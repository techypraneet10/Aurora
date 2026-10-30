import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
from app.config import get_settings, BACKEND_DIR
from app.services.olist_ingestion import get_sqlite_path
from app.utils.logger import logger

settings = get_settings()

# Known foreign key relationships in the Olist schema architecture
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
        "description": "CRITICAL REVENUE RELATIONSHIP: An order can be paid across multiple methods/vouchers/installments. Sum of payment_value gives total paid.",
    },
    {
        "parent_table": "orders",
        "parent_column": "order_id",
        "child_table": "order_reviews",
        "child_column": "order_id",
        "type": "one-to-many",
        "description": "Orders receive customer feedback ratings (review_score 1 to 5) and commentary.",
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
        "description": "Portuguese category names mapped to English translations.",
    },
]


class SchemaDiscoveryService:
    """
    Automatically inspects SQLite database tables, columns, data types,
    primary keys, foreign keys, and relationship semantics.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or get_sqlite_path()

    def get_connection(self) -> sqlite3.Connection:
        """Returns SQLite connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def discover_tables(self) -> List[Dict[str, Any]]:
        """
        Discovers all user tables in the SQLite database with row counts and column counts.
        """
        if not self.db_path.exists():
            return []

        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        tables = [r["name"] for r in cursor.fetchall()]

        results = []
        for table in tables:
            try:
                row_cnt = cursor.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                cols = cursor.execute(f"PRAGMA table_info({table})").fetchall()
                results.append({
                    "table_name": table,
                    "row_count": row_cnt,
                    "column_count": len(cols),
                    "primary_key": [c["name"] for c in cols if c["pk"] > 0],
                })
            except Exception as e:
                logger.warning(f"Error inspecting table {table}: {e}")

        conn.close()
        return results

    def discover_schema(self) -> Dict[str, Any]:
        """
        Full schema discovery: tables, column definitions, primary keys,
        foreign keys, relationship map, and revenue calculation semantics.
        """
        if not self.db_path.exists():
            return {"tables": {}, "relationships": [], "revenue_semantics": {}}

        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        table_names = [r["name"] for r in cursor.fetchall()]

        schema_tables: Dict[str, Any] = {}

        for table in table_names:
            try:
                # Column metadata
                cols_raw = cursor.execute(f"PRAGMA table_info({table})").fetchall()
                columns = []
                for c in cols_raw:
                    columns.append({
                        "name": c["name"],
                        "type": c["type"],
                        "nullable": not bool(c["notnull"]),
                        "is_primary_key": bool(c["pk"]),
                    })

                # Sample records
                sample_rows = cursor.execute(f"SELECT * FROM {table} LIMIT 3").fetchall()
                samples = [dict(row) for row in sample_rows]

                # Row count
                row_cnt = cursor.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

                # Foreign keys
                fks_raw = cursor.execute(f"PRAGMA foreign_key_list({table})").fetchall()
                foreign_keys = [
                    {
                        "column": fk["from"],
                        "referred_table": fk["table"],
                        "referred_column": fk["to"],
                    }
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
                logger.error(f"Error inspecting schema for table {table}: {e}", exc_info=True)

        conn.close()

        revenue_semantics = {
            "order_payments_revenue": {
                "formula": "SELECT SUM(payment_value) FROM order_payments",
                "scope": "Total payments processed across all customer orders, including credit card installments, boletos, and freight.",
                "best_for": "Top-line cashflow, gross payment volume (GMV), payment type revenue breakdown.",
            },
            "order_items_revenue": {
                "formula": "SELECT SUM(price) FROM order_items",
                "scope": "Gross product merchandise value (excluding freight). With freight: SUM(price) + SUM(freight_value).",
                "best_for": "Category sales analysis, seller revenue, product level margins.",
            },
            "join_warning": {
                "caution": "Do NOT perform direct simultaneous 1:M join between order_items and order_payments without pre-aggregation.",
                "reason": "An order with 3 items and 2 payments results in 6 joined rows (Cartesian explosion), duplicating payments and prices.",
                "safe_pattern": "To analyze revenue by product category, aggregate order_items directly (SUM(price)) without joining order_payments.",
            },
        }

        return {
            "tables": schema_tables,
            "relationships": OLIST_RELATIONSHIPS,
            "revenue_semantics": revenue_semantics,
        }

    def preview_table(
        self, table_name: str, limit: int = 50, offset: int = 0, search: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Preview rows from any discovered SQLite table with pagination and filtering.
        """
        if not self.db_path.exists():
            return {"table_name": table_name, "total_rows": 0, "records": []}

        conn = self.get_connection()
        cursor = conn.cursor()

        # Sanitize table name against sqlite_master
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name = ?", (table_name,))
        if not cursor.fetchone():
            conn.close()
            raise ValueError(f"Table '{table_name}' does not exist in database.")

        # Get total count
        total_rows = cursor.execute(f"SELECT count(*) FROM {table_name}").fetchone()[0]

        # Fetch records
        query = f"SELECT * FROM {table_name} LIMIT ? OFFSET ?"
        rows = cursor.execute(query, (limit, offset)).fetchall()
        records = [dict(r) for r in rows]

        # Fetch columns
        cols_info = cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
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

    def generate_schema_prompt_context(self) -> str:
        """
        Generates a concise, formatted schema context string for Gemini Text-to-SQL prompts.
        """
        schema_data = self.discover_schema()
        lines = ["# SQLite Database Schema for Olist Brazilian E-Commerce\n"]

        for table_name, info in schema_data.get("tables", {}).items():
            col_strs = [f"{c['name']} ({c['type']})" for c in info.get("columns", [])]
            lines.append(f"- **{table_name}** ({info.get('row_count', 0):,} rows):")
            lines.append(f"  Columns: {', '.join(col_strs)}")

        lines.append("\n# Key Relationships:")
        for rel in schema_data.get("relationships", []):
            lines.append(
                f"- `{rel['parent_table']}.{rel['parent_column']}` -> `{rel['child_table']}.{rel['child_column']}` ({rel['type']}): {rel['description']}"
            )

        lines.append("\n# Revenue Calculation Guidance:")
        rev = schema_data.get("revenue_semantics", {})
        lines.append(f"- Cash GMV: {rev.get('order_payments_revenue', {}).get('formula')}")
        lines.append(f"- Product Sales: {rev.get('order_items_revenue', {}).get('formula')}")
        lines.append(f"- Join Rule: {rev.get('join_warning', {}).get('caution')}")

        return "\n".join(lines)


schema_discovery_service = SchemaDiscoveryService()
