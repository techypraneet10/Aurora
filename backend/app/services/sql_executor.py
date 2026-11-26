import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from app.config import get_settings
from app.services.olist_ingestion import get_sqlite_path
from app.utils.logger import logger

settings = get_settings()

DEFAULT_MAX_ROWS = 500
ABSOLUTE_MAX_ROWS = 1000
QUERY_TIMEOUT_SECONDS = 15.0


class SQLExecutor:
    """
    Executes validated SQL queries against SQLite strictly using a read-only URI connection,
    with enforced row limits and execution timing.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or get_sqlite_path()

    def get_readonly_connection(self) -> sqlite3.Connection:
        """
        Creates a strictly read-only SQLite connection using the 'mode=ro' URI parameter.
        Even if an unsafe query somehow bypassed AST validation, SQLite's C-engine
        will reject write attempts with sqlite3.OperationalError.
        """
        if not self.db_path.exists():
            raise FileNotFoundError(f"SQLite database file not found at {self.db_path}")

        # SQLite URI connection string
        uri = f"file:{self.db_path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(
            uri,
            uri=True,
            timeout=QUERY_TIMEOUT_SECONDS,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        return conn

    def execute_query(
        self,
        sql: str,
        max_rows: int = DEFAULT_MAX_ROWS,
    ) -> Dict[str, Any]:
        """
        Executes a validated read-only SQL query.
        Returns:
            {
                "status": "success" | "error",
                "columns": List[str],
                "records": List[Dict[str, Any]],
                "row_count": int,
                "execution_time_ms": float,
                "error": Optional[str],
            }
        """
        clamped_max_rows = min(max(1, max_rows), ABSOLUTE_MAX_ROWS)
        start_time = time.perf_counter()

        conn = None
        try:
            conn = self.get_readonly_connection()
            cursor = conn.cursor()

            # Execute query
            cursor.execute(sql)

            # Extract columns from cursor description
            columns = [desc[0] for desc in cursor.description] if cursor.description else []

            # Fetch rows up to clamped_max_rows
            raw_rows = cursor.fetchmany(clamped_max_rows)
            records = [dict(row) for row in raw_rows]

            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)

            return {
                "status": "success",
                "columns": columns,
                "records": records,
                "row_count": len(records),
                "execution_time_ms": execution_time_ms,
                "error": None,
            }

        except sqlite3.OperationalError as oe:
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.warning(f"SQLite operational error executing query: {oe}")
            return {
                "status": "error",
                "columns": [],
                "records": [],
                "row_count": 0,
                "execution_time_ms": execution_time_ms,
                "error": f"SQLite execution error: {str(oe)}",
            }
        except Exception as e:
            execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.error(f"Unexpected query execution error: {e}", exc_info=True)
            return {
                "status": "error",
                "columns": [],
                "records": [],
                "row_count": 0,
                "execution_time_ms": execution_time_ms,
                "error": f"Database execution error: {str(e)}",
            }
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass


sql_executor = SQLExecutor()
