# Shared Project Handoff — TestFlow (`v1.1.0`, Cycle 2)
# Shared Project Handoff — TestFlow (`v1.2.0`, Cycle 2)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.1.0` (Requirements Management & RTM Module Complete; Phase 12 Docker/PG16 awaiting WSL 2 reboot)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `ca4c2e0` prior to RTM commit)
**Current Version:** `1.2.0` (Manual Test Execution & Mixed Suites Complete; Phase 12 Docker/PG16 awaiting WSL 2 reboot)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `7798cb1` prior to Manual Execution commit)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **requirements management & live end-to-end Requirements Traceability Matrix (RTM)**, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **requirements management & live end-to-end RTM**, **interactive manual test execution with mixed-suite semantics**, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Cycle 2 — Requirements Management & RTM Module (`FR-045`–`FR-050`, Alembic `0009_requirements_rtm`) COMPLETE.** Replaced the honest `requirements_coverage.available = false` limitation with genuine database-backed many-to-many traceability (`Requirement → Test Case → Test Execution → Test Result → Defect`) integrated across Project Details, Test Cases, Dashboard, Analytics, and PDF/CSV Reports. Phase 12 live Docker/PG16 verification remains blocked on elevated `wsl --install --no-distribution` + Windows reboot.
**Cycle 2 — Manual Test Execution Module & Mixed Suite Semantics (`FR-051`–`FR-056`, Alembic `0010_manual_execution`) COMPLETE.** Replaced the passive `ManualSkipExecutor` stub with an interactive step-by-step manual testing workflow integrated with `TestRun` (`pending_manual`), RTM (`blocked_by_defect`), Analytics, Reports, and Defect Tracking. Also cleaned up the 6 frontend files that caused the `7798cb1` Frontend CI lint failure. Phase 12 live Docker/PG16 verification remains blocked on elevated `wsl --install --no-distribution` + Windows reboot.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@theme` tokens), React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages including `/requirements`).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), `google-genai==3.12.0` (default `gemini-4-hydrogen`), `reportlab==5.1.3`, Pytest + `pytest-cov` (`concurrency = ["greenlet", "thread"]`), `pip-audit 2.10.1`, Ruff, mypy (`79` `.py` files).
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable SQLAlchemy types (`Uuid`, `JSON`/`JSONB` variant) enabling async SQLite for tests and zero-Docker local demo (`21` ORM tables at Alembic head `0009_requirements_rtm`).
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@theme` tokens), React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), `google-genai==3.12.0` (default `gemini-4-hydrogen`), `reportlab==5.1.3`, Pytest + `pytest-cov` (`concurrency = ["greenlet", "thread"]`), `pip-audit 2.10.1`, Ruff, mypy (`83` `.py` files).
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable SQLAlchemy types (`Uuid`, `JSON`/`JSONB` variant) enabling async SQLite for tests and zero-Docker local demo (`24` ORM tables at Alembic head `0010_manual_execution`).
- **Deployment / Ops:** Git for Windows `2.56.1.2` (`D:\Git\cmd\git.exe`), Docker Desktop `4.103.0` (awaiting WSL 2), Dockerfiles, `docker-compose.yml` + `docker-compose.prod.yml`, `9` PowerShell scripts, GitHub Actions CI.

