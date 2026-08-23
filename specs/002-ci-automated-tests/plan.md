# Implementation Plan: CI Pipeline for Automated Tests

**Branch**: `feature/002-ci-automated-tests` | **Date**: 2026-08-22 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-ci-automated-tests/spec.md`

## Summary

Create a GitHub Actions CI pipeline that automatically runs unit tests on every push and E2E tests on every pull request, with coverage reporting, dependency caching, and manual re-trigger support.

## Technical Context

**Language/Version**: Python >=3.12

**Primary Dependencies**: FastAPI, uvicorn, httpx, pytest, pytest-asyncio, pytest-cov

**Storage**: SQLite (via aiosqlite/SQLAlchemy async) — used for application state, not for CI artifacts

**Testing**: pytest with pytest-asyncio (async mode: auto), pytest-cov for coverage, httpx AsyncClient with ASGITransport for API-level E2E tests

**Target Platform**: Linux (Ubuntu runners on GitHub Actions)

**Project Type**: Web service (FastAPI-based LLM Gateway)

**Performance Goals**: Test suite completes within 5 minutes; individual test under 30s

**Constraints**: No real LLM API calls in CI (must mock external providers); no secrets leaked in logs; CI must be deterministic

**Scale/Scope**: Single workflow file with 2 jobs (unit tests, E2E tests); existing test directory structure (unit/, integration/, contract/)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution is not yet filled in (still template). No gates to evaluate. Proceeding with standard best practices:

| Principle | Status | Notes |
|-----------|--------|-------|
| No constitution defined | PASS | Constitution template is unfilled; no violations possible |

## Project Structure

### Documentation (this feature)

```text
specs/002-ci-automated-tests/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
└── tasks.md             # Phase 2 output (created by /speckit.tasks)
```

### Source Code (repository root)

```text
.github/
└── workflows/
    └── ci.yml           # GitHub Actions CI workflow

tests/
├── conftest.py          # Shared fixtures (already exists)
├── unit/                # Unit tests (already has __init__.py)
├── integration/         # Integration tests (already has __init__.py)
├── contract/            # Contract tests (already has __init__.py)
└── e2e/                 # E2E tests (to be created)
    └── __init__.py

src/
└── tproxy/              # Application source (unchanged)
```

**Structure Decision**: Single project structure. CI workflow file goes in `.github/workflows/ci.yml`. E2E tests will be organized under `tests/e2e/` alongside existing test directories.