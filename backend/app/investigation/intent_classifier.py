import re
from typing import Any, Dict, List, Optional
from app.investigation.models import (
    AnalyticalIntentIR,
    ClarificationOption,
    IntentClassification,
    SemanticIntentContract,
)
from app.semantic.catalog_service import semantic_catalog_service

UNSUPPORTED_MARKERS = [
    ("profit margin", "The Olist dataset contains item prices and freight charges, but no wholesale cost-of-goods-sold (COGS), operating expenses, or margin data."),
    ("operating margin", "The Olist dataset lacks operating expenses and COGS required to compute operating margin."),
    ("gross margin", "The Olist dataset lacks wholesale cost-of-goods-sold (COGS) required to compute gross margin."),
    ("contribution margin", "The Olist dataset lacks variable cost data required to compute contribution margin."),
    ("ebitda", "The Olist dataset lacks operating expenses, depreciation, and COGS required to compute EBITDA or EBITDA margin."),
    ("margin", "The Olist dataset contains prices and freight charges, not seller costs, so financial margins cannot be computed."),
    ("net profit", "The Olist dataset lacks cost-of-goods-sold (COGS) and expense ledgers required to compute net profit."),
    ("gross profit", "The Olist dataset lacks product cost data required to compute gross profit."),
    ("profit", "The Olist dataset contains prices and freight charges, not seller costs, so profit cannot be computed."),
    ("roi", "The Olist dataset lacks marketing/capital investment cost data required to compute ROI."),
    ("return on investment", "The Olist dataset lacks investment cost data required to compute ROI."),
    ("ltv", "The Olist dataset lacks seller/customer cost and retention margin data required to compute LTV."),
    ("lifetime value", "The Olist dataset lacks cost and margin data required to compute customer lifetime value."),
    ("refund rate", "The Olist dataset does not include a refund ledger table (only order_status = 'canceled' is recorded)."),
    ("refund", "The Olist dataset does not include refund transaction amounts."),
    ("customer acquisition cost", "The Olist dataset does not contain marketing spend or customer acquisition cost (CAC) data."),
    ("cac", "The Olist dataset does not contain marketing spend or customer acquisition cost (CAC) data."),
    ("cogs", "The Olist dataset does not contain wholesale cost-of-goods-sold (COGS) data."),
    ("churn", "The Olist dataset lacks subscription or account-churn tracking."),
]

NON_ANALYTICS_MARKERS = [
    "hello",
    "hi there",
    "who are you",
    "write a poem",
    "tell me a joke",
]

AMBIGUOUS_RELATIVE_TIME = re.compile(
    r"\b(last quarter|this quarter|last month|this month|last year|this year|recently|yesterday|today|last week|ytd|year to date)\b",
    re.IGNORECASE,
)


