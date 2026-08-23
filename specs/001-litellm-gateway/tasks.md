# Tasks: LLM Gateway (Simplified LiteLLM Clone)

**Input**: Design documents from `/specs/001-litellm-gateway/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/api.md, contracts/config.md, quickstart.md

**Tests**: Not explicitly requested in the feature specification. Test tasks are omitted per task generation rules.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root (per plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create project structure with `src/tproxy/` package, `pyproject.toml`, and directory layout per plan.md in `src/tproxy/`, `src/tproxy/models/`, `src/tproxy/providers/`, `src/tproxy/routing/`, `src/tproxy/api/`, `src/tproxy/db/`
- [x] T002 Initialize Python project with dependencies in `pyproject.toml` (FastAPI, Uvicorn, httpx, Pydantic v2, pydantic-settings, PyYAML, SQLAlchemy[asyncio], aiosqlite)
- [x] T003 [P] Create example configuration file `config.example.yaml` with provider, model, virtual key, and fallback definitions per contracts/config.md
- [x] T004 [P] Create Dockerfile and `docker-compose.yml` for containerized deployment per plan.md

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 Implement Pydantic configuration models for server, provider, model, virtual key, and fallback schema in `src/tproxy/models/config.py` per data-model.md and contracts/config.md
- [x] T006 Implement YAML/JSON config loader with environment variable interpolation (`${ENV_VAR}` syntax) and Pydantic Settings integration in `src/tproxy/config.py` per contracts/config.md
- [x] T007 [P] Implement OpenAI-compatible request schema models (ChatCompletionRequest, Message, EmbeddingRequest) in `src/tproxy/models/request.py` per contracts/api.md
- [x] T008 [P] Implement OpenAI-compatible response schema models (ChatCompletionResponse, EmbeddingResponse, UsageInfo, ErrorResponse) in `src/tproxy/models/response.py` per contracts/api.md
- [x] T009 [P] Implement SQLAlchemy async ORM model for request_logs table with indexes per data-model.md in `src/tproxy/db/models.py`
- [x] T010 [P] Implement async SQLite session management (engine creation, session factory, initialization) in `src/tproxy/db/session.py`
- [x] T011 Implement abstract BaseProvider class with `complete()`, `embed()`, and `stream()` async methods in `src/tproxy/providers/base.py` per research.md R3
- [x] T012 Implement FastAPI app factory with lifespan handler (config loading, DB init) and CORS middleware in `src/tproxy/main.py`
- [x] T013 Implement virtual API key authentication as FastAPI dependency with constant-time comparison (`hmac.compare_digest`) in `src/tproxy/auth.py` per research.md R5
- [x] T014 Implement OpenAI-compatible error response handler and middleware in `src/tproxy/main.py` per contracts/api.md error schema

**Checkpoint**: Foundation ready — config, models, DB, auth, and provider interface are in place. User story implementation can begin in parallel.

---

## Phase 3: User Story 1 — Unified LLM API (Priority: P1) 🎯 MVP

**Goal**: Developer can call any supported LLM provider through a single OpenAI-compatible endpoint with model prefix routing and response normalization.

**Independent Test**: Configure at least 2 LLM provider keys, send chat completion requests with different model prefixes (`openai/gpt-4o`, `anthropic/claude-sonnet-4-20250514`), verify all responses conform to OpenAI-compatible schema. Send request with invalid model prefix and verify 404 error.

### Implementation for User Story 1

- [x] T015 [US1] Implement model prefix → provider router that resolves `openai/gpt-4o` to the OpenAI provider and `anthropic/claude-sonnet-4-20250514` to the Anthropic provider, with default provider fallback for unprefixed model names, in `src/tproxy/routing/router.py` per spec.md FR-001
- [x] T016 [P] [US1] Implement OpenAI provider adapter that proxies requests to OpenAI API and normalizes responses to OpenAI format in `src/tproxy/providers/openai.py` per research.md R3
- [x] T017 [P] [US1] Implement Anthropic provider adapter that translates Anthropic Messages API format to/from OpenAI format in `src/tproxy/providers/anthropic.py` per research.md R3
- [x] T018 [P] [US1] Implement Google Gemini provider adapter that translates Gemini API format to/from OpenAI format in `src/tproxy/providers/gemini.py` per research.md R3
- [x] T019 [US1] Implement `/v1/chat/completions` endpoint that authenticates request, resolves model via router, delegates to provider, and returns normalized response in `src/tproxy/api/chat.py` per contracts/api.md
- [x] T020 [US1] Implement `/v1/models` endpoint that lists all configured models with capabilities in `src/tproxy/api/chat.py` per contracts/api.md
- [x] T021 [US1] Implement streaming support: add `stream()` method to provider adapters and `StreamingResponse` with SSE formatting in `/v1/chat/completions` when `stream: true` per spec.md FR-009 and contracts/api.md
- [x] T022 [US1] Implement provider error normalization: catch provider-specific errors and translate to OpenAI error format per research.md R9 and contracts/api.md error schema
- [x] T023 [US1] Implement `/health` endpoint that checks provider availability and returns gateway status in `src/tproxy/main.py` per contracts/api.md

**Checkpoint**: At this point, the gateway can accept chat completion requests, route to multiple providers, normalize responses, stream, and return errors. US1 is fully functional and testable independently.

---

## Phase 4: User Story 2 — Proxy Server Deployment (Priority: P1)

**Goal**: Team lead can deploy a centralized AI Gateway that team members authenticate to with virtual API keys, and all requests route through the proxy.

**Independent Test**: Start the proxy server with a config file, make requests with a valid virtual key (success), make requests without a valid key (401), and verify the server listens on the configured port.

### Implementation for User Story 2

- [x] T024 [US2] Implement CLI entry point with `tproxy serve --config` command that starts Uvicorn with the FastAPI app in `src/tproxy/main.py` per contracts/config.md config file locations
- [x] T025 [US2] Implement config file discovery logic (CLI arg → env var → `./tproxy.yaml` → `./tproxy.json` → `~/.config/tproxy/config.yaml` → `/etc/tproxy/config.yaml`) in `src/tproxy/config.py` per contracts/config.md
- [x] T026 [US2] Integrate virtual key authentication into all API routes (`/v1/chat/completions`, `/v1/embeddings`, `/v1/usage`, `/v1/models`) as a FastAPI dependency in `src/tproxy/auth.py` and route files per spec.md FR-006
- [x] T027 [US2] Implement virtual key model allowlist enforcement: reject requests for models not in the key's `allowed_models` list if specified in `src/tproxy/auth.py` per data-model.md VirtualKey
- [x] T028 [US2] Implement rate limiting middleware that returns 429 with `Retry-After` header when concurrent request capacity is exceeded in `src/tproxy/main.py` per contracts/api.md rate limiting section and spec.md edge case on concurrent capacity

**Checkpoint**: Gateway is deployable as a proxy server with virtual key auth, config file loading, and rate limiting. US1 + US2 together form the complete MVP.

---

## Phase 5: User Story 3 — Cost Tracking & Usage Logging (Priority: P2)

**Goal**: Team lead can see how much each team member/project is spending on LLM calls, with per-request cost attribution and queryable usage data.

**Independent Test**: Make several requests with different models and virtual keys, then query `/v1/usage` to verify costs are correctly attributed and filterable by key, model, and time range.

### Implementation for User Story 3

- [x] T029 [US3] Implement request logging middleware that captures model, provider, tokens, cost, latency, status, and virtual key per request and writes to SQLite via async session in `src/tproxy/logging.py` per spec.md FR-011
- [x] T030 [US3] Implement cost calculation logic: compute cost from token counts × model pricing (input/output prices per 1M tokens) with fallback for unknown pricing per spec.md FR-007 and data-model.md
- [x] T031 [US3] Implement `/v1/usage` endpoint with query parameters (virtual_key, model, start_time, end_time) and aggregated response with per-model breakdown in `src/tproxy/api/usage.py` per contracts/api.md
- [x] T032 [US3] Integrate request logging into chat completion and embeddings endpoints: record prompt_tokens, completion_tokens, total_tokens, cost_usd, latency_ms, and status after each request in `src/tproxy/api/chat.py`

**Checkpoint**: All LLM calls are now tracked with cost data, and usage is queryable via API. US3 is independently testable.

---

## Phase 6: User Story 4 — Fallback & Load Balancing (Priority: P2)

**Goal**: Developer can configure fallback chains so that if a primary model fails, the gateway automatically retries with the next model in the chain.

**Independent Test**: Configure a fallback chain (model A → model B), make the primary provider unavailable, verify the request succeeds via fallback and the response indicates which model handled it.

### Implementation for User Story 4

- [x] T033 [US4] Implement fallback chain logic that tries models sequentially on provider error or timeout, with configurable timeout overrides per chain, in `src/tproxy/routing/fallback.py` per research.md R8 and data-model.md FallbackChain
- [x] T034 [US4] Integrate fallback into chat completion endpoint: on provider error/timeout, attempt next model in fallback chain, track which model ultimately succeeded in `src/tproxy/api/chat.py` per spec.md FR-008
- [x] T035 [US4] Implement per-provider timeout configuration: apply `timeout_seconds` from provider config to httpx client calls in provider adapters per spec.md FR-013
- [x] T036 [US4] Update request logging to record `fallback_used` and `original_model` fields when a fallback model handles the request in `src/tproxy/logging.py` per data-model.md RequestLog

**Checkpoint**: Fallback chains work end-to-end. Requests failing on primary models automatically retry on configured fallbacks. US4 is independently testable.

---

## Phase 7: User Story 5 — Embeddings & Non-Chat Endpoints (Priority: P3)

**Goal**: Developer can use the gateway for embeddings generation by calling `/v1/embeddings` with a model prefix and receiving a normalized OpenAI-compatible embedding response.

**Independent Test**: Send embedding requests to different providers (e.g., `openai/text-embedding-3-small`) and verify the response format is consistent. Send an embedding request for a model that doesn't support embeddings and verify a clear error.

### Implementation for User Story 5

- [x] T037 [US5] Implement `/v1/embeddings` endpoint in `src/tproxy/api/embeddings.py` that authenticates, resolves model, validates capabilities, delegates to provider `embed()` method, and returns normalized response per contracts/api.md
- [x] T038 [US5] Implement `embed()` method on OpenAI provider adapter that proxies embedding requests to OpenAI and normalizes responses in `src/tproxy/providers/openai.py` per research.md R10
- [x] T039 [US5] Implement `embed()` method on custom/openai_compatible provider adapter for OpenAI-compatible embedding endpoints in `src/tproxy/providers/custom.py` per research.md R10
- [x] T040 [US5] Add capability check: return 400 `unsupported_operation` error when requesting embeddings on a model that lacks `"embeddings"` capability in `src/tproxy/api/embeddings.py` per contracts/api.md
- [x] T041 [US5] Implement custom provider adapter for OpenAI-compatible APIs (vLLM, Ollama, etc.) in `src/tproxy/providers/custom.py` per spec.md FR-015

**Checkpoint**: Embeddings endpoint works. Custom providers can be added. US5 is independently testable. All user stories are complete.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [x] T042 [P] Add graceful streaming error handling: close stream and log incomplete response on provider timeout mid-stream per spec.md edge case
- [x] T043 [P] Add ambiguous model name handling: apply `default_provider` config for unprefixed model names or return clear error per spec.md edge case
- [x] T044 [P] Add provider API key rotation support: reload config without downtime per spec.md edge case
- [x] T045 Implement request logging for streaming responses: capture token counts from SSE stream chunks and write to DB after stream completes in `src/tproxy/logging.py`
- [x] T046 [P] Run quickstart.md validation: verify all V1–V10 scenarios pass per quickstart.md
- [x] T047 [P] Add `tests/conftest.py` with shared fixtures (test client, mock config, mock providers) for future test infrastructure
- [x] T048 Performance validation: verify gateway overhead is <50ms (SC-002) and streaming delivery <100ms (SC-008)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 completion — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2. Core routing and provider adapters
- **US2 (Phase 4)**: Depends on Phase 2. Can proceed in parallel with US1 but requires US1's endpoint for full integration
- **US3 (Phase 5)**: Depends on Phase 2 and US1 (needs chat endpoint to log)
- **US4 (Phase 6)**: Depends on Phase 2 and US1 (needs provider routing to implement fallback)
- **US5 (Phase 7)**: Depends on Phase 2 and US1 (needs provider adapter pattern)
- **Polish (Phase 8)**: Depends on all desired user stories being complete

### User Story Dependencies

- **US1 (P1)**: Can start after Phase 2 — No dependencies on other stories
- **US2 (P1)**: Can start after Phase 2 — Auth and server setup are independent of provider routing
- **US3 (P2)**: Depends on US1 (needs chat endpoint to generate logs)
- **US4 (P2)**: Depends on US1 (needs provider routing to implement fallback)
- **US5 (P3)**: Depends on US1 (needs provider adapter pattern)

### Within Each User Story

- Provider adapters can be built in parallel (different files)
- Endpoints depend on routing and models being ready
- Logging depends on DB schema being ready

### Parallel Opportunities

- T003, T004 can run in parallel (different concerns)
- T007, T008, T009, T010 can run in parallel (different files)
- T016, T017, T018 can run in parallel (different provider adapters)
- T042, T043, T044, T046, T047 can run in parallel (different files/concerns)

---

## Parallel Example: User Story 1

```bash
# Launch provider adapters in parallel (different files, no dependencies):
Task: "Implement OpenAI provider adapter in src/tproxy/providers/openai.py"
Task: "Implement Anthropic provider adapter in src/tproxy/providers/anthropic.py"
Task: "Implement Gemini provider adapter in src/tproxy/providers/gemini.py"

# After adapters and router are complete, build the endpoint
Task: "Implement /v1/chat/completions endpoint in src/tproxy/api/chat.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1 (Unified LLM API)
4. Complete Phase 4: User Story 2 (Proxy Server Deployment)
5. **STOP and VALIDATE**: Test US1+US2 independently — this is the MVP
6. Deploy/demo if ready

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US1 → Test independently → Demo (unified API works)
3. Add US2 → Test independently → Demo (deployable proxy with auth)
4. Add US3 → Test independently → Demo (cost tracking available)
5. Add US4 → Test independently → Demo (fallback resilience)
6. Add US5 → Test independently → Demo (embeddings + custom providers)
7. Polish → Full feature complete

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: US1 (core routing + providers)
   - Developer B: US2 (server + auth — can start in parallel)
3. US1 complete:
   - Developer A: US4 (fallback)
   - Developer B: US3 (logging)
4. Both complete:
   - Either developer: US5 (embeddings)

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence
- Tests are not included per spec (no explicit TDD request). Add test tasks if desired.