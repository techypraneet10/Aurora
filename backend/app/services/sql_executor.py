import datetime
import decimal
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import psycopg
from psycopg.rows import dict_row
from app.config import get_settings
from app.services.olist_ingestion import get_sqlite_path
from app.utils.logger import logger

DEFAULT_MAX_ROWS = 500
ABSOLUTE_MAX_ROWS = 1000
QUERY_TIMEOUT_SECONDS = 15.0


def _serialize_value(val: Any) -> Any:
    if isinstance(val, decimal.Decimal):
        return float(val)
    if isinstance(val, (datetime.datetime, datetime.date)):
        return val.isoformat()
    return val


def _serialize_records(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{k: _serialize_value(v) for k, v in row.items()} for row in rows]


class CancellationToken:
    """Thread-safe cancellation token capable of cancelling active DB work."""

    def __init__(self) -> None:
        self._cancelled = threading.Event()
        self._lock = threading.Lock()
        self._active_pg_conn: Optional[psycopg.Connection] = None
        self._active_sqlite_conn: Optional[sqlite3.Connection] = None

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled.is_set()

    def attach_pg(self, conn: Optional[psycopg.Connection]) -> None:
        with self._lock:
            self._active_pg_conn = conn

    def attach_sqlite(self, conn: Optional[sqlite3.Connection]) -> None:
        with self._lock:
            self._active_sqlite_conn = conn

    def cancel(self) -> None:
        self._cancelled.set()
        with self._lock:
            if self._active_pg_conn is not None:
                try:
                    self._active_pg_conn.cancel()
                except Exception:
                    pass
            if self._active_sqlite_conn is not None:
                try:
                    self._active_sqlite_conn.interrupt()
                except Exception:
                    pass