def classify_intent(
    question: str,
    clarification_answers: Optional[Dict[str, Any]] = None,
) -> IntentClassification:
    """
    Stage 1: Deterministic + Semantic-Catalog-grounded Intent Classifier.
    Resolves metrics, detects unsupported/ambiguous requests, and extracts
    dimensions, time windows, and comparison requirements.
    """
    q = (question or "").strip()
    ql = q.lower()
    clar = clarification_answers or {}

    # 1. Non-analytics guard
    if len(ql) < 5 or any(ql == m or ql.startswith(m + " ") for m in NON_ANALYTICS_MARKERS):
        return IntentClassification(
            intent_type="non_analytics_request",
            business_objective=q,
            requires_clarification=True,
            clarification_reason="This appears to be a non-analytical prompt. Please ask a business question about the Olist e-commerce dataset.",
        )

    # 2. Unsupported metrics guard (profit, margin, ebitda, refunds, roi, ltv)
    for marker, reason in UNSUPPORTED_MARKERS:
        if re.search(rf"\b{re.escape(marker)}\b", ql):
            return IntentClassification(
                intent_type="unsupported_request",
                business_objective=q,
                requested_metrics=[marker],
                unsupported_reason=reason,
            )

    # 3. Ambiguous relative calendar time ("last quarter", "this month") without historical anchor
    if AMBIGUOUS_RELATIVE_TIME.search(ql) and not clar.get("time_window") and "olist" not in ql and "complete" not in ql:
        return IntentClassification(
            intent_type="ambiguous_request",
            business_objective=q,
            requested_metrics=["merchandise_revenue"] if "merchandise" in ql or "revenue" in ql else [],
            requires_clarification=True,
            clarification_reason=(
                "The Olist dataset is historical (covering 2016-09-04 to 2018-10-17). "
                "Relative calendar references like 'last quarter' cannot be mapped to the current calendar year without an explicit historical period."
            ),
            clarification_questions=[
                ClarificationOption(
                    key="time_window",
                    label="Select historical time period to analyze",
                    options=[
                        "2018 Q1 vs 2018 Q2 (Last two complete calendar quarters)",
                        "2018 Q2 (Last complete calendar quarter)",
                        "Full historical dataset (2016-09 to 2018-10)",
                    ],
                    recommended="2018 Q1 vs 2018 Q2 (Last two complete calendar quarters)",
                )
            ],
        )

    # 4. Ambiguous generic revenue/sales performance ("Show our revenue performance", "Show our sales performance")
    if (
        ("revenue" in ql or "sales" in ql or "net revenue" in ql)
        and "merchandise" not in ql
        and "payment" not in ql
        and "gmv" not in ql
        and "compare" not in ql
        and "categor" not in ql
        and "state" not in ql
        and "quarter" not in ql
        and "monthly" not in ql
        and "total" not in ql
        and not clar.get("metric")
        and not clar.get("metric_choice")
        and any(w in ql for w in ["performance", "our revenue", "our net revenue", "our sales", "how is revenue"])
    ):
        return IntentClassification(
            intent_type="ambiguous_request",
            business_objective=q,
            requested_metrics=["revenue"],
            requires_clarification=True,
            clarification_reason=(
                "In Olist, 'revenue' can refer to Merchandise Revenue (SUM(order_items.price)) "
                "or Gross Payment Volume (SUM(order_payments.payment_value), which includes freight). "
                "Please confirm the metric and time scope."
            ),
            clarification_questions=[
                ClarificationOption(
                    key="metric_choice",
                    label="Which revenue metric do you want to measure?",
                    options=[
                        "merchandise_revenue (SUM(order_items.price) — product sales)",
                        "gross_payment_volume (SUM(order_payments.payment_value) — cashflow incl. freight)",
                    ],
                    recommended="merchandise_revenue (SUM(order_items.price) — product sales)",
                ),
                ClarificationOption(
                    key="time_window",
                    label="Which historical time scope?",
                    options=[
                        "Full historical dataset (2016-09 to 2018-10)",
                        "Last two complete quarters (2018 Q1 vs 2018 Q2)",
                    ],
                    recommended="Full historical dataset (2016-09 to 2018-10)",
                ),
            ],
        )

    # 5. Metric resolution via Semantic Catalog
    resolved_ids: List[str] = []
    if clar.get("metric_choice"):
        if "gross_payment_volume" in clar["metric_choice"]:
            resolved_ids.append("gross_payment_volume")
        else:
            resolved_ids.append("merchandise_revenue")

    if any(k in ql for k in ["merchandise", "product sales", "item price"]) or (
        ("revenue" in ql or "sales" in ql) and "payment" not in ql and "gmv" not in ql
    ):
        if "merchandise_revenue" not in resolved_ids:
            resolved_ids.append("merchandise_revenue")

    if any(k in ql for k in ["payment volume", "payments", "gmv", "payment value", "payment method", "payment type"]):
        if "payment method" in ql or "payment type" in ql or "breakdown" in ql:
            resolved_ids.append("payment_method_distribution")
        elif "gross_payment_volume" not in resolved_ids:
            resolved_ids.append("gross_payment_volume")

    if "freight" in ql or "shipping" in ql:
        resolved_ids.append("freight_value")
    if any(k in ql for k in ["how many orders", "total orders", "number of orders", "order count"]):
        resolved_ids.append("total_order_count")
    if "cancel" in ql:
        resolved_ids.append("cancellation_rate")
    if "delivery" in ql or "transit" in ql:
        resolved_ids.append("average_delivery_duration")
    if "review" in ql or "rating" in ql or "satisfaction" in ql:
        resolved_ids.append("average_customer_review_score")

    if not resolved_ids:
        # Attempt catalog resolution
        res = semantic_catalog_service.resolve_metric(q)
        if res.get("metric"):
            resolved_ids.append(res["metric"]["metric_id"])

    # 6. Dimensions & Intent Type
    dimensions: List[str] = []
    if "state" in ql:
        dimensions.append("customer_state")
    if "categor" in ql:
        dimensions.append("product_category")
    if "month" in ql:
        dimensions.append("order_month")
    if "quarter" in ql:
        dimensions.append("order_quarter")

    # Extract explicit quarter tokens (YYYY-QN or QN YYYY)
    explicit_quarters: List[str] = []
    for y, qt in re.findall(r"\b(201[6-8])-Q([1-4])\b", q, flags=re.IGNORECASE):
        lbl = f"{y}-Q{qt}"
        if lbl not in explicit_quarters:
            explicit_quarters.append(lbl)
    for qt, y in re.findall(r"\bQ([1-4])[-\s]+(201[6-8])\b", q, flags=re.IGNORECASE):
        lbl = f"{y}-Q{qt}"
        if lbl not in explicit_quarters:
            explicit_quarters.append(lbl)

    has_two_quarters = len(explicit_quarters) >= 2 and any(
        k in ql for k in ["compare", "vs", "versus", "across", "between", "change", "contribut"]
    )
    is_quarter_comparison = (
        has_two_quarters
        or ("quarter" in ql and ("compare" in ql or "last two" in ql or "two complete" in ql))
        or ("2018 q1 vs 2018 q2" in str(clar.get("time_window", "")).lower())
    )
    if is_quarter_comparison and "order_quarter" not in dimensions:
        dimensions.append("order_quarter")

    is_contribution = (
        "contribut" in ql
        or (is_quarter_comparison and any(d in dimensions for d in ("customer_state", "product_category")))
        or (is_quarter_comparison and "why" in ql)
    )

    if is_quarter_comparison and is_contribution:
        intent_type = "contribution_analysis"
    elif is_quarter_comparison or "compare" in ql:
        intent_type = "period_comparison"
    elif any(k in ql for k in ["trend", "over time", "monthly"]):
        intent_type = "trend_analysis"
    elif any(k in ql for k in ["top ", "highest", "lowest", "rank"]):
        intent_type = "ranking"
    elif any(k in ql for k in ["outlier", "anomal", "correlation", "distribution"]):
        intent_type = "statistical_analysis"
    elif len(resolved_ids) > 1 or (" and " in ql and len(dimensions) > 1):
        intent_type = "multi_step_investigation"
    else:
        intent_type = "simple_aggregation"

    time_windows = [clar["time_window"]] if clar.get("time_window") else []
    comparison_periods = (
        explicit_quarters[:2]
        if len(explicit_quarters) >= 2 and is_quarter_comparison
        else (["2018-Q1", "2018-Q2"] if is_quarter_comparison else [])
    )

    return IntentClassification(
        intent_type=intent_type,
        business_objective=q,
        requested_metrics=resolved_ids,
        resolved_metric_ids=resolved_ids,
        dimensions=dimensions,
        time_windows=time_windows,
        comparison_periods=comparison_periods,
        desired_output="investigation_report" if intent_type in ("period_comparison", "contribution_analysis", "multi_step_investigation") else "table_and_chart",
        requires_clarification=False,
    )


