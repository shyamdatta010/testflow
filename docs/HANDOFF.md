# Shared Project Handoff — TestFlow (Cycle 2, T-125)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current milestone** T-125 cross-browser execution, following v1.5.0. Public GitHub main branch, base commit c920567.

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **audited Gemini AI test generation (`gemini-helium`, EP/BVA/decision table/state transition, RTM linking, duplicate detection)**, versioned JSON (`1.0`) + CSV import/export (`FR-016`, `QA-BUG-007` CLOSED), 4-role RBAC incl. read-only `Viewer` (`QA-BUG-006` CLOSED), requirements management & live end-to-end RTM, interactive manual test execution with mixed-suite semantics, automated web (Playwright Chromium, Firefox and WebKit) and API (HTTPX) test execution, 7-state defect tracking, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
Cycle 2 cross-browser execution verified locally. Docker and PostgreSQL verification remains pending.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium 1260, Firefox 1589 and WebKit 2413), **`google-genai==3.12.0` (`interactions_v1`, default `gemini-helium`)**, `reportlab==5.1.3`, Pytest + `pytest-cov`, `pip-audit 2.10.1`, Ruff, mypy (`85` `.py` files).
- **Database:** PostgreSQL 16 (prod / Docker Compose) + portable async SQLite for tests and zero-Docker local demo (`24` ORM tables at Alembic head `0011_viewer_role`).

## 4. Approved Architectural Decisions
- ADR-012 uses sequential browser profiles with a shared run budget. Missing selected engines reject the request before queueing.
- **Gemini SDK & Model Audit (`v1.5.0`):** Verified `google-genai 3.12.0` and stable Interactions API `v1` (`store=False`). `gemini-4-hydrogen` remains valid/active, but official docs recommend **`gemini-helium`** for new workloads → updated default `GEMINI_MODEL=gemini-helium` (still env-configurable).
- **Flat Provider JSON Schema:** `TextResponseFormat` warns nested `maxItems` can cause `400 INVALID_ARGUMENT`; `_build_provider_json_schema()` sends a flat schema without `$defs`/`$ref`/`maxItems` while backend strictly enforces `AIGeneratedBatch.model_validate_json()`.
- **Auth Error Isolation:** Invalid Gemini credentials map to HTTP `502` (never `401`) so frontend `AuthContext` never mistakes AI key errors for user JWT expiry.
- **Safety Invariant:** Accepted AI drafts always save as `source="ai_generated"`, `type="manual"`, `execution_type="manual"`, `status="draft"`; never auto-executed.

## 5. Completed Features
- T-125 implements Chromium by default, Firefox and WebKit, per-engine viewport and mode, installation checks, mixed suites, evidence, comparisons, retries and analytics with CSV/PDF export.
- **Gemini AI Test Case Generator Audit & Upgrade (`v1.5.0`):** All 4 scenarios (`positive`, `negative`, `boundary`, `edge_case`), all 4 structured strategies (`equivalence_partitioning`, `boundary_value_analysis`, `decision_table`, `state_transition`), requirement-linked prompt & automatic RTM linking (`requirement_test_cases`), live duplicate detection (existing project cases + intra-batch, `skip`/`create_new` on accept), distinct error mapping (`503`/`502`/`504`/`429`), SDK/model status metadata, honest local `.env` offline banner, and `docs/AI_MODULE.md` setup guide.
- **Previously Completed (`v1.0.0`–`v1.4.0`):** JSON (`1.0`) + CSV Import/Export (`QA-BUG-007`), Read-only `Viewer` RBAC (`QA-BUG-006`), Manual Test Execution & Mixed Suites (`0010_manual_execution`), Requirements & RTM (`0009_requirements_rtm`), Auth & RBAC, Projects/Suites/Cases, Automated Execution Engine, API Testing Studio, Web Automation Builder, 7-state Defect Tracker, Live Analytics/Reports/Logs.

## 6. Pending Features / Deferred Backlog
- **Live Gemini API Verification (Awaiting User Approval):** Configure `GEMINI_API_KEY` locally in `.env` (never paste in chat) and explicitly approve a single low-cost live test call.
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0011`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Remaining Minor Items:** `QA-UX-001`, `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` (`pillow 13.0.0` unreachable advisory), `QA-COV-001` (frontend `68.59%` stmts vs `70%` stretch; branches **`71.63%`**).

## 7. Files Created
- backend/app/services/browser_service.py and frontend web-automation BrowserSettings.tsx, BrowserComparison.tsx and BrowserSettings.test.tsx.

## 8. Files Modified
- Backend web and run schemas, endpoints, executors, analytics, report exports and integration tests.
- Web Automation, Test Execution and Analytics pages and API clients. Windows installer, Dockerfile, CI and engineering documentation.

## 9. Database Changes
No migration. Alembic stays at 0011_viewer_role with 24 tables. TestResult.actual_output carries the profile.

## 10. API Changes
Both run creation endpoints accept one browser or up to three profiles. The action catalog checks installations. Analytics and report snapshots include browser_comparison. See API_SPECIFICATION.md.

## 11. Commands Executed
Playwright install firefox webkit, Ruff check and format checks, mypy app, pytest --cov=app, npm run format:check, npm run lint, tsc -b --noEmit, npm run test and npm run build.

## 12. Actual Test Results (2026-12-23)
Backend 57 passed with 89% coverage. All 13 actions ran on three headless engines against the loopback demo with desktop and mobile dimensions. Failure screenshots, retry, missing Firefox, analytics and CSV/PDF verified. Frontend 24 tests passed in eight files. Formatting, lint, type checks and production build passed. Headed mode and container execution were not run.

## 13. Known Bugs / Warnings
- Existing React act warnings in the AI Viewer test. Executable availability cannot guarantee display or OS dependencies. Mobile presets test dimensions only.
- **`QA-BUG-006` & `QA-BUG-007`: CLOSED.**
- Non-blocking Pytest warnings: `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Live AI verification:** Awaits user configuring `GEMINI_API_KEY` in local `.env` and approving a single low-cost request.
- **Phase 12 Docker/PG16:** Awaits elevated `wsl --install --no-distribution` + Windows reboot + Docker Desktop startup.

## 15. Security Concerns
- Keep local targets disabled outside controlled tests. All engines use the existing URL guard, project permissions, context isolation, 13 actions, artifact limits and timeouts.
- `GEMINI_API_KEY` stays strictly backend-only (`.env`, gitignored); never echoed in errors, logs, or responses; `store=False` enabled; prompt inputs wrapped in `UNTRUSTED DATA` delimiters; `Viewer` blocked `403`.

## 16. Decisions Requiring User Approval
1. Configure `GEMINI_API_KEY` locally in `.env` and approve a single low-cost live generation call if live AI verification is desired.
2. **WSL 2 install & reboot** to complete Phase 12 Docker/PG16 verification.

## 17. Recommended Next Task
Verify the updated browser image under Linux CI and complete Phase 12 PostgreSQL and Docker checks when the host is ready. Include a restore drill that verifies artifacts in the named Docker storage volume.