## 4. Approved Architectural Decisions (`docs/DECISIONS.md`)
- `ADR-001`–`ADR-011` unchanged: Layered Modular Monolith, FastAPI + SQLAlchemy 2 Async + Alembic + PostgreSQL, Strategy Pattern (`TestExecutor`), DIP (`AITestGenerator`), SSRF `URLGuard`, isolated CLI demo seeder, Argon2id + UUID v4, unidirectional dependencies, in-process async runner (`UVICORN_WORKERS=1`), in-memory JWT + `HttpOnly` refresh cookie (restored on mount).
- **Strict RTM Verification Policy (`classify_requirement_status`):** A requirement is **never** marked `verified` merely because a test case exists; every linked test case must have a latest result of `passed` AND `0` unresolved defects (`new`, `open`, `in_progress`, `retest`, `reopened`). Active coverage denominators exclude `status = 'deprecated'`.
- **Strict RTM Verification Policy:** A requirement is **never** marked `verified` merely because a test case exists; requires all linked tests' latest result = `passed` and `0` unresolved defects (`blocked` maps to `blocked_by_defect`).
- **Deterministic Manual Final Result Rule:** `1) Any step 'failed' → 'failed'`, `2) Else any step 'blocked' → 'blocked'`, `3) Else ≥ 1 step 'passed' and 0 'pending' → 'passed'`, `4) Else → 'skipped'`.
- **Mixed Suite Rule:** `ManualSkipExecutor` marks `actual_output.manual_pending = True`; `runner.py` sets `run.status = "pending_manual"` when `failed == 0`, `errors == 0`, and `manual_pending > 0`. Completing linked manual sessions calls `recalculate_parent_run()`.
- **No `python-multipart` Dependency:** Evidence uploads use raw `request.body()` + `X-Filename` / `Content-Type` headers + `?step_result_id=`, matching `defects.py`.

## 5. Completed Features
- **Requirements Management & Traceability Matrix (`FR-045`–`FR-050`, NEW):**
  - Unique per-project requirement IDs (auto `{KEY}-FR-{NNN}` / `{KEY}-NFR-{NNN}` or custom), title, description, FR/NFR categories, acceptance criteria, priority, MoSCoW, status (`draft`/`approved`/`in_progress`/`implemented`/`deprecated`), version, owner.
  - Many-to-many `requirement_test_cases` join table enforcing same-project links (`400` on cross-project attempt); deleting a requirement preserves linked test cases.
  - Dedicated `/requirements` page (dark monochrome theme) with **Traceability Matrix** tab, **Requirements Manager** CRUD tab, Link Test Cases modal, End-to-End Trace Chain modal, filters, search, formula-safe CSV + landscape A4 ReportLab PDF exports, and Metric Formulas panel.
  - **Full Integrations:** `ProjectDetailsPage` (`Requirements Verified` KPI + `Requirements & RTM` button), `TestCasesPage` (linked req badges + bidirectional multi-select checkboxes), `DashboardPage` (live RTM verified line), `AnalyticsPage` (`Live DB` card replacing `Unavailable`), `ReportsPage` + `report_exporter.py` (`1b. Requirements Traceability Coverage` in PDF/CSV), and `activity_logs`.
- **Previously Completed (`v1.0.0` + Cycle 2 QA):** Auth & RBAC (refresh-on-mount, Profile/Password in Settings), Projects/Suites/Cases (CSV import/export), Automated Execution Engine, API Testing Studio, Web Automation Builder (`13` actions, clean 2-row layout), 7-state Defect Tracker (Table + Kanban + attachments), AI Test Case Generator (offline `503` fallback), Live Analytics/Reports/Logs, `FormControls.tsx` (`useId()` accessibility auto-link added in this session).
- **Manual Test Execution Module (`FR-051`–`FR-056`, NEW):**
  - Start, pause, resume, cancel, complete, and retest manual sessions (`retest_of_session_id` lineage) displaying preconditions, expected summary, tester identity, and live `mm:ss` active timer (excluding paused idle time).
  - Step-by-step execution (`pending`/`passed`/`failed`/`blocked`/`skipped`), tester-entered actual result, step/session notes, and synthetic `manual_verify` step for zero-step test cases.
  - Magic-byte validated PNG/JPEG/WebP screenshot evidence (`5 MiB` cap, UUID storage path, authorized download/delete).
  - `Create Defect` directly from `failed`/`blocked` steps, copying step evidence into `defect_attachments`.
  - Mixed-suite UI on `/test-execution`: `Automated & Mixed Runs` + `Manual Execution` tabs, `Pending Manual` & `Awaiting Manual` badges, `Execute Manually` trigger, and interactive dark-mode modal.
