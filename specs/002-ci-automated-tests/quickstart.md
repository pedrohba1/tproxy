# Quickstart: CI Pipeline for Automated Tests

**Feature**: 002-ci-automated-tests
**Date**: 2026-08-22

## Prerequisites

- A GitHub repository with push access
- Python >=3.12 installed locally (for local test verification)
- The project's `pyproject.toml` with dev dependencies defined

## Validation Scenarios

### Scenario 1: Unit Tests Run on Push

**Goal**: Verify that pushing code to any branch triggers unit tests.

**Steps**:

1. Create a commit and push to a feature branch:
   ```bash
   git checkout -b test/ci-unit-tests
   git commit --allow-empty -m "test: trigger CI unit tests"
   git push origin test/ci-unit-tests
   ```

2. Go to the repository on GitHub → Actions tab

3. **Expected outcome**: A new workflow run titled "CI" appears with the `unit-tests` job running. The job completes successfully (green check) if all unit tests pass.

4. Click on the run → Download the `test-results` and `coverage-report` artifacts to verify they were produced.

### Scenario 2: E2E Tests Run on Pull Request

**Goal**: Verify that opening a PR targeting `main` triggers both unit and E2E tests.

**Steps**:

1. Open a pull request from a feature branch to `main`:
   ```bash
   gh pr create --title "test: CI E2E tests" --body "Testing CI pipeline"
   ```

2. Go to the PR page on GitHub

3. **Expected outcome**: Two status checks appear — "Unit Tests" and "E2E Tests". Both complete with green checks if tests pass.

4. On subsequent pushes to the same PR, older in-progress runs are cancelled (verify in Actions tab).

### Scenario 3: Manual Re-trigger

**Goal**: Verify that the workflow can be manually triggered.

**Steps**:

1. Go to the repository on GitHub → Actions tab → "CI" workflow

2. Click "Run workflow" button (appears because of `workflow_dispatch` trigger)

3. Select the branch and click "Run workflow"

4. **Expected outcome**: A new workflow run starts within seconds, running both unit and E2E test jobs.

### Scenario 4: Failed Test Reporting

**Goal**: Verify that test failures produce clear, actionable output.

**Steps**:

1. Intentionally introduce a failing test (e.g., add `assert False` to a test)

2. Push the commit and observe the CI run

3. **Expected outcome**: The failing job shows a red X. Expand the step logs to see:
   - The specific test name that failed
   - The assertion error message
   - The file and line number of the failure

4. The `test-results` artifact contains the JUnit XML with failure details.

### Scenario 5: Coverage Report Available

**Goal**: Verify that coverage reports are generated and downloadable.

**Steps**:

1. Trigger a CI run (push or manual)

2. After the `unit-tests` job completes, go to the run summary

3. **Expected outcome**: The `coverage-report` artifact is listed and downloadable. Extract it and verify:
   - `results/coverage.xml` exists (Cobertura XML format)
   - `results/htmlcov/index.html` exists (HTML coverage report)

## Local Validation (Before Pushing)

Before pushing to GitHub, verify locally that the test suite works:

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run unit tests with coverage (same as CI)
python -m pytest tests/unit/ tests/contract/ \
  --cov=tproxy \
  --cov-report=term-missing \
  -v

# Run E2E tests (same as CI)
python -m pytest tests/integration/ tests/e2e/ \
  -v
```

## Files Created

| File | Purpose |
|------|---------|
| `.github/workflows/ci.yml` | GitHub Actions CI workflow definition |
| `tests/e2e/__init__.py` | E2E test package marker |