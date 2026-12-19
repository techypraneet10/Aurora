"""
Deterministic Catalog-Driven SQL Compiler for AURORA Phase 6.1.
Compiles well-defined metric + period + state/category filter combinations
directly from Semantic Catalog v2.0.0 definitions without LLM variability.
Returns None for flexible or complex queries so they route to Gemini + SQLValidator.
"""
import re
from typing import Any, Dict, List, Optional, Tuple

BRAZILIAN_STATES = {
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA",
    "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN",
    "RO", "RR", "RS", "SC", "SE", "SP", "TO",
}

QUARTER_PATTERN = re.compile(r"\b(201[6-8])-Q([1-4])\b", re.IGNORECASE)
QUARTER_REV_PATTERN = re.compile(r"\bQ([1-4])[-\s]+(201[6-8])\b", re.IGNORECASE)
MONTH_NAME_PATTERN = re.compile(
    r"\b(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sep|sept|october|oct|november|nov|december|dec)[-\s,]+(201[6-8])\b",
    re.IGNORECASE,
)
YEAR_MONTH_PATTERN = re.compile(r"\b(201[6-8])-(0[1-9]|1[0-2])\b")
MONTH_MAP = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6,
    "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
STATE_PAREN_PATTERN = re.compile(r"\(([A-Z]{2})\)")
STATE_WORD_PATTERN = re.compile(r"\bin\s+([A-Z]{2})\b")
CATEGORY_SLUG_PATTERN = re.compile(r"\b([a-z]+_[a-z0-9_]+)\b")

# All 71 English category names from Olist product_category_name_translation, sorted longest-first
KNOWN_PRODUCT_CATEGORIES = sorted([
    "agro_industry_and_commerce", "air_conditioning", "art", "arts_and_craftmanship",
    "audio", "auto", "baby", "bed_bath_table", "books_general_interest",
    "books_imported", "books_technical", "cds_dvds_musicals", "christmas_supplies",
    "cine_photo", "computers", "computers_accessories", "consoles_games",
    "construction_tools_construction", "construction_tools_lights",
    "construction_tools_safety", "cool_stuff", "costruction_tools_garden",
    "costruction_tools_tools", "diapers_and_hygiene", "drinks", "dvds_blu_ray",
    "electronics", "fashio_female_clothing", "fashion_bags_accessories",
    "fashion_childrens_clothes", "fashion_male_clothing", "fashion_shoes",
    "fashion_sport", "fashion_underwear_beach", "fixed_telephony", "flowers",
    "food", "food_drink", "furniture_bedroom", "furniture_decor",
    "furniture_living_room", "furniture_mattress_and_upholstery", "garden_tools",
    "health_beauty", "home_appliances", "home_appliances_2", "home_comfort_2",
    "home_confort", "home_construction", "housewares",
    "industry_commerce_and_business", "kitchen_dining_laundry_garden_furniture",
    "la_cuisine", "luggage_accessories", "market_place", "music",
    "musical_instruments", "office_furniture", "party_supplies", "perfumery",
    "pet_shop", "security_and_services", "signaling_and_security",
    "small_appliances", "small_appliances_home_oven_and_coffee",
    "sports_leisure", "stationery", "tablets_printing_image", "telephony",
    "toys", "watches_gifts",
], key=len, reverse=True)

COMPLEX_MARKERS = (
    "compare", "versus", "vs",
    "average order", "correlation",
    "outlier", "anomal", "share", "percentage of total", "contribut",
    "installment",
)


def _quarter_bounds(year: int, quarter: int) -> Tuple[str, str]:
    start_month = (quarter - 1) * 3 + 1
    end_year = year + (1 if quarter == 4 else 0)
    end_month = 1 if quarter == 4 else start_month + 3
    return f"{year:04d}-{start_month:02d}-01 00:00:00", f"{end_year:04d}-{end_month:02d}-01 00:00:00"