- **Previously Completed (`v1.0.0`–`v1.1.0`):** Auth & RBAC, Projects/Suites/Cases (CSV import/export), Requirements & RTM (`FR-045`–`FR-050`, `0009_requirements_rtm`), Automated Execution Engine, API Testing Studio, Web Automation Builder (`13` actions), 7-state Defect Tracker, AI Test Case Generator (offline fallback), Live Analytics/Reports/Logs.

## 6. Pending Features / Deferred Backlog
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0009`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Minor QA Backlog (`docs/FUNCTIONAL_AUDIT.md`):** `QA-UX-001` (expected `401` console log on logged-out `/login`/`/register` refresh probe), `QA-A11Y-002` (`Dropdown.tsx` nested trigger role), `QA-UI-002` (API assertion placeholder truncation), `QA-UI-003` (decorative breadcrumb `<Star />`), `QA-SEC-006` (`pillow 13.0.0` `CVE-2026-137940`, unreachable), `QA-COV-001` (frontend `66.49%` stmts vs `70%` stretch target; branches already **`70.45%`**).
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0010`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Minor QA Backlog (`docs/FUNCTIONAL_AUDIT.md`):** `QA-UX-001` (expected `401` console log on logged-out `/login`/`/register`), `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` (`pillow 13.0.0` `CVE-2026-137940`, unreachable), `QA-COV-001` (frontend `67.34%` stmts vs `70%` stretch target; branches **`70.94%`**).
- **Optional SRS `Could Have` / Deltas:** Cron runs (`FR-026`), SSE logs (`FR-043`), optional read-only `Viewer` role (`QA-BUG-006`), JSON test-case import/export (`QA-BUG-007`), Firefox/WebKit, Redis/Celery worker queue.

## 7. Files Created (RTM Module)
- `backend/app/models/requirement.py`
- `backend/alembic/versions/0009_requirements_rtm.py`
- `backend/app/schemas/requirement.py`
- `backend/app/repositories/requirement_repo.py`
- `backend/app/services/requirement_service.py`
- `backend/app/services/rtm_exporter.py`
- `backend/app/api/v1/endpoints/requirements.py`
- `backend/tests/test_requirements_rtm.py`
- `frontend/src/lib/requirementsApi.ts`
- `frontend/src/features/requirements/RequirementsPage.tsx`
- `frontend/src/__tests__/RequirementsPage.test.tsx`
- `docs/assets/audit/06_rtm_matrix.png`, `07_rtm_trace_modal.png`, `08_analytics_rtm.png`
## 7. Files Created (Manual Test Execution Module)
- `backend/app/models/manual_execution.py`
- `backend/alembic/versions/0010_manual_execution.py`
- `backend/app/schemas/manual_execution.py`
- `backend/app/services/manual_execution_service.py`
- `backend/app/api/v1/endpoints/manual_execution.py`
- `backend/tests/test_manual_execution.py`
- `frontend/src/lib/manualExecutionApi.ts`
- `frontend/src/__tests__/ManualExecution.test.tsx`
- `docs/assets/audit/09_manual_execution_modal.png`

