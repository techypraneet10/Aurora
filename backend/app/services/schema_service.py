import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import psycopg
from psycopg.rows import dict_row
from app.config import get_settings
from app.semantic.catalog_service import semantic_catalog_service
from app.services.olist_ingestion import get_sqlite_path
from app.services.sql_executor import _serialize_records, sql_executor
from app.services.sql_validator import sql_validator
from app.utils.logger import logger

INTERNAL_TABLES = {"alembic_version", "migration_audit_logs"}

OLIST_RELATIONSHIPS = [
    {
        "parent_table": "customers",
        "parent_column": "customer_id",
        "child_table": "orders",
        "child_column": "customer_id",
        "type": "one-to-many",
        "description": "Each customer can place multiple orders. Customer location and unique ID link here.",
    },
    {
        "parent_table": "orders",
        "parent_column": "order_id",
        "child_table": "order_items",
        "child_column": "order_id",
        "type": "one-to-many",
        "description": "CRITICAL REVENUE RELATIONSHIP: An order can contain multiple items. Item price is in order_items.price.",
    },
    {
        "parent_table": "orders",
        "parent_column": "order_id",
        "child_table": "order_payments",
        "child_column": "order_id",
        "type": "one-to-many",
        "description": "CRITICAL REVENUE RELATIONSHIP: An order can be paid across multiple methods/vouchers/installments. Use LEFT JOIN when counting all orders.",
    },
    {
        "parent_table": "orders",
        "parent_column": "order_id",
        "child_table": "order_reviews",
        "child_column": "order_id",
        "type": "one-to-many",
        "description": "Orders receive customer feedback ratings (review_score 1 to 5). Composite key is (review_id, order_id).",
    },
    {
        "parent_table": "products",
        "parent_column": "product_id",
        "child_table": "order_items",
        "child_column": "product_id",
        "type": "one-to-many",
        "description": "Products catalog linked to each purchased line item.",
    },
    {
        "parent_table": "sellers",
        "parent_column": "seller_id",
        "child_table": "order_items",
        "child_column": "seller_id",
        "type": "one-to-many",
        "description": "Merchant fulfillment seller responsible for shipping each item.",
    },
    {
        "parent_table": "product_category_name_translation",
        "parent_column": "product_category_name",
        "child_table": "products",
        "child_column": "product_category_name",
        "type": "one-to-many",
        "description": "Portuguese category names mapped to English translations (use LEFT JOIN).",
    },
]


