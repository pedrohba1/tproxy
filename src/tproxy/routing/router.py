from __future__ import annotations

from ..models.config import GatewayConfig, ModelConfig, ProviderConfig
from ..providers.base import BaseProvider
from ..providers.openai import OpenAIProvider
from ..providers.anthropic import AnthropicProvider
from ..providers.gemini import GeminiProvider
from ..providers.custom import CustomProvider


class Router:
    def __init__(self, config: GatewayConfig) -> None:
        self.config = config
        self._providers: dict[str, BaseProvider] = {}
        self._models: dict[str, ModelConfig] = {m.id: m for m in config.models}
        self._fallback_map: dict[str, list[str]] = {
            f.primary_model: f.fallbacks for f in config.fallbacks
        }
        self._fallback_timeouts: dict[str, float] = {
            f.primary_model: f.timeout_override
            for f in config.fallbacks
            if f.timeout_override is not None
        }
        self._init_providers(config.providers)

    def _init_providers(self, providers: list[ProviderConfig]) -> None:
        provider_map: dict[str, type[BaseProvider]] = {
            "openai": OpenAIProvider,
            "anthropic": AnthropicProvider,
            "gemini": GeminiProvider,
            "openai_compatible": CustomProvider,
        }
        for p in providers:
            cls = provider_map.get(p.type)
            if cls:
                self._providers[p.id] = cls(p)

    def get_provider(self, provider_id: str) -> BaseProvider:
        if provider_id not in self._providers:
            msg = f"Provider '{provider_id}' not found"
            raise ValueError(msg)
        return self._providers[provider_id]

    def resolve_model(self, model_id: str) -> tuple[ModelConfig, BaseProvider]:
        model = self._models.get(model_id)
        if model is None:
            if self.config.default_provider:
                default_model_id = f"{self.config.default_provider}/{model_id}"
                model = self._models.get(default_model_id)
                if model is None:
                    msg = f"Model '{model_id}' not found"
                    raise ValueError(msg)
            else:
                msg = f"Model '{model_id}' not found"
                raise ValueError(msg)

        provider = self._providers.get(model.provider_id)
        if provider is None:
            msg = f"Provider '{model.provider_id}' not found for model '{model_id}'"
            raise ValueError(msg)

        return model, provider

    def get_fallback_chain(self, model_id: str) -> list[str]:
        return self._fallback_map.get(model_id, [])

    def get_fallback_timeout(self, model_id: str) -> float | None:
        return self._fallback_timeouts.get(model_id)

    def list_models(self) -> list[ModelConfig]:
        return list(self._models.values())