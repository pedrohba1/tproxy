# Research: LLM Pool - Distributed Local LLM Sharing

**Feature**: 002-llm-pool
**Date**: 2026-08-22

## R1: Pool State Management — In-Memory vs. Persistent

**Decision**: In-memory pool state with periodic snapshot to SQLite

**Rationale**: Provider pool membership is inherently ephemeral — providers join and leave dynamically via heartbeats. An in-memory data structure (dict of tier → list of active providers) provides the lowest-latency routing decisions (sub-millisecond lookup). Periodic snapshots to SQLite enable recovery after proxy restarts (seed providers from config + re-register via heartbeat). This matches the "torrent-like" ephemeral nature described in the spec.

**Alternatives considered**:
- Pure SQLite pool state: Too slow for routing decisions (DB query per request adds latency overhead)
- Redis: Adds infrastructure dependency; overkill for in-process routing
- Pure in-memory (no snapshot): Pool state lost on restart; providers would need to re-register

## R2: Model Naming Convention for Parameter Tiers

**Decision**: `~<size><unit>` format (e.g., `~27b`, `~7b`, `~70b`) with case-insensitive matching

**Rationale**: The tilde (`~`) prefix clearly signals "approximate" to both humans and machines. The size+unit format (`27b` = 27 billion parameters) is compact, intuitive, and follows existing conventions in the LLM community (e.g., "Qwen2.5-27B"). Case-insensitive matching (`~27B` == `~27b`) reduces friction. The existing router's model resolution (`provider/model`) format is preserved for exact matches, so the tilde prefix unambiguously distinguishes parameter-count routing from exact model routing.

**Alternatives considered**:
- `param:27b`: Verbose, less intuitive
- `size:27b`: Could conflict with other size attributes
- `approx-27b`: Too long, not ergonomic in API calls
- Custom header/parameter instead of model name: Breaks OpenAI SDK compatibility; model name is the only field the SDK sends that we can repurpose

## R3: Parameter Tier Matching Algorithm

**Decision**: Configurable tolerance bands with ±20% default, mapping to discrete tiers

**Rationale**: A tier is defined by a center value and tolerance (e.g., tier "27b" = 21.6B–32.4B parameters). When a request specifies `~27b`, the proxy checks all providers whose model's parameter count falls within 27B ±20%. Tiers are configurable in the config file (allowing custom ranges like `~27b: [22b, 33b]`). This balances simplicity (no complex ML-based matching) with flexibility (users can define custom tiers).

**Algorithm**:
1. Parse request model name; if starts with `~`, extract parameter count
2. Find the tier whose center is closest to the requested count
3. Filter providers whose model parameter count is within the tier's tolerance band
4. Apply routing strategy among matching providers

**Alternatives considered**:
- Exact parameter count matching only: Too rigid; 27B models vary (e.g., Qwen2.5-27B is actually 27.09B)
- Fuzzy string matching on model names: Unreliable; different naming conventions across providers
- ML-based similarity: Massive overkill for this use case

## R4: Heartbeat Mechanism

**Decision**: HTTP-based heartbeat endpoint with configurable interval (default 30s) and timeout (default 90s = 3x interval)

**Rationale**: HTTP heartbeats are simple, work across NATs and firewalls (same protocol as the existing API), and don't require WebSocket infrastructure. The 3:1 timeout-to-interval ratio is a standard practice (allows 2 missed heartbeats before removal). Providers POST to `/v1/pool/heartbeat` with their provider ID; the proxy updates their last-seen timestamp. A background task (asyncio) sweeps the pool every interval to remove expired providers.

**Alternatives considered**:
- WebSocket persistent connection: More complex; requires connection management, reconnection logic
- gRPC bidirectional streaming: Adds dependency; overkill for simple liveness tracking
- MQTT: Requires separate broker; unnecessary infrastructure
- No heartbeat (poll-based): Higher latency in detecting provider failures; wastes resources

## R5: Routing Strategy

**Decision**: Pluggable routing strategies with "least-loaded" as default

**Rationale**: "Least-loaded" (route to the provider with fewest in-flight requests) provides the best latency for consumers and best load distribution across the pool. The strategy is pluggable via configuration, supporting round-robin, random, and least-loaded. This is configured per-tier in the config file.

**How least-loaded works**:
- Each provider tracks `active_requests` count (incremented on request start, decremented on completion)
- Router selects the provider with the lowest `active_requests` among eligible providers
- If tied, falls back to random selection among tied providers