class SchemaDiscoveryService:
    """
    Dialect-aware schema discovery service supporting SQLite and PostgreSQL,
    integrated with the AURORA V2 Semantic Catalog and MCP-compatible interfaces.
    """

    def __init__(self, db_path: Optional[Path] = None, dialect: Optional[str] = None):
        self.db_path = db_path or get_sqlite_path()
        self._explicit_dialect = dialect

    @property
    def dialect(self) -> str:
        return self._explicit_dialect or get_settings().active_dialect

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _get_pg_connection(self) -> psycopg.Connection:
        settings = get_settings()
        dsn = settings.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
        return psycopg.connect(
            dsn,
            connect_timeout=settings.POSTGRES_CONNECT_TIMEOUT_S,
            options=f"-c statement_timeout={settings.POSTGRES_STATEMENT_TIMEOUT_MS} -c default_transaction_read_only=on",
            row_factory=dict_row,
        )

    def discover_tables(self, dialect: Optional[str] = None) -> List[Dict[str, Any]]:
        target = dialect or self.dialect
        if target == "postgresql":
            return self._discover_pg_tables()
        return self._discover_sqlite_tables()

    def _discover_sqlite_tables(self) -> List[Dict[str, Any]]:
        if not self.db_path.exists():
            return []
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        tables = [r["name"] for r in cursor.fetchall() if r["name"] not in INTERNAL_TABLES]
        results = []
        for table in tables:
            try:
                row_cnt = cursor.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                cols = cursor.execute(f'PRAGMA table_info("{table}")').fetchall()
                results.append({
                    "table_name": table,
                    "row_count": row_cnt,
                    "column_count": len(cols),
                    "primary_key": [c["name"] for c in cols if c["pk"] > 0],
                })
            except Exception as e:
                logger.warning(f"Error inspecting SQLite table {table}: {e}")
        conn.close()
        return results

    def _discover_pg_tables(self) -> List[Dict[str, Any]]:
        conn = self._get_pg_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                    """
                )
                tables = [r["table_name"] for r in cur.fetchall() if r["table_name"] not in INTERNAL_TABLES]
                results = []
                for table in tables:
                    cur.execute(f'SELECT COUNT(*) AS cnt FROM "{table}"')
                    row_cnt = int(cur.fetchone()["cnt"])
                    cur.execute(
                        """
                        SELECT column_name
                        FROM information_schema.columns
                        WHERE table_schema = 'public' AND table_name = %s
                        """,
                        (table,),
                    )
                    col_cnt = len(cur.fetchall())
                    cur.execute(
                        """
                        SELECT kcu.column_name
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.key_column_usage kcu
                          ON tc.constraint_name = kcu.constraint_name
                         AND tc.table_schema = kcu.table_schema
                        WHERE tc.constraint_type = 'PRIMARY KEY'
                          AND tc.table_schema = 'public'
                          AND tc.table_name = %s
                        ORDER BY kcu.ordinal_position
                        """,
                        (table,),
                    )
                    pks = [r["column_name"] for r in cur.fetchall()]
                    results.append({
                        "table_name": table,
                        "row_count": row_cnt,
                        "column_count": col_cnt,
                        "primary_key": pks,
                    })
                return results
        finally:
            conn.close()

    def discover_schema(self, dialect: Optional[str] = None) -> Dict[str, Any]:
        target = dialect or self.dialect
        if target == "postgresql":
            return self._discover_pg_schema()
        return self._discover_sqlite_schema()

    def _revenue_semantics(self) -> Dict[str, Any]:
        return {
            "order_payments_revenue": {
                "formula": "SELECT SUM(payment_value) FROM order_payments",
                "scope": "Total payments processed across all customer orders, including credit card installments, boletos, and freight.",
                "best_for": "Top-line cashflow, gross payment volume (GMV), payment type revenue breakdown.",
            },
            "order_items_revenue": {
                "formula": "SELECT SUM(price) FROM order_items",
                "scope": "Gross product merchandise value (excluding freight). With freight: SUM(price) + SUM(freight_value).",
                "best_for": "Category sales analysis, seller revenue, product level calculations.",
            },
            "join_warning": {
                "caution": "Do NOT perform direct simultaneous 1:M join between order_items and order_payments without pre-aggregation.",
                "reason": "Direct simultaneous joins produce 117,601 rows and inflate merchandise revenue by R$617,471.64 and payment volume by R$4,299,262.59.",
                "safe_pattern": "Pre-aggregate order_items and order_payments independently by order_id in separate CTEs before joining.",
            },
        }

    def _discover_sqlite_schema(self) -> Dict[str, Any]:
        if not self.db_path.exists():
            return {"tables": {}, "relationships": [], "revenue_semantics": {}}

        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        table_names = [r["name"] for r in cursor.fetchall() if r["name"] not in INTERNAL_TABLES]
        schema_tables: Dict[str, Any] = {}

        for table in table_names:
            try:
                cols_raw = cursor.execute(f'PRAGMA table_info("{table}")').fetchall()
                columns = [
                    {
                        "name": c["name"],
                        "type": c["type"],
                        "nullable": not bool(c["notnull"]),
                        "is_primary_key": bool(c["pk"]),
                    }
                    for c in cols_raw
                ]
                sample_rows = cursor.execute(f'SELECT * FROM "{table}" LIMIT 3').fetchall()
                samples = _serialize_records([dict(row) for row in sample_rows])
                row_cnt = cursor.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                fks_raw = cursor.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
                foreign_keys = [
                    {"column": fk["from"], "referred_table": fk["table"], "referred_column": fk["to"]}
                    for fk in fks_raw
                ]
                schema_tables[table] = {
                    "table_name": table,
                    "row_count": row_cnt,
                    "column_count": len(columns),
                    "columns": columns,
                    "foreign_keys": foreign_keys,
                    "sample_records": samples,
                }
            except Exception as e:
                logger.error(f"Error inspecting SQLite schema for table {table}: {e}", exc_info=True)

        conn.close()
        return {
            "tables": schema_tables,
            "relationships": OLIST_RELATIONSHIPS,
            "revenue_semantics": self._revenue_semantics(),
        }

    def _discover_pg_schema(self) -> Dict[str, Any]:
        conn = self._get_pg_connection()
        schema_tables: Dict[str, Any] = {}
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                    """
                )
                table_names = [r["table_name"] for r in cur.fetchall() if r["table_name"] not in INTERNAL_TABLES]

                for table in table_names:
                    cur.execute(
                        """
                        SELECT column_name, data_type, is_nullable
                        FROM information_schema.columns
                        WHERE table_schema = 'public' AND table_name = %s
                        ORDER BY ordinal_position
                        """,
                        (table,),
                    )
                    col_rows = cur.fetchall()

                    cur.execute(
                        """
                        SELECT kcu.column_name
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.key_column_usage kcu
                          ON tc.constraint_name = kcu.constraint_name
                         AND tc.table_schema = kcu.table_schema
                        WHERE tc.constraint_type = 'PRIMARY KEY'
                          AND tc.table_schema = 'public'
                          AND tc.table_name = %s
                        """,
                        (table,),
                    )
                    pk_set = {r["column_name"] for r in cur.fetchall()}

                    cur.execute(
                        """
                        SELECT
                            kcu.column_name AS column,
                            ccu.table_name AS referred_table,
                            ccu.column_name AS referred_column
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.key_column_usage kcu
                          ON tc.constraint_name = kcu.constraint_name
                         AND tc.table_schema = kcu.table_schema
                        JOIN information_schema.constraint_column_usage ccu
                          ON ccu.constraint_name = tc.constraint_name
                         AND ccu.table_schema = tc.table_schema
                        WHERE tc.constraint_type = 'FOREIGN KEY'
                          AND tc.table_schema = 'public'
                          AND tc.table_name = %s
                        """,
                        (table,),
                    )
                    fks = [dict(r) for r in cur.fetchall()]

                    cur.execute(f'SELECT COUNT(*) AS cnt FROM "{table}"')
                    row_cnt = int(cur.fetchone()["cnt"])

                    cur.execute(f'SELECT * FROM "{table}" LIMIT 3')
                    samples = _serialize_records(list(cur.fetchall()))

                    columns = [
                        {
                            "name": c["column_name"],
                            "type": c["data_type"].upper(),
                            "nullable": c["is_nullable"] == "YES",
                            "is_primary_key": c["column_name"] in pk_set,
                        }
                        for c in col_rows
                    ]

                    schema_tables[table] = {
                        "table_name": table,
                        "row_count": row_cnt,
                        "column_count": len(columns),
                        "columns": columns,
                        "foreign_keys": fks,
                        "sample_records": samples,
                    }
        finally:
            conn.close()

        return {
            "tables": schema_tables,
            "relationships": OLIST_RELATIONSHIPS,
            "revenue_semantics": self._revenue_semantics(),
        }

    def preview_table(
        self,
        table_name: str,
        limit: int = 50,
        offset: int = 0,
        search: Optional[str] = None,
        dialect: Optional[str] = None,
    ) -> Dict[str, Any]:
        target = dialect or self.dialect
        if target == "postgresql":
            return self._preview_pg_table(table_name, limit, offset)
        return self._preview_sqlite_table(table_name, limit, offset)

    def _preview_sqlite_table(self, table_name: str, limit: int, offset: int) -> Dict[str, Any]:
        if not self.db_path.exists():
            return {"table_name": table_name, "total_rows": 0, "limit": limit, "offset": offset, "columns": [], "records": []}
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name = ?", (table_name,))
        if not cursor.fetchone():
            conn.close()
            raise ValueError(f"Table '{table_name}' does not exist in database.")
        total_rows = cursor.execute(f'SELECT count(*) FROM "{table_name}"').fetchone()[0]
        rows = cursor.execute(f'SELECT * FROM "{table_name}" LIMIT ? OFFSET ?', (limit, offset)).fetchall()
        records = _serialize_records([dict(r) for r in rows])
        cols_info = cursor.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        columns = [{"name": c["name"], "type": c["type"]} for c in cols_info]
        conn.close()
        return {
            "table_name": table_name,
            "total_rows": total_rows,
            "limit": limit,
            "offset": offset,
            "columns": columns,
            "records": records,
        }

    def _preview_pg_table(self, table_name: str, limit: int, offset: int) -> Dict[str, Any]:
        conn = self._get_pg_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name = %s",
                    (table_name,),
                )
                if not cur.fetchone():
                    raise ValueError(f"Table '{table_name}' does not exist in PostgreSQL database.")
                cur.execute(f'SELECT COUNT(*) AS cnt FROM "{table_name}"')
                total_rows = int(cur.fetchone()["cnt"])
                cur.execute(f'SELECT * FROM "{table_name}" LIMIT %s OFFSET %s', (limit, offset))
                records = _serialize_records(list(cur.fetchall()))
                cur.execute(
                    """
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (table_name,),
                )
                columns = [{"name": c["column_name"], "type": c["data_type"].upper()} for c in cur.fetchall()]
                return {
                    "table_name": table_name,
                    "total_rows": total_rows,
                    "limit": limit,
                    "offset": offset,
                    "columns": columns,
                    "records": records,
                }
        finally:
            conn.close()

    def detect_schema_drift(self, dialect: Optional[str] = None) -> Dict[str, Any]:
        """Compares live database tables against the Semantic Catalog table registry."""
        live_tables = {t["table_name"]: t for t in self.discover_tables(dialect=dialect)}
        catalog_tables = {t.table_name: t for t in semantic_catalog_service.list_tables()}
        missing_in_db = sorted(set(catalog_tables) - set(live_tables))
        row_count_diffs = {}
        for tname, cat_t in catalog_tables.items():
            if tname in live_tables and live_tables[tname]["row_count"] != cat_t.record_count:
                row_count_diffs[tname] = {
                    "catalog_expected": cat_t.record_count,
                    "live_actual": live_tables[tname]["row_count"],
                }
        return {
            "dialect": dialect or self.dialect,
            "catalog_version": semantic_catalog_service.get_version(),
            "drift_detected": bool(missing_in_db or row_count_diffs),
            "missing_in_db": missing_in_db,
            "row_count_diffs": row_count_diffs,
        }

    def generate_schema_prompt_context(self, question: Optional[str] = None, dialect: Optional[str] = None) -> str:
        target = dialect or self.dialect
        schema_data = self.discover_schema(dialect=target)
        catalog_tables = {t.table_name for t in semantic_catalog_service.list_tables()}
        lines = [f"# {target.upper()} Database Schema for Olist Brazilian E-Commerce\n"]

        for table_name, info in schema_data.get("tables", {}).items():
            if table_name not in catalog_tables:
                continue
            col_strs = [f"{c['name']} ({c['type']})" for c in info.get("columns", [])]
            lines.append(f"- **{table_name}** ({info.get('row_count', 0):,} rows):")
            lines.append(f"  Columns: {', '.join(col_strs)}")

        if question:
            lines.append("\n" + semantic_catalog_service.generate_relevant_context(question, dialect=target))
        else:
            lines.append("\n# Key Relationships:")
            for rel in schema_data.get("relationships", []):
                lines.append(
                    f"- `{rel['parent_table']}.{rel['parent_column']}` -> `{rel['child_table']}.{rel['child_column']}` ({rel['type']}): {rel['description']}"
                )

        return "\n".join(lines)

    # --- MCP-compatible interface methods (Phase 2 ready) ---
    def list_datasets(self) -> List[Dict[str, Any]]:
        return semantic_catalog_service.list_datasets()

    def describe_schema(self, table_name: Optional[str] = None) -> Dict[str, Any]:
        schema = self.discover_schema()
        if table_name:
            return schema.get("tables", {}).get(table_name, {})
        return schema

    def validate_plan(self, sql: str, dialect: Optional[str] = None) -> Dict[str, Any]:
        ok, err, _ = sql_validator.validate(sql, dialect=dialect or self.dialect)
        return {"valid": ok, "error": err, "dialect": dialect or self.dialect}

    def execute_query(self, sql: str, max_rows: int = 500, dialect: Optional[str] = None) -> Dict[str, Any]:
        return sql_executor.execute_query(sql, max_rows=max_rows, dialect=dialect or self.dialect)


schema_discovery_service = SchemaDiscoveryService()