## 8. Files Modified (RTM Module)
- Backend: `app/models/enums.py`, `app/models/__init__.py`, `app/api/deps.py`, `app/api/v1/router.py`, `app/schemas/analytics.py`, `app/schemas/project.py`, `app/schemas/testing.py`, `app/repositories/project_repo.py`, `app/services/analytics_service.py`, `app/services/project_service.py`, `app/services/testing_service.py`, `app/services/report_exporter.py`, `app/api/v1/endpoints/analytics_reports.py`, `scripts/seed_demo.py` (idempotent 11 `[DEMO]` requirements & RTM links).
- Frontend: `src/App.tsx`, `src/components/layout/AppShell.tsx`, `src/components/ui/FormControls.tsx` (`useId()` fix for `Select`/`Textarea`), `src/lib/analyticsApi.ts`, `src/lib/workspaceApi.ts`, `src/features/dashboard/DashboardPage.tsx`, `src/features/analytics/AnalyticsPage.tsx`, `src/features/reports/ReportsPage.tsx`, `src/features/projects/ProjectDetailsPage.tsx`, `src/features/test-cases/TestCasesPage.tsx`, `src/__tests__/FunctionalPages.test.tsx`.
- Docs & Diagrams: `docs/SRS.md` (`v1.1.0`, `FR-045`–`FR-050`), `docs/ARCHITECTURE.md` (`v1.1.0`), `docs/API_SPECIFICATION.md` (`v1.1.0`, §2.9), `docs/METRICS_AND_REPORTS.md`, `docs/PROJECT_REPORT.md` (Appendix B), `diagrams/04_database_er.mmd` (`21` tables), `diagrams/02_backend_component.mmd`, `diagrams/README.md`, `docs/TEST_REPORT.md`, `docs/PROGRESS.md`, `docs/TASKS.md`, `docs/HANDOFF.md`.
## 8. Files Modified (Manual Execution + RTM Lint Cleanup)
- Backend: `app/models/enums.py`, `app/models/execution.py`, `app/models/__init__.py`, `app/api/deps.py`, `app/api/v1/router.py`, `app/executors/runner.py`, `app/services/analytics_service.py`, `app/services/requirement_service.py`.
- Frontend: `src/lib/executionApi.ts` (`pending_manual`, `blocked`), `src/features/test-execution/TestExecutionPage.tsx` (2-tab Manual Execution UI & modal + `NotificationTone` mapping), plus lint-cleaned RTM files (`FormControls.tsx`, `AnalyticsPage.tsx`, `DashboardPage.tsx`, `ProjectDetailsPage.tsx`, `ReportsPage.tsx`, `TestCasesPage.tsx`, `RequirementsPage.tsx`, `requirementsApi.ts`, `RequirementsPage.test.tsx`).
- Docs & Diagrams: `diagrams/04_database_er.mmd` (`24` tables), `diagrams/README.md`, `docs/API_SPECIFICATION.md` (§2.10 — 14 endpoints), `docs/SRS.md` (`FR-051`–`FR-056`), `docs/TEST_REPORT.md` (§12), `docs/PROGRESS.md`, `docs/TASKS.md`, `docs/HANDOFF.md`.

