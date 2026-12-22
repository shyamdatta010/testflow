# Shared Project Handoff — TestFlow (`v1.0.0`)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-22`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.0.0` (Demo & Local Deployment Ready)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` @ `2a387b1` — CI Run `51125881358` green)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, optional Gemini AI test case drafting, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Phase 11 (Final Demonstration, Academic Documentation & Deployment Hardening) — COMPLETE.** All core application modules, QA/security/performance audits, Docker/Compose/PowerShell packaging, `[DEMO]` seed script, 26-section academic report (`docs/PROJECT_REPORT.md`), and 50 viva Q&A (`docs/VIVA_QA.md`) are finished. Only optional host-level installs (Git, Docker Desktop, PostgreSQL) and optional future backlog enhancements remain.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@theme` tokens), React Router v7, Recharts v3, Lucide icons, Vitest, ESLint, Prettier (`51` `.ts/.tsx` files, `11,149` LOC, `16` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium), `google-genai==3.12.0` (default `gemini-4-hydrogen`), `reportlab==5.1.3`, Pytest + `pytest-cov`, Ruff, mypy (`73` `.py` files, `10,600` LOC; `12` test files, `2,944` LOC).
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable SQLAlchemy types (`Uuid`, `JSON`/`JSONB` variant) enabling async SQLite for tests and zero-Docker local demo (`backend/storage/testflow_demo.db`).
- **Deployment / Ops:** Dockerfiles (backend non-root + optional Chromium; frontend multi-stage Nginx 1.27), `docker-compose.yml` + `docker-compose.prod.yml`, `9` PowerShell scripts (`scripts/*.ps1`), GitHub Actions CI template (`.github/workflows/ci.yml`).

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
- `ADR-010`: **In-memory JWT access token + SHA-256 hashed rotating refresh tokens** in `HttpOnly` `SameSite=Lax` cookie + CSRF `Origin` validation.

