# Implementation Plan: LLM Gateway (Simplified LiteLLM Clone)

**Branch**: `001-litellm-gateway` | **Date**: 2026-08-22 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-litellm-gateway/spec.md`

## Summary

Build a simplified LiteLLM clone — a Python-based AI Gateway that provides a unified OpenAI-compatible interface to multiple LLM providers (OpenAI, Anthropic, Google Gemini). The gateway routes requests by model name prefix, normalizes responses, tracks costs, supports fallback chains, and exposes a proxy server mode with virtual API key authentication. Technical approach: FastAPI-based async proxy with SQLite for local logging, provider adapters for each LLM service, and streaming via SSE.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI, Uvicorn, httpx (async HTTP client), Pydantic v2, PyYAML, SQLAlchemy (async, SQLite backend)

**Storage**: SQLite (local, for request logs and usage data — per spec v1 scope)

**Testing**: pytest, pytest-asyncio, httpx (test client), pytest-cov

**Target Platform**: Linux server (Docker + pip package)

**Project Type**: web-service (AI Gateway proxy)

**Performance Goals**: <50ms gateway overhead per request (SC-002), 1000 concurrent requests (SC-006), streaming token delivery <100ms (SC-008)

**Constraints**: <50ms p95 latency overhead, cost tracking within 5% accuracy (SC-004), 100% auth rejection for invalid keys (SC-007)

**Scale/Scope**: Team-level deployment (~10-50 concurrent users initially), 3 providers + custom endpoints, v1 scope (no external DB, no CLI-only mode)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constitution is in template state (all placeholder values). No enforceable principles to gate against. **Recommendation**: Populate constitution before `/speckit.implement`. Marking gate as PASSED with caveat that principles should be defined to constrain implementation quality.

**Gate Status**: PASSED (conditional — constitution requires population before implementation)

## Project Structure

### Documentation (this feature)

```text
specs/001-litellm-gateway/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── tproxy/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entrypoint, proxy server startup
│   ├── config.py                # YAML/JSON/env config loading
│   ├── auth.py                  # Virtual API key authentication
│   ├── models/
│   │   ├── __init__.py
│   │   ├── request.py           # OpenAI-compatible request schemas
│   │   ├── response.py          # OpenAI-compatible response schemas
│   │   ├── usage.py             # Token/cost tracking models
│   │   └── config.py            # Provider/key/fallback config schemas
│   ├── providers/
│   │   ├── __init__.py
│   │   ├── base.py              # Abstract provider interface
│   │   ├── openai.py            # OpenAI provider adapter
│   │   ├── anthropic.py         # Anthropic provider adapter
│   │   ├── gemini.py            # Google Gemini provider adapter
│   │   └── custom.py            # OpenAI-compatible custom endpoints
│   ├── routing/
│   │   ├── __init__.py
│   │   ├── router.py            # Model prefix → provider routing
│   │   └── fallback.py          # Fallback chain logic
│   ├── api/
│   │   ├── __init__.py
│   │   ├── chat.py              # /v1/chat/completions endpoint
│   │   ├── embeddings.py        # /v1/embeddings endpoint
│   │   └── usage.py             # Usage/spend query endpoint
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py            # SQLAlchemy ORM models
│   │   └── session.py           # Async SQLite session management
│   └── logging.py               # Request logging middleware
├── pyproject.toml
├── Dockerfile
└── docker-compose.yml

tests/
├── conftest.py
├── unit/
│   ├── test_routing.py
│   ├── test_fallback.py
│   ├── test_auth.py
│   └── test_config.py
├── integration/
│   ├── test_chat_endpoint.py
│   ├── test_embeddings_endpoint.py
│   ├── test_usage_endpoint.py
│   └── test_streaming.py
└── contract/
    ├── test_openai_schema.py
    ├── test_anthropic_adapter.py
    └── test_gemini_adapter.py
```

**Structure Decision**: Single-project Python package layout. The gateway is a web service with no frontend, so a flat `src/tproxy/` package under a single `pyproject.toml` is appropriate. Tests mirror the source structure with unit/integration/contract separation.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| N/A | Constitution is in template state | N/A |
