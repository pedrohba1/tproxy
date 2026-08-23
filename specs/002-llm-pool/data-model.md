# Data Model: LLM Pool - Distributed Local LLM Sharing

**Feature**: 002-llm-pool
**Date**: 2026-08-22

## Entities

### Provider (Pool Member)

A node running a local LLM that has joined the pool.

| Field | Type | Description |
|-------|------|-------------|
| id | string (UUID) | Unique identifier for this provider session |
| name | string | Human-readable name for the provider |
| endpoint_url | string | Base URL of the provider's OpenAI-compatible API (e.g., `http://192.168.1.50:8000`) |
| model_name | string | Exact model name served by this provider (e.g., `Qwen2.5-27B`) |
| parameter_count | integer | Approximate parameter count of the model (e.g., 27000000000 for ~27B) |
| tier_name | string | Parameter tier this provider belongs to (e.g., `~27b`) |
| capabilities | string[] | Supported capabilities: `["chat", "streaming", "embeddings"]` |
| provider_type | string | Type of provider endpoint: `openai_compatible`, `ollama`, `vllm` |
| status | enum | `registering`, `active`, `unhealthy`, `draining`, `offline` |
| active_requests | integer | Current number of in-flight requests being processed |
| total_requests | integer | Lifetime request count for this provider session |
| registered_at | datetime | When this provider joined the pool |
| last_heartbeat_at | datetime | Timestamp of last received heartbeat |
| last_health_check_at | datetime | Timestamp of last successful health check |
| is_seed | boolean | Whether this is a static seed provider from config (true) or dynamic (false) |
| metadata | map | Arbitrary key-value metadata from the provider |

**Relationships**: A Provider belongs to exactly one ParameterTier (determined by parameter_count matching). Multiple Providers can belong to the same ParameterTier.

### ParameterTier

A grouping of models by approximate parameter count.

| Field | Type | Description |
|-------|------|-------------|
| name | string | Tier identifier (e.g., `~27b`) |
| parameter_count | integer | Center parameter count for this tier (e.g., 27000000000) |
| tolerance | float | Matching tolerance as a fraction (e.g., 0.2 for ±20%) |
| min_parameters | integer | Lower bound = parameter_count × (1 - tolerance) |
| max_parameters | integer | Upper bound = parameter_count × (1 + tolerance) |

**Relationships**: A ParameterTier has many Providers. Defined in config (static) or derived dynamically.

### ProviderSession

A temporary registration record for a dynamic provider, tied to heartbeat activity.

| Field | Type | Description |
|-------|------|-------------|
| id | string (UUID) | Unique session identifier |
| provider_id | string (UUID) | The provider this session belongs to |
| registered_at | datetime | When the session was created |
| last_heartbeat_at | datetime | Last heartbeat timestamp |
| heartbeat_count | integer | Total heartbeats received in this session |
| expires_at | datetime | When this session expires if no heartbeat received |
| ip_address | string | Source IP of the provider |

**Relationships**: A ProviderSession belongs to one Provider. Seed providers do not have sessions (they are permanent).

### PoolRoutingRule

Configuration that determines how requests are distributed within a tier.

| Field | Type | Description |
|-------|------|-------------|
| tier_name | string | Which tier this rule applies to |
| strategy | enum | `least_loaded`, `round_robin`, `random` |
| max_retries | integer | Maximum retry attempts across providers in the tier |
| timeout_seconds | float | Per-request timeout for providers in this tier |

**Relationships**: Each ParameterTier can have one PoolRoutingRule. Defaults from global pool config if not specified.

### PoolConfig

Top-level configuration for the pool feature.

| Field | Type | Description |
|-------|------|-------------|
| enabled | boolean | Whether pool mode is active |
| heartbeat_interval | integer | Expected heartbeat interval in seconds (default: 30) |
| heartbeat_timeout | integer | Seconds without heartbeat before removal (default: 90) |
| default_tolerance | float | Default ±tolerance for tier matching (default: 0.2) |
| default_routing_strategy | enum | Default routing strategy (default: `least_loaded`) |
| max_retries | integer | Default max retry attempts per request (default: 3) |
| tiers | ParameterTier[] | Defined parameter tiers |
| routing_rules | PoolRoutingRule[] | Per-tier routing rules (optional) |

