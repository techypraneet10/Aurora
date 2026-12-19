import re
from typing import Any, List, Optional, Set, Tuple
import sqlglot
from sqlglot import exp
from app.config import get_settings
from app.semantic.catalog_service import semantic_catalog_service
from app.utils.logger import logger

FORBIDDEN_EXPRESSION_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Pragma,
    exp.TruncateTable,
    exp.Set,
    exp.Kill,
)

DANGEROUS_PATTERNS = [
    re.compile(r"\bATTACH\s+DATABASE\b", re.IGNORECASE),
    re.compile(r"\bDETACH\s+DATABASE\b", re.IGNORECASE),
    re.compile(r"\bVACUUM\b", re.IGNORECASE),
    re.compile(r"\bREINDEX\b", re.IGNORECASE),
    re.compile(r"\bCOPY\s+.*\s+(FROM|TO)\b", re.IGNORECASE),
    re.compile(r"\bSET\s+(LOCAL\s+|SESSION\s+)?(ROLE|SESSION\s+AUTHORIZATION)\b", re.IGNORECASE),
    re.compile(r"\b(RESET\s+ROLE|RESET\s+ALL)\b", re.IGNORECASE),
]

FORBIDDEN_FUNCTIONS = {
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "pg_stat_file",
    "lo_import",
    "lo_export",
    "dblink",
    "dblink_exec",
    "pg_sleep",
    "set_config",
    "current_setting",
    "load_extension",
    "query_to_xml",
}


class SQLValidationError(Exception):
    """Raised when an SQL query fails security or structural validation."""
    pass


