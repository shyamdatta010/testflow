# Shared Project Handoff — TestFlow (`v1.4.0`, Cycle 2)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.4.0` (Versioned JSON & CSV Import/Export Complete; `QA-BUG-006` & `QA-BUG-007` CLOSED)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `923d748` prior to JSON exchange commit)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **versioned JSON (`1.0`) + CSV import/export (`FR-016`, `QA-BUG-007` CLOSED)**, **4-role RBAC incl. read-only `Viewer` (`QA-BUG-006` CLOSED)**, **requirements management & live end-to-end RTM**, **interactive manual test execution with mixed-suite semantics**, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Cycle 2 — Versioned JSON & CSV Test Case Import/Export (`FR-016`, `QA-BUG-007` CLOSED) COMPLETE.** Both major SRS alignment deltas (`QA-BUG-006` Viewer RBAC and `QA-BUG-007` JSON import/export) are now **resolved and verified**. Phase 12 live Docker/PG16 verification remains blocked on elevated `wsl --install --no-distribution` + Windows reboot.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), `google-genai==3.12.0`, `reportlab==5.1.3`, Pytest + `pytest-cov`, `pip-audit 2.10.1`, Ruff, mypy (`84` `.py` files).
- **Database:** PostgreSQL 16 (prod / Docker Compose) + portable async SQLite for tests and zero-Docker local demo (`24` ORM tables at Alembic head `0011_viewer_role`).

## 4. Approved Architectural Decisions
- **JSON Test Case Exchange (`schema_version: "1.0"`, `testflow.test_cases`):** Cohesive `app/services/test_case_exchange.py` module enforcing recursive secret scrubbing (`sanitize_headers`, sensitive keys, inline token regex), `2 MiB` / `500` cases / `100` steps caps, strict `ALLOWED_WEB_ACTIONS` + `ALLOWED_HTTP_METHODS`, duplicate detection (`code` + normalized `(suite, title)` + intra-file), zero-write preview, and default `atomic=true` transactional rollback.
- **RBAC (`0011_viewer_role`):** Exports (`GET`, `export-bulk.json`) allow assigned `viewer`; preview/imports (`import-json/preview`, `import-json`, `import-csv`) require `ensure_project_write_access()` (`403` for `viewer`).

## 5. Completed Features
- **Versioned JSON & CSV Test Case Import/Export (`v1.4.0`, `FR-016`, `QA-BUG-007` CLOSED):** Individual, suite, bulk-selected, and full-project exports; zero-write preview & validation; secret-scrubbing warnings; duplicate strategies (`skip` / `create_new`); atomic rollback; downloadable JSON & CSV templates covering `manual`, `api`, and `web` cases; user guide (`docs/IMPORT_EXPORT_GUIDE.md`); `TestCaseExchangeModal.tsx`.
- **Previously Completed (`v1.0.0`–`v1.3.0`):** Read-only `Viewer` RBAC (`QA-BUG-006` CLOSED), Manual Test Execution & Mixed Suites (`0010_manual_execution`), Requirements & RTM (`0009_requirements_rtm`), Auth & RBAC, Projects/Suites/Cases, Automated Execution Engine, API Testing Studio, Web Automation Builder, 7-state Defect Tracker, AI Test Generator (offline fallback), Live Analytics/Reports/Logs.