## 9. Database Changes
- **New Migration `0009_requirements_rtm`** (revises `0008_perf_indexes`, SQLite + PostgreSQL compatible):
  - `requirements` (table #20): `id`, `project_id`, `code` (unique per project), `title`, `description`, `category`, `acceptance_criteria`, `priority`, `moscow`, `status`, `version`, `owner_id`, `created_by`, `created_at`, `updated_at`, check constraints & `ix_requirements_filter`.
  - `requirement_test_cases` (table #21): composite PK `(requirement_id, test_case_id)`, `linked_by`, `linked_at`, indexed `test_case_id`.
- `seed_demo.py` `_ensure_sqlite_schema()` automatically creates both tables on fresh SQLite demo DBs and seeds 11 `[DEMO]` requirements idempotently (incl. verified, blocked_by_defect, failing, untested, deprecated).
- **New Migration `0010_manual_execution`** (revises `0009_requirements_rtm`, SQLite `batch_alter_table` + PostgreSQL compatible):
  - Extended `ck_test_runs_status_valid` with `'pending_manual'`.
  - Extended `ck_test_results_status_valid` with `'blocked'`.
  - Added `manual_execution_sessions` (#22), `manual_step_results` (#23), and `manual_evidence_attachments` (#24).

## 10. API Changes
Added **12 operations** under tag `"Requirements & Traceability"` (`/api/v1/projects/{id}/requirements`, `/matrix`, `/matrix/export.csv`, `/matrix/export.pdf`, `/requirements/{id}`, `/requirements/{id}/test-cases`, `/test-cases/{id}/requirements`). Updated `/analytics/summary.requirements_coverage`, `/projects/{id}/stats`, `/test-cases` (`linked_requirements`), and `/reports` PDF/CSV snapshots.
Added **14 REST endpoints** under tag `"Manual Execution"` (`POST/GET /projects/{id}/manual-sessions`, `GET /manual-sessions/{id}`, `PATCH /steps/{step_id}`, `PATCH /notes`, `POST /pause`, `POST /resume`, `POST /cancel`, `POST /complete`, `POST /retest`, `POST /evidence` [raw body + `X-Filename`], `GET/DELETE /manual-evidence/{id}`, `POST /steps/{step_id}/create-defect`).

## 11. Commands Executed
- Backend: `uv run --no-sync ruff format`, `ruff check`, `mypy app`, `alembic upgrade head --sql`, `pytest --cov=app`
- Frontend: `npm.cmd run format`, `eslint .`, `tsc -b --noEmit`, `vitest run --coverage`, `npm.cmd run build`
- Live E2E: `qa_rtm_browser.py` (isolated SQLite + `seed_demo.py` double-seed idempotency + `demo_target` `:8001` + FastAPI `:8000` + `vite preview` `:5173` + headless Playwright Chromium + server restart check)
- Backend: `uv run --no-sync ruff format`, `ruff check`, `mypy app`, `alembic upgrade head --sql`, `pytest --cov=app --cov-report=term-missing -q`
- Frontend: `npm.cmd run format`, `npm.cmd run lint`, `npx.cmd tsc -b --noEmit`, `npx.cmd vitest run --coverage`, `npm.cmd run build`
- Live E2E: `qa_manual_browser.py` (isolated SQLite + `seed_demo.py` + `demo_target` `:8001` + FastAPI `:8000` + `vite preview` `:5173` + headless Playwright Chromium + SQLite shutdown check)

## 12. Actual Test Results (`2026-12-23`)
- **Backend Static & DDL:** Ruff `0` errors, mypy `0` errors (`79` files), `alembic upgrade head --sql` **`0001 → 0009_requirements_rtm` OK**
- **Backend Pytest & Coverage:** **`45 passed, 12 warnings`** · **`87.7%` (`4,560 / 5,201` statements, displayed `88%`)** (`rtm_exporter.py` `99%`, `report_exporter.py` `98%`, `analytics_service.py` `93%`, `requirement_repo.py` `84%`, `requirement_service.py` `78%`, `requirement.py` schemas `99%`)
- **Backend Static & DDL:** Ruff `0` errors, mypy `0` errors (`83` files), `alembic upgrade head --sql` **`0001 → 0010_manual_execution` OK**
- **Backend Pytest & Coverage:** **`49 passed, 15 warnings`** · **`87.7%` (`5,070 / 5,784` statements, displayed `88%`)** (`manual_execution.py` model/schema `100%`, `manual_execution_service.py` `81%`, `runner.py` `86%`, `analytics_service.py` `93%`, `requirement_service.py` `78%`)
- **Frontend Static & Build:** Prettier/ESLint/`tsc -b` `0` errors; `vite build` **`313.00 kB` initial JS (`96.89 kB` gzip), `0` warnings**
- **Frontend Vitest & v8 Coverage:** **`3` files, `16/16` passed** · **`66.49%` stmts/lines · `70.45%` branches · `26.98%` funcs** (`RequirementsPage.tsx` `78.52%`, `AnalyticsPage.tsx` `97.07%`, `FormControls.tsx` `100%`)
- **Live Playwright RTM E2E (`qa_rtm_browser.py`):** **`10 / 10` PASS**, `0` failures, `0` page errors; verified CSV (`DEMOAPI-RTM.csv`) & PDF (`DEMOAPI-RTM.pdf`) downloads, browser refresh persistence, `Live DB` Analytics card, Project Details KPI/button, Test Cases linked badges, mobile `390×844` overflow `0`, and SQLite persistence after shutdown (`DEMOAPI-FR-005`).
- **Frontend Vitest & v8 Coverage:** **`4` files, `17/17` passed** · **`67.34%` stmts/lines · `70.94%` branches · `28.25%` funcs** (`TestExecutionPage.tsx` `62.31%` stmts / `71.33%` branch, `manualExecutionApi.ts` `55.90%` stmts / `83.33%` branch)
- **Live Playwright Manual E2E (`qa_manual_browser.py`):** **`10 / 10` PASS**, `0` failures, `0` page errors (`1` expected `401` on `/login` refresh probe); verified Pause/Resume, step failure, PNG evidence upload, Complete Session + Retest, Create Defect from failed step, reload history persistence, and SQLite shutdown persistence (`sessions=1, evidence=1, defects_created=2`).

## 13. Known Bugs / Warnings
- Existing Cycle 2 low-priority items remain logged in `docs/FUNCTIONAL_AUDIT.md` (`QA-UX-001`, `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` `pillow 13.0.0`, `QA-COV-001`).
- Non-blocking Pytest warnings (12): `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult` and `httpx` per-request `cookies=<...>` deprecation.
- Existing Cycle 2 low-priority items remain logged in `docs/FUNCTIONAL_AUDIT.md`.
- Non-blocking Pytest warnings (15): `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Phase 12 Docker/PG16 blocked on WSL 2 + reboot:** Elevated `wsl --install --no-distribution` + Windows reboot + launching Docker Desktop required before live PostgreSQL 16 `alembic upgrade head` (`0001→0009`), `pg_indexes`, `EXPLAIN ANALYZE`, and Docker backup/restore.
- **Phase 12 Docker/PG16 blocked on WSL 2 + reboot:** Elevated `wsl --install --no-distribution` + Windows reboot + launching Docker Desktop required before live PostgreSQL 16 `alembic upgrade head` (`0001→0010`), `pg_indexes`, `EXPLAIN ANALYZE`, and Docker backup/restore.

## 15. Security Concerns
- All RTM endpoints enforce `get_project_authorized` (`403` for non-members) and reject cross-project test-case links (`400`).
- RTM CSV neutralizes formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`); RTM PDF escapes all untrusted text via `_xml_escape`.
- All manual execution & evidence endpoints enforce `get_project_authorized` (`403` for non-members), magic-byte PNG/JPEG/WebP validation, `5 MiB` upload cap, UUID storage paths, and path-traversal protection.
- Residual items unchanged (`pillow 13.0.0` unreachable advisory, `UVICORN_WORKERS=1`, `COOKIE_SECURE=true` in HTTPS prod, `ALLOW_LOCAL_TARGETS=false` on public hosts).

## 16. Decisions Requiring User Approval
1. **WSL 2 install & reboot** to complete Phase 12 Docker/PG16 verification.
2. **SRS delta sign-off** (`QA-BUG-006` 3 roles vs 4; `QA-BUG-007` CSV vs JSON test-case export).

## 17. Recommended Next Task
1. Enable **WSL 2** (`wsl --install --no-distribution` in Admin PowerShell + reboot), open Docker Desktop, and run Phase 12 Docker/PG16 verification (`alembic upgrade head` `0001→0009`, `EXPLAIN ANALYZE`, backup/restore, smoke tests).
1. Enable **WSL 2** (`wsl --install --no-distribution` in Admin PowerShell + reboot), open Docker Desktop, and run Phase 12 Docker/PG16 verification (`alembic upgrade head` `0001→0010`, `EXPLAIN ANALYZE`, backup/restore, smoke tests).

---

*Note for AI assistants: On Windows, use `D:\Git\cmd\git.exe`, prefer `write_file` or assertion-checked Python scripts over parallel `edit_file` calls, and pass `--no-sync` to `uv run` when offline.*
