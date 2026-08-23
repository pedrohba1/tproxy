# Feature Specification: LLM Gateway (Simplified LiteLLM Clone)

**Feature Branch**: `feature/001-litellm-gateway`

**Created**: 2026-08-22

**Status**: Draft

**Input**: User description: "A simplified clone of LiteLLM — an open-source AI Gateway that provides a unified interface to call multiple LLM providers in OpenAI format, with cost tracking, load balancing, and logging."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Unified LLM API (Priority: P1)

A developer wants to call different LLM providers (OpenAI, Anthropic, Google Gemini) from their application without writing provider-specific integration code. They configure their API keys for each provider, then call a single endpoint using OpenAI-compatible format, and the gateway routes the request to the correct provider based on the model name prefix (e.g., `openai/gpt-4o`, `anthropic/claude-sonnet-4-20250514`). Responses come back in a consistent OpenAI-compatible format regardless of the underlying provider.

**Why this priority**: This is the core value proposition — without unified API access, no other feature matters. It's the minimum viable product.

**Independent Test**: Can be fully tested by configuring at least 2 LLM provider keys, sending chat completion requests with different model prefixes, and verifying all responses conform to the same OpenAI-compatible schema.

**Acceptance Scenarios**:

1. **Given** API keys for OpenAI and Anthropic are configured, **When** a request with model `openai/gpt-4o` is sent to `/v1/chat/completions`, **Then** the gateway routes it to OpenAI and returns a response in OpenAI format
2. **Given** API keys for OpenAI and Anthropic are configured, **When** a request with model `anthropic/claude-sonnet-4-20250514` is sent to `/v1/chat/completions`, **Then** the gateway routes it to Anthropic, translates the request/response, and returns an OpenAI-compatible response
3. **Given** an invalid model prefix is used, **When** a request is sent, **Then** the gateway returns a clear error indicating the model is not supported
4. **Given** a provider API key is missing, **When** a request targets that provider, **Then** the gateway returns an authentication error without exposing internal details

---

### User Story 2 - Proxy Server Deployment (Priority: P1)

A team lead wants to deploy a centralized AI Gateway service that their entire team can use. They start the proxy server with a configuration file (or environment variables), set up virtual API keys for team members, and all team members point their OpenAI SDK to this proxy. The proxy handles routing to the correct LLM provider behind the scenes.

**Why this priority**: The proxy/server mode is essential for team use — it's the deployment model that makes the gateway useful in production, not just as a library.

**Independent Test**: Can be tested by starting the proxy server with a config file, creating a virtual key, and making requests through the proxy using the OpenAI SDK pointed at the proxy URL.

**Acceptance Scenarios**:

1. **Given** a valid configuration file with provider keys, **When** the proxy server is started, **Then** it listens on the configured port and accepts OpenAI-format requests
2. **Given** the proxy is running with a virtual key configured, **When** a request is made with that virtual key, **Then** the request is authenticated and processed
3. **Given** the proxy is running, **When** a request is made without a valid virtual key, **Then** the proxy returns a 401 authentication error

---

### User Story 3 - Cost Tracking & Usage Logging (Priority: P2)

A team lead wants to see how much each team member or project is spending on LLM calls. After each request, the gateway logs the prompt tokens, completion tokens, and calculated cost per model. They can query usage data by virtual key, model, or time range.

**Why this priority**: Cost visibility is critical for production use but not required for the core API routing to function. Teams can start using the gateway without it and add budget awareness later.

**Independent Test**: Can be tested by making several requests with different models and virtual keys, then querying the usage endpoint to verify costs are correctly attributed.

**Acceptance Scenarios**:

1. **Given** requests have been made using different models, **When** usage data is queried, **Then** prompt tokens, completion tokens, and cost are recorded per request and attributable to the virtual key used
2. **Given** multiple virtual keys exist, **When** usage is filtered by key, **Then** only requests made with that key are returned with accurate totals
3. **Given** a model's pricing is not in the default price list, **When** a request uses that model, **Then** cost is estimated based on the closest known model or marked as unknown without blocking the request

---

### User Story 4 - Fallback & Load Balancing (Priority: P2)

A developer wants resilience when an LLM provider is down or slow. They configure fallback models (e.g., if `openai/gpt-4o` fails, try `anthropic/claude-sonnet-4-20250514`). The gateway attempts the primary model first, and if it fails, automatically retries with the fallback model.

**Why this priority**: Fallback/load balancing increases reliability but the gateway is functional without it. Teams running in production need this, but it's not required for initial evaluation.

**Independent Test**: Can be tested by configuring a fallback chain, temporarily making the primary provider unavailable, and verifying the request succeeds via the fallback provider.

**Acceptance Scenarios**:

1. **Given** a fallback is configured (model A → model B), **When** model A fails with a server error, **Then** the gateway automatically retries with model B and returns the successful response
2. **Given** a fallback is configured, **When** model A times out, **Then** the gateway retries with model B within a configurable timeout
3. **Given** all fallback models fail, **When** no model in the chain succeeds, **Then** the gateway returns the last error with details about which models were attempted