class SQLValidator:
    """
    Validates SQL queries using dialect-aware SQLGlot AST analysis and semantic
    cardinality safeguards to ensure safe, read-only SELECT or CTE execution.
    """

    @staticmethod
    def _sqlglot_dialect(dialect: Optional[str] = None) -> str:
        d = (dialect or get_settings().active_dialect).strip().lower()
        return "postgres" if d in ("postgres", "postgresql") else "sqlite"

    @staticmethod
    def clean_sql(raw_sql: str) -> str:
        sql = raw_sql.strip()
        if sql.startswith("```"):
            lines = sql.split("\n")[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            sql = "\n".join(lines).strip()
        return sql.rstrip("; \t\n")

    @classmethod
    def detect_cardinality_hazards(cls, expr: exp.Expression) -> List[str]:
        """
        Inspects each SELECT scope in the AST for direct simultaneous joins of
        incompatible 1:M tables (e.g., order_items + order_payments, or geolocation).
        """
        hazards: List[str] = []
        cte_names: Set[str] = set()
        for cte in expr.find_all(exp.CTE):
            alias = cte.alias_or_name
            if alias:
                cte_names.add(alias.lower())

        for select_node in expr.find_all(exp.Select):
            # Collect direct table references in this SELECT's FROM / JOIN clauses (not nested subqueries)
            direct_tables: Set[str] = set()
            from_clause = select_node.args.get("from_")
            if from_clause:
                for tbl in from_clause.find_all(exp.Table):
                    if tbl.find_ancestor(exp.Select) is select_node:
                        name = tbl.name.lower()
                        if name and name not in cte_names:
                            direct_tables.add(name)
            for join_clause in select_node.args.get("joins") or []:
                for tbl in join_clause.find_all(exp.Table):
                    if tbl.find_ancestor(exp.Select) is select_node:
                        name = tbl.name.lower()
                        if name and name not in cte_names:
                            direct_tables.add(name)

            if "order_items" in direct_tables and "order_payments" in direct_tables:
                hazards.append(
                    "Unsafe 1:M Cartesian join detected: 'order_items' and 'order_payments' "
                    "joined directly in the same SELECT without separate CTE pre-aggregation."
                )
            if "geolocation" in direct_tables and len(direct_tables) > 1:
                hazards.append(
                    "Unsafe non-unique zip join detected: 'geolocation' joined directly without "
                    "deduplication/pre-aggregation."
                )
        return hazards

    @classmethod
    def validate(
        cls,
        raw_sql: str,
        dialect: Optional[str] = None,
        enforce_cardinality_guard: bool = True,
    ) -> Tuple[bool, Optional[str], Optional[exp.Expression]]:
        cleaned_sql = cls.clean_sql(raw_sql)

        if not cleaned_sql:
            return False, "Query cannot be empty.", None

        for pattern in DANGEROUS_PATTERNS:
            if pattern.search(cleaned_sql):
                return False, f"Dangerous command forbidden: pattern matched '{pattern.pattern}'", None

        sg_dialect = cls._sqlglot_dialect(dialect)
        # Normalize Python psycopg named parameters %(name)s -> :name for SQLGlot AST parsing
        parse_sql = re.sub(r"%\(([a-zA-Z0-9_]+)\)s", r":\1", cleaned_sql)
        try:
            parsed_list = sqlglot.parse(parse_sql, read=sg_dialect)
        except Exception as e:
            logger.warning(f"SQLGlot ({sg_dialect}) syntax parse failure: {e}")
            return False, f"SQL syntax error ({sg_dialect}): {str(e)}", None

        if not parsed_list:
            return False, "Failed to parse SQL into valid statements.", None

        if len(parsed_list) > 1:
            return (
                False,
                f"Multiple statements detected ({len(parsed_list)} statements). Only single read-only queries are permitted.",
                None,
            )

        expr = parsed_list[0]
        if expr is None:
            return False, "Parsed expression is null.", None

        for node in expr.walk():
            if isinstance(node, FORBIDDEN_EXPRESSION_TYPES):
                return (
                    False,
                    f"Forbidden SQL operation detected: {node.__class__.__name__}. Only read-only SELECT queries are permitted.",
                    None,
                )
            if isinstance(node, exp.Func):
                fn_name = (getattr(node, "name", None) or node.sql_name() or "").lower()
                if fn_name in FORBIDDEN_FUNCTIONS:
                    return (
                        False,
                        f"Forbidden SQL function detected: '{fn_name}' is not permitted.",
                        None,
                    )

        is_select = isinstance(expr, exp.Select)
        is_with_select = isinstance(expr, exp.Expression) and bool(expr.find(exp.Select))

        if not (is_select or is_with_select):
            return (
                False,
                f"Query must be a SELECT or WITH expression, received: {expr.__class__.__name__}",
                None,
            )

        if enforce_cardinality_guard:
            hazards = cls.detect_cardinality_hazards(expr)
            if hazards:
                return False, " ".join(hazards), None

        # Reject unauthorized system catalog access
        for tbl in expr.find_all(exp.Table):
            tname = (tbl.name or "").lower()
            tdb = (tbl.db or "").lower()
            if tdb in ("pg_catalog", "information_schema") or tname.startswith("pg_") or tname == "sqlite_master":
                return (
                    False,
                    f"Unauthorized system catalog access forbidden: '{tdb + '.' if tdb else ''}{tname}'.",
                    None,
                )

        return True, None, expr

    @classmethod
    def validate_complexity_and_shape(
        cls,
        expr: exp.Expression,
        max_joins: int = 8,
        expected_columns: Optional[List[str]] = None,
    ) -> Tuple[bool, Optional[str]]:
        joins = list(expr.find_all(exp.Join))
        if len(joins) > max_joins:
            return False, f"Query complexity budget exceeded: {len(joins)} joins (max {max_joins})."
        if expected_columns:
            # Check top-level SELECT aliases/projections
            top_select = expr if isinstance(expr, exp.Select) else expr.find(exp.Select)
            if top_select:
                projected = {
                    (s.alias_or_name or "").lower()
                    for s in top_select.expressions
                    if s.alias_or_name
                }
                if "*" not in projected and projected:
                    missing = [c for c in expected_columns if c.lower() not in projected]
                    if missing:
                        return False, f"Result shape mismatch; missing expected columns: {missing}"
        return True, None

    @classmethod
    def validate_semantic_contract(
        cls,
        expr: exp.Expression,
        contract: Any,
    ) -> Tuple[bool, Optional[str]]:
        """
        Enforces semantic intent rules on a parsed SQLGlot AST:
          1. Rejects unrequested order_status = 'delivered' filters (unless metric requires delivered).
          2. Enforces required metric filters (e.g. delivery duration / cancellation rate).
          3. Rejects unrequested seller_state / customer_state grouping when only city was requested.
          4. Rejects COUNT(DISTINCT review_id) / DISTINCT review_id unless explicitly requested.
        """
        if contract is None:
            return True, None

        req_filters = [f.lower() for f in (getattr(contract, "required_filters", None) or [])]
        explicit_delivered = bool(getattr(contract, "explicit_delivered_requested", False))
        explicit_status = [s.lower() for s in (getattr(contract, "explicit_status_filters", None) or [])]
        prohibited = [p.lower() for p in (getattr(contract, "prohibited_unrequested_filters", None) or [])]
        allow_distinct_review = bool(getattr(contract, "allow_distinct_review_id", False))
        req_dims = [d.lower() for d in (getattr(contract, "requested_dimensions", None) or [])]
        metric_id = (getattr(contract, "metric_id", None) or "").lower()

        # 1. Detect unrequested order_status filters across EQ, NEQ (<>/!=), IN, and NOT IN
        order_status_in_where = False
        for where_node in expr.find_all(exp.Where):
            for col in where_node.find_all(exp.Column):
                if (col.name or "").lower() == "order_status":
                    order_status_in_where = True
                    break
            if order_status_in_where:
                break

        order_status_referenced = any(
            (col.name or "").lower() == "order_status" for col in expr.find_all(exp.Column)
        )

        if order_status_in_where and (
            ("order_status" in prohibited)
            or (
                not explicit_delivered
                and not explicit_status
                and "order_status = 'delivered'" not in req_filters
                and "order_status = 'canceled'" not in req_filters
                and metric_id not in ("average_delivery_duration", "cancellation_rate")
            )
        ):
            return (
                False,
                "Semantic validation failed: Do NOT filter on order_status (such as order_status = 'delivered' or "
                "order_status <> 'canceled') unless the user explicitly requested a status filter or the metric requires it. "
                "Merchandise revenue, order counts, and payment volume cover all orders.",
            )

        # 2. Enforce required metric filters
        if ("order_status = 'delivered'" in req_filters or "order_status = 'canceled'" in req_filters) and not order_status_referenced:
            return (
                False,
                f"Semantic validation failed: Metric '{metric_id}' requires filtering or conditioning on order_status.",
            )

        # 3. Reject extra state dimension in GROUP BY when only city was requested
        group_cols = set()
        for grp in expr.find_all(exp.Group):
            for c in grp.find_all(exp.Column):
                if c.name:
                    group_cols.add(c.name.lower())
        if "seller_city" in req_dims and "seller_state" not in req_dims and "seller_state" in group_cols:
            return (
                False,
                "Semantic validation failed: Group ONLY by seller_city (do not add seller_state to GROUP BY) "
                "when the user requested seller cities.",
            )
        if "customer_city" in req_dims and "customer_state" not in req_dims and "customer_state" in group_cols:
            return (
                False,
                "Semantic validation failed: Group ONLY by customer_city (do not add customer_state to GROUP BY) "
                "when the user requested customer cities.",
            )

        # 4. Reject COUNT(DISTINCT review_id) / DISTINCT review_id unless explicitly requested
        if not allow_distinct_review:
            for cnt in expr.find_all(exp.Count):
                if isinstance(cnt.this, exp.Distinct):
                    cols = [c.name.lower() for c in cnt.this.find_all(exp.Column) if c.name]
                    if "review_id" in cols:
                        return (
                            False,
                            "Semantic validation failed: Do NOT use COUNT(DISTINCT review_id); count rows directly "
                            "in order_reviews because 789 review_id values legitimately span multiple orders.",
                        )

        return True, None

    @classmethod
    def extract_table_names(cls, expr: exp.Expression) -> List[str]:
        tables = set()
        for table in expr.find_all(exp.Table):
            if table.name:
                tables.add(table.name)
        return sorted(list(tables))

    @classmethod
    def extract_referenced_tables(cls, expr: exp.Expression) -> List[str]:
        return cls.extract_table_names(expr)


sql_validator = SQLValidator()