## 6. Pending Features / Deferred Backlog
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0011`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Remaining Minor Items:** `QA-UX-001` (expected `401` console log on logged-out `/login`/`/register`), `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` (`pillow 13.0.0` unreachable advisory), `QA-COV-001` (frontend `66.70%` stmts vs `70%` stretch; branches **`71.67%`**).

## 7. Files Created
- `backend/app/services/test_case_exchange.py`
- `backend/tests/test_json_exchange.py`
- `frontend/src/features/test-cases/TestCaseExchangeModal.tsx`
- `frontend/src/__tests__/JsonExchange.test.tsx`
- `docs/IMPORT_EXPORT_GUIDE.md`
- `docs/assets/audit/12_json_import_export_modal.png`

## 8. Files Modified
- Backend: `app/services/testing_service.py`, `app/api/v1/endpoints/test_cases.py`, `app/api/v1/endpoints/suites.py`.
- Frontend: `src/lib/workspaceApi.ts`, `src/features/test-cases/TestCasesPage.tsx`, `src/features/test-suites/TestSuitesPage.tsx`.
- Docs: `docs/SRS.md` (`FR-016`), `docs/API_SPECIFICATION.md` (`v1.4.0`), `docs/TEST_REPORT.md` (§14, `QA-BUG-007` CLOSED), `docs/TASKS.md`, `docs/PROGRESS.md`, `docs/HANDOFF.md`.

## 9. Database Changes
- None required (reuses existing `test_cases`, `test_steps.timeout_ms`, and `request_config` JSONB columns). Alembic head remains `0011_viewer_role` (24 ORM tables).

## 10. API Changes
- Added `GET /test-cases/templates/{json,csv}`, `GET /test-cases/{id}/export.json`, `GET /suites/{id}/export.json`, `GET /projects/{id}/test-cases/export.json`, `POST /projects/{id}/test-cases/export-bulk.json`, `POST /projects/{id}/test-cases/import-json/preview`, `POST /projects/{id}/test-cases/import-json`. Extended `/export.csv` with optional `?suite_id=&ids=` and added `2 MiB` cap to `/import-csv`.

## 11. Commands Executed
- Backend: `uv run --no-sync ruff format .`, `ruff check .`, `mypy app`, `pytest --cov=app --cov-report=term-missing -q`
- Frontend: `npm.cmd run format`, `npm.cmd run lint`, `npx.cmd tsc -b --noEmit`, `npx.cmd vitest run --coverage`, `npm.cmd run build`
- Live E2E: `qa_json_browser.py` (isolated SQLite + `seed_demo.py` + FastAPI `:8000` + `vite preview` `:5173` + headless Playwright Chromium)

## 12. Actual Test Results (`2026-12-23`)
- **Backend:** Ruff `0` errors, mypy `0` errors (`84` files), **`pytest --cov=app`: `53 passed, 17 warnings` · `88.5%` (`5,482 / 6,196` statements)** (`test_case_exchange.py` `85%`, `testing_service.py` `84%`).
- **Frontend:** Prettier/ESLint/`tsc -b` **`0` errors, `0` warnings**; **`vitest run --coverage`: `6` files / `20/20` passed · `66.70%` stmts/lines · `71.67%` branches**; `vite build` `317.26 kB` (`97.74 kB` gzip).
- **Live Playwright JSON E2E (`qa_json_browser.py`):** **`7 / 7` PASS**, `0` failures, `0` page errors.

## 13. Known Bugs / Warnings
- **`QA-BUG-006` & `QA-BUG-007`: CLOSED (Verified 2026-12-23).**
- Non-blocking Pytest warnings (17): `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Phase 12 Docker/PG16 blocked on WSL 2 + reboot:** Elevated `wsl --install --no-distribution` + Windows reboot + launching Docker Desktop required before live PostgreSQL 16 verification (`0001→0011`), `pg_indexes`, `EXPLAIN ANALYZE`, and Docker backup/restore.

## 15. Security Concerns
- Export & import recursively scrub credentials, headers, and inline token strings; `2 MiB` / `500` cases / `100` steps caps enforced; disallowed Playwright actions & HTTP methods rejected.

## 16. Decisions Requiring User Approval
1. **WSL 2 install & reboot** to complete Phase 12 Docker/PG16 verification.

## 17. Recommended Next Task
1. Enable **WSL 2** (`wsl --install --no-distribution` in Admin PowerShell + reboot), open Docker Desktop, and execute Phase 12 live Docker/PG16 verification (`alembic upgrade head` `0001→0011`, `EXPLAIN ANALYZE`, backup/restore, smoke tests).

---

*Note for AI assistants: On Windows, use `D:\Git\cmd\git.exe`, prefer assertion-checked Python scripts over parallel `edit_file` calls, run formatters right before `git commit` in one shell command, and pass `--no-sync` to `uv run` when offline.*