**Alternatives considered**:
- Round-robin only: Simple but ignores provider capacity/load differences
- Random only: Even simpler but no load optimization
- Weighted by latency: Requires latency tracking infrastructure; complexity not justified for v1
- Consistent hashing: Useful for session affinity but not needed for stateless LLM inference

## R6: Provider Registration and Validation

**Decision**: Registration endpoint with synchronous validation probe, then heartbeat-based lifecycle

**Rationale**: When a provider registers (POST `/v1/pool/register`), the proxy immediately probes the provider's `/v1/models` endpoint to: (1) verify connectivity, (2) extract model name and parameter count metadata, (3) confirm the model is actually loadable. This validation is synchronous — the registration either succeeds or fails. Once registered, the provider enters the heartbeat lifecycle (heartbeat every 30s, timeout after 90s). The provider can also report its own parameter count during registration, which is cross-validated against the probe result.

**Alternatives considered**:
- No validation (trust provider metadata): Risk of misconfigured or malicious providers
- Async background validation: Delays pool availability; complex state management
- Manual registration only (config file): No dynamic pool; defeats the torrent-like purpose

## R7: Failover Strategy Within Tier

**Decision**: Retry with next available provider in the same tier, up to a configurable maximum (default: 3 attempts)

**Rationale**: When a provider fails mid-request (connection error, timeout, 5xx), the proxy retries the request with the next available provider in the same parameter tier. This mirrors the existing fallback chain pattern in the gateway but scoped to the pool's tier-based providers. A maximum retry limit prevents infinite loops when all providers in a tier are down.

**Alternatives considered**:
- Single attempt only: Poor reliability; doesn't leverage the pool's redundancy
- Circuit breaker pattern: More sophisticated but adds complexity; appropriate for v2
- Request queue with backpressure: Good for overload scenarios but adds significant complexity; v2 consideration

## R8: Discovery Endpoint Design

**Decision**: Simple GET `/v1/pool/tiers` returning available tiers and provider counts

**Rationale**: A single endpoint is sufficient for v1. It returns the list of active parameter tiers with the count of available providers per tier and estimated availability status. No pagination needed (limited number of tiers). This gives consumers the information they need to choose a parameter count before making a request.

**Response format**:
```json
{
  "tiers": [
    {
      "name": "~27b",
      "parameter_count": 27000000000,
      "tolerance": 0.2,
      "available_providers": 3,
      "status": "available"
    }
  ]
}
```

**Alternatives considered**:
- Multiple endpoints (tiers, providers, models): Over-engineering for v1
- SSE-based real-time updates: Useful but unnecessary for v1; polling is sufficient
- Full provider details in discovery: Security/privacy concern; consumers don't need provider IPs

## R9: Integration with Existing Gateway

**Decision**: Pool routing is a parallel routing mode that takes priority when model name starts with `~`

**Rationale**: The existing gateway routes by exact model name (`provider/model`). Pool routing activates when the model name starts with `~`. This means:
- `openai/gpt-4o` → existing routing (exact match)
- `~27b` → pool routing (parameter tier)
- `qwen2.5-27b` without prefix → existing default provider logic, OR pool routing if configured

This preserves full backward compatibility with the existing gateway while adding the pool feature as an overlay. The `~` prefix makes the routing mode explicit and unambiguous.

**Alternatives considered**:
- Separate endpoint for pool requests (e.g., `/v1/pool/chat/completions`): Breaks OpenAI SDK compatibility; requires custom client
- Header-based routing (e.g., `X-Pool-Mode: true`): Not supported by OpenAI SDK; requires custom client
- Config-based toggle (entire proxy is pool or gateway): Too rigid; doesn't allow mixed usage

## R10: Seed Providers from Configuration

**Decision**: Config file defines static "seed providers" that are always available; dynamic providers join via registration API

**Rationale**: The existing config format already defines providers. These become the "seed" providers that are always in the pool (they don't need heartbeats). Dynamic providers (registered via API) are temporary and heartbeat-governed. This hybrid approach ensures: (1) the pool always has some baseline capacity (from config), (2) dynamic providers can join and leave freely, (3) the existing config format and deployment model continues to work.

**Config additions**:
```yaml
pool:
  enabled: true
  heartbeat_interval: 30
  heartbeat_timeout: 90
  default_tolerance: 0.2
  routing_strategy: least_loaded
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
```

**Alternatives considered**:
- Dynamic-only (no seed providers): Pool starts empty; requires registration before any requests can be served
- Static-only (config only): No dynamic joining; defeats the torrent-like purpose
- Separate config file for pool: Adds operational complexity; better to extend existing config