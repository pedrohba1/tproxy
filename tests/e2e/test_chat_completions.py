from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tproxy.models.response import (
    ChatCompletionResponse,
    ChatCompletionUsage,
    EmbeddingResponse,
    EmbeddingData,
)


pytestmark = pytest.mark.asyncio


async def test_chat_completions_returns_200_with_mocked_provider(
    client: AsyncClient, auth_headers: dict[str, str]
):
    mock_response = ChatCompletionResponse(
        id="chatcmpl-test",
        object="chat.completion",
        created=1234567890,
        model="openai/gpt-4o",
        choices=[
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello!"},
                "finish_reason": "stop",
            }
        ],
        usage=ChatCompletionUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )

    with patch(
        "tproxy.providers.openai.OpenAIProvider.complete",
        new_callable=AsyncMock,
        return_value=mock_response,
    ):
        response = await client.post(
            "/v1/chat/completions",
            json={
                "model": "openai/gpt-4o",
                "messages": [{"role": "user", "content": "Hello"}],
            },
            headers=auth_headers,
        )

    assert response.status_code == 200


async def test_chat_completions_response_structure(
    client: AsyncClient, auth_headers: dict[str, str]
):
    mock_response = ChatCompletionResponse(
        id="chatcmpl-test",
        object="chat.completion",
        created=1234567890,
        model="openai/gpt-4o",
        choices=[
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello!"},
                "finish_reason": "stop",
            }
        ],
        usage=ChatCompletionUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )

    with patch(
        "tproxy.providers.openai.OpenAIProvider.complete",
        new_callable=AsyncMock,
        return_value=mock_response,
    ):
        response = await client.post(
            "/v1/chat/completions",
            json={
                "model": "openai/gpt-4o",
                "messages": [{"role": "user", "content": "Hello"}],
            },
            headers=auth_headers,
        )

    data = response.json()
    assert "id" in data
    assert "choices" in data
    assert len(data["choices"]) == 1
    assert data["choices"][0]["message"]["role"] == "assistant"


async def test_chat_completions_requires_authentication(client: AsyncClient):
    response = await client.post(
        "/v1/chat/completions",
        json={
            "model": "openai/gpt-4o",
            "messages": [{"role": "user", "content": "Hello"}],
        },
    )

    assert response.status_code in (401, 403)


async def test_models_list_returns_200(client: AsyncClient, auth_headers: dict[str, str]):
    response = await client.get("/v1/models", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert isinstance(data["data"], list)