## State Transitions

### Provider Lifecycle

```text
                         register()
                             |
                             v
                      [registering]
                             |
                      validate endpoint
                             |
                   +----success----+----failure---+
                   |                              |
                   v                              v
              [active]                         [offline]
                   |                              ^
          +--------+--------+                   |
          |        |        |                    |
    heartbeat   health     deregister()    session expires
    received    check         |             / heartbeat timeout
          |      fails        |                    |
          |        |          v                    |
          v        v    [draining]                  |
     [active]   [unhealthy]  |                     |
          |        |        | drain requests      |
          |        +--------+ complete             |
          |                 |                      |
          +--re-register---+----------------------+
```

**States**:
- `registering`: Provider submitted registration; endpoint validation in progress
- `active`: Provider is in the pool and accepting requests
- `unhealthy`: Provider failed health check; not receiving new requests; existing requests may complete
- `draining`: Provider is being removed; no new requests; waiting for in-flight requests to complete
- `offline`: Provider is removed from the pool

**Transitions**:
- `registering` → `active`: Endpoint validation succeeded
- `registering` → `offline`: Endpoint validation failed
- `active` → `unhealthy`: Health check failed
- `unhealthy` → `active`: Health check recovered
- `active` → `draining`: Explicit deregistration or session expiry detected
- `unhealthy` → `draining`: Explicit deregistration or session expiry
- `draining` → `offline`: All in-flight requests completed
- `offline` → `registering`: Provider re-registers (new session)

### Heartbeat Lifecycle

```text
provider                  proxy
   |                        |
   |--- heartbeat ---------->|
   |                        | update last_heartbeat_at
   |                        | reset expiry timer
   |                        |
   |... (interval passes) ...|
   |                        |
   |--- heartbeat ---------->|
   |                        |
   |                        |
   |... (no heartbeat) .....|
   |                        | timeout elapses
   |                        | transition to draining
   |                        | redistribute requests
```

## SQLite Schema Additions

### provider_sessions table

```sql
CREATE TABLE provider_sessions (
    id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    endpoint_url TEXT NOT NULL,
    model_name TEXT NOT NULL,
    parameter_count BIGINT NOT NULL,
    tier_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'registering',
    active_requests INTEGER NOT NULL DEFAULT 0,
    total_requests INTEGER NOT NULL DEFAULT 0,
    registered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_heartbeat_at DATETIME NOT NULL,
    last_health_check_at DATETIME,
    is_seed BOOLEAN NOT NULL DEFAULT 0,
    ip_address TEXT,
    metadata TEXT,  -- JSON blob
    FOREIGN KEY (provider_id) REFERENCES providers(id)
);

CREATE INDEX idx_provider_sessions_tier ON provider_sessions(tier_name, status);
CREATE INDEX idx_provider_sessions_status ON provider_sessions(status);
CREATE INDEX idx_provider_sessions_heartbeat ON provider_sessions(last_heartbeat_at);
```

**Note**: The `providers` table stores validated provider information (name, endpoint, model metadata). The `provider_sessions` table tracks the ephemeral session state. Seed providers have a permanent entry in `providers` but no corresponding `provider_sessions` row (or a permanent session with `is_seed = true`).

## Request Processing Flow

```text
Consumer Request (model: "~27b")
         |
         v
   Parse model name
         |
    starts with "~"?
    /          \
   YES          NO
    |            |
    v            v
 Pool Router   Existing Router
    |            |
    v            v
 Resolve tier  Resolve provider
 (find ~27b)   (find openai/gpt-4o)
    |            |
    v            v
 Select provider  Select provider
 (least_loaded)   (from config)
    |            |
    v            v
 Forward request  Forward request
    |            |
    v            v
 Normalize response  Normalize response
    |            |
    +----+-------+
         |
         v
   Return to consumer
```