def _compile_explicit_status_orders(ql: str, contract: Any) -> Optional[Tuple[str, Dict[str, Any]]]:
    statuses = getattr(contract, "explicit_status_filters", None) or []
    if len(statuses) == 1 and statuses[0] != "exclude_canceled":
        wants_orders = any(k in ql for k in ("order", "orders", "how many"))
        if wants_orders and not any(k in ql for k in ("revenue", "sales", "payment", "freight", "review")):
            return (
                "SELECT COUNT(*) AS total_orders FROM orders WHERE order_status = %(order_status)s",
                {"order_status": statuses[0]},
            )
    return None


def _compile_grouped_or_trend_sql(
    q: str,
    ql: str,
    dialect: str,
    where_clauses: List[str],
    params: Dict[str, Any],
    wants_revenue: bool,
    wants_freight: bool,
    wants_orders: bool,
    wants_payment: bool,
    state_code: Optional[str],
    cat_slug: Optional[str],
) -> Optional[Tuple[str, Dict[str, Any]]]:
    round_fn = lambda expr: f"ROUND(({expr})::numeric, 2)" if dialect == "postgresql" else f"ROUND({expr}, 2)"

    # 1. Temporal bucketing operator (monthly / quarterly trend)
    is_monthly = any(k in ql for k in ("monthly", "by month", "per month", "each month"))
    is_quarterly = any(k in ql for k in ("quarterly", "by quarter", "per quarter", "each quarter"))
    if is_monthly or is_quarterly:
        if state_code or cat_slug:
            return None
        if wants_payment and (wants_revenue or wants_orders):
            return None
        if dialect == "postgresql":
            bucket_expr = (
                "TO_CHAR(DATE_TRUNC('month', o.order_purchase_timestamp), 'YYYY-MM')"
                if is_monthly
                else "CONCAT(EXTRACT(YEAR FROM o.order_purchase_timestamp)::int, '-Q', EXTRACT(QUARTER FROM o.order_purchase_timestamp)::int)"
            )
        else:
            bucket_expr = (
                "strftime('%Y-%m', o.order_purchase_timestamp)"
                if is_monthly
                else "strftime('%Y', o.order_purchase_timestamp) || '-Q' || ((CAST(strftime('%m', o.order_purchase_timestamp) AS INTEGER) + 2) / 3)"
            )
        bucket_alias = "order_month" if is_monthly else "order_quarter"
        if wants_revenue:
            metric_sql = f"{round_fn('SUM(oi.price)')} AS total_merchandise_revenue"
            from_sql = "orders o\nJOIN order_items oi ON o.order_id = oi.order_id"
        elif wants_freight:
            metric_sql = f"{round_fn('SUM(oi.freight_value)')} AS total_freight_value"
            from_sql = "orders o\nJOIN order_items oi ON o.order_id = oi.order_id"
        elif wants_payment:
            metric_sql = f"{round_fn('SUM(op.payment_value)')} AS total_payment_volume"
            from_sql = "orders o\nJOIN order_payments op ON o.order_id = op.order_id"
        elif wants_orders:
            metric_sql = "COUNT(*) AS total_orders"
            from_sql = "orders o"
        else:
            return None
        where_sql = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        sql = f"SELECT {bucket_expr} AS {bucket_alias}, {metric_sql}\nFROM {from_sql}{where_sql}\nGROUP BY 1\nORDER BY 1"
        return sql, params

    # 2. Dimensional grouping & ranking operator (top N / by state / by category / by payment method)
    dim: Optional[str] = None
    if any(k in ql for k in ("product categor", "categories", "by category", "per category")):
        dim = "product_category"
    elif any(k in ql for k in ("seller state", "seller states")):
        dim = "seller_state"
    elif any(k in ql for k in ("customer state", "customer states", "by state", "per state", "states")):
        dim = "customer_state"
    elif any(k in ql for k in ("payment method", "payment type", "payment methods", "payment types")):
        dim = "payment_type"

    if not dim:
        return None
    if dim == "payment_type" and (wants_revenue or wants_freight or cat_slug or state_code):
        return None
    if wants_payment and dim in ("product_category", "seller_state"):
        return None

    m_top = re.search(r"\btop\s+(\d+)\b", ql)
    limit_n = max(1, min(int(m_top.group(1)), 500)) if m_top else None
    is_ranking = bool(limit_n) or any(k in ql for k in ("highest", "lowest", "most", "least", "best", "worst", "rank", "top "))
    order_dir = "ASC" if any(k in ql for k in ("lowest", "least", "smallest", "worst", "bottom")) else "DESC"

    joins: List[str] = []
    if dim == "customer_state":
        dim_expr = "c.customer_state"
        joins.append("JOIN customers c ON o.customer_id = c.customer_id")
    elif dim == "seller_state":
        dim_expr = "s.seller_state"
        if not (wants_revenue or wants_freight):
            joins.append("JOIN order_items oi ON o.order_id = oi.order_id")
        joins.append("JOIN sellers s ON oi.seller_id = s.seller_id")
    elif dim == "product_category":
        dim_expr = "COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown')"
        if not (wants_revenue or wants_freight):
            joins.append("JOIN order_items oi ON o.order_id = oi.order_id")
        joins.append("JOIN products p ON oi.product_id = p.product_id")
        joins.append("LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name")
    else:
        dim_expr = "op.payment_type"

    if wants_payment:
        base_from = "orders o"
        joins.insert(0, "JOIN order_payments op ON o.order_id = op.order_id")
        metric_alias = "total_payment_volume"
        metric_expr = f"{round_fn('SUM(op.payment_value)')} AS {metric_alias}"
    elif wants_revenue:
        base_from = "orders o"
        joins.insert(0, "JOIN order_items oi ON o.order_id = oi.order_id")
        metric_alias = "total_merchandise_revenue"
        metric_expr = f"{round_fn('SUM(oi.price)')} AS {metric_alias}"
    elif wants_freight:
        base_from = "orders o"
        joins.insert(0, "JOIN order_items oi ON o.order_id = oi.order_id")
        metric_alias = "total_freight_value"
        metric_expr = f"{round_fn('SUM(oi.freight_value)')} AS {metric_alias}"
    elif wants_orders:
        base_from = "orders o"
        metric_alias = "total_orders"
        metric_expr = (
            "COUNT(DISTINCT o.order_id) AS total_orders"
            if dim in ("product_category", "seller_state", "payment_type")
            else "COUNT(*) AS total_orders"
        )
    else:
        return None

    where_sql = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    join_sql = "\n" + "\n".join(dict.fromkeys(joins))
    order_sql = f"\nORDER BY {metric_alias} {order_dir}" if is_ranking else f"\nORDER BY {metric_alias} DESC"
    limit_sql = f"\nLIMIT %(limit_n)s" if limit_n else ""
    if limit_n:
        params["limit_n"] = limit_n

    sql = f"SELECT {dim_expr} AS {dim}, {metric_expr}\nFROM {base_from}{join_sql}{where_sql}\nGROUP BY 1{order_sql}{limit_sql}"
    return sql, params


