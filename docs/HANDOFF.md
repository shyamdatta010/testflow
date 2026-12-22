# Shared Project Handoff — TestFlow (`v1.0.0`, Cycle 2)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-22`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.0.0` (Cycle 2 Functional Audit Complete; Phase 12 Docker/PG16 awaiting WSL 2 reboot)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `91bb675` prior to Cycle 2 QA commit)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Cycle 2 — Independent Functional Audit COMPLETE; Phase 12 Environment/Deployment Verification PARTIAL.** All high-priority functional, visual, and accessibility defects discovered during live browser testing (`QA-FUNC-001`–`004`, `QA-A11Y-001`, `QA-UI-001`) are fixed and verified. Coverage tooling (`@vitest/coverage-v8@2.1.9` and `pip-audit 2.10.1`) is installed. Only Docker/PostgreSQL 16 live container verification awaits elevated `wsl --install --no-distribution` + Windows reboot.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@theme` tokens), React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`16` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), `google-genai==3.12.0` (default `gemini-4-hydrogen`), `reportlab==5.1.3`, Pytest + `pytest-cov` (`concurrency = ["greenlet", "thread"]`), `pip-audit 2.10.1`, Ruff, mypy.
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable SQLAlchemy types (`Uuid`, `JSON`/`JSONB` variant) enabling async SQLite for tests and zero-Docker local demo (`backend/storage/testflow_demo.db`).
- **Deployment / Ops:** Git for Windows `2.56.1.2` (`D:\Git\cmd\git.exe`), Docker Desktop `4.103.0` (`Docker 29.10.2`, `Compose v5.8.1`, awaiting WSL 2), Dockerfiles (backend non-root + optional Chromium; frontend multi-stage Nginx 1.27), `docker-compose.yml` + `docker-compose.prod.yml`, `9` PowerShell scripts (`scripts/*.ps1`), GitHub Actions CI (`.github/workflows/ci.yml`).

## 4. Approved Architectural Decisions (`docs/DECISIONS.md`)
- `ADR-001`: **Layered Modular Monolith** (`api → services → repositories → models`), no microservices.
- `ADR-002`: **FastAPI + SQLAlchemy 2 Async + Alembic + PostgreSQL**.
- `ADR-003`: **Strategy Pattern** (`TestExecutor` → `ApiTestExecutor`, `PlaywrightWebExecutor`, `ManualSkipExecutor`).
- `ADR-004`: **Dependency Inversion** (`AITestGenerator` protocol isolating `google-genai`, `store=False`, backend-only API key).
- `ADR-005`: **SSRF Defense (`url_guard.py`)** blocking non-HTTP(S), metadata hosts, and private/loopback IPs unless `ALLOW_LOCAL_TARGETS=true`.
- `ADR-006`: **Zero hardcoded production data** (demo records strictly isolated in standalone CLI `backend/scripts/seed_demo.py`).
- `ADR-007`: **Argon2id password hashing & UUID v4 primary keys**.
- `ADR-008`: **Unidirectional module dependencies & 4 trust boundaries (`B1`–`B4`)**.
- `ADR-009` / `ADR-011`: **In-process async runner** (`asyncio.create_task` + cooperative `_CANCEL_EVENTS`), **allowlisted declarative steps only** (no arbitrary Python/shell execution), **`UVICORN_WORKERS=1`**.
- `ADR-010`: **In-memory JWT access token + SHA-256 hashed rotating refresh tokens** in `HttpOnly` `SameSite=Lax` cookie + CSRF `Origin` validation (**restored automatically on mount via `AuthContext.tsx`**).

