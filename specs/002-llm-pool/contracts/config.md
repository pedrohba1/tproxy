# Configuration Contract: LLM Pool

**Feature**: 002-llm-pool
**Date**: 2026-08-22

## Overview

The LLM Pool extends the existing gateway configuration with a `pool` section. All existing configuration (server, providers, models, virtual_keys, fallbacks) continues to work unchanged. The `pool` section is optional — when absent or `enabled: false`, the proxy operates as a standard gateway only.

---

## Configuration File

### Pool Section (new)

Added to the top level of the existing YAML/JSON config:

```yaml
pool:
  enabled: true
  heartbeat_interval: 30
  heartbeat_timeout: 90
  default_tolerance: 0.2
  default_routing_strategy: least_loaded
  max_retries: 3
  request_timeout: 120
  drain_timeout: 30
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
  routing_rules:
    - tier: "~27b"
      strategy: least_loaded
      max_retries: 5
      timeout_seconds: 180
  seed_providers:
    - name: "local-qwen27"
      endpoint_url: "http://localhost:8000"
      model_name: "Qwen2.5-27B"
      parameter_count: 27000000000
      provider_type: "openai_compatible"
      capabilities: ["chat", "streaming"]
```

### Field Reference

#### pool (top-level)

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| enabled | boolean | no | `false` | Enable or disable pool mode |
| heartbeat_interval | integer | no | `30` | Expected seconds between provider heartbeats |
| heartbeat_timeout | integer | no | `90` | Seconds without heartbeat before removing provider |
| default_tolerance | float | no | `0.2` | Default ±tolerance for tier matching (0.2 = ±20%) |
| default_routing_strategy | string | no | `least_loaded` | Default strategy: `least_loaded`, `round_robin`, `random` |
| max_retries | integer | no | `3` | Default max retry attempts per request across providers |
| request_timeout | integer | no | `120` | Default timeout in seconds for requests to providers |
| drain_timeout | integer | no | `30` | Seconds to wait for in-flight requests when deregistering |
| tiers | TierConfig[] | no | `[]` | Defined parameter tiers (see below) |
| routing_rules | RoutingRuleConfig[] | no | `[]` | Per-tier routing overrides (see below) |
| seed_providers | SeedProviderConfig[] | no | `[]` | Static providers always in the pool (see below) |

#### TierConfig

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| name | string | yes | - | Tier identifier (e.g., `~27b`). Must start with `~` |
| parameter_count | integer | yes | - | Center parameter count (e.g., 27000000000 for ~27B) |
| tolerance | float | no | inherits `pool.default_tolerance` | Matching tolerance for this tier |

**Validation**:
- `name` must match pattern `^~\d+[bmk]?$` (e.g., `~27b`, `~7b`, `~70b`)
- `parameter_count` must be a positive integer
- `tolerance` must be between 0.0 and 1.0
- Tier names must be unique within the config

#### RoutingRuleConfig

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| tier | string | yes | - | Tier name this rule applies to (must match a TierConfig name) |
| strategy | string | no | inherits `pool.default_routing_strategy` | `least_loaded`, `round_robin`, `random` |
| max_retries | integer | no | inherits `pool.max_retries` | Max retry attempts for this tier |
| timeout_seconds | integer | no | inherits `pool.request_timeout` | Request timeout for this tier |

#### SeedProviderConfig

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| name | string | yes | - | Human-readable name |
| endpoint_url | string | yes | - | Base URL of the provider's API |
| model_name | string | no | auto-detected | Model name; probed from endpoint if not provided |
| parameter_count | integer | no | auto-detected | Approximate parameter count |
| provider_type | string | no | `openai_compatible` | `openai_compatible`, `ollama`, `vllm` |
| capabilities | string[] | no | auto-detected | Supported capabilities |

**Seed providers behavior**:
- Seed providers are validated at startup (like existing `providers`)
- They do NOT require heartbeats — they are always considered active
- They appear in the pool with `is_seed: true`
- They are removed only via config reload (not via deregistration API)
- If an endpoint URL is also listed in the existing `providers` section, the provider is treated as a seed provider (always available) rather than a dynamic one

---

## Environment Variable Overrides

All pool config values can be overridden via environment variables with the `TPROXY_POOL_` prefix:

| Environment Variable | Config Path | Example |
|---------------------|-------------|---------|
| `TPROXY_POOL_ENABLED` | pool.enabled | `true` |
| `TPROXY_POOL_HEARTBEAT_INTERVAL` | pool.heartbeat_interval | `30` |
| `TPROXY_POOL_HEARTBEAT_TIMEOUT` | pool.heartbeat_timeout | `90` |
| `TPROXY_POOL_DEFAULT_TOLERANCE` | pool.default_tolerance | `0.2` |
| `TPROXY_POOL_DEFAULT_ROUTING_STRATEGY` | pool.default_routing_strategy | `least_loaded` |
| `TPROXY_POOL_MAX_RETRIES` | pool.max_retries | `3` |
| `TPROXY_POOL_REQUEST_TIMEOUT` | pool.request_timeout | `120` |

Note: Tiers, routing rules, and seed providers cannot be set via environment variables (they require structured data). Use the config file for these.

---

## Interaction with Existing Config

### Providers Section

The existing `providers` section continues to work as-is for standard gateway routing (exact model names). Seed providers in `pool.seed_providers` are a separate concept:

- **`providers` section**: Used for standard gateway routing (exact model names like `openai/gpt-4o`). These are always available, configured statically.
- **`pool.seed_providers` section**: Used for pool routing (parameter-count-based like `~27b`). These are always available in the pool, but are also static.

A provider can appear in both sections if it serves dual purpose (exact model routing AND pool participation). The `endpoint_url` is the unique identifier — if the same URL appears in both, it's treated as a seed provider in the pool context.

### Models Section

The existing `models` section continues to work for standard routing. Pool routing does NOT use the `models` section — provider model information is discovered dynamically (from registration or endpoint probing).

### Fallbacks Section

The existing `fallbacks` section applies to standard routing only. Pool routing has its own retry logic (retry within the same tier, up to `max_retries`). These are independent systems.

### Virtual Keys

Virtual keys continue to work for authentication on ALL endpoints, including pool endpoints. If `virtual_keys` are configured, both the existing endpoints and the new pool endpoints require a valid virtual key.