## 5. Completed Features
- **Auth & RBAC:** Register, login, logout, refresh rotation, profile/password change, `admin`/`tester`/`developer` roles, cross-user `403` isolation, auth rate limiting (`30/60s` per IP).
- **Projects, Suites & Cases:** CRUD, archive, enriched members, stats, activity, unique `{KEY}-TC-{NNN}` codes, duplicate (preserving `timeout_ms`), search/filter/sort/pagination, formula-safe CSV import/export.
- **Automated Execution Engine:** `202` async trigger (individual/suite/batch), cooperative cancel, retry-failed, timeouts, expected vs actual, logs, failure PNG screenshots, controlled `backend/demo_target/app.py` (`:8001`).
- **API Testing Studio:** `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, params/headers/Bearer/API-Key (secrets stripped on save), `1 MiB` response cap + truncation, `follow_redirects=False`, 5 assertions, collections, sanitized history, save-as-test-case, rate limit (`60/60s` per user).
- **Web Automation Builder:** `13` validated low-code Playwright Chromium actions (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, `screenshot`), per-step `timeout_ms` (`500–30000 ms`), isolated contexts, route-level `page.route` guard, live step timeline & screenshots.
- **Defect Tracking:** Unique `{KEY}-BUG-{NNN}` IDs, 7-state `DefectStateMachine` (`new → open → in_progress → resolved → retest → closed` + `reopened`), Table & 7-column Kanban views, comments, activity history, PNG/JPEG/WebP magic-byte uploads (`5 MiB` cap), two-step user-confirmed auto-draft from failed results.
- **AI Test Case Generator:** `google-genai` Interactions API (`gemini-4-hydrogen`), 5 input types, EP/BVA & scenario toggles, JSON Schema + Pydantic validation, prompt-injection delimiters, rate limit (`10/60s`), human review saving strictly as `manual` `draft`, honest offline fallback (`503`).
- **Analytics, Reports & Logs:** Live SQL KPIs (zero fabricated coverage; `requirements_coverage` returns `available: false`), Recharts interactive charts, XML-escaped ReportLab A4 PDF & formula-safe CSV exports persisted in `reports`, append-only `activity_logs`.
- **Audits, Deployment & Academic Docs:** QA audit (`docs/TEST_REPORT.md`), 12-domain security audit (`docs/SECURITY_AUDIT.md`), 7-domain performance audit (`docs/PERFORMANCE_REPORT.md`), deployment guide (`docs/DEPLOYMENT.md`), zero-Docker demo + Docker Compose prod configs, 6 live screenshots, 26-section academic report (`docs/PROJECT_REPORT.md`), and 50 viva Q&A (`docs/VIVA_QA.md`).

## 6. Pending Features / Deferred Backlog
- Optional SRS `Could Have`: scheduled cron test runs (`FR-026`), SSE live log streaming (`FR-043`).
- Optional SRS deltas: read-only `Viewer` role (`QA-BUG-006`, currently 3 roles vs 4 in SRS §8); JSON test-case import/export (`QA-BUG-007`, CSV implemented instead).
- Multi-browser Playwright support (`firefox`, `webkit` — Chromium active only).
- Requirements traceability table (needed before computing real `requirements_coverage`).
- Durable distributed worker queue (Redis/Celery or PostgreSQL `SKIP LOCKED`) & Redis-backed rate limiters for multi-worker scaling.
- Host-dependent validation (Phase 12 — blocked pending user install approval): Git for Windows, WSL 2, Docker Desktop image builds, live PostgreSQL 16 `alembic upgrade head` (`0001→0008`), `EXPLAIN ANALYZE`, and Docker PG backup/restore.

## 7. Files Created (Recent Session: Demo, Deployment, Academic & Phase 12 Docs)
- `docs/ENVIRONMENT_VERIFICATION.md`
- `backend/scripts/seed_demo.py`, `backend/docker-entrypoint.sh`, `backend/.dockerignore`, `frontend/.dockerignore`
- `docker-compose.prod.yml`, `.env.production.example`
- `scripts/install.ps1`, `scripts/migrate.ps1`, `scripts/start-demo.ps1`, `scripts/start-prod-local.ps1`, `scripts/backup.ps1`, `scripts/restore.ps1`
- `docs/DEPLOYMENT.md`, `docs/PROJECT_REPORT.md`, `docs/VIVA_QA.md`
- `docs/assets/bug-tracker-preview.png`, `docs/assets/project-details-preview.png` (and refreshed `login-preview.png`, `dashboard-preview.png`, `analytics-preview.png`, `ai-generator-preview.png`)

## 8. Files Modified (Recent Session)
- `frontend/src/features/test-cases/TestCasesPage.tsx` (`UX-001`: swapped `Import CSV` ↔ `Export CSV` icons)
- `backend/scripts/seed_demo.py`, `scripts/start-demo.ps1`, `docs/DEPLOYMENT.md` (`DEMO-001`: `@demo.testflow.org` + `_ensure_sqlite_schema()`)
- `docs/TEST_REPORT.md`, `docs/SECURITY_AUDIT.md`, `docs/PERFORMANCE_REPORT.md`, `docs/PROGRESS.md`, `docs/HANDOFF.md`
- `backend/app/core/config.py` (version `1.0.0`, `log_format`, `log_file`)
- `backend/app/core/logging.py` (JSON/text formatter, rotating file handler, enhanced `RedactingFilter`)
- `backend/app/main.py` (hides `/docs`, `/redoc`, `/openapi.json` in `production` when `APP_DEBUG=false`)
- `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/vite.config.ts` (`preview.proxy`), `docker-compose.yml`
- `backend/pyproject.toml`, `frontend/package.json` (version `1.0.0`), `.env.example`, `.gitignore`
- `README.md`, `AGENTS.md`, `docs/TASKS.md`, `docs/PROGRESS.md`, `docs/HANDOFF.md`

## 9. Database Changes
**No new migrations in the latest docs session.** Current Alembic head remains **`0008_perf_indexes`** (**19 ORM tables**): `users`, `refresh_tokens`, `projects`, `project_members`, `test_suites`, `test_cases`, `test_steps`, `test_runs`, `test_results`, `artifacts`, `defects`, `defect_comments`, `defect_attachments`, `api_collections`, `api_saved_requests`, `api_request_history`, `ai_generation_jobs`, `reports`, `activity_logs`.
- Migration chain: `0001_initial_schema` → `0002_test_case_category_exec` → `0003_api_testing_tables` → `0004_web_step_timeout` → `0005_defect_module_upgrade` → `0006_ai_generation_jobs` → `0007_report_format_pdf` → `0008_perf_indexes`.
- Note: PostgreSQL uses Alembic `0001→0008`; zero-Docker SQLite demo initializes tables via `Base.metadata.create_all` in `backend/scripts/seed_demo.py` (because `0002–0007` use `ALTER` constraints unsupported by SQLite).

## 10. API Changes
**59 unique `/api/v1` paths / 76 HTTP operations across 12 OpenAPI tags:** `Health`, `Authentication`, `Users (Admin)`, `Projects`, `Test Suites`, `Test Cases`, `Test Execution`, `API Testing`, `Web Automation`, `Defects`, `AI Test Generator`, `Analytics & Reports`.
- Production behavior change: `/docs`, `/redoc`, and `/openapi.json` now return **`404`** when `APP_ENV=production` and `APP_DEBUG=false`.
- No new business endpoints added during academic documentation phase.

## 11. Commands Executed (Latest Verification Cycle)
- PowerShell parser validation across `scripts/*.ps1`
- YAML validation (`yaml.safe_load`) on `docker-compose.yml` & `docker-compose.prod.yml`
- `uv run --no-sync ruff check .` & `uv run --no-sync ruff format --check .` (`98` files)
- `uv run --no-sync mypy app`
- `uv run --no-sync pytest --cov=app --cov-report=term-missing`
- `npm run lint`, `npm run test`, `npm run build`, `npm audit --omit=dev --json`
- Clean SQLite demo bootstrap + double `seed_demo.py` idempotency test + `backup.ps1` / `restore.ps1` SHA-256 round-trip
- Live production-mode smoke test (`APP_ENV=production`, `demo_target` `:8001` + backend `:8000` + `vite preview` `:5173`) + Playwright screenshot capture
- Repo metrics & doc integrity check (`PROJECT_REPORT.md` 26 sections / 6 images, `VIVA_QA.md` 50 questions)

## 12. Actual Test Results (Phase 12 Baseline `2026-12-22`)
- **GitHub Actions CI (`ubuntu-latest`):** Run `51125881358` (`2a387b1`) — `Backend` & `Frontend` both **`success`** (also `d11825d` / `74f7add` green)
- **Local SQLite Demo Health:** `demo_target` `:8001/health` `200`, `/health/live` `200`, `/health/ready` `200`, `localhost:5173` `200`, `19` SQLite tables intact
- **Local vs Remote Tree:** `244` remote = `244` local blobs (`ONLY_LOCAL=[]`, `ONLY_REMOTE=[]`; `AGENTS.md` + Phase 12 docs updated)
- **Backend Ruff:** `0` errors (`All checks passed!`)
- **Backend mypy:** `0` errors across `73` source files
- **Backend Pytest & Coverage:** **`43 passed, 10 warnings in 29.48s`** · **`71.9%` coverage (`3,153 / 4,388` statements)**
- **Frontend ESLint & TS:** `0` errors; **Vitest:** **`6/6 passed`** (`2.53s`); **Vite Build:** **`310.65 kB` initial JS (`96.16 kB` gzip), `0` chunk warnings**; **`npm audit --omit=dev`:** **`0` vulnerabilities (`47` prod packages)**
- **API Latency (15 req each, in-process SQLite):** `health/live` p50 `0.73ms`/p95 `0.96ms`; `projects` p50 `3.79ms`/p95 `5.44ms`; `suites` p50 `5.57ms`/p95 `6.67ms`; `analytics/summary` p50 `5.89ms`/p95 `9.22ms`
- **Scripts / Compose / Smoke:** `9/9` PowerShell scripts OK; Compose YAML valid; SQLite seed idempotent; backup/restore SHA-256 verified; prod smoke test `/health` `200`, `/health/live` `200`, `/health/ready` `200`, `/docs` `404`, **`0` console/page errors**
- **Responsive UI Audit:** `15` routes × `3` viewports → **`0` horizontal overflows**, `0` mock leaks, `0` unlabeled buttons.
- **Unmeasured:** Frontend JS coverage (`@vitest/coverage-v8` not installed); Python CVE scan (`pip-audit` not installed).

## 13. Known Bugs / Warnings
- **`QA-BUG-006` (Low, Backlog):** 3-role RBAC (`admin`, `tester`, `developer`) vs 4 roles in SRS §8 (no `Viewer`).
- **`QA-BUG-007` (Low, Backlog):** CSV import/export implemented instead of JSON (`FR-016`).
- **`QA-BUG-008` (Env):** `git`, `docker`, `psql`, Firefox/WebKit, `pip-audit`, and `@vitest/coverage-v8` missing on local host.
- **Non-blocking test warnings (10):** `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult` and `httpx` per-request `cookies=<...>` deprecation.
- **Minor polish:** Revoke blob URLs on page unmount in screenshot preview modals; `smoke.log` file stayed empty during quiet smoke run because no WARNING/ERROR fired on root logger.

## 14. Current Blockers
- **Phase 12 Docker/PG/Git blocked on host installs:** `git`, `wsl --install` (WSL 2), `docker` (Docker Desktop), and `psql` are missing (see `docs/ENVIRONMENT_VERIFICATION.md`). RAM `15.71 GB` (`6.72 GB` free), `C:` `54.08 GB` free, `D:` `209.43 GB` free.
- **Host tooling:** Git for Windows (local clone/push), Docker Desktop (WSL 2), and PostgreSQL 16/17 are not yet installed locally (initial 244-file upload was pushed via GitHub REST Git Data API).
- **Optional AI live call:** No `GEMINI_API_KEY` configured in local `.env` (core platform works 100% without it; demo credentials are documented solely in `docs/DEPLOYMENT.md` — never here).

## 15. Security Concerns (Residual / Production Deployment)
- In-process rate limiters and `asyncio.create_task` runner reset on restart and are non-shared across workers (`UVICORN_WORKERS=1` required until Redis/Celery).
- `COOKIE_SECURE` defaults to `false` for local HTTP dev — **must** be set to `true` behind HTTPS/TLS in production.
- DNS-rebinding TOCTOU window on `URLGuard` for internet-facing multi-tenant deployments — mitigate via egress firewalling.
- Keep `ALLOW_LOCAL_TARGETS=false` on public deployments; keep `SECRET_KEY` strong (`32+` random chars) and out of version control.
- Note: Earlier `SEC-001`–`SEC-005` and `QA-BUG-001` are **FIXED** (see `docs/SECURITY_AUDIT.md`).

## 16. Decisions Requiring User Approval
1. **Install local host tools?** Confirm whether to install Git for Windows, Docker Desktop (WSL 2), or native PostgreSQL 16/17 for live container/migration verification and `git init`.
2. **Public/cloud deployment or repo visibility?** GitHub repo `shyamdatta010/testflow` is **public**; approve explicitly before changing visibility or deploying externally.
3. **SRS delta sign-off:** Confirm whether to keep 3 roles (`QA-BUG-006`) and CSV import/export (`QA-BUG-007`) as final academic scope or schedule changes.
4. **Live Gemini key / AI test run:** Optional — confirm if you want to configure a key locally to test live Gemini generation.

## 17. Recommended Next Task
1. **Approve Host Installs (Phase 12):** Install Git for Windows, WSL 2 (+ reboot), and Docker Desktop (see [ENVIRONMENT_VERIFICATION.md](ENVIRONMENT_VERIFICATION.md) for exact `winget` commands & official links).
2. **Complete Phase 12 Verification:** Safely attach local folder to `origin/main` via `git reset --mixed origin/main`, build Docker images, start PostgreSQL 16, run Alembic `0001→0008`, run `EXPLAIN ANALYZE`, verify Docker backup/restore & prod smoke tests, then create a verified local Git checkpoint.

---

*Note for AI assistants: On Windows, avoid parallel `edit_file` calls on existing files (line-duplication splice issue observed earlier); prefer clean single-file scripts with UTF-8 LF line endings. Also pass `--no-sync` to `uv run` when offline.*
