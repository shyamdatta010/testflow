# Shared Project Handoff — TestFlow (`v1.3.0`, Cycle 2)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.3.0` (Read-Only Viewer Role & `QA-BUG-006` Closed; Phase 12 Docker/PG16 awaiting WSL 2 reboot)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `b34fb8b` prior to Viewer commit)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **4-role RBAC incl. read-only `Viewer` (`QA-BUG-006` CLOSED)**, **requirements management & live end-to-end RTM**, **interactive manual test execution with mixed-suite semantics**, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Cycle 2 — Read-Only `Viewer` Role (`0011_viewer_role`, `QA-BUG-006` CLOSED) COMPLETE.** Implemented backend-enforced global and project-scoped `viewer` RBAC, fixed a cross-project `/analytics/summary?project_id=` `200 → 403` authorization gap, added frontend `ForbiddenState (403)` and read-only UI states, updated the demo seeder (`DEMOSHOP` only), and verified with `51/51` backend Pytest, `19/19` frontend Vitest, and `10/10` live Playwright checks.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@theme` tokens), React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), `google-genai==3.12.0` (default `gemini-4-hydrogen`), `reportlab==5.1.3`, Pytest + `pytest-cov` (`concurrency = ["greenlet", "thread"]`), `pip-audit 2.10.1`, Ruff, mypy (`83` `.py` files).
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable SQLAlchemy types enabling async SQLite for tests and zero-Docker local demo (`24` ORM tables at Alembic head `0011_viewer_role`).
- **Deployment / Ops:** Git for Windows `2.56.1.2` (`D:\Git\cmd\git.exe`), Docker Desktop `4.103.0` (awaiting WSL 2), Dockerfiles, `docker-compose.yml` + `docker-compose.prod.yml`, `9` PowerShell scripts, GitHub Actions CI.

## 4. Approved Architectural Decisions
- `ADR-001`–`ADR-011` unchanged (Layered Modular Monolith, FastAPI + SQLAlchemy 2 Async + Alembic + PostgreSQL, Strategy Pattern, DIP, SSRF `URLGuard`, isolated CLI demo seeder, Argon2id + UUID v4, unidirectional deps, `UVICORN_WORKERS=1`, in-memory JWT + `HttpOnly` refresh cookie).
- **Defense-in-Depth Viewer RBAC (`0011_viewer_role`):** Both `users.role` and `project_members.project_role` accept `admin | tester | developer | viewer`. `ProjectService.ensure_project_write_access()` checks global `viewer` first (blocking writes even on originally owned projects) and then project-level `project_role == 'viewer'`. All API Testing endpoints and AI job/generation routes are blocked for Viewers (`403`) to prevent credential or execution exposure.

## 5. Completed Features
- **Read-Only `Viewer` Role & `QA-BUG-006` Closure (`v1.3.0`, NEW):**
  - Permitted reads on assigned projects only: Projects, Test Suites, Test Cases (Export CSV OK), Requirements/RTM (CSV/PDF export OK), Automated & Manual Test Results/Artifacts/Evidence, Defects (Table/Kanban/Detail/Attachments), Analytics (`403` on foreign `project_id`), Reports (list & download snapshots).
  - Blocked (`403` backend + hidden controls / `ForbiddenState` frontend): all creates, edits, deletes, test triggers/cancellations/retries, manual session mutations, defect creation/transitions/comments/attachments, user management, `POST /reports/generate`, API Testing Studio, Web Automation Builder, AI Generator.
  - Seeded `[DEMO]` Viewer (`demo.viewer@demo.testflow.org`) assigned **only to `DEMOSHOP`** (excluded from `DEMOAPI`).
- **Previously Completed (`v1.0.0`–`v1.2.0`):** Auth & RBAC, Projects/Suites/Cases, Requirements & RTM (`0009_requirements_rtm`), Manual Test Execution & Mixed Suites (`0010_manual_execution`), Automated Execution Engine, API Testing Studio, Web Automation Builder (`13` actions), 7-state Defect Tracker, AI Test Generator (offline fallback), Live Analytics/Reports/Logs.

