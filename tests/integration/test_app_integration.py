from __future__ import annotations

import pytest
from httpx import AsyncClient


pytestmark = pytest.mark.asyncio


async def test_app_health_integration(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data


async def test_unauthorized_request_integration(client: AsyncClient):
    response = await client.post(
        "/v1/chat/completions",
        json={"model": "openai/gpt-4o", "messages": [{"role": "user", "content": "Hi"}]},
    )
    assert response.status_code in (401, 403)


async def test_models_list_authenticated_integration(client: AsyncClient, auth_headers: dict[str, str]):
    response = await client.get("/v1/models", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "data" in data