from __future__ import annotations

from pydantic import BaseModel


class UsageInfo(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class MessageResponse(BaseModel):
    role: str
    content: str | None = None


class ChoiceResponse(BaseModel):
    index: int
    message: MessageResponse
    finish_reason: str | None


class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[ChoiceResponse]
    usage: UsageInfo | None = None


class DeltaMessage(BaseModel):
    role: str | None = None
    content: str | None = None


class StreamChoiceResponse(BaseModel):
    index: int
    delta: DeltaMessage
    finish_reason: str | None = None


class ChatCompletionChunk(BaseModel):
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[StreamChoiceResponse]


class EmbeddingData(BaseModel):
    object: str = "embedding"
    index: int
    embedding: list[float]


class EmbeddingUsage(BaseModel):
    prompt_tokens: int
    total_tokens: int


class EmbeddingResponse(BaseModel):
    object: str = "list"
    data: list[EmbeddingData]
    model: str
    usage: EmbeddingUsage


class ErrorResponseDetail(BaseModel):
    message: str
    type: str
    code: str


class ErrorResponse(BaseModel):
    error: ErrorResponseDetail


class ModelInfo(BaseModel):
    id: str
    object: str = "model"
    created: int
    owned_by: str
    capabilities: list[str]


class ModelListResponse(BaseModel):
    object: str = "list"
    data: list[ModelInfo]


class UsageByModel(BaseModel):
    requests: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float


class UsageResponse(BaseModel):
    total_requests: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost_usd: float
    by_model: dict[str, UsageByModel]
    time_range: dict[str, str] | None = None


class HealthProviderStatus(BaseModel):
    status: str


class HealthResponse(BaseModel):
    status: str
    providers: dict[str, str]