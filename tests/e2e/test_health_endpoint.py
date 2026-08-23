from __future__ import annotations

import pytest
from httpx import AsyncClient


pytestmark = pytest.mark.asyncio


async def test_health_endpoint_returns_200(client: AsyncClient):
    response = await client.get("/health")

    assert response.status_code == 200


async def test_health_endpoint_returns_json(client: AsyncClient):
    response = await client.get("/health")

    data = response.json()
    assert "status" in data
    assert data["status"] == "healthy"


async def test_health_endpoint_includes_providers(client: AsyncClient):
    response = await client.get("/health")

    data = response.json()
    assert "providers" in data
    assert isinstance(data["providers"], dict)