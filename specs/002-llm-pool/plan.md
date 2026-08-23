# Implementation Plan: LLM Pool - Distributed Local LLM Sharing

**Branch**: `002-llm-pool` | **Date**: 2026-08-22 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-llm-pool/spec.md`

## Summary

Transform the existing LLM gateway (spec 001) into a torrent-like pool system where consumers request models by approximate parameter count (e.g., `~27b`) instead of exact model names, and the proxy routes requests to the best available provider from a dynamic pool. Providers join temporarily via heartbeat-based registration, and the proxy handles discovery, routing, failover, and OpenAI-compatible response normalization. This builds on the existing gateway infrastructure (FastAPI, providers, routing, auth) but adds pool management, parameter-tier-based routing, heartbeat lifecycle, and provider registration/deregistration.

## Technical Context

**Language/Version**: Python 3.12+ (existing project requirement)

**Primary Dependencies**: FastAPI, Uvicorn, httpx, Pydantic, Pydantic Settings, SQLAlchemy (async), aiosqlite, PyYAML (all existing)

**Storage**: SQLite (async via SQLAlchemy + aiosqlite) for request logs; in-memory pool state for active providers and sessions

**Testing**: pytest, pytest-asyncio, pytest-cov, httpx (ASGITransport for integration tests)

**Target Platform**: Linux server (Docker container)

**Project Type**: Web service (API gateway/proxy)

**Performance Goals**: <100ms proxy overhead, 500 concurrent requests, <5s discovery staleness

**Constraints**: Must maintain OpenAI API compatibility; must coexist with existing gateway features (virtual keys, fallback chains, cost tracking)

**Scale/Scope**: Initially ~27B parameter models; extensible to other tiers; designed for small-to-medium pools (10-100 providers)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constitution is in template state (no project-specific principles defined). No gates to enforce. Proceeding with default principles:

- **Architecture**: Extend existing codebase patterns (Pydantic models, provider adapters, FastAPI routers)
- **Quality**: Maintain test structure (unit/integration/contract) as established in spec 001
- **Simplicity**: Build on existing infrastructure rather than introducing new frameworks

## Project Structure

### Documentation (this feature)

```text
specs/002-llm-pool/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── api.md           # Pool API contracts
│   └── config.md        # Pool configuration contract
└── checklists/
    └── requirements.md  # Quality checklist
```

### Source Code (repository root)

```text
src/tproxy/
├── __init__.py
├── main.py                  # Updated: register pool routers, lifespan for heartbeat task
├── config.py                # Updated: load pool config section
├── auth.py                  # Existing: virtual key auth (unchanged)
├── logging.py               # Existing: request logging (unchanged)
├── models/
│   ├── __init__.py
│   ├── config.py            # Updated: add PoolConfig, ProviderRegistrationConfig
│   ├── request.py           # Updated: add parameter-count model format parsing
│   ├── response.py          # Updated: add pool discovery response models
│   └── pool.py              # NEW: Provider, ParameterTier, PoolState models
├── providers/
│   ├── __init__.py
│   ├── base.py              # Existing: add pool-aware health check
│   ├── openai.py            # Existing: unchanged
│   ├── anthropic.py         # Existing: unchanged
│   ├── gemini.py            # Existing: unchanged
│   └── custom.py            # Existing: unchanged (key for local LLM providers)
├── pool/
│   ├── __init__.py           # NEW: exports
│   ├── manager.py            # NEW: PoolManager - register/deregister/heartbeat/route
│   ├── router.py             # NEW: ParameterTierRouter - route by ~N parameter count
│   ├── heartbeat.py          # NEW: HeartbeatManager - track provider liveness
│   └── discovery.py          # NEW: DiscoveryService - list available tiers/providers
├── routing/
│   ├── __init__.py           # Existing: exports Router
│   ├── router.py             # Existing: model-based routing (updated: integrate with pool)
│   └── fallback.py          # Existing: fallback handler (unchanged)
├── api/
│   ├── __init__.py
│   ├── chat.py               # Updated: integrate pool routing for ~N model names
│   ├── embeddings.py         # Updated: integrate pool routing for ~N model names
│   ├── usage.py              # Existing: unchanged
│   ├── pool.py               # NEW: /v1/pool/* endpoints (register, deregister, heartbeat, discover)
│   └── admin.py              # NEW: /admin/pool/* endpoints (pool status, config reload)
└── db/
    ├── __init__.py
    ├── models.py             # Updated: add ProviderSession table
    └── session.py            # Existing: unchanged

tests/
├── conftest.py              # Updated: add pool fixtures
├── unit/
│   ├── __init__.py
│   ├── test_pool_manager.py  # NEW
│   ├── test_tier_router.py   # NEW
│   └── test_heartbeat.py     # NEW
├── integration/
│   ├── __init__.py
│   ├── test_pool_api.py      # NEW
│   └── test_pool_routing.py  # NEW
└── contract/
    ├── __init__.py
    └── test_pool_contract.py  # NEW
```

**Structure Decision**: Extends the existing single-project Python layout. New `pool/` package contains the core pool management logic. New `api/pool.py` exposes the pool endpoints. Models extend existing Pydantic schemas.

## Complexity Tracking

> No constitution violations. No complexity justifications needed.