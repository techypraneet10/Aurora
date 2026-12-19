import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.investigation.intent_classifier import classify_intent
from app.main import app
from app.services.gemini_client import GeminiService, classify_gemini_error
from app.services.sql_agent import SQLAgent


def test_production_startup_rejects_insecure_defaults():
    # Default AUTH_SECRET_KEY / DEBUG=True / dev DB passwords rejected in production
    s = Settings(ENVIRONMENT="production", DEBUG=True, DB_BACKEND="postgresql")
    with pytest.raises(RuntimeError, match="Insecure production/staging configuration rejected"):
        s.validate_production_safety()

    # Valid production config passes
    s_ok = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        DB_BACKEND="postgresql",
        AUTH_SECRET_KEY="a" * 40,
        POSTGRES_PASSWORD="StrongOwnerPassword!99",
        POSTGRES_APP_PASSWORD="StrongAppPassword!99",
        POSTGRES_ANALYTICS_PASSWORD="StrongAnalyticsPassword!99",
        GEMINI_API_KEY="AIzaSyFakeValidLengthKeyForConfigTestOnly123",
        BACKEND_CORS_ORIGINS=["https://staging.aurora.example"],
    )
    s_ok.validate_production_safety()


def test_gemini_429_vs_daily_quota_and_safe_fallback():
    # Per-minute 429 and 503 are transient (retryable)
    assert classify_gemini_error(RuntimeError("429 RESOURCE_EXHAUSTED"))[0] is True
    assert classify_gemini_error(RuntimeError("503 UNAVAILABLE"))[0] is True
    # Daily quota exhaustion is permanent (do not retry blindly)
    assert classify_gemini_error(RuntimeError("429 Quota exceeded per_day"))[0] is False
    assert classify_gemini_error(RuntimeError("401 UNAUTHENTICATED"))[0] is False

    agent = SQLAgent()
    # Unrelated all-time fallback must NOT be returned for time-windowed freight queries
    assert agent.find_fallback_sql("Compare total freight value between 2018-Q1 and 2018-Q2.", dialect="postgresql") is None
    assert agent.find_fallback_sql("What is the average freight value per item in 2018-Q1?", dialect="postgresql") is None
    # Exact supported fallback still works
    assert agent.find_fallback_sql("How many total orders?", dialect="postgresql") is not None


def test_enhanced_clarification_and_unsupported_metrics():
    assert classify_intent("Show our sales performance.").requires_clarification is True
    assert classify_intent("Compare sales this year vs last year.").requires_clarification is True
    assert classify_intent("Show customer acquisition cost (CAC) by state.").intent_type == "unsupported_request"
    assert classify_intent("Show total COGS by category.").intent_type == "unsupported_request"


@pytest.mark.asyncio
async def test_readiness_probe_and_csrf_origin_guard():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r_ready = await ac.get("/api/v1/health/ready")
        assert r_ready.status_code == 200
        assert r_ready.json()["status"] == "ready"
        assert "X-Request-ID" in r_ready.headers

        # Cookie-authenticated POST from untrusted Origin is rejected (403)
        r_csrf = await ac.post(
            "/api/v1/auth/logout",
            cookies={"aurora_access_token": "dummy"},
            headers={"Origin": "https://evil.attacker.example"},
        )
        assert r_csrf.status_code == 403
