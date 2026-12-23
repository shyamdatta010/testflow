# Task Backlog — TestFlow

**Last Updated:** 2026-12-22 (`v1.0.0`)  
**Legend:** `[x]` Done | `[~]` In Progress | `[ ]` Pending | `[!]` Blocked

---

## Phase 1: Requirements, Scaffold & Baseline Docs (Week 1)
- [x] `T-001` Inspect workspace and Windows 11 local toolchain (`node`, `npm`, `python`, `uv`, `git`, `docker`, `psql`).
- [x] `T-002` Create and approve comprehensive implementation plan.
- [x] `T-003` Scaffold project directory at `C:\Users\shyam\.gemini\antigravity\scratch\testflow` with `.gitignore` and `.env.example`.
- [x] `T-004` Create all 12 baseline project documentation files (`AGENTS.md`, `README.md`, and 10 files under `docs/`).
- [x] `T-004b` Upgrade `docs/SRS.md` to full IEEE 29148-inspired specification (`FR-001`–`FR-044`, `NFR-001`–`NFR-017`, MoSCoW, UCs, ACs, RTM, Feasibility, Risks).
- [x] `T-005` Archive reference GUI image (`design/reference-gui.jpg`, `docs/assets/reference-gui.jpg`) and lock exact theme tokens in `docs/GUI_GUIDELINES.md`.
- [x] `T-005b` Complete modular monolith architecture (`docs/ARCHITECTURE.md v1.0.0`), 16 Mermaid diagrams in `diagrams/`, dependency matrix, security boundaries & `ADR-008`/`ADR-009`.
- [x] `T-006` Installed **Git for Windows `2.56.1.2`** (`D:\Git\cmd\git.exe`) and safely attached local workspace to `origin/main` (`git reset --mixed origin/main`, zero force-push).
- [!] `T-007` Install **Docker Desktop (WSL 2)** or native **PostgreSQL 16/17**. *(Blocked: `docker` and `psql` not installed on host)*
- [x] `T-008` Server-generated PDF report export implemented via pure-Python ReportLab (`0007_report_format_pdf.py`).

## Phase 2: Architecture & Foundation Setup (Week 2)
- [x] `T-010` Add `docker-compose.yml` + `docker-compose.prod.yml` and `database/init/01_extensions.sql`.
- [x] `T-011` Initialize `backend/` with `uv` (Python 3.12), FastAPI app factory, `pydantic-settings`, JSON/text redacted logging, JSON error envelope, `/api/v1/health/live`, `/api/v1/health/ready`.
- [x] `T-012` Configure SQLAlchemy 2 async engine/base mixins and async Alembic migration env.
- [x] `T-013` Initialize `frontend/` with Vite 6 + React 19 + TypeScript + Tailwind CSS v4 + ESLint + Prettier + Vitest + Playwright E2E.
- [x] `T-014` Apply exact GUI theme tokens from `docs/GUI_GUIDELINES.md` into `frontend/src/index.css` and build dark layout shell.
- [x] `T-015` Add `.github/workflows/ci.yml` and Windows PowerShell scripts (`check-env.ps1`, `start-dev.ps1`, `stop-dev.ps1`).
- [x] `T-015b` Build complete 16-page frontend interface using locked design system and reusable UI library.
- [!] `T-016` Verify live PostgreSQL connectivity (`alembic upgrade head` + `EXPLAIN ANALYZE` + `/health/ready` → `200`). *(Blocked on `T-007`)*

## Phase 3: Authentication & RBAC (Week 3)
- [x] `T-020` Implement ORM models, migration `0001_initial_schema`, Argon2id hashing, JWT access & SHA-256 hashed refresh token utilities.
- [x] `T-021` Build `/auth/*`, `/users` (admin RBAC), and `/projects/*` endpoints with cross-user project isolation (`admin`, `tester`, `developer`).
- [x] `T-022` Build frontend `AuthProvider`, `authApi.ts`, connected `LoginPage`/`RegisterPage`, and `AppShell` Sign Out / user menu.
- [x] `T-023` Write Pytest & Vitest auth/RBAC tests covering success, failures, refresh rotation, logout revocation, and isolation.

## Phase 4: Projects, Test Suites & Test Cases (Weeks 4–5)
- [x] `T-030` Projects API (edit, archive, stats, activity, enriched members) & live-connected `ProjectsPage`/`ProjectDetailsPage`.
- [x] `T-031` Test Suites & Test Cases models (`category`, `execution_type`), migration `0002_test_case_category_exec`, CRUD API, duplicate, search/filter/sort/pagination, suite run history.
- [x] `T-032` CSV export (with formula-injection protection) & CSV import endpoints *(paired with versioned JSON `1.0` in `T-115`)*.
- [x] `T-033` Connected frontend `TestSuitesPage` and `TestCasesPage` (with inline step editor & CSV upload/download) to live FastAPI APIs.
- [x] `T-034` Pytest & Vitest integration tests for projects/suites/cases.

