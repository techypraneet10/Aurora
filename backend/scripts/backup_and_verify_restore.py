"""
PostgreSQL backup and isolated restore verification script for AURORA V2.
Executes pg_dump inside aurora-postgres, restores into an isolated temporary
database 'aurora_restore_verify', verifies all 9 Olist table counts, financial
reference totals, and Alembic revision, then cleans up the temporary DB.
"""
import json
import os
import subprocess
import time
from pathlib import Path
from dotenv import load_dotenv
import psycopg

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

EXPECTED_COUNTS = {
    "orders": 99441,
    "order_items": 112650,
    "customers": 99441,
    "order_payments": 103886,
    "order_reviews": 99224,
    "products": 32951,
    "sellers": 3095,
    "geolocation": 1000163,
    "product_category_name_translation": 71,
}


def run_backup_and_restore_verify() -> dict:
    container = os.getenv("POSTGRES_CONTAINER", "aurora-postgres")
    owner = os.getenv("POSTGRES_USER", "aurora_owner")
    db_name = os.getenv("POSTGRES_DB", "aurora")
    pw = os.getenv("POSTGRES_PASSWORD", "aurora_owner_dev")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = int(os.getenv("POSTGRES_PORT", "5433"))

    dump_path = "/tmp/aurora_rc1_verify.dump"
    temp_db = "aurora_restore_verify"

    # 1. Backup using pg_dump custom format
    t0 = time.perf_counter()
    subprocess.run(
        ["docker", "exec", container, "pg_dump", "-U", owner, "-d", db_name, "-Fc", "-f", dump_path],
        check=True,
    )
    backup_ms = round((time.perf_counter() - t0) * 1000, 2)

    size_out = subprocess.check_output(
        ["docker", "exec", container, "stat", "-c", "%s", dump_path],
        text=True,
    ).strip()

    # 2. Create isolated temporary database
    with psycopg.connect(host=host, port=port, dbname="postgres", user=owner, password=pw, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {temp_db};")
            cur.execute(f"CREATE DATABASE {temp_db} OWNER {owner};")

    # 3. Restore into isolated database
    t1 = time.perf_counter()
    subprocess.run(
        ["docker", "exec", container, "pg_restore", "-U", owner, "-d", temp_db, "--no-owner", "--no-privileges", dump_path],
        check=True,
    )
    restore_ms = round((time.perf_counter() - t1) * 1000, 2)

    # 4. Verify counts, financial totals, and Alembic revision in restored DB
    counts = {}
    with psycopg.connect(host=host, port=port, dbname=temp_db, user=owner, password=pw) as rconn:
        with rconn.cursor() as cur:
            for tbl in EXPECTED_COUNTS:
                cur.execute(f"SELECT COUNT(*) FROM {tbl};")
                counts[tbl] = cur.fetchone()[0]
            cur.execute("SELECT ROUND(SUM(price)::numeric, 2) FROM order_items;")
            merch_rev = float(cur.fetchone()[0])
            cur.execute("SELECT ROUND(SUM(payment_value)::numeric, 2) FROM order_payments;")
            pay_vol = float(cur.fetchone()[0])
            cur.execute("SELECT version_num FROM alembic_version LIMIT 1;")
            alembic_rev = cur.fetchone()[0]

    # 5. Cleanup temporary DB and dump file
    with psycopg.connect(host=host, port=port, dbname="postgres", user=owner, password=pw, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {temp_db};")
    subprocess.run(["docker", "exec", container, "rm", "-f", dump_path], check=True)

    counts_match = counts == EXPECTED_COUNTS
    total_rows = sum(counts.values())
    return {
        "backup_duration_ms": backup_ms,
        "restore_duration_ms": restore_ms,
        "dump_size_bytes": int(size_out),
        "total_restored_records": total_rows,
        "all_9_counts_match": counts_match,
        "merchandise_revenue": merch_rev,
        "payment_volume": pay_vol,
        "alembic_revision": alembic_rev,
    }


if __name__ == "__main__":
    print(json.dumps(run_backup_and_restore_verify(), indent=2))