class SQLExecutor:
    """
    Executes validated read-only SQL queries against SQLite (?mode=ro) or
    PostgreSQL (restricted aurora_analytics role), with parameter binding,
    truncation detection, statement timeouts, snapshot batching, and cancellation.
    """

    def __init__(self, db_path: Optional[Path] = None, dialect: Optional[str] = None):
        self.db_path = db_path or get_sqlite_path()
        self._explicit_dialect = dialect

    @property
    def dialect(self) -> str:
        return self._explicit_dialect or get_settings().active_dialect

    def get_readonly_connection(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(f"SQLite database file not found at {self.db_path}")
        uri = f"file:{self.db_path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(
            uri,
            uri=True,
            timeout=QUERY_TIMEOUT_SECONDS,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        return conn

    def get_postgres_readonly_connection(self) -> psycopg.Connection:
        settings = get_settings()
        dsn = settings.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
        return psycopg.connect(
            dsn,
            connect_timeout=settings.POSTGRES_CONNECT_TIMEOUT_S,
            options=f"-c statement_timeout={settings.POSTGRES_STATEMENT_TIMEOUT_MS} -c default_transaction_read_only=on",
            row_factory=dict_row,
        )

    def execute_query(
        self,
        sql: str,
        max_rows: int = DEFAULT_MAX_ROWS,
        dialect: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        cancel_token: Optional[CancellationToken] = None,
    ) -> Dict[str, Any]:
        target_dialect = dialect or self.dialect
        clamped_max_rows = min(max(1, max_rows), ABSOLUTE_MAX_ROWS)
        start_time = time.perf_counter()

        if cancel_token and cancel_token.is_cancelled:
            return {
                "status": "cancelled",
                "dialect": target_dialect,
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": 0.0,
                "error": "Query cancelled before execution.",
                "error_category": "cancelled",
            }

        if target_dialect == "postgresql":
            return self._execute_postgres(sql, clamped_max_rows, start_time, params, cancel_token)
        return self._execute_sqlite(sql, clamped_max_rows, start_time, params, cancel_token)

    def execute_snapshot_batch(
        self,
        queries: List[Dict[str, Any]],
        max_rows: int = DEFAULT_MAX_ROWS,
        dialect: Optional[str] = None,
        cancel_token: Optional[CancellationToken] = None,
    ) -> List[Dict[str, Any]]:
        """
        Executes multiple dependent read-only queries under a single consistent
        REPEATABLE READ READ ONLY snapshot on PostgreSQL (or single connection on SQLite),
        never holding the transaction open during LLM calls.
        """
        target_dialect = dialect or self.dialect
        clamped = min(max(1, max_rows), ABSOLUTE_MAX_ROWS)
        if target_dialect != "postgresql":
            return [
                self.execute_query(
                    q["sql"], max_rows=clamped, dialect="sqlite", params=q.get("params"), cancel_token=cancel_token
                )
                for q in queries
            ]

        conn = None
        results: List[Dict[str, Any]] = []
        try:
            conn = self.get_postgres_readonly_connection()
            if cancel_token:
                cancel_token.attach_pg(conn)
            with conn.cursor() as cur:
                cur.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
                for q in queries:
                    if cancel_token and cancel_token.is_cancelled:
                        results.append(
                            {
                                "status": "cancelled",
                                "dialect": "postgresql",
                                "columns": [],
                                "records": [],
                                "row_count": 0,
                                "truncated": False,
                                "execution_time_ms": 0.0,
                                "error": "Execution cancelled.",
                                "error_category": "cancelled",
                            }
                        )
                        continue
                    t0 = time.perf_counter()
                    cur.execute(q["sql"], q.get("params"))
                    cols = [d.name for d in cur.description] if cur.description else []
                    raw = cur.fetchmany(clamped + 1)
                    truncated = len(raw) > clamped
                    records = _serialize_records(list(raw[:clamped]))
                    results.append(
                        {
                            "status": "success",
                            "dialect": "postgresql",
                            "columns": cols,
                            "records": records,
                            "row_count": len(records),
                            "truncated": truncated,
                            "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
                            "error": None,
                            "error_category": None,
                        }
                    )
                cur.execute("COMMIT")
            return results
        except Exception as e:
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            raise e
        finally:
            if cancel_token:
                cancel_token.attach_pg(None)
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def _execute_sqlite(
        self,
        sql: str,
        max_rows: int,
        start_time: float,
        params: Optional[Dict[str, Any]],
        cancel_token: Optional[CancellationToken],
    ) -> Dict[str, Any]:
        conn = None
        try:
            conn = self.get_readonly_connection()
            if cancel_token:
                cancel_token.attach_sqlite(conn)
            cursor = conn.cursor()
            if params:
                # Convert %(name)s style to :name for sqlite3 if needed
                sqlite_sql = sql
                for k in params:
                    sqlite_sql = sqlite_sql.replace(f"%({k})s", f":{k}")
                cursor.execute(sqlite_sql, params)
            else:
                cursor.execute(sql)
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            raw_rows = cursor.fetchmany(max_rows + 1)
            truncated = len(raw_rows) > max_rows
            records = _serialize_records([dict(row) for row in raw_rows[:max_rows]])
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return {
                "status": "success",
                "dialect": "sqlite",
                "columns": columns,
                "records": records,
                "row_count": len(records),
                "truncated": truncated,
                "execution_time_ms": execution_time_ms,
                "error": None,
                "error_category": None,
            }
        except sqlite3.OperationalError as oe:
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            is_interrupted = "interrupted" in str(oe).lower()
            return {
                "status": "cancelled" if is_interrupted else "error",
                "dialect": "sqlite",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": execution_time_ms,
                "error": f"SQLite execution error: {str(oe)}",
                "error_category": "cancelled" if is_interrupted else "operational_error",
            }
        except Exception as e:
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return {
                "status": "error",
                "dialect": "sqlite",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": execution_time_ms,
                "error": f"Database execution error: {str(e)}",
                "error_category": "database_error",
            }
        finally:
            if cancel_token:
                cancel_token.attach_sqlite(None)
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def _execute_postgres(
        self,
        sql: str,
        max_rows: int,
        start_time: float,
        params: Optional[Dict[str, Any]],
        cancel_token: Optional[CancellationToken],
    ) -> Dict[str, Any]:
        conn = None
        try:
            conn = self.get_postgres_readonly_connection()
            if cancel_token:
                cancel_token.attach_pg(conn)
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                columns = [desc.name for desc in cursor.description] if cursor.description else []
                raw_rows = cursor.fetchmany(max_rows + 1)
                truncated = len(raw_rows) > max_rows
                records = _serialize_records(list(raw_rows[:max_rows]))
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return {
                "status": "success",
                "dialect": "postgresql",
                "columns": columns,
                "records": records,
                "row_count": len(records),
                "truncated": truncated,
                "execution_time_ms": execution_time_ms,
                "error": None,
                "error_category": None,
            }
        except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction) as pe:
            return {
                "status": "error",
                "dialect": "postgresql",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": round((time.perf_counter() - start_time) * 1000, 2),
                "error": f"PostgreSQL permission/read-only error: {str(pe)}",
                "error_category": "permission_error",
            }
        except psycopg.errors.QueryCanceled as qe:
            is_user_cancel = bool(cancel_token and cancel_token.is_cancelled)
            return {
                "status": "cancelled" if is_user_cancel else "error",
                "dialect": "postgresql",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": round((time.perf_counter() - start_time) * 1000, 2),
                "error": f"PostgreSQL query cancelled/timed out: {str(qe)}",
                "error_category": "cancelled" if is_user_cancel else "timeout_error",
            }
        except psycopg.Error as pe:
            return {
                "status": "error",
                "dialect": "postgresql",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": round((time.perf_counter() - start_time) * 1000, 2),
                "error": f"PostgreSQL execution error: {str(pe)}",
                "error_category": "operational_error",
            }
        except Exception as e:
            return {
                "status": "error",
                "dialect": "postgresql",
                "columns": [],
                "records": [],
                "row_count": 0,
                "truncated": False,
                "execution_time_ms": round((time.perf_counter() - start_time) * 1000, 2),
                "error": f"PostgreSQL connection/execution error: {str(e)}",
                "error_category": "database_error",
            }
        finally:
            if cancel_token:
                cancel_token.attach_pg(None)
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass


sql_executor = SQLExecutor()
