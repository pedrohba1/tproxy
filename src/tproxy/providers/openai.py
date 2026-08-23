from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator

import httpx

from ..models.config import ProviderConfig
from ..models.response import (
    ChatCompletionChunk,
    ChatCompletionResponse,
    ChoiceResponse,
    DeltaMessage,
    EmbeddingData,
    EmbeddingResponse,
    EmbeddingUsage,
    MessageResponse,
    StreamChoiceResponse,
    UsageInfo,
)
from .base import BaseProvider


class OpenAIProvider(BaseProvider):
    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    **{k: v for k, v in self.config.custom_headers.items()},
                },
                timeout=self.timeout,
            )
        return self._client

    async def complete(self, messages: list[dict], model: str, **kwargs: object) -> ChatCompletionResponse:
        client = await self._get_client()
        payload: dict = {
            "model": model,
            "messages": messages,
        }
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            payload["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs and kwargs["max_tokens"] is not None:
            payload["max_tokens"] = kwargs["max_tokens"]
        if "top_p" in kwargs and kwargs["top_p"] is not None:
            payload["top_p"] = kwargs["top_p"]
        if "stop" in kwargs and kwargs["stop"] is not None:
            payload["stop"] = kwargs["stop"]

        response = await client.post("/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()

        usage = None
        if "usage" in data:
            usage = UsageInfo(
                prompt_tokens=data["usage"].get("prompt_tokens", 0),
                completion_tokens=data["usage"].get("completion_tokens", 0),
                total_tokens=data["usage"].get("total_tokens", 0),
            )

        return ChatCompletionResponse(
            id=data.get("id", f"chatcmpl-{uuid.uuid4().hex[:8]}"),
            created=data.get("created", int(time.time())),
            model=data.get("model", model),
            choices=[
                ChoiceResponse(
                    index=c["index"],
                    message=MessageResponse(
                        role=c["message"]["role"],
                        content=c["message"].get("content"),
                    ),
                    finish_reason=c.get("finish_reason"),
                )
                for c in data.get("choices", [])
            ],
            usage=usage,
        )

    async def stream(self, messages: list[dict], model: str, **kwargs: object) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._get_client()
        payload: dict = {
            "model": model,
            "messages": messages,
            "stream": True,
        }
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            payload["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs and kwargs["max_tokens"] is not None:
            payload["max_tokens"] = kwargs["max_tokens"]

        async with client.stream("POST", "/chat/completions", json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    choices = []
                    for c in data.get("choices", []):
                        delta = c.get("delta", {})
                        choices.append(StreamChoiceResponse(
                            index=c.get("index", 0),
                            delta=DeltaMessage(
                                role=delta.get("role"),
                                content=delta.get("content"),
                            ),
                            finish_reason=c.get("finish_reason"),
                        ))
                    yield ChatCompletionChunk(
                        id=data.get("id", f"chatcmpl-{uuid.uuid4().hex[:8]}"),
                        created=data.get("created", int(time.time())),
                        model=data.get("model", model),
                        choices=choices,
                    )
                except json.JSONDecodeError:
                    continue

    async def embed(self, input: str | list[str], model: str, **kwargs: object) -> EmbeddingResponse:
        client = await self._get_client()
        payload: dict = {
            "model": model,
            "input": input,
        }
        if "encoding_format" in kwargs and kwargs["encoding_format"] is not None:
            payload["encoding_format"] = kwargs["encoding_format"]

        response = await client.post("/embeddings", json=payload)
        response.raise_for_status()
        data = response.json()

        return EmbeddingResponse(
            object=data.get("object", "list"),
            data=[
                EmbeddingData(
                    object=d.get("object", "embedding"),
                    index=d["index"],
                    embedding=d["embedding"],
                )
                for d in data.get("data", [])
            ],
            model=data.get("model", model),
            usage=EmbeddingUsage(
                prompt_tokens=data.get("usage", {}).get("prompt_tokens", 0),
                total_tokens=data.get("usage", {}).get("total_tokens", 0),
            ),
        )

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get("/models", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False