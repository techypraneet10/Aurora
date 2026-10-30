import pytest
from httpx import ASGITransport, AsyncClient
import sys
from pathlib import Path

# Ensure backend package is in pythonpath
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app


@pytest.mark.asyncio
async def test_health_endpoint():
    """Verify that the health check endpoint returns 200 and required fields."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["project"] == "AURORA"
        assert "database" in data
        assert "gemini" in data
        assert "dataset" in data
        assert data["database"]["connected"] is True
        assert data["dataset"]["available"] is True


@pytest.mark.asyncio
async def test_ping_endpoint():
    """Verify that /api/v1/health/ping returns 200."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/health/ping")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["app"] == "AURORA"
