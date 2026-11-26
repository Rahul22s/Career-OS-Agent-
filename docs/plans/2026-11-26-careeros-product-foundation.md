# CareerOS Product Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn CareerOS into a safe, scalable job-search product by connecting discovery sources, supporting interchangeable LLM providers, and adding an approval-based application workflow.

**Architecture:** Keep the existing Flask app as a modular monolith while product boundaries settle. External collectors publish normalized job records to CareerOS; CareerOS owns candidate data, drafts, approvals, and audit events. Background discovery may be scheduled later, but external submission is never scheduled automatically.

**Tech Stack:** Python 3.9+, Flask, SQLite for development, PostgreSQL migration before multi-user launch, APScheduler, Ollama, Gemini SDK, Anthropic SDK.

---

## File map

- `services/job_import_service.py` — normalize discovery records from Job-Agent and Job_Radar.
- `services/llm_service.py` — select a local or cloud LLM without exposing keys.
- `database/schema.sql` and `database/db.py` — store applications, approval events, source provenance, and per-user data.
- `app.py` — versioned API routes and authorization boundary.
- `agents/` — match explanation, resume tailoring, and interview preparation.
- `tests/test_careeros.py` — end-to-end behavior for every public API.

### Task 1: Stabilize provider and discovery boundaries

- [x] Write failing integration tests for normalized imports and LLM-provider selection.
- [x] Verify they fail because the endpoint and provider factory are absent.
- [x] Add the Job-Agent import boundary and Ollama/Gemini/Claude provider factory.
- [x] Verify focused tests pass without an API key or a billable request.

### Task 2: Add source provenance and idempotent import

- [ ] Write a failing test that imports the same source record twice and asserts a single canonical job plus two source events.
- [ ] Add `job_sources` and `job_import_events` tables with a unique source URL key and immutable raw payload hash.
- [ ] Change `/api/jobs/import` to require a source run ID and record accepted, duplicate, and rejected rows.
- [ ] Run `python -m unittest discover -s tests -v`; expected: green with no model download in import tests.

### Task 3: Build the approval-based application queue

- [ ] Write failing tests for creating a draft, rejecting a missing resume version, approving once, and rejecting a second approval.
- [ ] Add `application_drafts`, `application_actions`, and `audit_events` tables. Store user ID, job ID, document version IDs, state, and timestamps.
- [ ] Implement `POST /api/v1/application-drafts`, `POST /api/v1/application-drafts/<id>/approve`, and `GET /api/v1/application-drafts`.
- [ ] Make approval create an immutable audit event; do not call a browser, email, or job platform from this endpoint.
- [ ] Run the focused approval tests and then the full suite.

### Task 4: Make matching explainable and truthful

- [ ] Write a failing test asserting each match explanation names matched skills, missing skills, source evidence, and a score version.
- [ ] Persist a `match_explanations` version with the profile and job revision used to calculate it.
- [ ] Reject generated resume claims that are not supported by the profile; return a review warning instead.
- [ ] Add an API endpoint that exposes the explanation alongside the score.
- [ ] Run matcher and optimizer tests with an unavailable LLM to verify deterministic fallback behavior.

### Task 5: Prepare for multi-user SaaS

- [ ] Write failing tests proving one user cannot list another user’s profile, jobs, drafts, or audit events.
- [ ] Introduce authenticated `users` and `workspaces`, migrate single-user data, and scope every query by workspace ID.
- [ ] Replace SQLite-only production configuration with a PostgreSQL URL option and migration runner; keep SQLite for local development.
- [ ] Add per-user provider configuration metadata without persisting raw provider keys.
- [ ] Run authorization tests plus a fresh-database migration test.

### Task 6: Measure outcomes and monetize

- [ ] Write failing tests for funnel metrics by job source and resume version.
- [ ] Store job status transitions and recruiter/interview/offer outcomes as events.
- [ ] Provide a dashboard API for application-to-interview and interview-to-offer conversion by source, role, and resume variant.
- [ ] Add feature entitlements: Free (tracker), Pro (unlimited drafts/connectors/analytics), and Coach (multi-candidate workspace).
- [ ] Run analytics, entitlement, and regression tests.

## Release gates

- No automated external submission path without explicit, logged per-application approval.
- No API key in source control, database, logs, or status response.
- No connector is marked production-ready until its source terms, failure behavior, deduplication, and rate limits are tested.
- Job_Radar work begins only after the repository is reachable.
