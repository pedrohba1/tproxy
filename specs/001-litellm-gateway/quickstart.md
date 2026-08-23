# Quickstart Validation Guide: LLM Gateway

**Feature**: 001-litellm-gateway | **Date**: 2026-08-22

## Prerequisites

- Python 3.12+
- pip or uv package manager
- At least one LLM provider API key (OpenAI, Anthropic, or Gemini)
- curl or httpie for manual testing

## Setup

```bash
# Clone and install
git checkout feature/001-litellm-gateway
cd tproxy
pip install -e ".[dev]"

# Create config file
cp config.example.yaml tproxy.yaml

# Edit config: add at least one provider API key
# Set environment variables for API keys
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."

# Start the gateway
tproxy serve --config tproxy.yaml
```

## Validation Scenarios

### V1: Health Check

```bash
curl http://localhost:8000/health
```

**Expected**: `{"status": "healthy", "providers": {"openai": "available", ...}}`

---

### V2: Chat Completion — OpenAI Provider

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "openai/gpt-4o",
    "messages": [{"role": "user", "content": "Say hello in one word"}],
    "max_tokens": 10
  }'
```

**Expected**: OpenAI-format response with `choices[0].message.content`, `usage` containing token counts, and `model` field set to `"openai/gpt-4o"`.

---

### V3: Chat Completion — Anthropic Provider

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "anthropic/claude-sonnet-4-20250514",
    "messages": [{"role": "user", "content": "Say hello in one word"}],
    "max_tokens": 10
  }'
```

**Expected**: OpenAI-format response (normalized from Anthropic format) with consistent schema.

---

### V4: Streaming Chat Completion

```bash
curl -N http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "openai/gpt-4o",
    "messages": [{"role": "user", "content": "Count from 1 to 5"}],
    "stream": true,
    "max_tokens": 50
  }'
```

**Expected**: SSE stream with `data:` lines, each containing a `chat.completion.chunk` object, ending with `data: [DONE]`.

---

### V5: Authentication — Invalid Key

```bash
curl -s http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer invalid-key" \
  -H "Content-Type: application/json" \
  -d '{"model": "openai/gpt-4o", "messages": [{"role": "user", "content": "test"}]}'
```

**Expected**: HTTP 401 with error body `{"error": {"message": "...", "type": "authentication_error", "code": "invalid_key"}}`.

---

### V6: Unsupported Model

```bash
curl -s http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{"model": "unknown/model", "messages": [{"role": "user", "content": "test"}]}'
```

**Expected**: HTTP 404 with `model_not_found` error code.

---

### V7: Embeddings Endpoint

```bash
curl http://localhost:8000/v1/embeddings \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{"model": "openai/text-embedding-3-small", "input": "Hello, world!"}'
```

**Expected**: OpenAI-format embedding response with `data[0].embedding` array.

---

### V8: Usage Query

```bash
# After making at least one request above
curl -s "http://localhost:8000/v1/usage?virtual_key=sk-virtual-alice" \
  -H "Authorization: Bearer sk-virtual-alice"
```

**Expected**: JSON with `total_requests`, `total_tokens`, `total_cost_usd`, and `by_model` breakdown.

---

### V9: Fallback (Manual Test)

1. Configure a fallback chain in `tproxy.yaml` (e.g., `openai/gpt-4o` → `anthropic/claude-sonnet-4-20250514`)
2. Make the primary provider unavailable (e.g., set invalid API key temporarily)
3. Send a request targeting the primary model

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-virtual-alice" \
  -H "Content-Type: application/json" \
  -d '{"model": "openai/gpt-4o", "messages": [{"role": "user", "content": "test"}]}'
```

**Expected**: Successful response from fallback provider. Response includes `model` field showing which provider actually handled it.

---

### V10: List Models

```bash
curl -s http://localhost:8000/v1/models \
  -H "Authorization: Bearer sk-virtual-alice"
```

**Expected**: List of all configured models with IDs, capabilities, and provider info.

---

## Automated Test Suite

```bash
# Run all tests
pytest

# Run only unit tests
pytest tests/unit/

# Run integration tests (requires running gateway)
pytest tests/integration/

# Run contract tests (verifies OpenAI schema compliance)
pytest tests/contract/
```