def compile_deterministic_sql(
    question: str,
    contract: Any = None,
    dialect: str = "postgresql",
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Attempts deterministic compilation for unambiguous scalar, filtered, grouped,
    ranked, and temporal-bucketed metric queries.
    Returns (sql, params) or None if the question should be handled by Gemini.
    """
    q = (question or "").strip()
    ql = q.lower()
    if not q:
        return None

    # Special case: explicit single-status order count (e.g. "How many orders have order_status equal to 'shipped'?")
    if contract and getattr(contract, "explicit_status_filters", None):
        status_res = _compile_explicit_status_orders(ql, contract)
        if status_res is not None:
            return status_res
        return None

    # Review score explicit comparison (e.g. "score 1 versus score 5")
    if "review" in ql and "score" in ql and any(w in ql for w in ("versus", "vs", "and")):
        scores = sorted({int(s) for s in re.findall(r"\bscore\s+([1-5])\b", ql)})
        if len(scores) >= 2:
            placeholders = ", ".join(str(s) for s in scores)
            return (
                f"SELECT review_score, COUNT(*) AS review_count FROM order_reviews WHERE review_score IN ({placeholders}) GROUP BY review_score ORDER BY review_score",
                {},
            )

    if any(m in ql for m in COMPLEX_MARKERS):
        return None

    # Identify requested metrics
    wants_revenue = any(k in ql for k in ("merchandise revenue", "merchandise sales", "item revenue")) or (
        "revenue" in ql and "payment" not in ql and "freight" not in ql and "net" not in ql and "profit" not in ql
    )
    wants_orders = any(k in ql for k in ("order count", "total orders", "how many orders", "number of orders"))
    wants_payment = any(k in ql for k in ("payment volume", "total payment", "gross payment"))
    wants_freight = "freight" in ql and not wants_revenue and not wants_payment

    if not (wants_revenue or wants_orders or wants_payment or wants_freight):
        return None
    if wants_payment and (wants_revenue or wants_orders):
        # Mixed payment + order_items requires separate CTEs; let planner/Gemini handle
        return None

    # Extract time window: YYYY-QN / QN YYYY, YYYY-MM / Month YYYY, or single YYYY
    where_clauses: List[str] = []
    params: Dict[str, Any] = {}
    needs_orders = wants_orders

    q_matches = [(int(y), int(qt)) for y, qt in QUARTER_PATTERN.findall(q)]
    q_matches += [(int(y), int(qt)) for qt, y in QUARTER_REV_PATTERN.findall(q)]
    q_matches = list(dict.fromkeys(q_matches))

    m_matches = [(int(y), MONTH_MAP[mn.lower()]) for mn, y in MONTH_NAME_PATTERN.findall(q)]
    m_matches += [(int(y), int(mo)) for y, mo in YEAR_MONTH_PATTERN.findall(q)]
    m_matches = list(dict.fromkeys(m_matches))

    if len(q_matches) > 1 or len(m_matches) > 1 or (q_matches and m_matches):
        return None
    if len(q_matches) == 1:
        yr, qt = q_matches[0]
        start_ts, end_ts = _quarter_bounds(yr, qt)
        where_clauses.append("o.order_purchase_timestamp >= %(start_ts)s")
        where_clauses.append("o.order_purchase_timestamp < %(end_ts)s")
        params["start_ts"] = start_ts
        params["end_ts"] = end_ts
        needs_orders = True
    elif len(m_matches) == 1:
        yr, mo = m_matches[0]
        end_yr = yr + (1 if mo == 12 else 0)
        end_mo = 1 if mo == 12 else mo + 1
        where_clauses.append("o.order_purchase_timestamp >= %(start_ts)s")
        where_clauses.append("o.order_purchase_timestamp < %(end_ts)s")
        params["start_ts"] = f"{yr:04d}-{mo:02d}-01 00:00:00"
        params["end_ts"] = f"{end_yr:04d}-{end_mo:02d}-01 00:00:00"
        needs_orders = True
    else:
        yr_matches = re.findall(r"\b(201[6-8])\b", q)
        if len(set(yr_matches)) > 1:
            return None
        if len(yr_matches) == 1:
            yr = int(yr_matches[0])
            where_clauses.append("o.order_purchase_timestamp >= %(start_ts)s")
            where_clauses.append("o.order_purchase_timestamp < %(end_ts)s")
            params["start_ts"] = f"{yr:04d}-01-01 00:00:00"
            params["end_ts"] = f"{yr + 1:04d}-01-01 00:00:00"
            needs_orders = True

    # Extract state filter (e.g. "Bahia (BA)" or "in SP")
    state_code: Optional[str] = None
    m_paren = STATE_PAREN_PATTERN.search(q)
    if m_paren and m_paren.group(1) in BRAZILIAN_STATES:
        state_code = m_paren.group(1)
    else:
        m_word = STATE_WORD_PATTERN.search(q)
        if m_word and m_word.group(1) in BRAZILIAN_STATES:
            state_code = m_word.group(1)
    if state_code:
        where_clauses.append("c.customer_state = %(state_code)s")
        params["state_code"] = state_code
        needs_orders = True

    # Extract product category from the 71 catalog-approved English categories (longest-first)
    cat_slug: Optional[str] = None
    for known_cat in KNOWN_PRODUCT_CATEGORIES:
        if re.search(rf"\b{re.escape(known_cat)}\b", ql):
            cat_slug = known_cat
            break
    if not cat_slug:
        # Never silently ignore an unrecognized snake_case category filter; route to Gemini
        ignored_tokens = {"order_count", "merchandise_revenue", "payment_volume", "freight_value", "how_many", "order_status"}
        for m_cat in CATEGORY_SLUG_PATTERN.findall(ql):
            if m_cat not in ignored_tokens:
                return None
    if cat_slug:
        where_clauses.append("t.product_category_name_english = %(cat_slug)s")
        params["cat_slug"] = cat_slug

    # Attempt grouped / ranked / temporal-bucketed compilation first if dimensional/trend markers exist
    grouped_res = _compile_grouped_or_trend_sql(
        q, ql, dialect, list(where_clauses), dict(params),
        wants_revenue, wants_freight, wants_orders, wants_payment,
        state_code, cat_slug,
    )
    if grouped_res is not None:
        return grouped_res

    # Do not compile grouped/ranking requests as scalar totals if grouping failed above
    if any(k in ql for k in ("top ", "highest", "lowest", "rank", "trend", "monthly", "quarterly", "by ", "per ", "each ", "distribution", "breakdown", "payment method", "payment type")):
        return None

    # Only deterministically compile scoped/filtered scalar queries
    if not where_clauses:
        return None

    # Build SELECT & FROM cleanly from Semantic Catalog grain
    round_fn = lambda expr: f"ROUND(({expr})::numeric, 2)" if dialect == "postgresql" else f"ROUND({expr}, 2)"

    select_cols: List[str] = []
    if wants_revenue:
        select_cols.append(f"{round_fn('SUM(oi.price)')} AS total_merchandise_revenue")
    if wants_freight:
        select_cols.append(f"{round_fn('SUM(oi.freight_value)')} AS total_freight_value")
    if wants_orders:
        if wants_revenue or wants_freight or cat_slug or state_code:
            select_cols.append("COUNT(DISTINCT o.order_id) AS total_order_count")
        else:
            select_cols.append("COUNT(*) AS total_orders")
    if wants_payment:
        select_cols.append(f"{round_fn('SUM(op.payment_value)')} AS total_payment_volume")

    joins: List[str] = []
    if wants_payment:
        base_from = "order_payments op"
        if needs_orders or state_code:
            joins.append("JOIN orders o ON op.order_id = o.order_id")
        if state_code:
            joins.append("JOIN customers c ON o.customer_id = c.customer_id")
        if cat_slug:
            return None  # payment_volume + category requires pre-aggregation
    elif wants_revenue or wants_freight or cat_slug:
        if needs_orders or state_code:
            base_from = "orders o"
            joins.append("JOIN order_items oi ON o.order_id = oi.order_id")
        else:
            base_from = "order_items oi"
        if state_code:
            joins.append("JOIN customers c ON o.customer_id = c.customer_id")
        if cat_slug:
            joins.append("JOIN products p ON oi.product_id = p.product_id")
            joins.append(
                "JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name"
            )
    else:
        base_from = "orders o"
        if state_code:
            joins.append("JOIN customers c ON o.customer_id = c.customer_id")

    where_sql = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    join_sql = ("\n" + "\n".join(joins)) if joins else ""
    sql = f"SELECT {', '.join(select_cols)}\nFROM {base_from}{join_sql}{where_sql}"
    return sql, params