## 6. Pending Features / Deferred Backlog
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0011`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Remaining Minor Backlog:** `QA-BUG-007` (CSV vs JSON test-case format delta), `QA-UX-001` (expected `401` console log on logged-out `/login`/`/register`), `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` (`pillow 13.0.0` unreachable advisory), `QA-COV-001` (frontend `66.78%` stmts vs `70%` stretch; branches **`72.17%`**).

## 7. Files Created
- `backend/alembic/versions/0011_viewer_role.py`
- `backend/tests/test_viewer_role.py`
- `frontend/src/__tests__/ViewerRole.test.tsx`
- `docs/assets/audit/10_viewer_forbidden.png`, `11_viewer_projects_readonly.png`

## 8. Files Modified
- Backend: `app/models/enums.py`, `app/models/user.py`, `app/models/project.py`, `app/schemas/auth.py`, `app/services/project_service.py`, `app/services/testing_service.py`, `app/services/defect_service.py`, `app/services/requirement_service.py`, `app/services/manual_execution_service.py`, `app/services/ai_service.py`, `app/services/analytics_service.py` (fixed foreign `project_id` `403`), `app/api/v1/endpoints/runs.py`, `web_automation.py`, `api_testing.py`, `analytics_reports.py`, `scripts/seed_demo.py`.
- Frontend: `src/lib/authApi.ts`, `src/app/AuthContext.tsx`, `src/components/ui/States.tsx` (`ForbiddenState`), `src/components/ui/index.ts`, `src/components/layout/AppShell.tsx`, `src/features/auth/RegisterPage.tsx`, `ApiTestingPage.tsx`, `WebAutomationPage.tsx`, `AiTestGeneratorPage.tsx`, `ProjectsPage.tsx`, `ProjectDetailsPage.tsx`, `TestSuitesPage.tsx`, `TestCasesPage.tsx`, `RequirementsPage.tsx`, `TestExecutionPage.tsx`, `BugTrackerPage.tsx`, `ReportsPage.tsx`.
- Docs & Diagrams: `diagrams/04_database_er.mmd`, `docs/SRS.md` (full 4-role matrix), `docs/API_SPECIFICATION.md` (`v1.3.0`), `docs/SECURITY_AUDIT.md`, `docs/TEST_REPORT.md` (§13, `QA-BUG-006` CLOSED), `docs/PROGRESS.md`, `docs/TASKS.md`, `docs/HANDOFF.md`.

## 9. Database Changes
- **Migration `0011_viewer_role`** (revises `0010_manual_execution`, SQLite `batch_alter_table` + PostgreSQL compatible): extends `ck_users_role_valid` and `ck_project_members_role_valid` to include `'viewer'`.

## 10. API Changes
- No new routes; hardened authorization on all mutating, execution, AI, report-generation, and API Testing endpoints via `ensure_project_write_access()`, allowed `role="viewer"` on public registration (`admin` still `422`), and fixed `GET /api/v1/analytics/summary?project_id=<foreign>` to return `403`.

## 11. Commands Executed
- Backend: `uv run --no-sync ruff format .`, `ruff check .`, `mypy app`, `alembic upgrade head --sql`, `pytest --cov=app --cov-report=term-missing -q`
- Frontend: `npm.cmd run format`, `npm.cmd run lint`, `npx.cmd tsc -b --noEmit`, `npx.cmd vitest run --coverage`, `npm.cmd run build`
- Live E2E: `qa_viewer_browser.py` (isolated SQLite + double `seed_demo.py` idempotency + FastAPI `:8000` + `vite preview` `:5173` + headless Playwright Chromium)

## 12. Actual Test Results (`2026-12-23`)
- **Backend Static & DDL:** Ruff `0` errors, mypy `0` errors (`83` files), `alembic upgrade head --sql` **`0001 → 0011_viewer_role` OK**
- **Backend Pytest & Coverage:** **`51 passed, 17 warnings`** · **`88.7%` (`5,150 / 5,808` statements, displayed `89%`)**
- **Frontend Static & Build:** Prettier/ESLint/`tsc -b` **`0` errors, `0` warnings**; `vite build` **`314.75 kB` initial JS (`97.27 kB` gzip)**
- **Frontend Vitest & v8 Coverage:** **`5` files, `19/19` passed** · **`66.78%` stmts/lines · `72.17%` branches · `28.32%` funcs**
- **Live Playwright Viewer E2E (`qa_viewer_browser.py`):** **`10 / 10` PASS**, `0` failures, `0` page errors.

## 13. Known Bugs / Warnings
- **`QA-BUG-006`: CLOSED (Verified 2026-12-23).**
- Remaining low-priority backlog items: `QA-BUG-007` (CSV vs JSON test-case format), `QA-UX-001`, `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006`, `QA-COV-001`.
- Non-blocking Pytest warnings (17): `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Phase 12 Docker/PG16 blocked on WSL 2 + reboot:** Elevated `wsl --install --no-distribution` + Windows reboot + launching Docker Desktop required before live PostgreSQL 16 `alembic upgrade head` (`0001→0011`), `pg_indexes`, `EXPLAIN ANALYZE`, and Docker backup/restore.

## 15. Security Concerns
- **Zero Viewer write/execute/credential bypasses remaining** — enforced server-side with `403` and mirrored in UI.
- Residual items unchanged (`pillow 13.0.0` unreachable advisory, `UVICORN_WORKERS=1`, `COOKIE_SECURE=true` in HTTPS prod, `ALLOW_LOCAL_TARGETS=false` on public hosts).

## 16. Decisions Requiring User Approval
1. **WSL 2 install & reboot** to complete Phase 12 Docker/PG16 verification.
2. **CSV vs JSON delta sign-off** (`QA-BUG-007`).

## 17. Recommended Next Task
1. Enable **WSL 2** (`wsl --install --no-distribution` in Admin PowerShell + reboot), open Docker Desktop, and run Phase 12 Docker/PG16 verification (`alembic upgrade head` `0001→0011`, `EXPLAIN ANALYZE`, backup/restore, smoke tests).

---

*Note for AI assistants: On Windows, use `D:\Git\cmd\git.exe`, prefer assertion-checked Python scripts over parallel `edit_file` calls, run formatters right before `git commit` in one shell command, and pass `--no-sync` to `uv run` when offline.*