## Phase 5: Automated API Test Runner & Studio (Week 6)
- [x] `T-040` Define `TestExecutor` base interface (Strategy Pattern), strict allowlists, and `url_guard.py` SSRF protection.
- [x] `T-041` Implement shared `http_runner.py` & `ApiTestExecutor` (`httpx` async) with 5 assertions, `1 MiB` truncation, and redacted logs.
- [x] `T-042` Implement background run orchestrator (`runner.py`), `runs.py` endpoints (`202`, cancel, retry-failed), and authorized `GET /artifacts/{id}`.
- [x] `T-043` Implement `0003_api_testing_tables`, collections, saved requests, sanitized history, save-as-test-case & `ApiTestingPage.tsx`.
- [x] `T-044` Integration tests (`test_execution_engine.py`, `test_api_testing.py`).

## Phase 6: Automated Web Test Runner (Week 7)
- [x] `T-050` Verified Playwright launching system Chrome cleanly on Windows 11.
- [x] `T-051` Implement `0004_web_step_timeout`, `web_actions.py` (`13` validated actions), `PlaywrightWebExecutor` (isolated `BrowserContext`, route guard, screenshots).
- [x] `T-052` Build low-code `WebAutomationPage.tsx` and step-by-step screenshot/log preview modal in `TestExecutionPage.tsx`.
- [x] `T-053` Verified full Playwright flows against controlled `backend/demo_target/app.py` (`/login`, `/playground`, `/playground/summary`).

## Phase 7: Defect Management (Week 8)
- [x] `T-060` Upgrade `defects` (7-state lifecycle), add `defect_attachments` (`0005_defect_module_upgrade`), and `DefectStateMachine`.
- [x] `T-061` Implement Defect CRUD, `/transition`, comments, activity history, magic-byte screenshot uploads, and two-step auto-draft from failed results.
- [x] `T-062` Connect `BugTrackerPage.tsx` (Table + 7-column Kanban, filters, attachments) & `TestExecutionPage.tsx` Create Defect modal.
- [x] `T-063` Exhaustive `7×7 = 49` pair decision-table tests & integration tests (`test_defects.py`).

## Phase 8: AI Test Case Generator (Week 9)
- [x] `T-070` Define `AITestGenerator` protocol & `GeminiTestGenerator` (`google-genai==3.12.0`, `gemini-4-hydrogen`, `store=False`, JSON Schema).
- [x] `T-071` Implement `0006_ai_generation_jobs`, sliding-window rate limiter (`10/60s`), generation & human-approved import endpoints, honest `503`/`429`/`502`.
- [x] `T-072` Connect `AiTestGeneratorPage.tsx` (EP/BVA toggles, edit/approve modal, offline fallback banner).
- [x] `T-073` Unit & integration tests with mocked `AITestGenerator` (`test_ai_generator.py`).

## Phase 9: Analytics & Reporting (Week 10)
- [x] `T-080` Live SQL aggregation endpoints (`/analytics/summary`, `/activity-logs`) with zero fabricated coverage scores.
- [x] `T-081` ReportLab A4 PDF (`0007_report_format_pdf`) + formula-safe CSV exporter (`report_exporter.py`).
- [x] `T-082` Connect `DashboardPage.tsx`, `AnalyticsPage.tsx`, `ReportsPage.tsx`, and `ActivityLogsPage.tsx` to live APIs.

