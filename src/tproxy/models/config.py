from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000


class ProviderConfig(BaseModel):
    id: str
    type: str
    name: str
    base_url: str
    api_key: str
    timeout_seconds: float = 30.0
    custom_headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {"openai", "anthropic", "gemini", "openai_compatible"}
        if v not in allowed:
            msg = f"Provider type must be one of {allowed}, got '{v}'"
            raise ValueError(msg)
        return v

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            msg = f"base_url must start with http:// or https://, got '{v}'"
            raise ValueError(msg)
        return v

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        if not v:
            msg = "api_key must not be empty"
            raise ValueError(msg)
        return v


class ModelConfig(BaseModel):
    id: str
    provider_id: str
    provider_model: str
    capabilities: list[str]
    input_price_per_1m: float | None = None
    output_price_per_1m: float | None = None
    max_tokens: int | None = None

    @field_validator("capabilities")
    @classmethod
    def validate_capabilities(cls, v: list[str]) -> list[str]:
        allowed = {"chat", "streaming", "embeddings"}
        for cap in v:
            if cap not in allowed:
                msg = f"Capability must be one of {allowed}, got '{cap}'"
                raise ValueError(msg)
        if not v:
            msg = "Capabilities must contain at least one entry"
            raise ValueError(msg)
        return v


class VirtualKeyConfig(BaseModel):
    key: str
    name: str
    enabled: bool = True
    allowed_models: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        if not v:
            msg = "Virtual key must not be empty"
            raise ValueError(msg)
        return v


class FallbackChainConfig(BaseModel):
    primary_model: str
    fallbacks: list[str] = Field(default_factory=list)
    timeout_override: float | None = None


class GatewayConfig(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    providers: list[ProviderConfig]
    models: list[ModelConfig]
    virtual_keys: list[VirtualKeyConfig]
    fallbacks: list[FallbackChainConfig] = Field(default_factory=list)
    default_provider: str | None = None

    @field_validator("providers")
    @classmethod
    def validate_providers_unique(cls, v: list[ProviderConfig]) -> list[ProviderConfig]:
        ids = [p.id for p in v]
        if len(ids) != len(set(ids)):
            msg = "Provider IDs must be unique"
            raise ValueError(msg)
        return v

    @field_validator("models")
    @classmethod
    def validate_models_unique(cls, v: list[ModelConfig]) -> list[ModelConfig]:
        ids = [m.id for m in v]
        if len(ids) != len(set(ids)):
            msg = "Model IDs must be unique"
            raise ValueError(msg)
        return v