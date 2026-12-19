import sys
import os
import json
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.olist_ingestion import olist_ingestion_service
from app.services.schema_service import schema_discovery_service

if __name__ == "__main__":
    print("=" * 60)
    print("AURORA PHASE 2: OLIST BRAZILIAN E-COMMERCE INGESTION")
    print("=" * 60)

    # 1. Verify files exist
    files_check = olist_ingestion_service.check_files_exist()
    print(f"Total files detected: {files_check['total_files']}")
    for fname, info in files_check["files"].items():
        size_kb = round(info["size_bytes"] / 1024, 1)
        print(f"  • {fname}: {'FOUND' if info['exists'] else 'MISSING'} ({size_kb} KB)")

    if not files_check["all_files_found"]:
        print(f"ERROR: Missing files: {files_check['missing_files']}")
        sys.exit(1)

    # 2. Ingest all 9 tables
    print("\nLoading 9 CSV files into SQLite...")
    report = olist_ingestion_service.ingest_all()

    print("\n" + "=" * 60)
    print("INGESTION AUDIT REPORT")
    print("=" * 60)
    print(f"Status: {report['status'].upper()}")
    print(f"Total Tables Created: {report['successful_tables']} / {report['total_files']}")
    print(f"Total Records Ingested: {report['total_records_loaded']:,}")
    print(f"Database Size on Disk: {report['database_size_mb']} MB")
    print(f"Total Execution Time: {round(report['total_duration_ms'] / 1000, 2)} seconds\n")

    print(f"{'Table Name':<35} | {'Rows':<10} | {'Cols':<5} | {'Missing':<10} | {'Time (ms)':<10}")
    print("-" * 80)
    for t in report["tables"]:
        tname = t["table_name"]
        rows = f"{t['row_count']:,}"
        cols = t["column_count"]
        missing = f"{t['total_missing_values']:,}"
        ms = t["duration_ms"]
        print(f"{tname:<35} | {rows:<10} | {cols:<5} | {missing:<10} | {ms:<10}")

    # 3. Discover schema and verify relationships
    print("\n" + "=" * 60)
    print("AUTOMATIC SCHEMA DISCOVERY")
    print("=" * 60)
    discovered = schema_discovery_service.discover_tables()
    for d in discovered:
        pk = ", ".join(d["primary_key"]) if d["primary_key"] else "None (Composite/Log)"
        print(f"  • Table: {d['table_name']:<30} | Rows: {d['row_count']:,} | PK: {pk}")

    print("\nRelationships:")
    for rel in schema_discovery_service.discover_schema()["relationships"]:
        print(f"  • {rel['parent_table']}.{rel['parent_column']} -> {rel['child_table']}.{rel['child_column']} ({rel['type']})")
