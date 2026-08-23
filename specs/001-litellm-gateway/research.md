# Research: LLM Gateway (Simplified LiteLLM Clone)

**Feature**: 001-litellm-gateway | **Date**: 2026-08-22

## R1: Python Async Framework Choice

**Decision**: FastAPI + Uvicorn

**Rationale**: FastAPI provides native async/await support, automatic OpenAPI schema generation, Pydantic integration for request/response validation, and SSE support via `StreamingResponse`. The spec requires OpenAI-compatible HTTP endpoints and streaming, which FastAPI handles natively. Uvicorn is the standard ASGI server for production deployment.

**Alternatives considered**:
- **Flask + gevent**: Simpler but lacks native async; gevent adds complexity for streaming
- **aiohttp**: Lower-level, requires more boilerplate for request validation and API documentation
- **Starlette (bare)**: FastAPI is built on Starlette and adds Pydantic validation + OpenAPI docs which are needed

## R2: HTTP Client for Provider Calls

**Decision**: httpx (async mode)

**Rationale**: httpx provides async HTTP client with connection pooling, timeout configuration per-request, and an API matching `requests` (familiar). Provider calls require per-provider timeouts (FR-013), streaming support, and connection reuse. httpx supports all of these natively.

**Alternatives considered**:
- **aiohttp**: Viable but httpx has a more familiar API and better timeout granularity
- **requests**: Synchronous only; would block the event loop on provider calls

## R3: Provider Adapter Pattern

**Decision**: Abstract base class with per-provider concrete adapters

**Rationale**: Each LLM provider (OpenAI, Anthropic, Gemini) has different request/response formats, authentication headers, and error schemas. An abstract `BaseProvider` class defines the interface (`complete()`, `embed()`, `stream()`) and each provider implements translation to/from OpenAI format. This allows adding custom OpenAI-compatible providers (FR-015) by subclassing.

**Alternatives considered**:
- **LiteLLM library**: Using litellm as a dependency would couple us to its release cycle and add unnecessary abstraction; we're building a simplified clone
- **Plugin/registry pattern with entry_points**: Over-engineering for v1 with only 3+1 provider types; can evolve later

## R4: Configuration Loading

**Decision**: Pydantic Settings with YAML/JSON file + environment variable override

**Rationale**: FR-005 requires YAML/JSON config file and environment variable support. Pydantic Settings (pydantic-settings) provides a unified model that reads from env vars, `.env` files, and can be extended to load from YAML/JSON. YAML parsing via PyYAML for the config file format.

**Alternatives considered**:
- **Dynaconf**: Heavier dependency for what is essentially key-value loading
- **Manual dict parsing**: Error-prone, no validation; Pydantic gives us schema validation for free

## R5: Virtual API Key Authentication

**Decision**: FastAPI dependency with constant-time key comparison

**Rationale**: FR-006 requires virtual keys independent of provider keys. A FastAPI `Depends` authentication dependency checks incoming requests against configured keys. Using `hmac.compare_digest` for constant-time comparison prevents timing attacks. Keys stored in config (v1 scope — no database needed per spec assumptions).

**Alternatives considered**:
- **API key via database**: Over-engineering for v1; spec explicitly states "no database required for v1"
- **JWT tokens**: Unnecessary complexity for simple team-level key auth; virtual keys are static API keys

## R6: Request Logging & Cost Tracking

**Decision**: SQLite via SQLAlchemy async + built-in pricing table

**Rationale**: FR-007, FR-011, FR-014 require token/cost tracking per request with query filtering by key/model/time. SQLite is the v1 storage choice (per spec assumptions). SQLAlchemy async session provides a clean ORM layer and can be swapped to PostgreSQL later. Pricing data stored as an in-memory dict loaded from config with built-in defaults.

**Alternatives considered**:
- **Pure file-based JSON logging**: No queryability; FR-014 requires filtered queries
- **Redis**: Overkill for v1 scope; adds operational complexity
- **Direct sqlite3 with raw SQL**: Loses type safety and async support; SQLAlchemy async gives us both

## R7: Streaming (SSE) Implementation

**Decision**: FastAPI `StreamingResponse` with async generator

**Rationale**: FR-009 requires streaming responses via server-sent events. FastAPI's `StreamingResponse` accepts an async generator that yields SSE-formatted chunks. Each provider adapter implements a `stream()` method returning an async iterator that yields normalized chunks. The gateway forwards these chunks to the client with <100ms delivery overhead (SC-008).

**Alternatives considered**:
- **WebSocket**: SSE is the OpenAI standard; WebSocket adds unnecessary bidirectional complexity
- **Chunked transfer without SSE framing**: Would break OpenAI SDK compatibility

## R8: Fallback Chain Logic

**Decision**: Sequential try-with-timeout per configured fallback order

**Rationale**: FR-008 requires fallback model chains. The router attempts the primary model, and on failure (server error or timeout), tries the next model in the chain. Per-provider timeout config (FR-013) determines how long to wait before considering a provider failed. SC-005 requires fallback within 2x normal timeout.

**Alternatives considered**:
- **Parallel racing (hedged requests)**: Reduces latency but doubles cost; not requested in spec
- **Circuit breaker pattern**: Useful for production but adds complexity; can be added later

## R9: Error Handling Strategy

**Decision**: Normalize provider errors to OpenAI error format with structured error codes

**Rationale**: FR-012 requires meaningful error messages for unsupported models, auth failures, and provider errors. Each provider adapter catches provider-specific errors and translates them to a unified error schema matching OpenAI's error response format. This keeps the client-facing API consistent.

**Alternatives considered**:
- **Pass-through provider errors**: Breaks the unified interface contract; different providers return different error shapes
- **Generic error messages**: Loses debuggability; the spec requires "clear error" and "meaningful" messages

## R10: Embeddings Endpoint Normalization

**Decision**: Provider adapters implement `embed()` method with response normalization

**Rationale**: FR-010 requires `/v1/embeddings` endpoint with normalization across providers. Same adapter pattern as chat completions — each provider implements embedding request translation and response normalization to OpenAI embedding format. Some providers (Anthropic) don't offer embeddings, so the router returns a clear error for unsupported operations.

**Alternatives considered**:
- **Separate embedding service**: Over-engineering; embeddings are a second endpoint on the same gateway
- **Skip embeddings for v1**: The spec includes it as P3 (FR-010), so it's in scope but lower priority