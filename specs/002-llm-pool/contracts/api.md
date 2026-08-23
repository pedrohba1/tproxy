# API Contract: LLM Pool Endpoints

**Feature**: 002-llm-pool
**Date**: 2026-08-22

## Overview

The LLM Pool adds endpoints for provider registration, heartbeat, deregistration, and discovery, while extending the existing chat completions and embeddings endpoints to support parameter-count-based model selection (e.g., `~27b`).

All existing gateway endpoints remain unchanged. Pool endpoints are under `/v1/pool/`. Pool routing is triggered when the `model` field in chat/embeddings requests starts with `~`.

---

## Pool Management Endpoints

### POST /v1/pool/register

Register a provider endpoint with the pool. The proxy validates the endpoint by probing its `/v1/models` endpoint before adding it to the active pool.

**Authentication**: No authentication required for v1 (open pool).

**Request**:

```json
{
  "name": "my-qwen-server",
  "endpoint_url": "http://192.168.1.50:8000",
  "model_name": "Qwen2.5-27B",
  "parameter_count": 27000000000,
  "provider_type": "openai_compatible",
  "capabilities": ["chat", "streaming"],
  "metadata": {
    "gpu": "RTX 4090",
    "location": "us-east"
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| name | string | yes | Human-readable provider name |
| endpoint_url | string | yes | Base URL of the OpenAI-compatible API |
| model_name | string | no | Model name; auto-detected from endpoint if not provided |
| parameter_count | integer | no | Approximate parameter count; auto-detected or inferred if not provided |
| provider_type | string | no | Endpoint type: `openai_compatible` (default), `ollama`, `vllm` |
| capabilities | string[] | no | Supported capabilities; auto-detected if not provided |
| metadata | map | no | Arbitrary key-value metadata |

**Response (201 Created)**:

```json
{
  "provider_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "name": "my-qwen-server",
  "endpoint_url": "http://192.168.1.50:8000",
  "model_name": "Qwen2.5-27B",
  "parameter_count": 27000000000,
  "tier_name": "~27b",
  "capabilities": ["chat", "streaming"],
  "status": "active",
  "heartbeat_interval": 30,
  "heartbeat_timeout": 90
}
```

**Error Responses**:

| Status | Type | Description |
|--------|------|-------------|
| 400 | invalid_request_error | Missing required fields or invalid URL format |
| 502 | api_error | Endpoint validation failed (unreachable or incompatible) |
| 409 | invalid_request_error | Provider with this endpoint_url already registered |

---

### POST /v1/pool/heartbeat

Renew a provider's session. Must be called within the heartbeat timeout period to remain in the active pool.

**Authentication**: No authentication required for v1.

**Request**:

```json
{
  "provider_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "660e8400-e29b-41d4-a716-446655440001"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| provider_id | string (UUID) | yes | Provider identifier from registration |
| session_id | string (UUID) | yes | Session identifier from registration |

**Response (200 OK)**:

```json
{
  "provider_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "active",
  "next_heartbeat_before": "2026-08-22T10:01:30Z",
  "active_requests": 2
}
```

**Error Responses**:

| Status | Type | Description |
|--------|------|-------------|
| 404 | not_found_error | Provider or session not found (may have expired) |

---

### DELETE /v1/pool/deregister

Explicitly remove a provider from the pool. In-flight requests will be drained before removal.

**Authentication**: No authentication required for v1.

**Request body**:

```json
{
  "provider_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "drain_timeout": 30
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| provider_id | string (UUID) | yes | Provider identifier |
| session_id | string (UUID) | yes | Session identifier |
| drain_timeout | integer | no | Seconds to wait for in-flight requests to complete (default: 30) |

**Response (200 OK)**:

```json
{
  "provider_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "draining",
  "drain_timeout": 30,
  "in_flight_requests": 1
}
```

**Error Responses**:

| Status | Type | Description |
|--------|------|-------------|
| 404 | not_found_error | Provider or session not found |
| 409 | invalid_request_error | Provider already in draining/offline state |

---

### GET /v1/pool/tiers

List available parameter tiers and the number of active providers per tier.

**Authentication**: No authentication required for v1.

**Query Parameters**:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| include_offline | boolean | no | Include tiers with zero available providers (default: false) |

**Response (200 OK)**:

```json
{
  "tiers": [
    {
      "name": "~7b",
      "parameter_count": 7000000000,
      "tolerance": 0.2,
      "min_parameters": 5600000000,
      "max_parameters": 8400000000,
      "available_providers": 2,
      "status": "available"
    },
    {
      "name": "~27b",
      "parameter_count": 27000000000,
      "tolerance": 0.2,
      "min_parameters": 21600000000,
      "max_parameters": 32400000000,
      "available_providers": 3,
      "status": "available"
    },
    {
      "name": "~70b",
      "parameter_count": 70000000000,
      "tolerance": 0.2,
      "min_parameters": 56000000000,
      "max_parameters": 84000000000,
      "available_providers": 0,
      "status": "unavailable"
    }
  ]
}
```

---

### GET /v1/pool/providers

List active providers in the pool. Intended for monitoring/debugging, not for consumer routing.

**Authentication**: No authentication required for v1.

**Query Parameters**:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| tier | string | no | Filter by tier name (e.g., `~27b`) |
| status | string | no | Filter by status: `active`, `unhealthy`, `draining` |

**Response (200 OK)**:

```json
{
  "providers": [
    {
      "provider_id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "my-qwen-server",
      "endpoint_url": "http://192.168.1.50:8000",
      "model_name": "Qwen2.5-27B",
      "parameter_count": 27000000000,
      "tier_name": "~27b",
      "capabilities": ["chat", "streaming"],
      "status": "active",
      "active_requests": 2,
      "total_requests": 150,
      "registered_at": "2026-08-22T09:30:00Z",
      "last_heartbeat_at": "2026-08-22T10:01:00Z",
      "is_seed": false,
      "metadata": {
        "gpu": "RTX 4090",
        "location": "us-east"
      }
    }
  ]
}
```

---

## Extended Chat Completions Endpoint

### POST /v1/chat/completions (Pool Mode)

When the `model` field starts with `~`, the proxy routes the request through the pool instead of the standard routing.

**Request** (unchanged from existing, showing pool-specific model field):

```json
{
  "model": "~27b",
  "messages": [
    {"role": "user", "content": "Hello!"}
  ],
  "stream": true
}
```

The proxy:
1. Parses `~27b` as a parameter tier request
2. Finds all active providers in the `~27b` tier
3. Selects a provider using the configured routing strategy (default: least-loaded)
4. Forwards the request to the selected provider
5. Normalizes the response to OpenAI format
6. If the selected provider fails, retries with the next provider in the tier (up to max_retries)

**Response**: Standard OpenAI chat completion response with additional pool metadata:

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "created": 1724321400,
  "model": "Qwen2.5-27B",
  "choices": [...],
  "usage": {...},
  "pool_info": {
    "requested_tier": "~27b",
    "routed_provider": "my-qwen-server",
    "routing_strategy": "least_loaded"
  }
}
```

The `pool_info` field is added to responses when pool routing is used. It can be disabled via configuration.

**Streaming**: Works identically to existing streaming, with `pool_info` included in the final SSE event only.

**Error when no providers available**:

```json
{
  "error": {
    "message": "No available providers for tier '~27b'",
    "type": "api_error",
    "param": "model",
    "code": "no_providers_available"
  }
}
```

---

## Error Format

All pool errors follow the OpenAI error format (consistent with existing gateway):

```json
{
  "error": {
    "message": "Human-readable error message",
    "type": "error_type",
    "param": "affected_parameter",
    "code": "error_code"
  }
}
```

**Pool-specific error types**:

| Type | Code | HTTP Status | Description |
|------|------|-------------|-------------|
| invalid_request_error | invalid_tier | 400 | Malformed tier specification |
| not_found_error | provider_not_found | 404 | Provider/session ID not found |
| not_found_error | session_expired | 404 | Session has expired (re-register) |
| invalid_request_error | provider_already_registered | 409 | Endpoint URL already registered |
| api_error | endpoint_validation_failed | 502 | Provider endpoint unreachable or incompatible |
| api_error | no_providers_available | 503 | No active providers for requested tier |
| rate_limit_error | pool_at_capacity | 429 | All providers in tier at capacity (future) |