## Phase 10: QA, Security, Performance & Containerization (Week 11)
- [x] `T-090` Harden `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `docker-compose.prod.yml`, `.env.production.example`. *(Live image build awaits `T-007`)*
- [x] `T-091` Independent Senior QA audit (`docs/TEST_REPORT.md`, 13 test types, `QA-BUG-001`–`004` fixed, `71.9%` coverage).
- [x] `T-092` 12-domain security & 7-domain performance audits (`SEC-001`–`005`, `PERF-001`–`004`, `0008_perf_indexes`, −67% JS bundle, 0 mobile overflows).

## Phase 11: Final Demo, Deployment & Academic Documentation (Week 12)
- [x] `T-100` Idempotent `[DEMO]` data seeder (`backend/scripts/seed_demo.py`) + Windows 11 scripts (`install.ps1`, `migrate.ps1`, `start-demo.ps1`, `start-prod-local.ps1`, `backup.ps1`, `restore.ps1`).
- [x] `T-101` Finalize `docs/DEPLOYMENT.md`, `README.md` (with 6 live screenshots), `docs/PROJECT_REPORT.md` (26 sections), `docs/VIVA_QA.md` (50 Q&A), `docs/PROGRESS.md`, `docs/HANDOFF.md`.

## Cycle 2: Functional Audit & Environment Hardening

- [x] `T-125` Cross-browser execution, installation checks, configurable viewports, per-engine results, comparisons, analytics, exports and controlled Chromium/Firefox/WebKit tests.
- [x] `T-110` Independent live Playwright functional audit (`26/26` PASS), fixed `QA-FUNC-001`–`004`, `QA-A11Y-001`, `QA-UI-001`, installed `@vitest/coverage-v8@2.1.9` & `pip-audit 2.10.1`, measured backend `87.5%` & frontend `65.38%` coverage (`docs/FUNCTIONAL_AUDIT.md`).
- [x] `T-112` Implement Requirements Management & Requirements Traceability Matrix (`FR-045`–`FR-050`, `0009_requirements_rtm`, 21 tables, strict verification metrics, CSV/PDF export, full UI/Analytics/Reports integration, `FormControls.tsx` `useId()` fix, `45/45` Pytest / `16/16` Vitest / `10/10` live RTM E2E).
- [x] `T-113` Implement Manual Test Execution module & fix mixed-suite semantics (`FR-051`–`FR-056`, `0010_manual_execution`, 24 tables, 14 REST endpoints, raw-body evidence upload, pause/resume timer, deterministic final result, defect filing with copied evidence, retest lineage, `pending_manual` mixed runs, `49/49` Pytest / `17/17` Vitest / `10/10` live browser E2E).
- [x] `T-114` Implement read-only `Viewer` role & close `QA-BUG-006` (`0011_viewer_role`, global + project-level `ensure_project_write_access`, `ForbiddenState`, `/analytics/summary?project_id=` `403` fix, demo viewer `DEMOSHOP` only, `51/51` Pytest `88.7%` / `19/19` Vitest / `10/10` live browser E2E).
- [x] `T-116` Audit & upgrade Gemini AI Test Case Generator (`v1.5.0`: `google-genai 3.12.0`, `gemini-helium` default, flat JSON schema, `decision_table` + `state_transition`, requirement-linked RTM persistence, duplicate detection, distinct `502`/`503`/`504`/`429` errors, `56/56` Pytest `89%` / `22/22` Vitest / `7/7` offline E2E). *(Live API test awaits user local `GEMINI_API_KEY` + approval)*
- [!] `T-111` Complete Phase 12 Docker image builds, PostgreSQL 16 `alembic upgrade head` (`0001→0011`), `EXPLAIN ANALYZE`, and Docker backup/restore. *(Blocked on elevated `wsl --install --no-distribution` + Windows reboot)*

## Optional Future Enhancements
- [x] `T-110` *(Resolved via `T-114`)* Read-only `Viewer` role (`QA-BUG-006` **CLOSED**).
- [x] `T-111` *(Resolved via `T-115`, 2026-12-23)* Versioned JSON `1.0` + CSV import/export, preview, secret scrubbing, duplicate detection, atomic rollback, templates & guide (`QA-BUG-007` / `FR-016` **CLOSED**).
- [x] `T-112` Implement scheduled test execution (`FR-026`, `0012_scheduled_runs`, 26 ORM tables, single-worker `asyncio` scheduler with restart recovery, overlap prevention, `once`/`daily`/`weekly`/`interval`/`cron`, timezone support, `ScheduledTestsPage.tsx`, deterministic controlled-clock tests).
- [x] `T-112b` Implement real-time Server-Sent Events (SSE) execution monitoring (`FR-043`, `RunEventBroker`, `GET /runs/{id}/events`, `Last-Event-ID` replay, heartbeats, secret scrubbing, Nginx `proxy_buffering off`, `LiveRunMonitor.tsx` with automatic polling fallback).
- [ ] `T-113` Replace in-process async runner & rate limiters with Redis + Celery / PostgreSQL `SKIP LOCKED`.
- [ ] `T-114` Install `pip-audit` & `@vitest/coverage-v8` in CI.

## Phase 12: Environment & Deployment Verification (Cycle 2)
- [x] `T-120` Inspect Windows 11 tools, OS/RAM/CPU/disk, Playwright Chromium, WSL 2, and local-vs-remote GitHub diff.
- [x] `T-121` Verify zero-Docker SQLite demo stays live (`:5173`, `:8000`, `:8001`, `19` tables).
- [x] `T-122` Create `docs/ENVIRONMENT_VERIFICATION.md` with official links, install commands, safe Git attach procedure & honest blockers.
- [~] `T-123` Git `2.56.1.2`, Playwright Chromium `v1260`, and Docker Desktop `4.103.0` installed; awaiting elevated `wsl --install --no-distribution` + reboot.
- [!] `T-124` Build Docker images, start PostgreSQL 16, run Alembic `0001→0008`, inspect tables/indexes, run `EXPLAIN ANALYZE`, verify Docker backup/restore & prod smoke tests. *(Blocked on `T-123`)*
