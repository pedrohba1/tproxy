from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from ..models.config import ProviderConfig
from ..models.response import ChatCompletionResponse, ChatCompletionChunk, EmbeddingResponse


class BaseProvider(ABC):
    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self.id = config.id
        self.name = config.name
        self.base_url = config.base_url
        self.api_key = config.api_key
        self.timeout = config.timeout_seconds

    @abstractmethod
    async def complete(self, messages: list[dict], model: str, **kwargs: object) -> ChatCompletionResponse:
        ...

    @abstractmethod
    async def stream(self, messages: list[dict], model: str, **kwargs: object) -> AsyncIterator[ChatCompletionChunk]:
        ...

    @abstractmethod
    async def embed(self, input: str | list[str], model: str, **kwargs: object) -> EmbeddingResponse:
        ...

    @abstractmethod
    async def health_check(self) -> bool:
        ...