# API Contract: LLM Gateway

**Feature**: 001-litellm-gateway | **Date**: 2026-08-22

## Base URL

```
http://{host}:{port}
```

Default: `http://localhost:8000`

## Authentication

All requests require a virtual API key via the `Authorization` header:

```
Authorization: Bearer sk-virtual-{key}
```

Invalid or missing keys return `401 Unauthorized`.

---

## Endpoints

### POST /v1/chat/completions

Create a chat completion. Primary endpoint for LLM calls.

**Request**:

```json
{
  "model": "openai/gpt-4o",
  "messages": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello!"}
  ],
  "temperature": 0.7,
  "max_tokens": 1024,
  "stream": false
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| model | string | yes | Model ID with provider prefix (e.g., `"openai/gpt-4o"`, `"anthropic/claude-sonnet-4-20250514"`) |
| messages | array | yes | Array of message objects with `role` and `content` |
| temperature | number | no | Sampling temperature (0-2). Default: provider default |
| max_tokens | integer | no | Maximum tokens to generate |
| stream | boolean | no | Enable SSE streaming. Default: false |
| top_p | number | no | Nucleus sampling parameter |
| stop | string/array | no | Stop sequences |

**Response (non-streaming)**:

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "created": 1700000000,
  "model": "openai/gpt-4o",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "Hello! How can I help you?"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 15,
    "completion_tokens": 8,
    "total_tokens": 23
  }
}
```

**Response (streaming)** — SSE format:

```
data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"openai/gpt-4o","choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}]}

data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"openai/gpt-4o","choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}

data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"openai/gpt-4o","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]
```

**Error Responses**:

| Status | Condition | Body |
|--------|-----------|------|
| 401 | Missing or invalid virtual key | `{"error": {"message": "Invalid API key", "type": "authentication_error", "code": "invalid_key"}}` |
| 404 | Model not found | `{"error": {"message": "Model 'unknown/model' not found", "type": "invalid_request_error", "code": "model_not_found"}}` |
| 429 | Rate limit exceeded (concurrent capacity) | `{"error": {"message": "Rate limit exceeded", "type": "rate_limit_error", "code": "rate_limit_exceeded"}}` |
| 502 | Provider error (no fallback available) | `{"error": {"message": "Provider 'openai' returned an error", "type": "api_error", "code": "provider_error"}}` |
| 504 | Provider timeout (no fallback available) | `{"error": {"message": "Provider 'openai' timed out", "type": "api_error", "code": "provider_timeout"}}` |

---

### POST /v1/embeddings

Create embeddings for text input.

**Request**:

```json
{
  "model": "openai/text-embedding-3-small",
  "input": "Hello, world!"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| model | string | yes | Model ID with provider prefix |
| input | string/array | yes | Text or array of texts to embed |
| encoding_format | string | no | `"float"` (default) or `"base64"` |

**Response**:

```json
{
  "object": "list",
  "data": [
    {
      "object": "embedding",
      "index": 0,
      "embedding": [0.0023, -0.0104, ...]
    }
  ],
  "model": "openai/text-embedding-3-small",
  "usage": {
    "prompt_tokens": 2,
    "total_tokens": 2
  }
}
```

**Error Responses**: Same pattern as chat completions. Additionally:
| Status | Condition | Body |
|--------|-----------|------|
| 400 | Model does not support embeddings | `{"error": {"message": "Model 'anthropic/claude-sonnet-4-20250514' does not support embeddings", "type": "invalid_request_error", "code": "unsupported_operation"}}` |

---

### GET /v1/usage

Query usage and cost data. Requires authentication.

**Request**:

```
GET /v1/usage?virtual_key=sk-virtual-abc123&model=openai/gpt-4o&start_time=2026-08-01T00:00:00Z&end_time=2026-08-22T23:59:59Z
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| virtual_key | string | no | Filter by virtual key |
| model | string | no | Filter by model |
| start_time | ISO 8601 | no | Start of time range |
| end_time | ISO 8601 | no | End of time range |

**Response**:

```json
{
  "total_requests": 142,
  "total_prompt_tokens": 15230,
  "total_completion_tokens": 8940,
  "total_tokens": 24170,
  "total_cost_usd": 0.3421,
  "by_model": {
    "openai/gpt-4o": {
      "requests": 98,
      "prompt_tokens": 12000,
      "completion_tokens": 6200,
      "total_tokens": 18200,
      "cost_usd": 0.2841
    },
    "anthropic/claude-sonnet-4-20250514": {
      "requests": 44,
      "prompt_tokens": 3230,
      "completion_tokens": 2740,
      "total_tokens": 5970,
      "cost_usd": 0.0580
    }
  },
  "time_range": {
    "start": "2026-08-01T00:00:00Z",
    "end": "2026-08-22T23:59:59Z"
  }
}
```

---

### GET /v1/models

List available models.

**Request**: No parameters. Requires authentication.

**Response**:

```json
{
  "object": "list",
  "data": [
    {
      "id": "openai/gpt-4o",
      "object": "model",
      "created": 1700000000,
      "owned_by": "openai",
      "capabilities": ["chat", "streaming"]
    },
    {
      "id": "anthropic/claude-sonnet-4-20250514",
      "object": "model",
      "created": 1700000000,
      "owned_by": "anthropic",
      "capabilities": ["chat", "streaming"]
    }
  ]
}
```

---

### GET /health

Health check endpoint (no authentication required).

**Response**:

```json
{
  "status": "healthy",
  "providers": {
    "openai": "available",
    "anthropic": "available",
    "gemini": "unavailable"
  }
}
```

---

## Error Schema

All errors follow the OpenAI error format:

```json
{
  "error": {
    "message": "Human-readable error description",
    "type": "error_type",
    "code": "error_code"
  }
}
```

**Error types**: `authentication_error`, `invalid_request_error`, `rate_limit_error`, `api_error`

**Error codes**: `invalid_key`, `model_not_found`, `unsupported_operation`, `rate_limit_exceeded`, `provider_error`, `provider_timeout`, `config_error`

---

## Rate Limiting

The gateway applies rate limiting based on concurrent request capacity. When capacity is exceeded:

- Returns `429 Too Many Requests`
- Includes `Retry-After` header with seconds to wait

---

## Streaming Protocol

When `stream: true` is set in a chat completion request:

1. Response Content-Type: `text/event-stream`
2. Each chunk is a `data:` line with a JSON object following OpenAI's chunk schema
3. The final message is `data: [DONE]`
4. On provider timeout mid-stream, the gateway sends a final error chunk and closes the stream gracefully