# Contract: CI Workflow Trigger Interface

**Feature**: 002-ci-automated-tests
**Date**: 2026-08-22

## Overview

This contract defines the interface between the GitHub repository events and the CI pipeline. Since this feature is a CI configuration (not a library or API), the "contract" describes the expected inputs, triggers, and outputs of the workflow.

## Workflow Input Contract

### Triggers

| Trigger | Event | Branch Filter | Purpose |
|---------|-------|---------------|---------|
| push | Any push | `**` (all branches) | Run unit tests on every commit |
| pull_request | PR opened/synchronized | `main` branch only | Run unit + E2E tests before merge |
| workflow_dispatch | Manual | N/A | Allow manual re-triggering |

### Input Parameters (workflow_dispatch)

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| (none defined) | — | — | — | No custom inputs needed; re-runs with same config |

## Workflow Output Contract

### Status Checks

Each job produces a GitHub commit status check:

| Job | Check Name | Possible Values | Visible In |
|-----|------------|-----------------|------------|
| unit-tests | `Unit Tests` | success, failure, cancelled | PR checks, commit status |
| e2e-tests | `E2E Tests` | success, failure, cancelled | PR checks, commit status |

### Artifacts

| Artifact Name | Produced By | Contents | Retention |
|---------------|-------------|----------|-----------|
| `test-results` | unit-tests | JUnit XML reports (`results/unit-tests.xml`) | 30 days |
| `coverage-report` | unit-tests | Coverage XML (`results/coverage.xml`) + HTML (`results/htmlcov/`) | 30 days |
| `e2e-results` | e2e-tests | JUnit XML reports (`results/e2e-tests.xml`) | 30 days |

### Exit Codes

| Code | Meaning |
|------|---------|
| 0 | All tests passed |
| 1 | One or more tests failed |
| 2 | Test execution error (e.g., import failure, collection error) |

## Job Execution Contract

### Unit Tests Job

**Preconditions**:
- Python 3.12 environment available
- Project source code checked out
- Dependencies installed from `pyproject.toml`

**Execution**:
```bash
python -m pytest tests/unit/ tests/contract/ \
  --junitxml=results/unit-tests.xml \
  --cov=tproxy \
  --cov-report=xml:results/coverage.xml \
  --cov-report=term-missing \
  --cov-report=html:results/htmlcov
```

**Postconditions**:
- `results/unit-tests.xml` exists with test results
- `results/coverage.xml` exists with coverage data
- `results/htmlcov/` directory exists with HTML coverage report
- Job status reflects pass/fail of test suite

### E2E Tests Job

**Preconditions**:
- Python 3.12 environment available
- Project source code checked out
- Dependencies installed from `pyproject.toml`
- Application can be created via `create_app()` (in-process, no external server needed)

**Execution**:
```bash
python -m pytest tests/integration/ tests/e2e/ \
  --junitxml=results/e2e-tests.xml
```

**Postconditions**:
- `results/e2e-tests.xml` exists with test results
- Job status reflects pass/fail of test suite

## Dependency Contract

### Required GitHub Actions

| Action | Version | Purpose |
|--------|---------|---------|
| `actions/checkout` | v4 | Check out repository code |
| `actions/setup-python` | v5 | Set up Python 3.12 environment with pip caching |
| `actions/upload-artifact` | v4 | Upload test results and coverage reports |

### Required pip packages (dev dependencies)

| Package | Purpose |
|---------|---------|
| `pytest` | Test runner |
| `pytest-asyncio` | Async test support |
| `pytest-cov` | Coverage reporting |
| `httpx` | HTTP client for E2E tests |