import os
import time
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy import create_engine, text
from app.config import get_settings, BACKEND_DIR
from app.utils.logger import logger

settings = get_settings()

# File to Table mapping for all 9 original Olist CSV files
OLIST_FILES_MAP = {
    "olist_orders_dataset.csv": {
        "table": "orders",
        "date_cols": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "primary_key": "order_id",
        "indexes": ["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
    },
    "olist_order_items_dataset.csv": {
        "table": "order_items",
        "date_cols": ["shipping_limit_date"],
        "primary_key": None,  # Composite (order_id, order_item_id)
        "indexes": ["order_id", "product_id", "seller_id"],
    },
    "olist_customers_dataset.csv": {
        "table": "customers",
        "date_cols": [],
        "primary_key": "customer_id",
        "indexes": ["customer_id", "customer_unique_id", "customer_state"],
    },
    "olist_order_payments_dataset.csv": {
        "table": "order_payments",
        "date_cols": [],
        "primary_key": None,
        "indexes": ["order_id", "payment_type"],
    },
    "olist_order_reviews_dataset.csv": {
        "table": "order_reviews",
        "date_cols": ["review_creation_date", "review_answer_timestamp"],
        "primary_key": None,
        "indexes": ["review_id", "order_id", "review_score"],
    },
    "olist_products_dataset.csv": {
        "table": "products",
        "date_cols": [],
        "primary_key": "product_id",
        "indexes": ["product_id", "product_category_name"],
    },
    "olist_sellers_dataset.csv": {
        "table": "sellers",
        "date_cols": [],
        "primary_key": "seller_id",
        "indexes": ["seller_id", "seller_state"],
    },
    "olist_geolocation_dataset.csv": {
        "table": "geolocation",
        "date_cols": [],
        "primary_key": None,
        "indexes": ["geolocation_zip_code_prefix", "geolocation_state"],
    },
    "product_category_name_translation.csv": {
        "table": "product_category_name_translation",
        "date_cols": [],
        "primary_key": "product_category_name",
        "indexes": ["product_category_name"],
    },
}


def get_sqlite_path() -> Path:
    """Returns absolute path to the local SQLite database file."""
    # Ensure consistent path under backend directory
    return BACKEND_DIR / "aurora.db"


class OlistIngestionService:
    """
    Ingests all 9 original Olist Brazilian E-Commerce CSV files into SQLite.
    Preserves all records and original columns, normalizes date fields,
    computes missing value statistics, builds indexes, and generates audit reports.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir: Path = data_dir or settings.DATA_DIR
        self.db_path: Path = get_sqlite_path()

    def check_files_exist(self) -> Dict[str, Any]:
        """Verify existence and size of all 9 original CSV files."""
        status = {}
        all_found = True
        missing = []

        for filename in OLIST_FILES_MAP.keys():
            file_path = self.data_dir / filename
            if file_path.exists():
                status[filename] = {
                    "exists": True,
                    "size_bytes": file_path.stat().st_size,
                    "path": str(file_path),
                }
            else:
                status[filename] = {
                    "exists": False,
                    "size_bytes": 0,
                    "path": str(file_path),
                }
                all_found = False
                missing.append(filename)

        return {
            "all_files_found": all_found,
            "total_files": len(OLIST_FILES_MAP),
            "missing_files": missing,
            "files": status,
        }

    def ingest_all(self, force: bool = False) -> Dict[str, Any]:
        """
        Loads all 9 CSV files into SQLite database.
        Returns a comprehensive ingestion report.
        """
        start_overall = time.time()
        logger.info(f"Starting Olist CSV ingestion into SQLite at: {self.db_path}")

        files_check = self.check_files_exist()
        if not files_check["all_files_found"]:
            raise FileNotFoundError(
                f"Missing required Olist CSV files: {files_check['missing_files']}"
            )

        reports: List[Dict[str, Any]] = []
        total_rows_loaded = 0

        # Create sync SQLite engine for pandas
        sync_url = f"sqlite:///{self.db_path.as_posix()}"
        engine = create_engine(sync_url, echo=False)

        # Raw connection for PRAGMA optimizations during bulk ingestion
        raw_conn = sqlite3.connect(self.db_path)
        try:
            raw_conn.execute("PRAGMA synchronous = OFF")
            raw_conn.execute("PRAGMA journal_mode = MEMORY")
            raw_conn.execute("PRAGMA cache_size = 10000")
            raw_conn.commit()
        finally:
            raw_conn.close()

        for filename, config in OLIST_FILES_MAP.items():
            table_name = config["table"]
            date_cols = config["date_cols"]
            file_path = self.data_dir / filename
            file_start = time.time()

            logger.info(f"Ingesting '{filename}' -> table '{table_name}'...")

            try:
                # Read CSV with pandas, preserving all columns
                df = pd.read_csv(file_path, low_memory=False)
                row_count = len(df)
                col_count = len(df.columns)

                # Count missing values without dropping rows
                missing_by_col = {
                    col: int(df[col].isna().sum())
                    for col in df.columns
                    if df[col].isna().sum() > 0
                }
                total_missing = int(df.isna().sum().sum())

                # Parse date columns safely without dropping rows
                parsed_dates = []
                for date_col in date_cols:
                    if date_col in df.columns:
                        # Convert to datetime and then to standard ISO string format or leave as None
                        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
                        df[date_col] = df[date_col].dt.strftime("%Y-%m-%d %H:%M:%S")
                        parsed_dates.append(date_col)

                # Write DataFrame to SQLite
                chunksize = 20000 if row_count > 50000 else 5000
                df.to_sql(
                    name=table_name,
                    con=engine,
                    if_exists="replace",
                    index=False,
                    chunksize=chunksize,
                )

                # Create indexes on table
                with engine.begin() as conn:
                    for idx_col in config.get("indexes", []):
                        if idx_col in df.columns:
                            idx_name = f"idx_{table_name}_{idx_col}"
                            conn.execute(
                                text(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table_name} ({idx_col})")
                            )

                file_duration = round((time.time() - file_start) * 1000, 2)
                total_rows_loaded += row_count

                table_report = {
                    "filename": filename,
                    "table_name": table_name,
                    "status": "success",
                    "row_count": row_count,
                    "column_count": col_count,
                    "columns": list(df.columns),
                    "total_missing_values": total_missing,
                    "missing_by_column": missing_by_col,
                    "date_columns_parsed": parsed_dates,
                    "primary_key": config.get("primary_key"),
                    "duration_ms": file_duration,
                }
                reports.append(table_report)
                logger.info(
                    f"✓ Table '{table_name}' successfully loaded: {row_count:,} rows, "
                    f"{col_count} columns in {file_duration} ms"
                )

            except Exception as e:
                file_duration = round((time.time() - file_start) * 1000, 2)
                logger.error(f"Failed to ingest {filename}: {e}", exc_info=True)
                reports.append({
                    "filename": filename,
                    "table_name": table_name,
                    "status": "error",
                    "error": str(e),
                    "row_count": 0,
                    "column_count": 0,
                    "duration_ms": file_duration,
                })

        # Reset SQLite PRAGMAs back to WAL / NORMAL
        raw_conn = sqlite3.connect(self.db_path)
        try:
            raw_conn.execute("PRAGMA synchronous = NORMAL")
            raw_conn.execute("PRAGMA journal_mode = WAL")
            raw_conn.commit()
        finally:
            raw_conn.close()

        total_duration = round((time.time() - start_overall) * 1000, 2)
        db_size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0

        summary_report = {
            "status": "completed",
            "total_files": len(reports),
            "successful_tables": sum(1 for r in reports if r["status"] == "success"),
            "total_records_loaded": total_rows_loaded,
            "database_size_bytes": db_size_bytes,
            "database_size_mb": round(db_size_bytes / (1024 * 1024), 2),
            "total_duration_ms": total_duration,
            "tables": reports,
        }

        # Cache metadata in SQLite dataset_registry table
        self._record_registry(summary_report)

        return summary_report

    def _record_registry(self, summary_report: Dict[str, Any]) -> None:
        """Persist metadata of loaded tables into the dataset_registry table."""
        try:
            import json
            raw_conn = sqlite3.connect(self.db_path)
            c = raw_conn.cursor()
            for t in summary_report.get("tables", []):
                if t.get("status") == "success":
                    t_name = t["table_name"]
                    c.execute(
                        """
                        INSERT OR REPLACE INTO dataset_registry 
                        (id, name, file_path, row_count, column_count, summary_metadata, created_at)
                        VALUES (
                            (SELECT id FROM dataset_registry WHERE name = ?),
                            ?, ?, ?, ?, ?, datetime('now')
                        )
                        """,
                        (
                            t_name,
                            t_name,
                            str(self.data_dir / t["filename"]),
                            t["row_count"],
                            t["column_count"],
                            json.dumps(t),
                        ),
                    )
            raw_conn.commit()
            raw_conn.close()
        except Exception as e:
            logger.warning(f"Could not update dataset_registry: {e}")

    def get_ingestion_summary(self, dialect: Optional[str] = None) -> Dict[str, Any]:
        """
        Retrieves current table statistics directly from the active database
        (SQLite or PostgreSQL) without re-ingesting.
        """
        target_dialect = dialect or get_settings().active_dialect
        if target_dialect == "postgresql":
            return self._get_postgres_ingestion_summary()

        if not self.db_path.exists():
            return {"status": "uninitialized", "tables": [], "total_records": 0}

        raw_conn = sqlite3.connect(self.db_path)
        c = raw_conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        all_tables = [r[0] for r in c.fetchall()]

        # Filter for Olist tables
        olist_table_names = [cfg["table"] for cfg in OLIST_FILES_MAP.values()]
        active_olist_tables = [t for t in all_tables if t in olist_table_names]

        table_stats = []
        total_rows = 0

        for t in active_olist_tables:
            try:
                row_cnt = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                col_info = c.execute(f"PRAGMA table_info({t})").fetchall()
                total_rows += row_cnt
                table_stats.append({
                    "table_name": t,
                    "row_count": row_cnt,
                    "column_count": len(col_info),
                    "columns": [col[1] for col in col_info],
                })
            except Exception as e:
                logger.warning(f"Error fetching stats for {t}: {e}")

        raw_conn.close()

        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0

        return {
            "status": "ready" if len(active_olist_tables) == len(OLIST_FILES_MAP) else "partial",
            "total_tables": len(active_olist_tables),
            "expected_tables": len(OLIST_FILES_MAP),
            "total_records": total_rows,
            "database_size_mb": round(db_size / (1024 * 1024), 2),
            "tables": table_stats,
        }

    def _get_postgres_ingestion_summary(self) -> Dict[str, Any]:
        import psycopg
        from psycopg.rows import dict_row

        settings = get_settings()
        dsn = settings.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
        olist_table_names = [cfg["table"] for cfg in OLIST_FILES_MAP.values()]
        table_stats = []
        total_rows = 0
        db_size_bytes = 0

        try:
            with psycopg.connect(
                dsn,
                connect_timeout=settings.POSTGRES_CONNECT_TIMEOUT_S,
                options=f"-c statement_timeout={settings.POSTGRES_STATEMENT_TIMEOUT_MS} -c default_transaction_read_only=on",
                row_factory=dict_row,
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_database_size(current_database()) AS sz")
                    db_size_bytes = int(cur.fetchone()["sz"])

                    cur.execute(
                        """
                        SELECT table_name
                        FROM information_schema.tables
                        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                        """
                    )
                    existing = {r["table_name"] for r in cur.fetchall()}

                    for t in olist_table_names:
                        if t not in existing:
                            continue
                        cur.execute(f'SELECT COUNT(*) AS cnt FROM "{t}"')
                        row_cnt = int(cur.fetchone()["cnt"])
                        cur.execute(
                            """
                            SELECT column_name
                            FROM information_schema.columns
                            WHERE table_schema = 'public' AND table_name = %s
                            ORDER BY ordinal_position
                            """,
                            (t,),
                        )
                        cols = [r["column_name"] for r in cur.fetchall()]
                        total_rows += row_cnt
                        table_stats.append({
                            "table_name": t,
                            "row_count": row_cnt,
                            "column_count": len(cols),
                            "columns": cols,
                        })
        except Exception as e:
            logger.warning(f"Error fetching PostgreSQL ingestion summary: {e}")
            return {
                "status": "error",
                "total_tables": 0,
                "expected_tables": len(OLIST_FILES_MAP),
                "total_records": 0,
                "database_size_mb": 0.0,
                "tables": [],
            }

        return {
            "status": "ready" if len(table_stats) == len(OLIST_FILES_MAP) else "partial",
            "total_tables": len(table_stats),
            "expected_tables": len(OLIST_FILES_MAP),
            "total_records": total_rows,
            "database_size_mb": round(db_size_bytes / (1024 * 1024), 2),
            "tables": table_stats,
        }


olist_ingestion_service = OlistIngestionService()
