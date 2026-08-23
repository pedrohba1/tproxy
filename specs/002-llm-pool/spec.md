# Feature Specification: LLM Pool - Distributed Local LLM Sharing

**Feature Branch**: `feature/002-llm-pool`

**Created**: 2026-08-22

**Status**: Draft

**Input**: User description: "O proxy deve funcionar como um mecanismo de torrent, onde uma pessoa que se conecta a esse proxy pode usar um LLM, de maneira temporariamente persistida, de qualquer um dos provedores. Existe uma pool de provedores, e esse LLM é servido dessa pool. Primeiro os LLMs de em torno de 27b parâmetros. O usuário só precisa saber qual a quantidade aproximada de parâmetros que ele quer usar."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Request LLM by Parameter Count (Priority: P1)

A developer running a local LLM application wants to use a model with approximately 27 billion parameters. They don't know or care about the specific model name (e.g., whether it's "Qwen2.5-27B" or "Command-R-35B" — both fall in the ~27B range). They send a request to the proxy specifying they want a model in the ~27B parameter range, and the proxy selects an available provider from the pool that can serve such a model, routing the request to that provider. The response comes back in OpenAI-compatible format, regardless of which provider actually served it.

**Why this priority**: This is the core value proposition — abstracting away specific model names and instead letting users request by parameter count. Without this, the pool concept has no differentiator from a standard proxy.

**Independent Test**: Can be fully tested by configuring at least 2 providers in the pool (each offering models in the ~27B range), sending a chat completion request specifying parameter count ~27B, and verifying the response is returned in OpenAI-compatible format from whichever provider was selected.

**Acceptance Scenarios**:

1. **Given** the pool has providers with ~27B models available, **When** a request is sent specifying `~27B` parameter count, **Then** the proxy selects an available provider and returns a response in OpenAI-compatible format
2. **Given** the pool has providers with models of different parameter counts (e.g., ~7B, ~27B, ~70B), **When** a request specifies `~27B`, **Then** only providers offering models in that approximate range are selected
3. **Given** a request specifies an approximate parameter count, **When** multiple providers match, **Then** the proxy selects one according to its routing strategy (e.g., least loaded, random, round-robin)
4. **Given** no provider in the pool has a model matching the requested parameter count, **When** a request is sent, **Then** the proxy returns a clear error indicating no matching model is available

---

### User Story 2 - Join the Provider Pool (Priority: P1)

A developer has a machine running a local LLM (e.g., Qwen2.5-27B via vLLM or Ollama) and wants to make it available to others in the pool. They register their local endpoint with the proxy, specifying the model's parameter count and capabilities. The proxy validates the endpoint and adds it to the pool. Other users can now route requests to this provider.

**Why this priority**: Without providers joining the pool, there's no pool to serve from. This is the supply side of the equation and is equally critical as the demand side (requesting by parameter count).

**Independent Test**: Can be tested by starting a local LLM server, registering it with the proxy, verifying it appears in the pool, and then having another client successfully route a request through the proxy to this provider.

**Acceptance Scenarios**:

1. **Given** a developer has a local LLM endpoint running, **When** they register it with the proxy specifying the parameter count and endpoint URL, **Then** the proxy validates the endpoint and adds it to the pool
2. **Given** a provider is registered in the pool, **When** its health check fails, **Then** the proxy marks it as unavailable and stops routing new requests to it
3. **Given** a provider's health check recovers after a failure, **When** the proxy detects it's healthy again, **Then** the provider is automatically re-added to the active pool
4. **Given** a provider wants to leave the pool, **When** they deregister or their session expires, **Then** the proxy removes them from the pool and drains in-flight requests gracefully

---

### User Story 3 - Temporary Provider Persistence (Priority: P2)

A provider joins the pool and their model becomes available to consumers. The provider's registration is temporary — it persists only while the provider maintains an active connection (heartbeat) with the proxy. If the provider disconnects or stops sending heartbeats, it is automatically removed from the pool after a configurable timeout. This ensures the pool only contains truly available providers.

**Why this priority**: Temporary persistence is essential for a torrent-like model — providers come and go, and the pool must reflect real-time availability. However, the core routing by parameter count can be tested first with static providers.

**Independent Test**: Can be tested by registering a provider, verifying it appears in the pool, stopping the heartbeat, and confirming the provider is removed after the timeout period.

