# Research: CI Pipeline for Automated Tests

**Feature**: 002-ci-automated-tests
**Date**: 2026-08-22

## Research Tasks

### R1: GitHub Actions workflow structure for Python projects

**Decision**: Use a single workflow file (`ci.yml`) with two separate jobs: `unit-tests` and `e2e-tests`.

**Rationale**: 
- A single file keeps CI configuration centralized and easy to maintain.
- Separate jobs allow independent execution — unit tests run on every push, E2E tests run on pull requests.
- Jobs can share setup steps via YAML anchors or reusable workflows, but for simplicity at this scale, a single file is sufficient.
- GitHub Actions supports `concurrency` groups per PR to cancel in-progress runs.

**Alternatives considered**:
- Separate workflow files for unit and E2E tests: More modular, but harder to coordinate triggers and share configuration.
- Matrix strategy for multiple Python versions: Overkill since the project requires only Python >=3.12.

### R2: Dependency caching strategy for Python/pip in GitHub Actions

**Decision**: Use `actions/cache` with `pip` cache directory (`~/.cache/pip` on Linux) keyed on `requirements.txt` or `pyproject.toml` hash.

**Rationale**:
- The project uses `pyproject.toml` with `hatchling` build backend. Dependencies are declared there.
- `actions/setup-python` with `cache: 'pip'` provides built-in pip caching based on `requirements.txt` or `pyproject.toml`.
- This is the simplest, most idiomatic approach for GitHub Actions with Python projects.

**Alternatives considered**:
- Manual `actions/cache` step: More control but redundant since `setup-python` has built-in caching.
- `pip install --editable .` with caching: The project is installed in editable mode for development, but in CI we install normally.

### R3: Running pytest with coverage in CI

**Decision**: Use `pytest --cov=tproxy --cov-report=xml --cov-report=term-missing` and upload coverage to Codecov or use `coverage-report` artifact.

**Rationale**:
- `pytest-cov` is already a dev dependency in the project.
- `--cov-report=xml` produces Cobertura XML format, widely supported by coverage services.
- `--cov-report=term-missing` provides immediate terminal output with line numbers for failed tests.
- Coverage artifacts can be uploaded as GitHub Actions artifacts for download without requiring an external service.

**Alternatives considered**:
- Codecov/coveralls integration: Adds a third-party dependency; can be added later.
- Only terminal output: Loses detailed per-file coverage data for review.

### R4: Mocking external LLM API calls in E2E tests

**Decision**: Use `respx` (HTTP mocking for httpx) or `pytest-httpx` to mock all outbound HTTP calls to LLM providers during E2E tests. Alternatively, use the existing `ASGITransport` approach from `conftest.py` which bypasses real HTTP entirely.

**Rationale**:
- The project already uses `httpx.AsyncClient` with `ASGITransport` for testing (see `conftest.py`). This means E2E tests using the test client already bypass real HTTP.
- For integration tests that hit actual provider HTTP endpoints, mocking can be done with `respx` or `pytest-httpx`.
- No API keys needed in CI, making tests deterministic and free.

**Alternatives considered**:
- Using real API keys as GitHub Secrets: Non-deterministic, costs money, rate-limited, slow.
- Running a local mock server: More complex setup, harder to maintain.

### R5: E2E test organization and startup strategy

**Decision**: E2E tests live in `tests/e2e/` and use `ASGITransport` from the existing `conftest.py` to start the app in-process. No separate server process needed.

**Rationale**:
- The project's `conftest.py` already creates a FastAPI app via `create_app(config)` and wraps it in `ASGITransport`.
- This approach is faster and more reliable than starting a real uvicorn server in CI.
- It matches the existing test pattern and doesn't require port management or health checks in the workflow.

**Alternatives considered**:
- Starting uvicorn as a background service: Slower, requires port management, health check waiting, and cleanup. Unnecessary given the existing test infrastructure.
- Using Docker Compose in CI: Overkill for the current test approach; the app uses ASGITransport.

### R6: GitHub Actions concurrency and cancellation

**Decision**: Use `concurrency` with `group: ci-${{ github.ref }}` and `cancel-in-progress: true` for the E2E job. Unit tests use default behavior (no cancellation for push events).

**Rationale**:
- Cancelling in-progress runs on the same PR prevents wasted CI minutes.
- `github.ref` groups runs per branch/PR, so different PRs don't cancel each other.
- For push events to non-PR branches, we generally want all runs to complete.

**Alternatives considered**:
- Cancel all runs on new pushes: Too aggressive; push to `main` should always complete.
- No cancellation: Wastes CI minutes on superseded PR commits.

### R7: Manual workflow re-triggering

**Decision**: Use `workflow_dispatch` trigger in addition to `push` and `pull_request` events.

**Rationale**:
- `workflow_dispatch` allows manual triggering from the GitHub Actions UI.
- It's the standard, idiomatic way to enable re-runs in GitHub Actions.
- No additional configuration needed.

**Alternatives considered**:
- `repository_dispatch`: More complex, requires API call; better for cross-repo triggers.
- Re-run failed jobs only: Built into GitHub Actions UI for completed runs; `workflow_dispatch` covers the re-trigger-from-scratch case.

### R8: Test result reporting and status checks

**Decision**: Use `pytest` with `--junitxml` output plus GitHub Actions default status check behavior. Upload test results as artifacts.

**Rationale**:
- `--junitxml=results/test-results.xml` produces JUnit XML format, which GitHub Actions can parse natively for test annotations.
- Combined with `actions/upload-artifact`, test results and coverage are available for download.
- No additional GitHub Actions marketplace actions needed for basic reporting.

**Alternatives considered**:
- `dorny/test-reporter` action: Provides nicer UI in PR comments but adds a third-party action dependency.
- `pytest-github-actions-annotate-failures`: Useful for inline failure annotations; can be added later as an enhancement.

## Summary of Decisions

| # | Topic | Decision |
|---|-------|----------|
| R1 | Workflow structure | Single `ci.yml` with two jobs |
| R2 | Dependency caching | `actions/setup-python` with built-in pip cache |
| R3 | Coverage reporting | `pytest-cov` with XML + terminal reports, artifacts upload |
| R4 | Mocking external APIs | Use existing `ASGITransport` pattern; `respx` if needed |
| R5 | E2E test startup | In-process via `ASGITransport`, no separate server |
| R6 | Concurrency/cancellation | Per-PR concurrency group with cancel-in-progress |
| R7 | Manual re-trigger | `workflow_dispatch` trigger |
| R8 | Result reporting | JUnit XML + artifact upload; default status checks |