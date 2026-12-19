import asyncio
import os
import sys
from pathlib import Path
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import AsyncSessionLocal
from app.main import app
from app.security.provisioning import provision_user_and_workspace
from app.security.rate_limiter import rate_limiter


async def _ensure_test_analyst_headers() -> dict:
    rate_limiter.reset()
    async with AsyncSessionLocal() as db:
        await provision_user_and_workspace(
            db,
            email="test_analyst@aurora.local",
            full_name="Test Analyst",
            password="AuroraTestPassword!2026",
            workspace_slug="ws-test-alpha",
            workspace_name="Test Workspace Alpha",
            role="analyst",
            grant_olist_dataset=True,
        )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/auth/login",
            json={
                "email": "test_analyst@aurora.local",
                "password": "AuroraTestPassword!2026",
                "workspace_slug": "ws-test-alpha",
            },
        )
        assert res.status_code == 200, f"Test login failed: {res.text}"
        tok = res.json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}


@pytest_asyncio.fixture
async def auth_headers() -> dict:
    return await _ensure_test_analyst_headers()


@pytest.fixture
def sync_auth_headers() -> dict:
    return asyncio.run(_ensure_test_analyst_headers())
