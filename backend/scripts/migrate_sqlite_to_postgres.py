"""
AURORA V2 Phase 1: Reproducible, idempotent SQLite -> PostgreSQL Olist data migration.

Uses:
- Source: backend/aurora.db (strictly ?mode=ro) + CSV SHA-256 verification against docs/v2/DATASET_MANIFEST.json
- Target: PostgreSQL 16 via aurora_ingestor role (psycopg COPY FROM STDIN)
- Audit: Records per-table migration metrics in migration_audit_logs (via aurora_owner/ingestor)
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg

import os
ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings

MANIFEST_PATH = Path(os.getenv("AURORA_MANIFEST_PATH", str(ROOT / "docs" / "v2" / "DATASET_MANIFEST.json")))
SQLITE_PATH = Path(os.getenv("AURORA_SQLITE_PATH", str(BACKEND_DIR / "aurora.db")))
DATA_DIR = Path(os.getenv("AURORA_DATA_DIR", str(BACKEND_DIR / "data" / "olist")))

# Topological order respecting foreign-key dependencies
MIGRATION_ORDER = [
    ("product_category_name_translation", ["product_category_name", "product_category_name_english"]),
    ("customers", ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"]),
    ("sellers", ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]),
    (
        "products",
        [
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    ),
    (
        "orders",
        [
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    ),
    (
        "order_items",
        [
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ],
    ),
    (
        "order_payments",
        ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
    ),
    (
        "order_reviews",
        [
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ],
    ),
    (
        "geolocation",
        [
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ],
    ),
]


INT_COLUMNS = {
    "product_name_lenght",
    "product_description_lenght",
    "product_photos_qty",
    "product_weight_g",
    "product_length_cm",
    "product_height_cm",
    "product_width_cm",
    "order_item_id",
    "payment_sequential",
    "payment_installments",
    "review_score",
}


def _coerce_row(cols: list, row: tuple) -> tuple:
    out = []
    for col, val in zip(cols, row):
        if val is not None and col in INT_COLUMNS and isinstance(val, float) and val.is_integer():
            out.append(int(val))
        else:
            out.append(val)
    return tuple(out)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_source_checksums() -> dict:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Phase 0 manifest not found at {MANIFEST_PATH}")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    expected_csvs = manifest.get("source_csv_files", {})
    results = {}
    for fname, meta in expected_csvs.items():
        fpath = DATA_DIR / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Source CSV missing: {fpath}")
        actual = sha256_file(fpath)
        if actual != meta["sha256"]:
            raise ValueError(f"Checksum mismatch for {fname}: expected {meta['sha256']}, got {actual}")
        results[fname] = actual
    return results


def migrate(confirm_truncate: bool = False) -> int:
    settings = get_settings()
    migration_id = f"mig_{uuid.uuid4().hex[:12]}"
    print(f"=== AURORA V2 PostgreSQL Migration ({migration_id}) ===")

    # 1. Verify source CSV checksums against Phase 0 manifest
    checksums = verify_source_checksums()
    print(f"Verified SHA-256 checksums for {len(checksums)} source CSV files.")

    # 2. Connect to SQLite (?mode=ro) and PostgreSQL (aurora_ingestor)
    sqlite_uri = f"file:{SQLITE_PATH.resolve().as_posix()}?mode=ro&immutable=1"
    s_conn = sqlite3.connect(sqlite_uri, uri=True)
    s_cur = s_conn.cursor()

    pg_dsn = settings.postgres_ingestor_dsn.replace("postgresql+psycopg://", "postgresql://")
    total_loaded = 0
    failed = False

    with psycopg.connect(pg_dsn, connect_timeout=settings.POSTGRES_CONNECT_TIMEOUT_S) as pg_conn:
        with pg_conn.cursor() as pg_cur:
            # Check if any Olist table already contains data
            existing_total = 0
            for tname, _ in MIGRATION_ORDER:
                pg_cur.execute(f'SELECT COUNT(*) FROM "{tname}"')
                existing_total += pg_cur.fetchone()[0]

            if existing_total > 0 and not confirm_truncate:
                print(
                    f"Target PostgreSQL already has {existing_total:,} Olist rows. "
                    "Skipping destructive re-ingestion (pass --confirm-truncate to reload)."
                )
                s_conn.close()
                return 0

            if existing_total > 0 and confirm_truncate:
                print("Truncating existing Olist tables (--confirm-truncate confirmed)...")
                table_list = ", ".join(t for t, _ in reversed(MIGRATION_ORDER))
                pg_cur.execute(f"TRUNCATE TABLE {table_list} CASCADE")
                pg_conn.commit()

            for table_name, cols in MIGRATION_ORDER:
                t0 = time.perf_counter()
                expected_rows = s_cur.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()[0]
                col_select = ", ".join(f'"{c}"' for c in cols)
                rows_written = 0

                try:
                    with pg_cur.copy(f'COPY "{table_name}" ({col_select}) FROM STDIN') as copy:
                        s_cur.execute(f'SELECT {col_select} FROM "{table_name}"')
                        while True:
                            batch = s_cur.fetchmany(10000)
                            if not batch:
                                break
                            for row in batch:
                                copy.write_row(_coerce_row(cols, row))
                                rows_written += 1

                    pg_cur.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                    pg_count = pg_cur.fetchone()[0]
                    if pg_count != expected_rows:
                        raise RuntimeError(
                            f"Row count mismatch on {table_name}: expected {expected_rows}, got {pg_count}"
                        )

                    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
                    pg_cur.execute(
                        """
                        INSERT INTO migration_audit_logs
                        (migration_id, source_type, table_name, source_checksum, rows_expected, rows_loaded, duration_ms, status, error_message, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            migration_id,
                            "sqlite_ro_verified_csv",
                            table_name,
                            None,
                            expected_rows,
                            rows_written,
                            duration_ms,
                            "success",
                            None,
                            datetime.now(timezone.utc),
                        ),
                    )
                    pg_conn.commit()
                    total_loaded += rows_written
                    print(f"  [OK] {table_name:<35} {rows_written:>10,} / {expected_rows:>10,} ({duration_ms:.1f} ms)")
                except Exception as exc:
                    pg_conn.rollback()
                    failed = True
                    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
                    print(f"  [FAIL] {table_name}: {exc}")
                    try:
                        pg_cur.execute(
                            """
                            INSERT INTO migration_audit_logs
                            (migration_id, source_type, table_name, source_checksum, rows_expected, rows_loaded, duration_ms, status, error_message, created_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                migration_id,
                                "sqlite_ro_verified_csv",
                                table_name,
                                None,
                                expected_rows,
                                rows_written,
                                duration_ms,
                                "failed",
                                str(exc),
                                datetime.now(timezone.utc),
                            ),
                        )
                        pg_conn.commit()
                    except Exception:
                        pass
                    break

    s_conn.close()
    print(f"Total rows migrated: {total_loaded:,}")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate Olist data from SQLite to PostgreSQL.")
    parser.add_argument(
        "--confirm-truncate",
        action="store_true",
        help="Explicitly truncate existing PostgreSQL Olist tables before loading.",
    )
    args = parser.parse_args()
    sys.exit(migrate(confirm_truncate=args.confirm_truncate))
