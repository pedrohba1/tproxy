# Tasks: LLM Pool - Distributed Local LLM Sharing

**Input**: Design documents from `/specs/002-llm-pool/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/api.md, contracts/config.md, quickstart.md

**Tests**: No explicit test request in the feature specification. Test tasks are included as integration/contract validation aligned with the existing project test structure.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4, US5)
- Include exact file paths in descriptions

## Path Conventions

- **Source**: `src/tproxy/` at repository root
- **Tests**: `tests/` at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure for the pool feature

- [ ] T001 Add Pydantic models for pool configuration (PoolConfig, TierConfig, RoutingRuleConfig, SeedProviderConfig) in src/tproxy/models/config.py
- [ ] T002 [P] Add Pydantic models for pool entities (Provider, ParameterTier, PoolState, ProviderSession) in src/tproxy/models/pool.py
- [ ] T003 [P] Add Pydantic models for pool request/response (ProviderRegistrationRequest, HeartbeatRequest, DeregisterRequest, TierListResponse, ProviderListResponse, PoolInfoResponse) in src/tproxy/models/response.py
- [ ] T004 [P] Update config loader to parse pool section from YAML/JSON config in src/tproxy/config.py
- [ ] T005 [P] Add ProviderSession SQLAlchemy model and migration in src/tproxy/db/models.py
- [ ] T006 [P] Create pool package with __init__.py exports in src/tproxy/pool/__init__.py

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core pool infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T007 Implement ParameterTierRouter — parse ~N model names, match to tier, select provider via routing strategy — in src/tproxy/pool/router.py
- [ ] T008 Implement HeartbeatManager — track provider liveness, detect timeouts, trigger removal — in src/tproxy/pool/heartbeat.py
- [ ] T009 Implement PoolManager — register, deregister, route, maintain in-memory pool state, seed provider initialization — in src/tproxy/pool/manager.py
- [ ] T010 Implement DiscoveryService — list available tiers with active provider counts — in src/tproxy/pool/discovery.py
- [ ] T011 Update main.py app factory to initialize PoolManager, HeartbeatManager, and DiscoveryService on startup; register pool routers; start heartbeat sweep background task in src/tproxy/main.py
- [ ] T012 Update chat endpoint to detect ~N model names and delegate to pool routing when pool mode is active in src/tproxy/api/chat.py
- [ ] T013 Update embeddings endpoint to detect ~N model names and delegate to pool routing when pool mode is active in src/tproxy/api/embeddings.py

**Checkpoint**: Foundation ready — pool routing core, heartbeat, and manager are functional. User story implementation can now begin.

---

## Phase 3: User Story 1 — Request LLM by Parameter Count (Priority: P1) 🎯 MVP

**Goal**: A consumer can send a chat completion request with model `~27b` and receive a response from an available provider in the pool, without knowing the exact model name.

**Independent Test**: Configure 2+ seed providers in the ~27B tier, send a request with model `~27b`, verify response is OpenAI-compatible and includes pool_info.

### Implementation for User Story 1

- [ ] T014 [US1] Implement parameter tier matching in ParameterTierRouter — resolve `~27b` to a tier, find matching providers, apply routing strategy — in src/tproxy/pool/router.py
- [ ] T015 [US1] Implement least-loaded routing strategy — select provider with fewest active_requests, with random tiebreaker — in src/tproxy/pool/router.py
- [ ] T016 [US1] Implement round-robin and random routing strategies — pluggable strategy selection based on tier config — in src/tproxy/pool/router.py
- [ ] T017 [US1] Implement pool routing integration in chat endpoint — detect `~` prefix, call ParameterTierRouter.route(), forward request to selected provider, return response with pool_info — in src/tproxy/api/chat.py
- [ ] T018 [US1] Implement seed provider initialization — on startup, validate seed provider endpoints from config and add them to the pool with is_seed=true — in src/tproxy/pool/manager.py
- [ ] T019 [US1] Implement failover within tier — on provider failure, retry with next available provider in same tier up to max_retries — in src/tproxy/pool/manager.py
- [ ] T020 [US1] Return no_providers_available error (503) when no provider matches the requested tier in src/tproxy/api/chat.py
- [ ] T021 [US1] Add pool_info field to chat completion response — include requested_tier, routed_provider, routing_strategy — in src/tproxy/models/response.py

**Checkpoint**: At this point, User Story 1 should be fully functional — requests with `~27b` model name route through the pool to seed providers.

---

## Phase 4: User Story 2 — Join the Provider Pool (Priority: P1)

**Goal**: A provider can register their local LLM endpoint with the proxy, be validated, and become available in the pool for consumers to route to.

**Independent Test**: Start a local LLM server, register it via POST /v1/pool/register, verify it appears in the pool, and route a request to it.

### Implementation for User Story 2

- [ ] T022 [US2] Implement POST /v1/pool/register endpoint — accept registration request, validate provider endpoint (probe /v1/models), determine tier, add to pool — in src/tproxy/api/pool.py
- [ ] T023 [US2] Implement provider endpoint validation — probe provider's /v1/models, verify connectivity, extract model name and capabilities — in src/tproxy/pool/manager.py
- [ ] T024 [US2] Implement GET /v1/pool/providers endpoint — list active providers with optional tier and status filters — in src/tproxy/api/pool.py
- [ ] T025 [US2] Implement provider health check — periodic background check of active providers, mark unhealthy if check fails, re-mark active if recovered — in src/tproxy/pool/heartbeat.py
- [ ] T026 [US2] Implement DELETE /v1/pool/deregister endpoint — transition provider to draining state, wait for in-flight requests, remove from pool — in src/tproxy/api/pool.py
- [ ] T027 [US2] Implement graceful drain — track in-flight requests per provider, wait for completion or timeout on deregistration — in src/tproxy/pool/manager.py

**Checkpoint**: At this point, User Stories 1 AND 2 should both work — providers can register and consumers can route requests to them by parameter count.

---

## Phase 5: User Story 3 — Temporary Provider Persistence (Priority: P2)

**Goal**: Provider registration is temporary — providers must send heartbeats to stay in the pool, and are automatically removed when heartbeats stop.

**Independent Test**: Register a provider, verify it stays active with heartbeats, stop heartbeats, verify removal after timeout.

### Implementation for User Story 3

- [ ] T028 [US3] Implement POST /v1/pool/heartbeat endpoint — accept heartbeat, update last_heartbeat_at, return next_heartbeat_before — in src/tproxy/api/pool.py
- [ ] T029 [US3] Implement heartbeat sweep background task — periodic asyncio task that checks all providers for expired heartbeats and transitions them to draining/offline — in src/tproxy/pool/heartbeat.py
- [ ] T030 [US3] Implement provider session lifecycle — create session on registration, track heartbeat_count, compute expires_at, handle session expiry — in src/tproxy/pool/manager.py
- [ ] T031 [US3] Implement automatic removal on heartbeat timeout — when sweep detects expired provider, transition to draining, redistribute in-flight requests, move to offline — in src/tproxy/pool/heartbeat.py
- [ ] T032 [US3] Implement provider re-registration — when a provider that was offline re-registers, create new session, validate endpoint, add back to active pool — in src/tproxy/pool/manager.py

**Checkpoint**: All core pool functionality is working — providers join via registration, stay alive via heartbeats, and are removed on timeout.

---

## Phase 6: User Story 4 — OpenAI-Compatible Interface for Consumers (Priority: P2)

**Goal**: Existing OpenAI SDK clients can point at the proxy and use parameter-count model names (`~27b`) seamlessly, including streaming support.

**Independent Test**: Point an OpenAI SDK client at the proxy, send a request with model `~27b`, verify the response is OpenAI-compatible. Test streaming.

### Implementation for User Story 4

- [ ] T033 [US4] Implement pool routing integration for streaming — detect `~` prefix in streaming chat requests, route through pool, stream response with pool_info in final chunk — in src/tproxy/api/chat.py
- [ ] T034 [US4] Implement exact model name fallback — when a non-`~` model name is provided, check pool providers first for exact match, then fall back to existing gateway routing — in src/tproxy/routing/router.py
- [ ] T035 [US4] Implement pool routing for embeddings — detect `~` prefix in embedding requests, route through pool to a provider that supports embeddings — in src/tproxy/api/embeddings.py
- [ ] T036 [US4] Ensure OpenAI SDK compatibility — verify that the proxy works with the OpenAI Python SDK when model names start with `~` — validation only, adjust response format if needed in src/tproxy/api/chat.py
- [ ] T037 [US4] Add pool_info to streaming final chunk — include requested_tier, routed_provider, routing_strategy in the [DONE] chunk or last SSE event — in src/tproxy/api/chat.py

**Checkpoint**: The proxy is now fully compatible with OpenAI SDK clients using parameter-count model names for both regular and streaming requests.

---

## Phase 7: User Story 5 — Pool Visibility and Discovery (Priority: P3)

**Goal**: Consumers can query which parameter tiers are available and how many providers are in each tier before making a request.

**Independent Test**: Register providers in different tiers, query GET /v1/pool/tiers, verify the response lists correct tiers and counts.

### Implementation for User Story 5

- [ ] T038 [US5] Implement GET /v1/pool/tiers endpoint — return list of available tiers with parameter_count, tolerance, min/max bounds, available_providers count, and status — in src/tproxy/api/pool.py
- [ ] T039 [US5] Implement include_offline query parameter — when true, include tiers with zero available providers; when false (default), only show tiers with at least one provider — in src/tproxy/api/pool.py
- [ ] T040 [US5] Implement dynamic tier updates — reflect providers joining/leaving in the tiers endpoint response with less than 5-second staleness — in src/tproxy/pool/discovery.py

**Checkpoint**: All user stories are now independently functional. Discovery endpoint provides real-time pool visibility.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T041 [P] Update config.example.yaml with pool section documentation and example configuration in config.example.yaml
- [ ] T042 [P] Add pool-related fixtures to conftest.py — create test config with pool enabled, seed providers, and mock provider endpoints — in tests/conftest.py
- [ ] T043 [P] Add unit tests for ParameterTierRouter — tier matching, tolerance calculation, routing strategies — in tests/unit/test_tier_router.py
- [ ] T044 [P] Add unit tests for HeartbeatManager — session tracking, timeout detection, sweep logic — in tests/unit/test_heartbeat.py
- [ ] T045 [P] Add unit tests for PoolManager — register, deregister, route, failover, seed providers — in tests/unit/test_pool_manager.py
- [ ] T046 Add integration tests for pool API endpoints — register, heartbeat, deregister, tiers, providers — in tests/integration/test_pool_api.py
- [ ] T047 Add integration tests for pool routing — chat completions with ~N model names, streaming, failover, error cases — in tests/integration/test_pool_routing.py
- [ ] T048 Add contract tests for pool API — validate request/response schemas against contracts/api.md for all pool endpoints — in tests/contract/test_pool_contract.py
- [ ] T049 Run quickstart.md validation — manually or programmatically verify all 10 validation scenarios (V1-V10) pass
- [ ] T050 [P] Add Docker support for pool mode — update Dockerfile and docker-compose.yml with pool configuration example in Dockerfile and docker-compose.yml

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Foundational — can start after Phase 2
- **US2 (Phase 4)**: Depends on Foundational — can start after Phase 2 (parallel with US1 possible, but US1 is recommended first for MVP)
- **US3 (Phase 5)**: Depends on US2 (heartbeat builds on registration)
- **US4 (Phase 6)**: Depends on US1 (streaming builds on basic pool routing)
- **US5 (Phase 7)**: Depends on US2 (discovery lists registered providers)
- **Polish (Phase 8)**: Depends on all desired user stories being complete

### User Story Dependencies

- **US1 (P1)**: Depends on Phase 2 (foundational) — no dependency on other stories
- **US2 (P1)**: Depends on Phase 2 (foundational) — no dependency on other stories
- **US3 (P2)**: Depends on US2 (heartbeat extends registration lifecycle)
- **US4 (P2)**: Depends on US1 (streaming extends basic routing)
- **US5 (P3)**: Depends on US2 (discovery reads provider state)

### Within Each User Story

- Models/config before services
- Services before endpoints
- Core implementation before integration
- Story complete before moving to next priority

### Parallel Opportunities

- T001 and T002 can run in parallel (different model files)
- T002 and T003 can run in parallel (different model files)
- T004, T005, T006 can all run in parallel (different files)
- T015 and T016 can run in parallel (different strategies, same file — coordinate)
- T043, T044, T045 can all run in parallel (different test files)
- T041 and T050 can run in parallel (different config files)

---

## Parallel Example: User Story 1

```text
# After foundational phase completes, these US1 tasks can start:
T014 → T015, T016 (tier matching must exist before strategies use it)
T018 → (seed provider init is independent of routing)
T021 → (pool_info model is independent of routing logic)

# Parallel within US1:
T015 + T016 (both routing strategies, can be developed together)
T018 + T021 (seed providers and response model are independent)
```

---

## Implementation Strategy

### MVP First (User Stories 1 + 2)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1 (Request LLM by Parameter Count)
4. Complete Phase 4: User Story 2 (Join the Provider Pool)
5. **STOP and VALIDATE**: Test that consumers can request `~27b` and providers can register and serve requests
6. Deploy/demo if ready — this is the minimum viable pool

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US1 + US2 → Consumers can route by parameter count, providers can join → **MVP!**
3. Add US3 → Providers have heartbeat lifecycle → More robust pool
4. Add US4 → OpenAI SDK compatibility + streaming → Production-ready for clients
5. Add US5 → Discovery endpoint → Better consumer UX
6. Polish → Tests, docs, Docker → Production quality

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: US1 (pool routing) + US4 (streaming/SDK compat)
   - Developer B: US2 (registration) + US3 (heartbeat) + US5 (discovery)
3. US4 depends on US1, US3 depends on US2, US5 depends on US2
4. Stories complete and integrate independently