**Acceptance Scenarios**:

1. **Given** a provider is registered and sending heartbeats, **When** heartbeats are received within the expected interval, **Then** the provider remains in the active pool
2. **Given** a provider stops sending heartbeats, **When** the heartbeat timeout elapses, **Then** the provider is automatically removed from the pool
3. **Given** a provider reconnects after a temporary disconnection, **When** they re-register, **Then** they are added back to the pool with a new session
4. **Given** multiple providers in the pool, **When** one provider disconnects, **Then** the proxy redistributes its pending and future requests to other available providers

---

### User Story 4 - OpenAI-Compatible Interface for Consumers (Priority: P2)

An application built to use local LLMs (e.g., a coding assistant, a chat UI) wants to connect to the pool proxy. The application already uses OpenAI SDK or compatible HTTP calls. It points its base URL to the proxy and sends standard OpenAI-format requests, but instead of specifying an exact model name, it specifies a parameter count (e.g., `~27b`). The proxy translates this into a selection from the pool and returns standard OpenAI-compatible responses.

**Why this priority**: OpenAI compatibility ensures low friction for adoption — existing tools can connect without modification. However, the core pool routing mechanism must work first.

**Independent Test**: Can be tested by configuring an OpenAI SDK client to point at the proxy, sending requests with parameter-count-based model selection, and verifying responses conform to the OpenAI chat completion schema.

**Acceptance Scenarios**:

1. **Given** an OpenAI SDK client is pointed at the proxy, **When** a chat completion request is sent with model `~27b`, **Then** the proxy routes it to a matching provider and returns an OpenAI-compatible response
2. **Given** a streaming request is sent, **When** the proxy routes it to a provider, **Then** the response is streamed back in OpenAI SSE format
3. **Given** the proxy receives a standard model name (e.g., `qwen2.5-27b`), **When** an exact model name is provided, **Then** the proxy can also route by exact name if that model exists in the pool

---

### User Story 5 - Pool Visibility and Discovery (Priority: P3)

A consumer wants to see what parameter count ranges are currently available in the pool before making a request. They query a discovery endpoint that returns the available parameter tiers (e.g., "~7B available", "~27B available", "~70B available") along with the number of active providers for each tier. This helps them choose the right model size for their needs.

**Why this priority**: Discovery improves user experience but isn't strictly necessary — consumers can simply request a parameter count and handle errors if unavailable. The core routing and pool management must work first.

**Independent Test**: Can be tested by registering providers with different parameter counts, querying the discovery endpoint, and verifying the response lists the correct tiers and provider counts.

**Acceptance Scenarios**:

1. **Given** providers with ~7B, ~27B, and ~70B models are in the pool, **When** the discovery endpoint is queried, **Then** it returns all three tiers with their active provider counts
2. **Given** no providers exist for a parameter tier, **When** the discovery endpoint is queried, **Then** that tier is either not shown or shown with zero available providers
3. **Given** providers are dynamically joining and leaving, **When** the discovery endpoint is queried repeatedly, **Then** the results reflect the current state of the pool

### Edge Cases