---

### User Story 5 - Embeddings & Non-Chat Endpoints (Priority: P3)

A developer wants to use the gateway for embeddings generation and not just chat completions. They call `/v1/embeddings` with a model like `openai/text-embedding-3-small` and receive a standardized embedding response.

**Why this priority**: Embeddings support expands the gateway's utility but is secondary to the core chat completion functionality. Most initial users need chat completions first.

**Independent Test**: Can be tested by sending embedding requests to different providers and verifying the response format is consistent.

**Acceptance Scenarios**:

1. **Given** an OpenAI embedding model is configured, **When** a request is sent to `/v1/embeddings`, **Then** the gateway returns embeddings in OpenAI-compatible format
2. **Given** multiple embedding providers are configured, **When** requests target different providers, **Then** responses are normalized to a consistent format

### Edge Cases

- What happens when a provider returns an unexpected response format? The gateway should normalize or return a clear error.
- What happens when the proxy server receives concurrent requests exceeding its capacity? The gateway should queue or reject with a 429 status.
- How does the system handle provider API key rotation without downtime? Keys should be reloadable via config refresh.
- What happens when a model name is ambiguous (e.g., `gpt-4o` without a provider prefix)? The gateway should apply a default provider mapping or return a clear error.
- What happens if a request times out mid-stream during a streaming response? The gateway should close the stream gracefully and log the incomplete response.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Gateway MUST accept OpenAI-compatible `/v1/chat/completions` requests and route them to the correct LLM provider based on the model name prefix
- **FR-002**: Gateway MUST support at minimum OpenAI, Anthropic, and Google Gemini providers out of the box
- **FR-003**: Gateway MUST normalize responses from all supported providers into OpenAI-compatible format
- **FR-004**: Gateway MUST expose a proxy server mode that listens for HTTP requests and acts as an AI Gateway
- **FR-005**: Gateway MUST support configuration via YAML/JSON config file and environment variables
- **FR-006**: Gateway MUST support virtual API keys for authenticating requests to the proxy, independent of provider keys
- **FR-007**: Gateway MUST track prompt tokens, completion tokens, and estimated cost per request
- **FR-008**: Gateway MUST support fallback model configurations (primary → fallback chains)
- **FR-009**: Gateway MUST support streaming responses (server-sent events) for chat completions
- **FR-010**: Gateway MUST support `/v1/embeddings` endpoint with response normalization across providers
- **FR-011**: Gateway MUST log all requests with metadata (model, provider, tokens, cost, latency, status)
- **FR-012**: Gateway MUST return meaningful error messages for unsupported models, authentication failures, and provider errors
- **FR-013**: Gateway MUST support request timeout configuration per provider
- **FR-014**: Gateway MUST provide a usage/spend query endpoint filtered by virtual key, model, and time range
- **FR-015**: Gateway MUST support adding custom provider endpoints (OpenAI-compatible APIs like vLLM, Ollama, etc.)

### Key Entities

- **Provider**: An LLM service (OpenAI, Anthropic, Gemini) with its API endpoint, authentication key, and supported models
- **Model**: A specific LLM model identifier with its provider mapping, pricing, and capabilities (chat, embeddings, streaming)
- **Virtual Key**: A proxy-level authentication key that maps to a team member or project, used to authenticate requests to the gateway
- **Request Log**: A record of each API call including model, provider, tokens, cost, latency, status, and the virtual key used
- **Fallback Chain**: An ordered list of models to try sequentially if the primary model fails
- **Configuration**: The YAML/JSON file (or environment variables) defining providers, models, keys, and routing rules

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can make LLM calls to any supported provider through a single endpoint within 5 minutes of initial setup
- **SC-002**: Response latency overhead added by the gateway is under 50ms compared to calling the provider directly
- **SC-003**: All responses from different providers are structurally consistent with OpenAI's API format (validated by schema)
- **SC-004**: Cost tracking accuracy is within 5% of actual provider billing
- **SC-005**: Fallback to a secondary model completes within 2x the normal request timeout
- **SC-006**: The gateway handles 1000 concurrent requests without errors or memory leaks
- **SC-007**: Virtual key authentication rejects unauthorized requests 100% of the time
- **SC-008**: Streaming responses are delivered to clients within 100ms of each token being received from the provider

## Assumptions

- Users have stable internet connectivity to reach LLM provider APIs
- Users will provide their own LLM provider API keys (OpenAI, Anthropic, etc.)
- The initial version targets Python SDK users and HTTP API users (CLI-only is out of scope for v1)
- The initial supported providers are OpenAI, Anthropic, and Google Gemini; other providers can be added via custom endpoints
- Pricing data for cost calculation will use a built-in default table, overridable via configuration
- Virtual keys are simple API keys managed in the config file (no database required for v1)
- Request logs are stored locally (file-based or SQLite) for v1; external database support is out of scope
- The gateway will be distributed as a Python package installable via pip, with a Docker image for deployment
- Mobile client SDKs are out of scope for v1