# Tasks: CI Pipeline for Automated Tests

**Input**: Design documents from `/specs/002-ci-automated-tests/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Tests are included as this feature is specifically about creating automated tests and CI infrastructure.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the foundational CI workflow file and E2E test directory structure.

- [x] T001 Create `.github/workflows/` directory structure for GitHub Actions
- [x] T002 [P] Create E2E test package marker at `tests/e2e/__init__.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Create the base CI workflow configuration that all user stories depend on. This MUST be complete before any user story work can begin.

- [x] T003 Create base CI workflow file at `.github/workflows/ci.yml` with workflow name "CI", triggers for push (all branches), pull_request (main branch only), and workflow_dispatch per contracts/ci-workflow.md trigger specification
- [x] T004 Add concurrency configuration to `.github/workflows/ci.yml` with group `ci-${{ github.ref }}` and `cancel-in-progress: true` per research.md decision R6
- [x] T005 Add Python 3.12 environment setup step to `.github/workflows/ci.yml` using `actions/setup-python@v5` with pip caching per research.md decision R2

**Checkpoint**: Base workflow structure ready — triggers, concurrency, and Python environment configured. User story jobs can now be added.

---

## Phase 3: User Story 1 - Run Unit Tests on Every Push (Priority: P1) 🎯 MVP

**Goal**: Unit tests run automatically on every push to any branch, producing coverage reports and JUnit XML results.

**Independent Test**: Push a commit to any branch and verify that unit tests execute in GitHub Actions with pass/fail status and downloadable artifacts.

### Implementation for User Story 1

- [x] T006 [US1] Add `unit-tests` job to `.github/workflows/ci.yml` that runs on all triggers (push, pull_request, workflow_dispatch) with `ubuntu-latest` runner per data-model.md Job entity
- [x] T007 [US1] Add checkout step (`actions/checkout@v4`), Python setup step, and pip install step (`pip install -e ".[dev]"`) to the unit-tests job in `.github/workflows/ci.yml` per contracts/ci-workflow.md Unit Tests Job preconditions
- [x] T008 [US1] Add step to create `results/` directory and run unit tests with pytest in `.github/workflows/ci.yml`: `python -m pytest tests/unit/ tests/contract/ --junitxml=results/unit-tests.xml --cov=tproxy --cov-report=xml:results/coverage.xml --cov-report=term-missing --cov-report=html:results/htmlcov -v` per contracts/ci-workflow.md execution contract
- [x] T009 [US1] Add artifact upload steps to `.github/workflows/ci.yml` for unit-tests job: upload `results/unit-tests.xml` as `test-results` artifact and `results/coverage.xml` + `results/htmlcov/` as `coverage-report` artifact using `actions/upload-artifact@v4` per contracts/ci-workflow.md artifact specification
- [ ] T010 [US1] Verify local test execution matches CI by running `python -m pytest tests/unit/ tests/contract/ --cov=tproxy --cov-report=term-missing -v` and ensuring all existing tests pass locally before pushing

**Checkpoint**: At this point, pushing to any branch triggers unit tests with coverage and artifact reporting. User Story 1 is fully functional and independently testable.

---

## Phase 4: User Story 2 - Run End-to-End Tests on Pull Requests (Priority: P2)

**Goal**: E2E tests run automatically on every pull request targeting main, using in-process app startup via ASGITransport (no external server needed).

**Independent Test**: Open a pull request targeting main and verify that E2E tests execute against the application with pass/fail status.

### Implementation for User Story 2

- [x] T011 [US2] Add `e2e-tests` job to `.github/workflows/ci.yml` that runs on pull_request (main branch only) and workflow_dispatch, with `ubuntu-latest` runner per data-model.md Job entity and contracts/ci-workflow.md trigger specification
- [x] T012 [US2] Add checkout step (`actions/checkout@v4`), Python setup step, and pip install step (`pip install -e ".[dev]"`) to the e2e-tests job in `.github/workflows/ci.yml` per contracts/ci-workflow.md E2E Tests Job preconditions
- [x] T013 [US2] Add step to create `results/` directory and run E2E tests with pytest in `.github/workflows/ci.yml`: `python -m pytest tests/integration/ tests/e2e/ --junitxml=results/e2e-tests.xml -v` per contracts/ci-workflow.md execution contract
- [x] T014 [US2] Add artifact upload step to `.github/workflows/ci.yml` for e2e-tests job: upload `results/e2e-tests.xml` as `e2e-results` artifact using `actions/upload-artifact@v4` per contracts/ci-workflow.md artifact specification
- [x] T015 [US2] Create a basic E2E test at `tests/e2e/test_health_endpoint.py` that verifies the `/health` endpoint returns a successful response, using the existing `client` and `auth_headers` fixtures from `tests/conftest.py`
- [x] T016 [US2] Create a basic E2E test at `tests/e2e/test_chat_completions.py` that verifies the `/v1/chat/completions` endpoint returns a valid response structure, mocking external LLM API calls using `respx` or `httpx` mock transport per research.md decision R4