- What happens when all providers for a requested parameter count are busy? The proxy should queue the request with a timeout or return a 503 with retry guidance.
- What happens when a provider mid-request disconnects? The proxy should attempt failover to another provider with the same parameter count, or return a partial error.
- What happens when a provider registers with incorrect parameter count metadata? The proxy should validate by probing the endpoint (if possible) and reject or flag mismatched registrations.
- How does the system handle parameter count approximation (e.g., is 32B "close enough" to 27B)? The proxy should use configurable tolerance ranges (e.g., ±20%) for matching.
- What happens if two providers offer the same parameter count but different models (e.g., Qwen2.5-27B vs Command-R-35B)? The proxy should treat them as equivalent for routing purposes since the user only specified parameter count.
- What happens when a consumer sends a request with an exact model name instead of a parameter count? The proxy should attempt exact match first, then fall back to parameter count matching if configured.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Proxy MUST accept OpenAI-compatible `/v1/chat/completions` requests and route them to providers in the pool based on the requested approximate parameter count
- **FR-002**: Proxy MUST support a model naming convention based on approximate parameter counts (e.g., `~27b`) that maps to available models in the pool within a configurable tolerance range
- **FR-003**: Proxy MUST allow providers to register their local LLM endpoints with the pool, specifying the model's approximate parameter count and endpoint URL
- **FR-004**: Proxy MUST validate provider endpoints upon registration (health check / connectivity test) before adding them to the active pool
- **FR-005**: Proxy MUST implement a heartbeat mechanism for providers, where provider registration is temporary and expires if heartbeats stop within a configurable timeout
- **FR-006**: Proxy MUST automatically remove providers from the pool when heartbeat timeouts elapse and automatically re-add them when they reconnect
- **FR-007**: Proxy MUST normalize responses from all providers into OpenAI-compatible format regardless of the underlying model or provider
- **FR-008**: Proxy MUST support streaming responses (server-sent events) in OpenAI-compatible SSE format
- **FR-009**: Proxy MUST route requests to available providers using a configurable routing strategy (e.g., least loaded, round-robin, random)
- **FR-010**: Proxy MUST return a clear error when no provider matching the requested parameter count is available in the pool
- **FR-011**: Proxy MUST support failover: if a provider fails mid-request, the proxy should attempt to route to another provider with matching parameter count before returning an error
- **FR-012**: Proxy MUST support exact model name routing as a fallback when a specific model name is provided instead of a parameter count
- **FR-013**: Proxy MUST provide a discovery endpoint that lists available parameter count tiers and the number of active providers per tier
- **FR-014**: Proxy MUST support provider deregistration, both explicit (provider requests removal) and implicit (session expiry/heartbeat timeout)
- **FR-015**: Proxy MUST drain in-flight requests gracefully when a provider is removed from the pool
- **FR-016**: Proxy MUST support configuration via YAML/JSON config file and environment variables for initial pool setup (seed providers, tolerance ranges, timeouts)

### Key Entities

- **Provider**: A node running a local LLM that joins the pool. Key attributes: endpoint URL, approximate parameter count, model name, health status, last heartbeat timestamp, capabilities (streaming, etc.)
- **Parameter Tier**: A grouping of models by approximate parameter count (e.g., ~7B, ~27B, ~70B). Defines the tolerance range for matching exact models to parameter count requests.
- **Consumer**: A client application that connects to the proxy to request LLM inference by parameter count. Uses OpenAI-compatible API format.
- **Pool Routing Rule**: Configuration that determines how requests are distributed among available providers in a parameter tier (e.g., round-robin, least loaded, random).
- **Provider Session**: A temporary registration record for a provider, tied to heartbeat activity. Expires when heartbeats stop.
- **Request Log**: A record of each inference request including parameter tier selected, provider routed to, tokens used, latency, and status.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A consumer can successfully make an LLM inference request by specifying `~27b` and receive a valid response within 10 seconds of setup
- **SC-002**: Provider registration and pool entry completes within 30 seconds, including endpoint validation
- **SC-003**: Unavailable providers are removed from the pool within 2x the configured heartbeat timeout period
- **SC-004**: Failover to an alternate provider completes within 1.5x the normal request latency
- **SC-005**: The proxy adds less than 100ms latency overhead compared to calling a provider directly
- **SC-006**: All responses from different providers are structurally consistent with OpenAI's chat completion API format
- **SC-007**: The discovery endpoint accurately reflects the current state of the pool with less than 5-second staleness
- **SC-008**: The proxy handles 500 concurrent requests across multiple providers without errors or memory leaks

## Assumptions

- Providers are running OpenAI-compatible inference servers (e.g., vLLM, Ollama, LM Studio) that accept standard OpenAI-format requests
- Consumers have network connectivity to the proxy; the proxy has network connectivity to all providers
- The initial focus is on ~27B parameter models; other tiers (~7B, ~70B, etc.) follow the same pattern but are secondary
- Parameter count tolerance is configurable with a default of ±20% (so ~27B matches models from ~22B to ~32B)
- Providers join the pool voluntarily and are responsible for their own infrastructure costs
- No authentication is required for v1 (pool is open/trusted); authentication can be added later
- Provider endpoint validation is a best-effort check (connectivity + model info probe), not a comprehensive capability test
- The proxy does not shard or distribute inference across providers; each request is routed to a single provider
- Model weights are not shared or distributed by the proxy; providers bring their own models