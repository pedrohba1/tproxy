# Quickstart Validation Guide: LLM Pool

**Feature**: 002-llm-pool
**Date**: 2026-08-22

## Prerequisites

- Python 3.12+ installed
- A local LLM server running (e.g., Ollama with a ~27B model, or vLLM)
- The tproxy project installed (`pip install -e .` from project root)
- curl or httpie for manual testing

## Setup

### 1. Create a Pool Configuration

Create `tproxy-pool.yaml`:

```yaml
server:
  host: "0.0.0.0"
  port: 8000

pool:
  enabled: true
  heartbeat_interval: 30
  heartbeat_timeout: 90
  default_tolerance: 0.2
  default_routing_strategy: least_loaded
  max_retries: 3
  tiers:
    - name: "~7b"
      parameter_count: 7000000000
      tolerance: 0.2
    - name: "~27b"
      parameter_count: 27000000000
      tolerance: 0.2
    - name: "~70b"
      parameter_count: 70000000000
      tolerance: 0.2
  seed_providers:
    - name: "local-qwen27"
      endpoint_url: "http://localhost:11434"
      model_name: "qwen2.5:27b"
      parameter_count: 27000000000
      provider_type: "ollama"
      capabilities: ["chat", "streaming"]
```

### 2. Start the Proxy

```bash
tproxy serve --config tproxy-pool.yaml
```

Verify startup logs show "Pool enabled" and seed provider validation.

### 3. Start a Local LLM Server (if not already running)

```bash
# Example with Ollama
ollama serve
ollama pull qwen2.5:27b
```

---

## Validation Scenarios

### V1: Pool Discovery — List Available Tiers

```bash
curl http://localhost:8000/v1/pool/tiers
```

**Expected**: 200 OK with JSON listing the `~27b` tier with at least 1 available provider (the seed).

### V2: Register a Dynamic Provider

```bash
curl -X POST http://localhost:8000/v1/pool/register \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my-second-provider",
    "endpoint_url": "http://localhost:8001",
    "model_name": "Qwen2.5-27B",
    "parameter_count": 27000000000,
    "provider_type": "openai_compatible",
    "capabilities": ["chat", "streaming"]
  }'
```

**Expected**: 201 Created with `provider_id`, `session_id`, `status: "active"`, `tier_name: "~27b"`, and `heartbeat_interval: 30`.

### V3: Chat Completion via Pool (Parameter Count)

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "~27b",
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 50
  }'
```

**Expected**: 200 OK with standard OpenAI chat completion response, including `pool_info` field showing the tier and provider selected.

### V4: Streaming Chat Completion via Pool

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "~27b",
    "messages": [{"role": "user", "content": "Tell me a story"}],
    "stream": true,
    "max_tokens": 100
  }'
```

**Expected**: 200 OK with SSE stream. Each chunk is a standard OpenAI streaming chunk. Final chunk includes `pool_info`.

### V5: Provider Heartbeat

```bash
curl -X POST http://localhost:8000/v1/pool/heartbeat \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": "<provider_id_from_v2>",
    "session_id": "<session_id_from_v2>"
  }'
```

**Expected**: 200 OK with `status: "active"` and `next_heartbeat_before` timestamp.

### V6: List Providers

```bash
curl http://localhost:8000/v1/pool/providers
```

**Expected**: 200 OK with JSON listing both the seed provider and the dynamically registered provider.

### V7: Chat Completion with Exact Model Name (Fallback)

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen2.5:27b",
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 50
  }'
```

**Expected**: If `qwen2.5:27b` is an exact model name in the pool, it routes to that specific provider. If not found in pool, falls back to existing gateway routing.

### V8: No Providers Available for Tier

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "~70b",
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 50
  }'
```

**Expected**: 503 error with message "No available providers for tier '~70b'" and `code: "no_providers_available"`.

### V9: Provider Deregistration

```bash
curl -X DELETE http://localhost:8000/v1/pool/deregister \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": "<provider_id_from_v2>",
    "session_id": "<session_id_from_v2>"
  }'
```

**Expected**: 200 OK with `status: "draining"` and `in_flight_requests` count.

### V10: Heartbeat Timeout (Automatic Removal)

1. Register a provider (see V2)
2. Do NOT send heartbeats for 90+ seconds
3. Check providers list

```bash
# After waiting 90+ seconds
curl http://localhost:8000/v1/pool/providers
```

**Expected**: The provider that stopped sending heartbeats is no longer listed (or shows `status: "offline"`).

---

## Automated Tests

```bash
# Run all tests
pytest

# Run only pool-related tests
pytest tests/unit/test_pool_manager.py tests/unit/test_tier_router.py tests/unit/test_heartbeat.py
pytest tests/integration/test_pool_api.py tests/integration/test_pool_routing.py
pytest tests/contract/test_pool_contract.py
```

## Validation Checklist

- [ ] V1: Discovery endpoint returns correct tiers
- [ ] V2: Dynamic provider registration succeeds
- [ ] V3: Chat completion routes by parameter count
- [ ] V4: Streaming works through pool routing
- [ ] V5: Heartbeat renews provider session
- [ ] V6: Provider list shows seed and dynamic providers
- [ ] V7: Exact model name routing works alongside pool routing
- [ ] V8: Appropriate error when no providers available
- [ ] V9: Explicit deregistration works with graceful draining
- [ ] V10: Heartbeat timeout removes expired providers