**Checkpoint**: At this point, opening a PR targeting main triggers both unit tests and E2E tests. User Story 2 is fully functional and independently testable alongside US1.

---

## Phase 5: User Story 3 - View Test Results and Coverage (Priority: P3)

**Goal**: Test results are visible as GitHub status checks and coverage reports are downloadable as artifacts.

**Independent Test**: Run the CI pipeline and verify that status checks appear on commits/PRs and coverage artifacts are downloadable.

### Implementation for User Story 3

- [x] T017 [US3] Verify that GitHub Actions automatically creates status checks for `unit-tests` and `e2e-tests` jobs by pushing a commit and checking the commit status in the GitHub UI — this is built-in behavior requiring no additional configuration per contracts/ci-workflow.md status check contract
- [x] T018 [US3] Add `pytest-github-actions-annotate-failures` action to `.github/workflows/ci.yml` in the unit-tests job after the pytest step, to provide inline failure annotations in the GitHub Actions run summary per research.md decision R8 enhancement
- [x] T019 [US3] Add `pytest-github-actions-annotate-failures` action to `.github/workflows/ci.yml` in the e2e-tests job after the pytest step, for consistent failure reporting across both jobs
- [ ] T020 [US3] Verify artifact download by triggering a workflow run, downloading the `coverage-report` and `test-results` artifacts from the GitHub Actions run summary page, and confirming they contain the expected files per quickstart.md Scenario 5

**Checkpoint**: All user stories complete. Test results appear as status checks, coverage reports are downloadable, and failures are annotated inline.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Final improvements and validation across all stories.

- [x] T021 [P] Add `respx` as a dev dependency in `pyproject.toml` under `[project.optional-dependencies] dev` if not already present, for mocking HTTP calls in E2E tests per research.md decision R4
- [ ] T022 Run the full quickstart.md validation: push a commit to verify unit tests trigger, open a PR to verify E2E tests trigger, manually trigger via workflow_dispatch, and verify all artifacts and status checks per quickstart.md Scenarios 1-5
- [x] T023 [P] Add `.github/workflows/ci.yml` to the `.gitignore` exemption list if needed (verify it is not being ignored) in `.gitignore`
- [ ] T024 Verify concurrency behavior: push multiple commits to the same PR and confirm that older in-progress runs are cancelled per spec.md edge case FR-005

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Foundational — can start after Phase 2
- **US2 (Phase 4)**: Depends on Foundational — can start after Phase 2 (parallel with US1 possible)
- **US3 (Phase 5)**: Depends on US1 and US2 being functionally complete (needs both jobs to exist for status checks)
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: Depends on Phase 2. No dependency on other user stories.
- **US2 (P2)**: Depends on Phase 2. Integrates with US1 (shares workflow file) but independently testable.
- **US3 (P3)**: Depends on US1 and US2 being implemented (needs both jobs for full status check visibility).

### Within Each User Story

- Setup steps before implementation steps
- Job creation before steps within the job
- Test execution step before artifact upload step
- Local verification before pushing to remote

### Parallel Opportunities

- T001 and T002 can run in parallel (different directories)
- T015 and T016 can run in parallel (different test files)
- T017 and T018/T019 can run in parallel (verification vs configuration)
- T021, T023 can run in parallel (different files)

---

## Parallel Example: User Story 1

```bash
# These can be launched together (different concerns, same file but additive):
Task: "Add unit-tests job to ci.yml"
Task: "Add checkout, Python setup, and pip install steps"
# Then sequentially:
Task: "Add pytest execution step"
Task: "Add artifact upload steps"
Task: "Verify locally before pushing"
```

## Parallel Example: User Story 2

```bash
# These can be launched together (different files):
Task: "Create test_health_endpoint.py in tests/e2e/"
Task: "Create test_chat_completions.py in tests/e2e/"
# Then after both are ready:
Task: "Add e2e-tests job and steps to ci.yml"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (create directories)
2. Complete Phase 2: Foundational (base workflow structure)
3. Complete Phase 3: User Story 1 (unit tests on push)
4. **STOP and VALIDATE**: Push a commit, verify unit tests run in CI, check artifacts
5. The CI pipeline is now functional for the most critical use case

### Incremental Delivery

1. Setup + Foundational → Base workflow ready
2. Add US1 → Unit tests run on every push → **MVP!**
3. Add US2 → E2E tests run on PRs → Enhanced coverage
4. Add US3 → Status checks and annotations visible → Full visibility
5. Polish → Respx dependency, full validation, concurrency test

### Parallel Team Strategy

With multiple developers:
1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: US1 (unit-tests job)
   - Developer B: US2 (e2e-tests job + E2E test files)
3. US1 and US2 modify the same file (`ci.yml`), so coordinate via sequential PRs or merge US1 first

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- The CI workflow file (`.github/workflows/ci.yml`) is the primary deliverable — most tasks modify this single file
- E2E tests use in-process `ASGITransport` (no separate server startup needed) per research.md R5
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts (coordinate ci.yml edits sequentially)