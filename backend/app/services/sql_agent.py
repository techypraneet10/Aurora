import time
from typing import Any, Dict, List, Optional
from app.config import get_settings
from app.services.gemini_client import gemini_service
from app.services.schema_service import schema_discovery_service
from app.services.sql_executor import sql_executor, DEFAULT_MAX_ROWS
from app.services.sql_validator import sql_validator
from app.utils.logger import logger

settings = get_settings()

MAX_CORRECTION_ATTEMPTS = 2  # Total attempts allowed = 1 initial + 2 corrections = 3


class SQLAgent:
    """
    Autonomous SQL Agent that converts natural-language business questions
    into secure, verified SQLite queries using schema context, Olist business rules,
    SQLGlot validation, read-only execution, and bounded self-correction.
    """

    def __init__(self):
        self.settings = get_settings()

    def build_system_instruction(self, question: Optional[str] = None, dialect: Optional[str] = None) -> str:
        """
        Builds the comprehensive system instruction containing dialect-aware schema definitions,
        focused semantic catalog metadata, and critical Olist domain business rules.
        """
        target_dialect = dialect or get_settings().active_dialect
        schema_context = schema_discovery_service.generate_schema_prompt_context(
            question=question, dialect=target_dialect
        )

        if target_dialect == "postgresql":
            dialect_label = "PostgreSQL 16"
            dialect_rules = """9. POSTGRESQL 16 COMPATIBILITY: Use standard PostgreSQL syntax and functions:
   - Use `ROUND((val)::numeric, 2)` for currency, averages, and percentages.
   - Use `TO_CHAR(DATE_TRUNC('month', order_purchase_timestamp), 'YYYY-MM')` for monthly dates.
   - Use `EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400.0` for delivery duration in days.
   - Use `COALESCE(...)` for null handling (do NOT use `IFNULL`).
   - Do NOT use SQLite-only functions (`strftime`, `julianday`, `IFNULL`).
   - Do NOT reference SELECT column aliases inside `HAVING` or `WHERE` clauses; repeat the aggregate expression in `HAVING`.
   - Use standard `LIMIT` for top-N ranking."""
        else:
            dialect_label = "SQLite"
            dialect_rules = """9. SQLITE COMPATIBILITY: Use standard SQLite syntax and functions:
   - Use `ROUND(val, 2)` for currency and percentages.
   - Use `strftime('%Y-%m', order_purchase_timestamp)` for monthly dates.
   - Use `julianday(...)` for date differences in days.
   - Use `COALESCE(...)` for null handling.
   - Use standard `LIMIT` for top-N ranking."""

        return f"""You are an expert {dialect_label} Business Intelligence Data Analyst for the Brazilian Olist E-commerce platform.
Your objective is to translate natural-language business questions into precise, highly performant, read-only {dialect_label} SQL queries.

CRITICAL OLIST BUSINESS RULES & DOMAIN KNOWLEDGE:
1. PRODUCT MERCHANDISE REVENUE: Calculated as SUM(order_items.price).
2. PAYMENT RECEIVED / CASH GMV: Calculated as SUM(order_payments.payment_value).
3. DO NOT CONFUSE REVENUE WITH PROFIT: The dataset contains prices and freight costs, but not seller wholesale cost-of-goods-sold. Do not label revenue as profit.
4. CARTESIAN PRODUCT PREVENTATIVE RULE: NEVER directly join `order_items` and `order_payments` together without pre-aggregating them first in separate Common Table Expressions (CTEs). Joining an order with multiple items and multiple payment installments causes duplicate multiplication of both rows and aggregates!
5. ORDER-LEVEL VS ITEM-LEVEL METRICS:
   - Order count, order status, and customer journey are in `orders` (1 row per order_id).
   - When counting ALL orders alongside payments or items, use `LEFT JOIN` from `orders` to pre-aggregated CTEs so unpaid orders are not dropped.
   - Product pricing, quantity, and merchant sellers are in `order_items` (1 row per item).
6. PRODUCT CATEGORY TRANSLATIONS: Category names in `products.product_category_name` are in Portuguese. Always LEFT JOIN `product_category_name_translation t ON p.product_category_name = t.product_category_name` and use `COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category` for human-readable outputs.
7. CUSTOMER LOCATION: Customer state is `customers.customer_state`. To analyze sales by customer state, join `customers c ON o.customer_id = c.customer_id` and `order_items oi ON o.order_id = oi.order_id`.
8. REVIEWS & RATINGS: Customer satisfaction scores are in `order_reviews.review_score` (integer 1 to 5). Composite key is `(review_id, order_id)`.
{dialect_rules}
10. STRICT OUTPUT FORMAT:
   - Return ONLY the executable {dialect_label} SQL query.
   - Do NOT wrap in markdown backticks (no ```sql).
   - Do NOT include conversational commentary, explanations, or assumptions.
   - Only reference tables and columns that exist in the provided schema.

{schema_context}
"""

    async def generate_sql(self, question: str, dialect: Optional[str] = None) -> str:
        """
        Invokes Gemini to generate dialect-appropriate SQL for the natural language question.
        """
        target_dialect = dialect or get_settings().active_dialect
        system_instruction = self.build_system_instruction(question=question, dialect=target_dialect)
        prompt = f'Generate a {target_dialect} SQL query to answer this business question: "{question}"'

        raw_sql = await gemini_service.generate_text(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.1,
        )
        return sql_validator.clean_sql(raw_sql)

    async def correct_sql(
        self,
        question: str,
        failed_sql: str,
        error_message: str,
        attempt_number: int,
        dialect: Optional[str] = None,
    ) -> str:
        """
        Invokes Gemini with error context to perform bounded SQL self-correction.
        """
        target_dialect = dialect or get_settings().active_dialect
        system_instruction = self.build_system_instruction(question=question, dialect=target_dialect)
        correction_prompt = f"""The previously generated SQL failed validation or execution.
Original Business Question: "{question}"

Attempted SQL Query:
{failed_sql}

Error Encountered:
{error_message}

Please fix this issue. Carefully inspect the schema and table column names.
Ensure:
1. All referenced columns and tables actually exist in the schema.
2. Table aliases are correctly applied.
3. It is a single, valid read-only {target_dialect} SELECT query.
4. Output ONLY the raw corrected SQL query without backticks or explanations.
"""
        logger.info(f"Triggering bounded self-correction attempt #{attempt_number} for question: {question}")
        raw_sql = await gemini_service.generate_text(
            prompt=correction_prompt,
            system_instruction=system_instruction,
            temperature=0.1,
        )
        return sql_validator.clean_sql(raw_sql)

    def find_fallback_sql(self, question: str, dialect: Optional[str] = None) -> Optional[str]:
        """
        Deterministic template fallback for benchmark Olist questions when Gemini
        encounters transient timeout or connectivity outages during live demonstrations.
        """
        q = question.lower().strip()

        # Guard: never return an all-time/unfiltered fallback when specific years, quarters, or comparisons are requested
        if any(tok in q for tok in ["2016", "2017", "2018", "q1", "q2", "q3", "q4", "quarter", "compare", "versus", " vs "]):
            return None

        # 1. Product category revenue
        if "categor" in q and any(k in q for k in ["revenue", "sales", "highest", "most", "gmv", "top"]):
            return (
                "SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category, "
                "ROUND(SUM(oi.price), 2) AS total_revenue, "
                "COUNT(oi.order_id) AS items_sold "
                "FROM order_items oi "
                "JOIN products p ON oi.product_id = p.product_id "
                "LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name "
                "GROUP BY product_category "
                "ORDER BY total_revenue DESC "
                "LIMIT 10;"
            )

        # 2. Customer state sales / revenue
        if "state" in q and any(k in q for k in ["sales", "revenue", "highest", "customer", "top"]):
            return (
                "SELECT c.customer_state, "
                "ROUND(SUM(oi.price), 2) AS total_sales, "
                "COUNT(DISTINCT o.order_id) AS total_orders "
                "FROM orders o "
                "JOIN customers c ON o.customer_id = c.customer_id "
                "JOIN order_items oi ON o.order_id = oi.order_id "
                "GROUP BY c.customer_state "
                "ORDER BY total_sales DESC "
                "LIMIT 10;"
            )

        # 3. Order cancellation rate / percentage canceled
        if any(k in q for k in ["cancel", "cancellation", "canceled", "cancelled"]):
            return (
                "SELECT order_status, "
                "COUNT(*) AS order_count, "
                "ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM orders), 2) AS percentage "
                "FROM orders "
                "GROUP BY order_status "
                "ORDER BY order_count DESC;"
            )

        # 4. Total orders in database
        if any(k in q for k in ["total number of orders", "total orders", "how many orders", "order count", "orders in the database"]):
            return (
                "SELECT COUNT(*) AS total_orders, "
                "COUNT(DISTINCT customer_id) AS unique_customers "
                "FROM orders;"
            )

        # 5. Average review score by category
        if "review" in q and "categor" in q:
            avg_expr = "ROUND(AVG(r.review_score)::numeric, 2)" if (dialect or get_settings().active_dialect) == "postgresql" else "ROUND(AVG(r.review_score), 2)"
            return (
                "SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category, "
                f"{avg_expr} AS average_review_score, "
                "COUNT(r.review_score) AS review_count "
                "FROM order_items oi "
                "JOIN products p ON oi.product_id = p.product_id "
                "LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name "
                "JOIN order_reviews r ON oi.order_id = r.order_id "
                "GROUP BY product_category "
                "HAVING COUNT(r.review_score) >= 10 "
                "ORDER BY average_review_score DESC "
                "LIMIT 10;"
            )

        # 6. Overall average customer review score
        if any(k in q for k in ["review score", "customer review", "average review", "rating", "satisfaction"]):
            avg_expr = "ROUND(AVG(review_score)::numeric, 2)" if (dialect or get_settings().active_dialect) == "postgresql" else "ROUND(AVG(review_score), 2)"
            return (
                f"SELECT {avg_expr} AS average_review_score, "
                "COUNT(*) AS total_reviews "
                "FROM order_reviews;"
            )

        # 7. Payment types breakdown
        if any(k in q for k in ["payment", "payment type", "payment method", "boleto", "credit card", "voucher"]):
            d = dialect or get_settings().active_dialect
            sum_expr = "ROUND(SUM(payment_value)::numeric, 2)" if d == "postgresql" else "ROUND(SUM(payment_value), 2)"
            avg_expr = "ROUND(AVG(payment_value)::numeric, 2)" if d == "postgresql" else "ROUND(AVG(payment_value), 2)"
            return (
                "SELECT payment_type, "
                "COUNT(*) AS transaction_count, "
                f"{sum_expr} AS total_payment_value, "
                f"{avg_expr} AS average_payment_value "
                "FROM order_payments "
                "GROUP BY payment_type "
                "ORDER BY total_payment_value DESC;"
            )

        # 8. Freight cost by state (only when state breakdown is actually requested)
        if "freight" in q and "state" in q:
            d = dialect or get_settings().active_dialect
            avg_expr = "ROUND(AVG(oi.freight_value)::numeric, 2)" if d == "postgresql" else "ROUND(AVG(oi.freight_value), 2)"
            sum_expr = "ROUND(SUM(oi.freight_value)::numeric, 2)" if d == "postgresql" else "ROUND(SUM(oi.freight_value), 2)"
            return (
                "SELECT c.customer_state, "
                f"{avg_expr} AS avg_freight_value, "
                f"{sum_expr} AS total_freight_value "
                "FROM orders o "
                "JOIN customers c ON o.customer_id = c.customer_id "
                "JOIN order_items oi ON o.order_id = oi.order_id "
                "GROUP BY c.customer_state "
                "ORDER BY avg_freight_value DESC "
                "LIMIT 10;"
            )

        # 9. Monthly order trends
        if any(k in q for k in ["monthly", "trend", "trends", "over time", "month"]):
            d = dialect or get_settings().active_dialect
            month_expr = (
                "TO_CHAR(DATE_TRUNC('month', order_purchase_timestamp), 'YYYY-MM')"
                if d == "postgresql"
                else "strftime('%Y-%m', order_purchase_timestamp)"
            )
            return (
                f"SELECT {month_expr} AS order_month, "
                "COUNT(*) AS order_count "
                "FROM orders "
                "WHERE order_purchase_timestamp IS NOT NULL "
                "GROUP BY order_month "
                "ORDER BY order_month ASC;"
            )

        # 10. Highest value orders / unusual order value patterns / outliers
        if any(k in q for k in ["highest value", "highest-value", "high value", "expensive", "unusual order", "order-value", "largest order"]):
            return (
                "SELECT oi.order_id, "
                "ROUND(SUM(oi.price), 2) AS total_order_value, "
                "COUNT(oi.order_item_id) AS items_count "
                "FROM order_items oi "
                "GROUP BY oi.order_id "
                "ORDER BY total_order_value DESC "
                "LIMIT 10;"
            )

        return None

    async def ask(
        self,
        question: str,
        max_rows: int = DEFAULT_MAX_ROWS,
        dialect: Optional[str] = None,
        semantic_contract: Optional[Any] = None,
        cache_scope: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        End-to-end pipeline:
        1. Generates dialect-aware SQL via Gemini with focused semantic catalog context.
        2. Validates SQL with dialect-aware SQLGlot AST + cardinality safeguards.
        3. Executes query in read-only mode against the active database backend.
        4. If validation or execution fails, triggers bounded self-correction (up to MAX_CORRECTION_ATTEMPTS).
        5. Returns query results, metadata, timing, and correction lineage.
        """
        target_dialect = dialect or get_settings().active_dialect
        if semantic_contract is None:
            from app.investigation.intent_classifier import build_semantic_intent_contract
            semantic_contract = build_semantic_intent_contract(question)

        cache_key: Optional[str] = None
        if cache_scope and cache_scope.get("workspace_id"):
            from app.services.query_cache import safe_query_cache
            s = get_settings()
            cache_key = safe_query_cache.build_key(
                workspace_id=str(cache_scope["workspace_id"]),
                authorized_dataset_ids=list(cache_scope.get("authorized_dataset_ids") or []),
                dataset_version=str(cache_scope.get("dataset_version", "1.0.0")),
                catalog_version=str(cache_scope.get("catalog_version", "2.0.0")),
                dialect=target_dialect,
                semantic_intent=semantic_contract.model_dump() if hasattr(semantic_contract, "model_dump") else {},
                normalized_query=question,
                bound_params={},
                model_id=s.GEMINI_MODEL,
                prompt_version=s.PROMPT_VERSION,
            )
            cached = safe_query_cache.get(cache_key, expected_workspace_id=str(cache_scope["workspace_id"]))
            if cached is not None:
                cached["cache_hit"] = True
                return cached

        start_pipeline = time.perf_counter()
        correction_history: List[Dict[str, Any]] = []
        fallback_used = False
        fallback_reason: Optional[str] = None
        sql_source = "gemini_generated"
        gemini_retries = 0
        gemini_calls = 0
        compiled_params: Dict[str, Any] = {}

        # Step 1a: Attempt deterministic catalog-driven SQL compilation for supported queries
        from app.semantic.deterministic_compiler import compile_deterministic_sql
        compiled = compile_deterministic_sql(question, contract=semantic_contract, dialect=target_dialect)
        if compiled is not None:
            current_sql, compiled_params = compiled
            sql_source = "deterministic_compiled"
        else:
            # Step 1b: Initial SQL generation via Gemini
            gen_start = time.perf_counter()
            try:
                current_sql = await self.generate_sql(question, dialect=target_dialect)
                tel = getattr(gemini_service, "last_call_telemetry", {}) or {}
                gemini_retries += int(tel.get("retries", 0))
                gemini_calls += int(tel.get("calls", 0))
            except Exception as e:
                tel = getattr(gemini_service, "last_call_telemetry", {}) or {}
                gemini_retries += int(tel.get("retries", 0))
                gemini_calls += int(tel.get("calls", 0))
                err_type = type(e).__name__
                err_msg = str(e).strip() or repr(e)
                err_desc = f"{err_type}: {err_msg}"
                logger.warning(f"Failed to generate SQL via Gemini ({err_desc}). Checking deterministic template fallback...")
                fallback_sql = self.find_fallback_sql(question, dialect=target_dialect)
                if fallback_sql:
                    logger.info(f"Using deterministic fallback SQL template for question: '{question}'")
                    current_sql = fallback_sql
                    fallback_used = True
                    fallback_reason = err_desc
                    sql_source = "deterministic_fallback"
                else:
                    generation_time_ms = round((time.perf_counter() - gen_start) * 1000, 2)
                    total_time_ms = round((time.perf_counter() - start_pipeline) * 1000, 2)
                    return {
                        "question": question,
                        "status": "error",
                        "dialect": target_dialect,
                        "fallback_used": False,
                        "fallback_reason": None,
                        "sql_source": "none",
                        "retry_count": gemini_retries,
                        "gemini_calls": gemini_calls,
                        "sql": "",
                        "records": [],
                        "columns": [],
                        "row_count": 0,
                        "execution_time_ms": 0.0,
                        "generation_time_ms": generation_time_ms,
                        "total_time_ms": total_time_ms,
                        "attempts": 0,
                        "correction_history": [],
                        "error": f"SQL generation failed: {err_desc}",
                    }
        gen_start = time.perf_counter() if compiled is not None else gen_start
        generation_time_ms = round((time.perf_counter() - gen_start) * 1000, 2)

        attempts = 1
        last_error: Optional[str] = None
        execution_result: Optional[Dict[str, Any]] = None

        while attempts <= (1 + MAX_CORRECTION_ATTEMPTS):
            # Step 2: Validate SQL with SQLGlot
            is_valid, validation_error, parsed_expr = sql_validator.validate(
                current_sql, dialect=target_dialect
            )
            if is_valid and parsed_expr is not None and semantic_contract is not None:
                sem_ok, sem_err = sql_validator.validate_semantic_contract(parsed_expr, semantic_contract)
                if not sem_ok:
                    is_valid = False
                    validation_error = sem_err

            if not is_valid:
                last_error = f"Validation Error: {validation_error}"
                logger.warning(f"SQL validation failed on attempt {attempts}: {validation_error}")
                correction_history.append({
                    "attempt": attempts,
                    "sql": current_sql,
                    "stage": "validation",
                    "error": validation_error,
                })

                if attempts <= MAX_CORRECTION_ATTEMPTS:
                    attempts += 1
                    try:
                        current_sql = await self.correct_sql(
                            question=question,
                            failed_sql=current_sql,
                            error_message=validation_error or "Unknown validation failure",
                            attempt_number=attempts,
                            dialect=target_dialect,
                        )
                    except Exception as e:
                        err_type = type(e).__name__
                        err_msg = str(e).strip() or repr(e)
                        logger.warning(f"SQL correction call failed: {err_type}: {err_msg}")
                        break
                    continue
                else:
                    break

            # Step 3: Execute query against read-only database
            execution_result = sql_executor.execute_query(
                current_sql,
                params=compiled_params or None,
                max_rows=max_rows,
                dialect=target_dialect,
            )

            if execution_result["status"] == "success":
                break
            else:
                last_error = f"Execution Error: {execution_result['error']}"
                logger.warning(f"SQL execution failed on attempt {attempts}: {execution_result['error']}")
                correction_history.append({
                    "attempt": attempts,
                    "sql": current_sql,
                    "stage": "execution",
                    "error": execution_result["error"],
                })

                if attempts <= MAX_CORRECTION_ATTEMPTS:
                    attempts += 1
                    try:
                        current_sql = await self.correct_sql(
                            question=question,
                            failed_sql=current_sql,
                            error_message=execution_result["error"] or "Unknown execution failure",
                            attempt_number=attempts,
                            dialect=target_dialect,
                        )
                    except Exception as e:
                        err_type = type(e).__name__
                        err_msg = str(e).strip() or repr(e)
                        logger.warning(f"SQL correction call failed: {err_type}: {err_msg}")
                        break
                else:
                    break

        total_pipeline_ms = round((time.perf_counter() - start_pipeline) * 1000, 2)

        if execution_result and execution_result.get("status") == "success":
            if not fallback_used and attempts > 1:
                sql_source = "gemini_corrected"
            payload = {
                "question": question,
                "sql": current_sql,
                "status": "success",
                "cache_hit": False,
                "dialect": target_dialect,
                "fallback_used": fallback_used,
                "fallback_reason": fallback_reason,
                "sql_source": sql_source,
                "retry_count": gemini_retries,
                "gemini_calls": gemini_calls,
                "columns": execution_result["columns"],
                "records": execution_result["records"],
                "row_count": execution_result["row_count"],
                "execution_time_ms": execution_result["execution_time_ms"],
                "generation_time_ms": generation_time_ms,
                "total_time_ms": total_pipeline_ms,
                "attempts": attempts,
                "correction_history": correction_history,
                "error": None,
            }
            if cache_key and cache_scope:
                from app.services.query_cache import safe_query_cache
                safe_query_cache.set(cache_key, payload, workspace_id=str(cache_scope["workspace_id"]))
            return payload
        else:
            final_err = last_error or "Failed to generate a valid, executable SQL query."
            fallback_sql = self.find_fallback_sql(question, dialect=target_dialect)
            if fallback_sql and fallback_sql != current_sql:
                fb_valid, fb_err, _ = sql_validator.validate(fallback_sql, dialect=target_dialect)
                if fb_valid:
                    logger.info(f"Retrying with deterministic fallback SQL after failures for: '{question}'")
                    fb_result = sql_executor.execute_query(
                        fallback_sql, max_rows=max_rows, dialect=target_dialect
                    )
                    if fb_result["status"] == "success":
                        return {
                            "question": question,
                            "sql": fallback_sql,
                            "status": "success",
                            "dialect": target_dialect,
                            "fallback_used": True,
                            "fallback_reason": final_err,
                            "sql_source": "deterministic_fallback",
                            "retry_count": gemini_retries,
                            "gemini_calls": gemini_calls,
                            "columns": fb_result["columns"],
                            "records": fb_result["records"],
                            "row_count": fb_result["row_count"],
                            "execution_time_ms": fb_result["execution_time_ms"],
                            "generation_time_ms": generation_time_ms,
                            "total_time_ms": round((time.perf_counter() - start_pipeline) * 1000, 2),
                            "attempts": attempts,
                            "correction_history": correction_history,
                            "error": None,
                        }
            return {
                "question": question,
                "sql": current_sql,
                "status": "error",
                "dialect": target_dialect,
                "fallback_used": fallback_used,
                "fallback_reason": fallback_reason,
                "sql_source": "none",
                "retry_count": gemini_retries,
                "gemini_calls": gemini_calls,
                "columns": [],
                "records": [],
                "row_count": 0,
                "execution_time_ms": execution_result["execution_time_ms"] if execution_result else 0.0,
                "generation_time_ms": generation_time_ms,
                "total_time_ms": total_pipeline_ms,
                "attempts": attempts,
                "correction_history": correction_history,
                "error": final_err,
            }


sql_agent = SQLAgent()