def build_semantic_intent_contract(
    question: str,
    resolved_metrics: Optional[List[str]] = None,
) -> SemanticIntentContract:
    """
    Derives a deterministic SemanticIntentContract from a user question and resolved metric IDs
    to prevent silent status filtering, extra GROUP BY dimensions, and review_id deduplication.
    """
    ql = (question or "").strip().lower()
    metrics = list(resolved_metrics or [])
    primary_metric = metrics[0] if metrics else None

    explicit_delivered = any(k in ql for k in ["delivered", "completed orders", "fulfilled"])
    explicit_canceled = any(k in ql for k in ["canceled", "cancelled"])
    explicit_exclude_canceled = any(k in ql for k in ["excluding canceled", "excluding cancelled", "non-canceled", "non-cancelled", "without canceled"])
    allow_distinct_review = any(k in ql for k in ["distinct review", "unique review"])

    dims: List[str] = []
    if "seller city" in ql or "seller cities" in ql:
        dims.append("seller_city")
    if "seller state" in ql or "seller states" in ql:
        dims.append("seller_state")
    if "customer city" in ql or "customer cities" in ql:
        dims.append("customer_city")
    if "customer state" in ql or "customer states" in ql or ("state" in ql and "seller" not in ql):
        dims.append("customer_state")
    if "categor" in ql:
        dims.append("product_category")
    if "review score" in ql or ("score" in ql and "review" in ql):
        dims.append("review_score")
    if "year" in ql or (any(y in ql for y in ("2016", "2017", "2018")) and "compar" in ql):
        dims.append("order_year")
    if "month" in ql:
        dims.append("order_month")
    if "quarter" in ql:
        dims.append("order_quarter")

    req_filters: List[str] = []
    if primary_metric == "average_delivery_duration":
        req_filters.append("order_status = 'delivered'")
    elif primary_metric == "cancellation_rate":
        req_filters.append("order_status = 'canceled'")

    explicit_filters: List[str] = []
    explicit_status: List[str] = []
    if explicit_delivered:
        explicit_filters.append("order_status = 'delivered'")
        explicit_status.append("delivered")
    if explicit_exclude_canceled:
        explicit_filters.append("order_status <> 'canceled'")
        explicit_status.append("exclude_canceled")
    elif explicit_canceled and primary_metric != "cancellation_rate":
        explicit_filters.append("order_status = 'canceled'")
        explicit_status.append("canceled")
    for st in ("shipped", "invoiced", "processing", "unavailable", "created", "approved"):
        if re.search(rf"\b{st}\b", ql):
            explicit_filters.append(f"order_status = '{st}'")
            explicit_status.append(st)

    prohibited = []
    if not explicit_status and not req_filters:
        prohibited.append("order_status")

    return SemanticIntentContract(
        metric_id=primary_metric,
        requested_dimensions=dims,
        expected_grain=dims[0] if dims else "scalar",
        required_filters=req_filters,
        explicitly_requested_filters=explicit_filters,
        explicit_status_filters=explicit_status,
        prohibited_unrequested_filters=prohibited,
        explicit_delivered_requested=explicit_delivered,
        allow_distinct_review_id=allow_distinct_review,
        expected_result_shape="table" if dims else "scalar",
    )


