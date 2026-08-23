from __future__ import annotations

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
    EmbeddingResponse,
    MessageResponse,
    StreamChoiceResponse,
    UsageInfo,
)
from .base import BaseProvider


class AnthropicProvider(BaseProvider):
    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                    **{k: v for k, v in self.config.custom_headers.items()},
                },
                timeout=self.timeout,
            )
        return self._client

    def _convert_messages_to_anthropic(self, messages: list[dict]) -> tuple[str, list[dict]]:
        system_msg = ""
        anthropic_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg += msg["content"] + "\n"
            else:
                anthropic_messages.append({"role": msg["role"], "content": msg["content"]})
        return system_msg.strip(), anthropic_messages

    async def complete(self, messages: list[dict], model: str, **kwargs: object) -> ChatCompletionResponse:
        client = await self._get_client()
        system_msg, anthropic_messages = self._convert_messages_to_anthropic(messages)

        payload: dict = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        if system_msg:
            payload["system"] = system_msg
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            payload["temperature"] = kwargs["temperature"]
        if "top_p" in kwargs and kwargs["top_p"] is not None:
            payload["top_p"] = kwargs["top_p"]
        if "stop" in kwargs and kwargs["stop"] is not None:
            stop = kwargs["stop"]
            if isinstance(stop, list):
                payload["stop_sequences"] = stop
            else:
                payload["stop_sequences"] = [stop]

        response = await client.post("/messages", json=payload)
        response.raise_for_status()
        data = response.json()

        content = ""
        if data.get("content"):
            for block in data["content"]:
                if block.get("type") == "text":
                    content += block.get("text", "")

        usage = UsageInfo(
            prompt_tokens=data.get("usage", {}).get("input_tokens", 0),
            completion_tokens=data.get("usage", {}).get("output_tokens", 0),
            total_tokens=(
                data.get("usage", {}).get("input_tokens", 0)
                + data.get("usage", {}).get("output_tokens", 0)
            ),
        )

        return ChatCompletionResponse(
            id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
            created=int(time.time()),
            model=f"anthropic/{model}",
            choices=[
                ChoiceResponse(
                    index=0,
                    message=MessageResponse(role="assistant", content=content),
                    finish_reason="stop" if data.get("stop_reason") == "end_turn" else data.get("stop_reason"),
                )
            ],
            usage=usage,
        )

    async def stream(self, messages: list[dict], model: str, **kwargs: object) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._get_client()
        system_msg, anthropic_messages = self._convert_messages_to_anthropic(messages)

        payload: dict = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": kwargs.get("max_tokens", 1024),
            "stream": True,
        }
        if system_msg:
            payload["system"] = system_msg
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            payload["temperature"] = kwargs["temperature"]

        import json

        async with client.stream("POST", "/messages", json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:]
                try:
                    data = json.loads(data_str)
                    if data.get("type") == "content_block_delta":
                        text = data.get("delta", {}).get("text", "")
                        yield ChatCompletionChunk(
                            id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
                            created=int(time.time()),
                            model=f"anthropic/{model}",
                            choices=[
                                StreamChoiceResponse(
                                    index=0,
                                    delta=DeltaMessage(role="assistant", content=text),
                                    finish_reason=None,
                                )
                            ],
                        )
                    elif data.get("type") == "message_stop":
                        yield ChatCompletionChunk(
                            id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
                            created=int(time.time()),
                            model=f"anthropic/{model}",
                            choices=[
                                StreamChoiceResponse(
                                    index=0,
                                    delta=DeltaMessage(),
                                    finish_reason="stop",
                                )
                            ],
                        )
                        break
                except json.JSONDecodeError:
                    continue

    async def embed(self, input: str | list[str], model: str, **kwargs: object) -> EmbeddingResponse:
        msg = f"Model 'anthropic/{model}' does not support embeddings"
        raise ValueError(msg)

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get("/", timeout=5.0)
            return True
        except Exception:
            return False