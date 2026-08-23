# Data Model: LLM Gateway (Simplified LiteLLM Clone)

**Feature**: 001-litellm-gateway | **Date**: 2026-08-22

## Entities

### Provider

Represents an LLM provider (OpenAI, Anthropic, Gemini, or custom OpenAI-compatible).

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | str | yes | Unique identifier (e.g., `"openai"`, `"anthropic"`, `"gemini"`, `"custom-ollama"`) |
| name | str | yes | Display name (e.g., `"OpenAI"`, `"Anthropic"`) |
| base_url | str | yes | API base URL for this provider |
| api_key | str | yes | Provider API key (from config/env) |
| timeout_seconds | float | no | Per-provider request timeout (default: 30.0) |
| custom_headers | dict[str, str] | no | Additional headers to send with each request |
| type | str | yes | Provider type: `"openai"`, `"anthropic"`, `"gemini"`, `"openai_compatible"` |

**Validation rules**:
- `id` must be unique across all providers
- `base_url` must be a valid HTTP(S) URL
- `api_key` must not be empty
- `timeout_seconds` must be > 0 if provided

### Model

Represents a specific LLM model and its provider mapping.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | str | yes | Full model identifier with prefix (e.g., `"openai/gpt-4o"`, `"anthropic/claude-sonnet-4-20250514"`) |
| provider_id | str | yes | Reference to Provider.id |
| provider_model | str | yes | Model name sent to the provider (e.g., `"gpt-4o"`, `"claude-sonnet-4-20250514"`) |
| capabilities | list[str] | yes | What the model supports: `["chat"]`, `["chat", "streaming"]`, `["embeddings"]` |
| input_price_per_1m | float | no | Input price per 1M tokens (USD) |
| output_price_per_1m | float | no | Output price per 1M tokens (USD) |
| max_tokens | int | no | Maximum output tokens supported |

**Validation rules**:
- `id` must follow `{provider_id}/{model_name}` format
- `provider_id` must reference an existing Provider
- `capabilities` must contain at least one of: `"chat"`, `"embeddings"`

### VirtualKey

A proxy-level authentication key that maps to a team member or project.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| key | str | yes | The virtual API key (e.g., `"sk-virtual-abc123"`) |
| name | str | yes | Human-readable identifier (e.g., `"alice"`, `"project-alpha"`) |
| enabled | bool | no | Whether the key is active (default: true) |
| allowed_models | list[str] | no | Optional model allowlist; empty means all models allowed |
| metadata | dict[str, str] | no | Arbitrary metadata for attribution (team, project, etc.) |

**Validation rules**:
- `key` must be unique and non-empty
- Keys should use a distinct prefix (e.g., `sk-virtual-`) to distinguish from provider keys

### FallbackChain

An ordered list of models to try sequentially if the primary model fails.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| primary_model | str | yes | The primary Model.id |
| fallbacks | list[str] | yes | Ordered list of Model.id to try on failure |
| timeout_override | float | no | Per-chain timeout override (seconds) |

**Validation rules**:
- `primary_model` must reference an existing Model
- Each entry in `fallbacks` must reference an existing Model
- No duplicate model entries in a chain

### RequestLog

A record of each API call for usage tracking and cost attribution.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | str | yes | Unique request ID (UUID) |
| virtual_key | str | no | The virtual key used (if authenticated) |
| model | str | yes | The model requested (e.g., `"openai/gpt-4o"`) |
| provider_id | str | yes | The provider that handled the request |
| prompt_tokens | int | no | Token count for the prompt |
| completion_tokens | int | no | Token count for the completion |
| total_tokens | int | no | Total tokens used |
| cost_usd | float | no | Estimated cost in USD |
| latency_ms | float | no | Response latency in milliseconds |
| status | str | yes | `"success"` or `"error"` |
| error_type | str | no | Error category if status is error |
| fallback_used | bool | no | Whether a fallback model was used |
| original_model | str | no | If fallback used, the originally requested model |
| created_at | datetime | yes | Timestamp of the request |

**Validation rules**:
- `status` must be `"success"` or `"error"`
- If `status` is `"success"`, `prompt_tokens`, `completion_tokens`, and `total_tokens` should be populated
- `cost_usd` is computed from token counts and model pricing

### Configuration

The top-level config structure loaded from YAML/JSON file and environment variables.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| server | ServerConfig | yes | Server settings (host, port) |
| providers | list[Provider] | yes | LLM provider configurations |
| models | list[Model] | yes | Model definitions with pricing |
| virtual_keys | list[VirtualKey] | yes | Virtual API key definitions |
| fallbacks | list[FallbackChain] | no | Fallback chain configurations |
| default_provider | str | no | Default provider for models without prefix |

**Validation rules**:
- At least one provider must be configured
- Model IDs must be unique
- Referential integrity: models reference providers, fallbacks reference models

## Relationships

```
Configuration ──┬── 1:N ──→ Provider
                ├── 1:N ──→ Model (Model.provider_id → Provider.id)
                ├── 1:N ──→ VirtualKey
                ├── 1:N ──→ FallbackChain
                              └── FallbackChain.primary_model → Model.id
                              └── FallbackChain.fallbacks[] → Model.id

RequestLog ──→ Provider.id (which provider handled it)
RequestLog ──→ Model.id (which model was used)
RequestLog ──→ VirtualKey.key (who made the request)
```

## State Transitions

### Request Processing Flow

```
[Incoming Request]
      │
      ▼
[Authenticate] ──→ Invalid Key → 401 Unauthorized
      │
      ▼ Valid Key
[Resolve Model] ──→ Unknown Model → 404 Model Not Found
      │
      ▼ Known Model
[Select Provider] ──→ Provider Unavailable → Try Fallback
      │
      ▼ Provider Available
[Send to Provider] ──→ Timeout/Error → Try Fallback
      │
      ▼ Success
[Normalize Response]
      │
      ▼
[Log Request] → SQLite
      │
      ▼
[Return OpenAI-compatible Response]
```

### Virtual Key State

```
[Active] ──→ Disabled (config change) ──→ [Inactive]
[Inactive] ──→ Re-enabled (config change) ──→ [Active]
```

No database-driven state transitions for v1 — keys are config-file driven.

## SQLite Schema

```sql
CREATE TABLE request_logs (
    id TEXT PRIMARY KEY,
    virtual_key TEXT,
    model TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    cost_usd REAL,
    latency_ms REAL,
    status TEXT NOT NULL CHECK (status IN ('success', 'error')),
    error_type TEXT,
    fallback_used BOOLEAN DEFAULT FALSE,
    original_model TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_request_logs_virtual_key ON request_logs(virtual_key);
CREATE INDEX idx_request_logs_model ON request_logs(model);
CREATE INDEX idx_request_logs_created_at ON request_logs(created_at);
CREATE INDEX idx_request_logs_provider_id ON request_logs(provider_id);
```