## 5. Completed Features
- **Auth & RBAC:** Register, login, logout, silent refresh on browser reload (`QA-FUNC-001`), profile update (`PATCH /auth/me`), password change (`POST /auth/change-password`), `admin`/`tester`/`developer` roles, cross-user `403` isolation, auth rate limiting (`30/60s` per IP).
- **Projects, Suites & Cases:** CRUD, archive, enriched members, stats, activity, immediate sidebar `Recent Projects` refresh (`QA-FUNC-003`), unique `{KEY}-TC-{NNN}` codes, duplicate (preserving `timeout_ms`), search/filter/sort/pagination, formula-safe CSV import/export (`Import CSV` `↓` / `Export CSV` `↑`).
- **Automated Execution Engine:** `202` async trigger (individual/suite/batch), cooperative cancel, retry-failed, timeouts, expected vs actual, logs, failure PNG screenshots, controlled `backend/demo_target/app.py` (`:8001`).
- **API Testing Studio:** `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, params/headers/Bearer/API-Key (secrets stripped on save), `1 MiB` response cap + truncation, `follow_redirects=False`, 5 assertions, collections, sanitized history, save-as-test-case, rate limit (`60/60s` per user).
- **Web Automation Builder:** `13` validated low-code Playwright Chromium actions, per-step `timeout_ms` (`500–30000 ms`), clean non-overlapping 2-row builder (`QA-UI-001`), isolated contexts, route-level `page.route` guard, live step timeline & screenshots.
- **Defect Tracking:** Unique `{KEY}-BUG-{NNN}` IDs, 7-state `DefectStateMachine` (`new → open → in_progress → resolved → retest → closed` + `reopened`), Table & 7-column Kanban views, comments, activity history, PNG/JPEG/WebP magic-byte uploads (`5 MiB` cap), two-step user-confirmed auto-draft from failed results.
- **AI Test Case Generator:** `google-genai` Interactions API (`gemini-4-hydrogen`), 5 input types, EP/BVA & scenario toggles, JSON Schema + Pydantic validation, prompt-injection delimiters, rate limit (`10/60s`), human review saving strictly as `manual` `draft`, honest offline fallback (`503`).
- **Analytics, Reports, Settings & Logs:** Live SQL KPIs (zero fabricated coverage), Recharts interactive charts, XML-escaped ReportLab A4 PDF & formula-safe CSV exports persisted in `reports`, append-only `activity_logs`, Profile/Password forms + honest DB dialect reporting in `SettingsPage.tsx` (`QA-FUNC-002`).
- **Audits, Deployment & Academic Docs:** `docs/FUNCTIONAL_AUDIT.md`, `docs/TEST_REPORT.md`, `docs/SECURITY_AUDIT.md`, `docs/PERFORMANCE_REPORT.md`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENT_VERIFICATION.md`, `docs/PROJECT_REPORT.md` (26 sections), `docs/VIVA_QA.md` (50 Q&A).

## 6. Pending Features / Deferred Backlog
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build frontend/backend images, start PostgreSQL 16, run Alembic `0001→0008`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Minor Cycle 2 QA Backlog:** `QA-UX-001` (expected `401` console log when unauthenticated `/register` probes `/auth/refresh`), `QA-A11Y-002` (`Dropdown.tsx` nested trigger role), `QA-UI-002` (API assertion placeholder truncation), `QA-UI-003` (decorative breadcrumb `<Star />`), `QA-COV-001` (frontend coverage `65.38%` vs `70%` stretch target), and doc alignment notes in `docs/FUNCTIONAL_AUDIT.md` §6.
- **Optional SRS `Could Have` / Deltas:** Scheduled cron runs (`FR-026`), SSE live log streaming (`FR-043`), optional read-only `Viewer` role (`QA-BUG-006`), JSON import/export (`QA-BUG-007`), Firefox/WebKit support, requirements traceability table, Redis/Celery multi-worker queue.

## 7. Files Created (Cycle 2 QA Audit)
- `docs/FUNCTIONAL_AUDIT.md`
- `frontend/src/__tests__/FunctionalPages.test.tsx`
- `docs/assets/audit/01_project_create_modal.png`
- `docs/assets/audit/02_api_testing.png`
- `docs/assets/audit/03_web_automation.png` *(post-fix clean 2-row step builder)*
- `docs/assets/audit/04_settings.png`
- `docs/assets/audit/05_test_cases_icons.png`

