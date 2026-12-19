import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
DB_PATH = ROOT / "backend" / "aurora.db"
SQL_FILE = Path(__file__).resolve().parent / "olist_reference_queries.sql"
OUT_JSON = Path(__file__).resolve().parent / "baseline_metrics_results.json"


def parse_named_queries(sql_text: str) -> dict:
    blocks = re.split(r"--\s*name:\s*([a-zA-Z0-9_]+)\s*\n", sql_text)
    queries = {}
    for i in range(1, len(blocks), 2):
        name = blocks[i].strip()
        body = blocks[i + 1].split("-- ")[0].strip().rstrip(";")
        queries[name] = body
    return queries


def main():
    sql_text = SQL_FILE.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)

    uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    results = {}
    for name, query in queries.items():
        rows = [dict(r) for r in cur.execute(query).fetchall()]
        results[name] = rows
        print(f"[{name}] -> {len(rows)} row(s): {rows[:2]}")

    conn.close()
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved baseline metrics to {OUT_JSON}")


if __name__ == "__main__":
    main()
