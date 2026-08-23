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
    EmbeddingData,
    EmbeddingResponse,
    EmbeddingUsage,
    MessageResponse,
    StreamChoiceResponse,
    UsageInfo,
)
from .base import BaseProvider


class GeminiProvider(BaseProvider):
    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
            )
        return self._client

    def _convert_messages_to_gemini(self, messages: list[dict]) -> list[dict]:
        gemini_contents = []
        for msg in messages:
            role = "user" if msg["role"] in ("user", "system") else "model"
            gemini_contents.append({
                "role": role,
                "parts": [{"text": msg["content"]}],
            })
        return gemini_contents

    async def complete(self, messages: list[dict], model: str, **kwargs: object) -> ChatCompletionResponse:
        client = await self._get_client()
        gemini_contents = self._convert_messages_to_gemini(messages)

        payload: dict = {
            "contents": gemini_contents,
        }
        generation_config: dict = {}
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            generation_config["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs and kwargs["max_tokens"] is not None:
            generation_config["maxOutputTokens"] = kwargs["max_tokens"]
        if "top_p" in kwargs and kwargs["top_p"] is not None:
            generation_config["topP"] = kwargs["top_p"]
        if generation_config:
            payload["generationConfig"] = generation_config

        url = f"/models/{model}:generateContent?key={self.api_key}"
        response = await client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()

        text_content = ""
        if "candidates" in data and data["candidates"]:
            parts = data["candidates"][0].get("content", {}).get("parts", [])
            for part in parts:
                if "text" in part:
                    text_content += part["text"]

        prompt_tokens = data.get("usageMetadata", {}).get("promptTokenCount", 0)
        completion_tokens = data.get("usageMetadata", {}).get("candidatesTokenCount", 0)
        total_tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)

        return ChatCompletionResponse(
            id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
            created=int(time.time()),
            model=f"gemini/{model}",
            choices=[
                ChoiceResponse(
                    index=0,
                    message=MessageResponse(role="assistant", content=text_content),
                    finish_reason="stop",
                )
            ],
            usage=UsageInfo(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )

    async def stream(self, messages: list[dict], model: str, **kwargs: object) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._get_client()
        gemini_contents = self._convert_messages_to_gemini(messages)

        payload: dict = {
            "contents": gemini_contents,
        }
        generation_config: dict = {}
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            generation_config["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs and kwargs["max_tokens"] is not None:
            generation_config["maxOutputTokens"] = kwargs["max_tokens"]
        if generation_config:
            payload["generationConfig"] = generation_config

        url = f"/models/{model}:streamGenerateContent?key={self.api_key}&alt=sse"

        import json

        async with client.stream("POST", url, json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:]
                try:
                    data = json.loads(data_str)
                    if "candidates" in data and data["candidates"]:
                        parts = data["candidates"][0].get("content", {}).get("parts", [])
                        for part in parts:
                            if "text" in part:
                                yield ChatCompletionChunk(
                                    id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
                                    created=int(time.time()),
                                    model=f"gemini/{model}",
                                    choices=[
                                        StreamChoiceResponse(
                                            index=0,
                                            delta=DeltaMessage(role="assistant", content=part["text"]),
                                            finish_reason=None,
                                        )
                                    ],
                                )
                    finish_reason = data.get("candidates", [{}])[0].get("finishReason")
                    if finish_reason and finish_reason != "STOP":
                        pass
                except json.JSONDecodeError:
                    continue

        yield ChatCompletionChunk(
            id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
            created=int(time.time()),
            model=f"gemini/{model}",
            choices=[
                StreamChoiceResponse(
                    index=0,
                    delta=DeltaMessage(),
                    finish_reason="stop",
                )
            ],
        )

    async def embed(self, input: str | list[str], model: str, **kwargs: object) -> EmbeddingResponse:
        client = await self._get_client()
        texts = [input] if isinstance(input, str) else input

        all_embeddings = []
        total_tokens = 0
        for i, text in enumerate(texts):
            payload: dict = {
                "model": f"models/{model}",
                "content": {"parts": [{"text": text}]},
            }
            url = f"/models/{model}:embedContent?key={self.api_key}"
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            embedding = data.get("embedding", {}).get("values", [])
            all_embeddings.append(
                EmbeddingData(object="embedding", index=i, embedding=embedding)
            )
            total_tokens += len(text) // 4

        return EmbeddingResponse(
            object="list",
            data=all_embeddings,
            model=f"gemini/{model}",
            usage=EmbeddingUsage(prompt_tokens=total_tokens, total_tokens=total_tokens),
        )

    async def health_check(self) -> bool:
        try:
            return True
        except Exception:
            return False