## 8. Files Modified (Cycle 2 QA Audit)
- `frontend/src/app/AuthContext.tsx` (`QA-FUNC-001`: mount refresh + `isInitializing`)
- `frontend/src/components/ui/Input.tsx` (`QA-A11Y-001`: React `useId()` auto-link)
- `frontend/src/features/web-automation/WebAutomationPage.tsx` (`QA-UI-001`: clean 2-row step builder)
- `frontend/src/features/settings/SettingsPage.tsx` & `frontend/src/lib/authApi.ts` (`QA-FUNC-002`: Profile Update, Change Password, honest DB label)
- `frontend/src/components/layout/AppShell.tsx` & `frontend/src/features/projects/ProjectsPage.tsx` (`QA-FUNC-003`: `testflow:projects-changed` sync; `QA-FUNC-004`: hide `"Login Screen"` while signed in)
- `backend/app/core/database.py` (`QA-FUNC-002`: honest SQLite vs PostgreSQL readiness message)
- `backend/pyproject.toml` (`[tool.coverage.run]` with `source = ["app"]` & `concurrency = ["greenlet", "thread"]`)
- `frontend/package.json`, `frontend/package-lock.json` (`@vitest/coverage-v8@2.1.9` devDep)
- `frontend/eslint.config.js`, `frontend/vitest.config.ts`, `.gitignore` (`coverage/` ignore + test/mock/type exclusions)
- `docs/TEST_REPORT.md`, `docs/PROGRESS.md`, `docs/TASKS.md`, `docs/HANDOFF.md`

## 9. Database Changes
**No schema or migration changes in Cycle 2 QA audit.** Alembic head remains **`0008_perf_indexes`** (**19 ORM tables**). `backend/app/core/database.py` updated readiness detail text only (reports active SQLite vs PostgreSQL dialect honestly).

## 10. API Changes
**No endpoint signature changes.** Still `59` unique `/api/v1` paths / `76` HTTP operations across `12` tags. Frontend `SettingsPage.tsx` now consumes existing `PATCH /api/v1/auth/me` and `POST /api/v1/auth/change-password`.

## 11. Commands Executed (Cycle 2 Verification)
- Backend: `uv run --no-sync ruff check .`, `ruff format --check .`, `mypy app`, `pytest --cov=app`, `pip-audit 2.10.1 --desc`
- Frontend: `npm.cmd run format`, `npm.cmd run lint`, `npx.cmd tsc -b --noEmit`, `npx.cmd vitest run --coverage`, `npm.cmd run build`
- Live E2E: `qa_functional_audit.py` (isolated SQLite + `demo_target` `:8001` + FastAPI `:8000` + `vite preview` `:5173`, headless Playwright Chromium + server restart + RBAC check)

## 12. Actual Test Results (Cycle 2 Verified `2026-12-22`)
- **Backend Ruff & Format:** `0` errors (`98` files formatted)
- **Backend mypy:** `0` errors across `73` source files
- **Backend Pytest & Coverage:** **`43 passed, 10 warnings in 33.40s`** · **`87.5%` (`3,842 / 4,390` statements, displayed `88%`)** with `concurrency = ["greenlet", "thread"]` (target `≥ 85%` **PASS**)
- **Python CVE Scan (`pip-audit 2.10.1`):** **`1` advisory — `pillow 13.0.0` (`CVE-2026-137940`)**, no upstream fix on PyPI; **not reachable** in TestFlow (`ImageMath` unused, TIFF rejected via magic-byte check)
- **Frontend Format / Lint / Types:** `0` errors, `0` warnings
- **Frontend Vitest & v8 Coverage:** **`2` files, `13/13` passed** (`7.84s`) · **`65.38%` statements/lines · `64.35%` branches · `26.37%` functions** (up from `23.99%` baseline)
- **Frontend Production Build:** **`311.21 kB` initial JS (`96.32 kB` gzip), `0` warnings**
- **Live Playwright Audit (`qa_functional_audit.py`):** **`26 / 26` PASS**, `0` failures, `0` page errors, `0` dead links, PDF download (`QALIVE-RPT-001.pdf`), mobile `390×844` overflow `0`, restart persistence verified, tester RBAC isolation (`[]`) verified; `1` expected `401` console/network entry (`QA-UX-001`: unauthenticated `/register` calling `/auth/refresh`)
- **Visual Re-Verification:** Inspected `01`–`05` audit screenshots directly; `03_web_automation.png` confirms `QA-UI-001` overlap eliminated.