def build_analytical_intent_ir(
    question: str,
    classification: Optional[IntentClassification] = None,
    contract: Optional[SemanticIntentContract] = None,
) -> AnalyticalIntentIR:
    """
    Phase 7 Task 2: Compiles natural-language intent into a catalog-validated
    AnalyticalIntentIR with explicit metrics, dimensions, date boundaries,
    ranking rules, join paths, units, and operator pipeline.
    """
    cls = classification or classify_intent(question)
    ql = (question or "").strip().lower()
    metric_ids = list(cls.resolved_metric_ids or cls.requested_metrics or [])
    if contract and contract.metric_id and contract.metric_id not in metric_ids:
        metric_ids.insert(0, contract.metric_id)

    catalog = semantic_catalog_service.get_catalog()
    metrics_by_id = {m.metric_id: m for m in catalog.metrics}
    rels_by_pair = {
        f"{r.source_table} -> {r.destination_table}": r for r in catalog.relationships
    }

    metric_versions: Dict[str, str] = {}
    agg_ops: Dict[str, str] = {}
    units: Dict[str, str] = {}
    calc_methods: Dict[str, str] = {}
    validation_errors: List[str] = []

    for mid in metric_ids:
        mdef = metrics_by_id.get(mid)
        if mdef:
            metric_versions[mid] = str(catalog.catalog_version)
            agg_ops[mid] = str(getattr(mdef, "aggregation", getattr(mdef, "aggregation_method", "SUM")))
            units[mid] = str(getattr(mdef, "unit", "count"))
            calc_methods[mid] = str(getattr(mdef, "sql_expression", getattr(mdef, "formula", "")))
        else:
            validation_errors.append(f"Metric '{mid}' is not defined in approved Semantic Catalog.")

    dims = list(cls.dimensions or (contract.requested_dimensions if contract else []) or [])

    # Ranking extraction
    top_n: Optional[int] = None
    m_top = re.search(r"\btop\s+(\d+)\b", ql)
    if m_top:
        top_n = max(1, min(int(m_top.group(1)), 500))
    ranking_dir: Optional[str] = None
    ranking_method: Optional[str] = None
    if any(k in ql for k in ("top ", "highest", "most", "largest", "best")):
        ranking_dir = "DESC"
        ranking_method = "absolute_change" if cls.intent_type == "contribution_analysis" else "value"
    elif any(k in ql for k in ("lowest", "least", "smallest", "worst", "bottom")):
        ranking_dir = "ASC"
        ranking_method = "absolute_change" if cls.intent_type == "contribution_analysis" else "value"

    # Join paths derived from metrics + dimensions
    joins: List[str] = []
    if any(m in ("merchandise_revenue", "freight_value") for m in metric_ids):
        joins.append("orders -> order_items")
    if any(m in ("gross_payment_volume", "payment_method_distribution") for m in metric_ids):
        joins.append("orders -> order_payments")
    if "average_customer_review_score" in metric_ids or "review_score" in dims:
        joins.append("orders -> order_reviews")
    if any(d in ("customer_state", "customer_city") for d in dims):
        joins.append("orders -> customers")
    if "product_category" in dims:
        if "orders -> order_items" not in joins:
            joins.append("orders -> order_items")
        joins.extend(["order_items -> products", "products -> product_category_name_translation"])
    joins = [j for j in dict.fromkeys(joins) if j in rels_by_pair]

    pipeline: List[str] = ["filter"]
    if any(d in ("order_month", "order_quarter", "order_year") for d in dims):
        pipeline.append("temporal_bucket")
    if dims:
        pipeline.append("group")
    pipeline.append("aggregate")
    if cls.intent_type == "contribution_analysis":
        pipeline.append("contribution_reconcile")
    if ranking_dir or top_n:
        pipeline.append("rank")

    expected_schema = list(dims) + list(metric_ids)
    return AnalyticalIntentIR(
        analytical_objective=cls.business_objective,
        metric_ids=metric_ids,
        metric_versions=metric_versions,
        dimensions=dims,
        aggregation_operations=agg_ops,
        explicit_filters=dict(cls.filters),
        approved_timestamp_column="order_purchase_timestamp",
        comparison_periods=list(cls.comparison_periods),
        ranking_method=ranking_method,  # type: ignore[arg-type]
        ranking_direction=ranking_dir,  # type: ignore[arg-type]
        top_n=top_n,
        join_relationships=joins,
        expected_result_grain=", ".join(dims) if dims else "scalar",
        currency="BRL",
        units=units,
        calculation_methods=calc_methods,
        requires_reconciliation=(cls.intent_type == "contribution_analysis"),
        expected_output_schema=expected_schema,
        operator_pipeline=pipeline,
        catalog_validated=(len(validation_errors) == 0),
        validation_errors=validation_errors,
    )
