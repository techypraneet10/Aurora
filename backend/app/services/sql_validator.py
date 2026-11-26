import re
from typing import List, Optional, Set, Tuple
import sqlglot
from sqlglot import exp
from app.utils.logger import logger

# AST Node types that represent mutations, administrative actions, or non-SELECT operations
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

# Dangerous keyword tokens or sqlite commands
DANGEROUS_PATTERNS = [
    re.compile(r"\bATTACH\s+DATABASE\b", re.IGNORECASE),
    re.compile(r"\bDETACH\s+DATABASE\b", re.IGNORECASE),
    re.compile(r"\bVACUUM\b", re.IGNORECASE),
    re.compile(r"\bREINDEX\b", re.IGNORECASE),
]


class SQLValidationError(Exception):
    """Raised when an SQL query fails security or structural validation."""
    pass


class SQLValidator:
    """
    Validates SQL queries using SQLGlot AST analysis to ensure safe,
    read-only SELECT or CTE execution against the SQLite database.
    """

    @staticmethod
    def clean_sql(raw_sql: str) -> str:
        """
        Strips markdown code fences, comments, and trailing semicolons.
        """
        sql = raw_sql.strip()

        # Remove markdown code blocks if wrapped by LLM
        if sql.startswith("```"):
            lines = sql.split("\n")
            # Drop the first line (```sql or ```)
            lines = lines[1:]
            # Drop trailing ``` if present
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            sql = "\n".join(lines).strip()

        # Remove trailing semicolons for single-statement processing
        sql = sql.rstrip("; \t\n")
        return sql

    @classmethod
    def validate(cls, raw_sql: str) -> Tuple[bool, Optional[str], Optional[exp.Expression]]:
        """
        Validates the SQL query.
        Returns:
            (is_valid: bool, error_message: Optional[str], parsed_expression: Optional[exp.Expression])
        """
        cleaned_sql = cls.clean_sql(raw_sql)

        if not cleaned_sql:
            return False, "Query cannot be empty.", None

        # Check for dangerous regex patterns
        for pattern in DANGEROUS_PATTERNS:
            if pattern.search(cleaned_sql):
                return False, f"Dangerous command forbidden: pattern matched '{pattern.pattern}'", None

        # Parse with sqlglot for SQLite dialect
        try:
            parsed_list = sqlglot.parse(cleaned_sql, read="sqlite")
        except Exception as e:
            logger.warning(f"SQLGlot syntax parse failure: {e}")
            return False, f"SQL syntax error: {str(e)}", None

        if not parsed_list:
            return False, "Failed to parse SQL into valid statements.", None

        # Strictly enforce single-statement rule
        if len(parsed_list) > 1:
            return False, f"Multiple statements detected ({len(parsed_list)} statements). Only single read-only queries are permitted.", None

        expr = parsed_list[0]
        if expr is None:
            return False, "Parsed expression is null.", None

        # Walk AST to forbid DDL/DML/PRAGMA/Transactions anywhere in query
        for node in expr.walk():
            if isinstance(node, FORBIDDEN_EXPRESSION_TYPES):
                return (
                    False,
                    f"Forbidden SQL operation detected: {node.__class__.__name__}. Only read-only SELECT queries are permitted.",
                    None,
                )

        # Ensure the query is a SELECT or a WITH/CTE query containing a SELECT
        is_select = isinstance(expr, exp.Select)
        is_with_select = isinstance(expr, exp.Expression) and bool(expr.find(exp.Select))

        if not (is_select or is_with_select):
            return (
                False,
                f"Query must be a SELECT or WITH expression, received: {expr.__class__.__name__}",
                None,
            )

        return True, None, expr

    @classmethod
    def extract_referenced_tables(cls, expr: exp.Expression) -> Set[str]:
        """
        Extracts all table names referenced in the query AST.
        """
        tables = set()
        for table_node in expr.find_all(exp.Table):
            if table_node.name:
                tables.add(table_node.name.lower())
        return tables


sql_validator = SQLValidator()