## 13. Known Bugs / Warnings
- **`QA-SEC-006` (Low reachable / High advisory):** `pillow 13.0.0` `CVE-2026-137940` — monitor PyPI for patched Pillow release.
- **`QA-UX-001` (Low):** Unauthenticated `/register` mount triggers expected `401` on `/auth/refresh` in DevTools console.
- **`QA-A11Y-002` (Low):** `Dropdown.tsx` wraps `<button>` triggers inside `<div role="button">`.
- **`QA-UI-002` / `QA-UI-003` (Low):** API assertion placeholder truncation at `1440px`; decorative breadcrumb `<Star />`.
- **`QA-COV-001` (Low):** Frontend coverage `65.38%` vs `70%` stretch target.
- **`QA-BUG-006` / `QA-BUG-007` (Backlog):** 3 roles vs 4 in SRS §8; CSV vs JSON import/export (`FR-016`).
- **Pre-existing doc discrepancies:** Logged in `docs/FUNCTIONAL_AUDIT.md` §6 (`PROJECT_REPORT.md` §12.2, `DECISIONS.md` `ADR-006`/`ADR-011`, `diagrams/README.md`, `SRS.md`/`ARCHITECTURE.md` headers).
- **Non-blocking Pytest warnings (10):** `PytestCollectionWarning` (`TestRun`/`TestResult` ORM names) & `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Phase 12 Docker/PG16 blocked on WSL 2 + reboot:** Git (`D:\Git\cmd\git.exe`), Playwright Chromium (`v1260`), and Docker Desktop (`4.103.0`) are installed; elevated `wsl --install --no-distribution` + Windows reboot + launching Docker Desktop are required before live PG16 steps `5.1–5.8`.
- **Optional AI live call:** No `GEMINI_API_KEY` set locally (core platform works 100% offline with honest `503` fallback).

## 15. Security Concerns (Residual / Production Deployment)
- Monitor `pillow 13.0.0` (`CVE-2026-137940`, currently unreachable — TIFF blocked, `ImageMath` unused).
- In-process rate limiters and `asyncio.create_task` runner require `UVICORN_WORKERS=1` until Redis/Celery migration.
- Set `COOKIE_SECURE=true` behind HTTPS and `ALLOW_LOCAL_TARGETS=false` on public deployments; keep `SECRET_KEY` strong (`32+` random chars) and out of Git.
- Dev-only npm transitive `glob` advisories exist inside `@vitest/coverage-v8@2.1.9` dev tree; production bundle (`npm audit --omit=dev`) had `0` vulnerabilities.

## 16. Decisions Requiring User Approval
1. **WSL 2 install & reboot:** Run `wsl --install --no-distribution` in elevated PowerShell and reboot so Phase 12 Docker/PG16 verification can finish.
2. **SRS / Doc alignment:** Confirm whether to sync `PROJECT_REPORT.md` §12.2, `DECISIONS.md`, `diagrams/README.md`, and keep 3 roles (`QA-BUG-006`) + CSV import/export (`QA-BUG-007`) as final academic scope.
3. **Public deployment / repo visibility:** Repo `shyamdatta010/testflow` is **public**; approve before external deployment or visibility changes.

## 17. Recommended Next Task
1. **Enable WSL 2 + Reboot & Launch Docker Desktop**, then execute Phase 12 Steps `5.1–5.8` (Docker image builds, live PostgreSQL 16, Alembic `0001→0008`, `pg_indexes`, `EXPLAIN ANALYZE`, Docker backup/restore & prod smoke tests).
2. Optional quick polish pass: fix `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-UX-001`, and sync pre-existing doc discrepancies (`FUNCTIONAL_AUDIT.md` §6).

---

*Note for AI assistants: On Windows, use `D:\Git\cmd\git.exe` for Git, avoid parallel `edit_file` calls on the same file, write Python helpers under `scratch/` instead of inline `python -c`, and pass `--no-sync` to `uv run` when offline.*
