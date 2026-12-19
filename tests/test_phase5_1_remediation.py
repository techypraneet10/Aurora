"""
Phase 5.1 Remediation Tests:
- Runtime PostgreSQL role separation & privilege denial
- SemanticIntentContract & SQLValidator semantic rules
- Bounded semantic correction & safe fallback
"""
import pytest
from unittest.mock import AsyncMock, patch
from sqlalchemy import text
from app.config import Settings
from app.database import engine
from app.investigation.intent_classifier import build_semantic_intent_contract
from app.services.sql_validator import SQLValidator
from app.services.sql_agent import SQLAgent


def test_production_rejects_superuser_runtime_roles():
    with pytest.raises(RuntimeError, match="POSTGRES_APP_USER"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            DB_BACKEND="postgresql",
            POSTGRES_APP_USER="aurora_owner",
            POSTGRES_APP_PASSWORD="StrongAppPassword!99",
            POSTGRES_ANALYTICS_USER="aurora_analytics",
            POSTGRES_ANALYTICS_PASSWORD="StrongAnalyticsPassword!99",
            AUTH_SECRET_KEY="x" * 40,
            GEMINI_API_KEY="AIzaSyFakeValidLengthKeyForConfigTestOnly123",
            BACKEND_CORS_ORIGINS=["https://staging.example.com"],
        ).validate_production_safety()

    with pytest.raises(RuntimeError, match="POSTGRES_ANALYTICS_USER"):
        Settings(
            ENVIRONMENT="staging",
            DEBUG=False,
            DB_BACKEND="postgresql",
            POSTGRES_APP_USER="aurora_app",
            POSTGRES_APP_PASSWORD="StrongAppPassword!99",
            POSTGRES_ANALYTICS_USER="aurora_owner",
            POSTGRES_ANALYTICS_PASSWORD="StrongAnalyticsPassword!99",
            AUTH_SECRET_KEY="x" * 40,
            GEMINI_API_KEY="AIzaSyFakeValidLengthKeyForConfigTestOnly123",
            BACKEND_CORS_ORIGINS=["https://staging.example.com"],
        ).validate_production_safety()


@pytest.mark.asyncio
async def test_runtime_postgres_role_is_aurora_app_and_non_superuser():
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT current_user, session_user, rolsuper, rolbypassrls, rolcreatedb, rolcreaterole "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            )
        ).first()
    assert row is not None
    assert row[0] == "aurora_app"
    assert row[1] == "aurora_app"
    assert row[2] is False  # rolsuper
    assert row[3] is False  # rolbypassrls
    assert row[4] is False  # rolcreatedb
    assert row[5] is False  # rolcreaterole

    # Verify aurora_app cannot write to Olist business tables
    async with engine.connect() as conn:
        with pytest.raises(Exception):
            await conn.execute(text("DELETE FROM orders WHERE order_id = 'nonexistent'"))


def test_semantic_validator_blocks_unrequested_delivered_filter():
    contract = build_semantic_intent_contract(
        "What was the total merchandise revenue in 2017 compared to 2018?",
        resolved_metrics=["merchandise_revenue"],
    )
    sql = (
        "SELECT EXTRACT(YEAR FROM o.order_purchase_timestamp)::int AS yr, "
        "ROUND(SUM(oi.price)::numeric, 2) AS rev "
        "FROM orders o JOIN order_items oi ON o.order_id = oi.order_id "
        "WHERE o.order_status = 'delivered' GROUP BY 1"
    )
    ok, err, expr = SQLValidator.validate(sql, dialect="postgresql")
    assert ok and expr is not None
    sem_ok, sem_err = SQLValidator.validate_semantic_contract(expr, contract)
    assert not sem_ok
    assert "order_status = 'delivered'" in (sem_err or "")

    # Explicitly requested delivered filter MUST pass
    explicit_contract = build_semantic_intent_contract(
        "What was the total delivered merchandise revenue in 2017?",
        resolved_metrics=["merchandise_revenue"],
    )
    sem_ok2, _ = SQLValidator.validate_semantic_contract(expr, explicit_contract)
    assert sem_ok2


def test_semantic_validator_blocks_extra_seller_state_and_distinct_review_id():
    city_contract = build_semantic_intent_contract(
        "Which top 3 seller cities generated the highest merchandise revenue?",
        resolved_metrics=["merchandise_revenue"],
    )
    bad_city_sql = (
        "SELECT s.seller_city, s.seller_state, SUM(oi.price) AS rev "
        "FROM order_items oi JOIN sellers s ON oi.seller_id = s.seller_id "
        "GROUP BY s.seller_city, s.seller_state ORDER BY rev DESC LIMIT 3"
    )
    ok, _, expr = SQLValidator.validate(bad_city_sql, dialect="postgresql")
    assert ok and expr is not None
    sem_ok, sem_err = SQLValidator.validate_semantic_contract(expr, city_contract)
    assert not sem_ok
    assert "seller_state" in (sem_err or "")

    review_contract = build_semantic_intent_contract(
        "How many reviews were submitted with score 1 versus score 5?",
        resolved_metrics=["average_customer_review_score"],
    )
    bad_review_sql = (
        "SELECT review_score, COUNT(DISTINCT review_id) AS cnt "
        "FROM order_reviews WHERE review_score IN (1, 5) GROUP BY review_score"
    )
    ok2, _, expr2 = SQLValidator.validate(bad_review_sql, dialect="postgresql")
    assert ok2 and expr2 is not None
    sem_ok2, sem_err2 = SQLValidator.validate_semantic_contract(expr2, review_contract)
    assert not sem_ok2
    assert "review_id" in (sem_err2 or "")


@pytest.mark.asyncio
async def test_sql_agent_bounded_semantic_correction():
    agent = SQLAgent()
    bad_sql = (
        "SELECT EXTRACT(YEAR FROM o.order_purchase_timestamp)::int AS yr, "
        "ROUND(SUM(oi.price)::numeric, 2) AS rev "
        "FROM orders o JOIN order_items oi ON o.order_id = oi.order_id "
        "WHERE o.order_status = 'delivered' GROUP BY 1"
    )
    good_sql = (
        "SELECT EXTRACT(YEAR FROM o.order_purchase_timestamp)::int AS yr, "
        "ROUND(SUM(oi.price)::numeric, 2) AS rev "
        "FROM orders o JOIN order_items oi ON o.order_id = oi.order_id "
        "WHERE EXTRACT(YEAR FROM o.order_purchase_timestamp) IN (2017, 2018) "
        "GROUP BY 1 ORDER BY 1"
    )
    with patch.object(agent, "generate_sql", new=AsyncMock(return_value=bad_sql)), \
         patch.object(agent, "correct_sql", new=AsyncMock(return_value=good_sql)):
        res = await agent.ask(
            "What was the total merchandise revenue in 2017 compared to 2018?",
            dialect="postgresql",
        )
    assert res["status"] == "success"
    assert res["sql_source"] == "gemini_corrected"
    assert res["attempts"] == 2
    assert len(res["records"]) == 2
    assert float(res["records"][0]["rev"]) == 6155806.98
