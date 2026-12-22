"""Health & error-envelope integration tests."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


async def test_health_live_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "TestFlow"
    assert "version" in body
    assert "timestamp" in body


async def test_health_ready_reports_up_when_db_reachable(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_check() -> tuple[bool, str]:
        return True, "PostgreSQL connection verified."

    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connectivity",
        fake_check,
    )
    response = await client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"]["status"] == "up"


async def test_health_ready_returns_503_when_db_unreachable(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_check() -> tuple[bool, str]:
        return False, "PostgreSQL unavailable (ConnectionRefusedError)."

    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connectivity",
        fake_check,
    )
    response = await client.get("/api/v1/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "down"


async def test_not_found_uses_standard_error_envelope(client: AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert "message" in body["error"]
