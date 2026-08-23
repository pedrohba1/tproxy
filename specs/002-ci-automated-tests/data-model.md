# Data Model: CI Pipeline for Automated Tests

**Feature**: 002-ci-automated-tests
**Date**: 2026-08-22

## Overview

This feature is a CI pipeline configuration (YAML workflow file), not a data-heavy application feature. The "data model" here describes the structural entities that make up the CI configuration and their relationships.

## Entities

### Workflow

The top-level GitHub Actions workflow entity.

| Field | Type | Description |
|-------|------|-------------|
| name | string | Display name in GitHub Actions UI: "CI" |
| triggers | list[Trigger] | Events that activate the workflow |
| concurrency | ConcurrencyConfig | Controls run cancellation behavior |
| jobs | list[Job] | The jobs that execute when triggered |

### Trigger

Defines when the workflow runs.

| Field | Type | Description |
|-------|------|-------------|
| push | PushConfig | Runs on push to any branch |
| pull_request | PullRequestConfig | Runs on PRs targeting main |
| workflow_dispatch | none | Enables manual re-triggering |

### PushConfig

| Field | Type | Description |
|-------|------|-------------|
| branches | list[string] | `["**"]` — all branches |

### PullRequestConfig

| Field | Type | Description |
|-------|------|-------------|
| branches | list[string] | `["main"]` — target branch filter |

### ConcurrencyConfig

| Field | Type | Description |
|-------|------|-------------|
| group | string | Identifier grouping runs: `ci-${{ github.ref }}` |
| cancel_in_progress | boolean | `true` — cancel older runs on same ref |

### Job

A single execution unit within the workflow.

| Field | Type | Description |
|-------|------|-------------|
| name | string | Human-readable job name |
| runs_on | string | Runner OS: `ubuntu-latest` |
| python_version | string | Python version: `"3.12"` |
| steps | list[Step] | Ordered list of actions to execute |
| artifacts | list[Artifact] | Files to persist after execution |

### Step

An individual action within a job.

| Field | Type | Description |
|-------|------|-------------|
| name | string | Human-readable step name |
| uses | string? | GitHub Action to reference (e.g., `actions/checkout@v4`) |
| run | string? | Shell command to execute |
| with | map | Input parameters for the action |

### Artifact

A file or directory to upload after job completion.

| Field | Type | Description |
|-------|------|-------------|
| name | string | Artifact name (e.g., `coverage-report`, `test-results`) |
| path | string | File path or glob pattern |
| retention_days | integer | How long to keep the artifact |

## Relationships

```
Workflow 1──* Trigger
Workflow 1──1 ConcurrencyConfig
Workflow 1──* Job
Job 1──* Step
Job 1──* Artifact
```

## Validation Rules (from Requirements)

- FR-001: Unit test job MUST be triggered on every push (all branches)
- FR-002: E2E test job MUST be triggered on pull_request to main
- FR-004: Workflow MUST include `workflow_dispatch` trigger
- FR-005: Concurrency group MUST cancel in-progress runs on same ref
- FR-006: Unit test job MUST produce coverage artifact
- FR-007: Job MUST use Python >=3.12 environment
- FR-008: Job MUST install dependencies before running tests
- FR-010: Job MUST use pip caching for dependency installation

## State Transitions

Not applicable — this is a declarative configuration, not a stateful system.