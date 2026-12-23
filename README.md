# TestFlow — Automated Software Testing and Quality Assurance Platform

[![TestFlow CI](https://github.com/shyamdatta010/testflow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shyamdatta010/testflow/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-2063EF?logo=python&logoColor=white)
![Node 22](https://img.shields.io/badge/Node.js-22-22A04F?logo=node.js&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-2063EF?logo=postgresql&logoColor=white)
![Docker Ready](https://img.shields.io/badge/Docker-Compose-28282A?logo=docker&logoColor=white)

**Recommended Final Academic Release:** **`v2.0.0`** *(awaiting tag approval; Alembic head `0013_run_reliability`, **26** ORM tables, **94** API paths / **120** ops, **18** lazy pages)* · **License:** Academic / University Software Engineering Project  
**Deployment:** Zero-cost local Windows 11 (Zero-Docker SQLite demo **or** Docker Compose + PostgreSQL 16)

TestFlow unifies software project management, requirements traceability (RTM), test case authoring (CSV & JSON `1.0`), automated Playwright web (Chromium, Firefox, WebKit) and HTTPX API execution, scheduled runs, real-time SSE monitoring, interactive manual test execution, 7-state defect tracking, Gemini AI-assisted test generation, and live QA analytics/PDF reporting inside a single dark-mode modular monolith.

---

## Screenshots (Live Production Build with `[DEMO]` Data)

| Sign-In (`LoginPage`) | Dashboard Overview (`DashboardPage`) |
| :---: | :---: |
| ![TestFlow Login](docs/assets/login-preview.png) | ![TestFlow Dashboard](docs/assets/dashboard-preview.png) |

| Project Details (`ProjectDetailsPage`) | Bug Tracker — 7-State Kanban (`BugTrackerPage`) |
| :---: | :---: |
| ![TestFlow Project Details](docs/assets/project-details-preview.png) | ![TestFlow Bug Tracker](docs/assets/bug-tracker-preview.png) |

| Live Analytics (`AnalyticsPage`) | AI Test Generator — Offline Safe (`AiTestGeneratorPage`) |
| :---: | :---: |
| ![TestFlow Analytics](docs/assets/analytics-preview.png) | ![TestFlow AI Generator](docs/assets/ux/after/ai_generator_desktop.png) |

### Cycle 2 UX & Responsive Screenshots (`docs/assets/ux/after/`)

| Dashboard — Desktop (`1440×900`) | Dashboard — Laptop (`1280×720`) |
| :---: | :---: |
| ![Dashboard Desktop](docs/assets/ux/after/dashboard_desktop.png) | ![Dashboard Laptop](docs/assets/ux/after/dashboard_laptop.png) |

| Dashboard — Tablet (`768×1024`) | Dashboard — Mobile (`390×844`) |
| :---: | :---: |
| ![Dashboard Tablet](docs/assets/ux/after/dashboard_tablet.png) | ![Dashboard Mobile](docs/assets/ux/after/dashboard_mobile.png) |

| Test Execution (`1440×900`) | Scheduled Tests (`1440×900`) |
| :---: | :---: |
| ![Test Execution](docs/assets/ux/after/test_execution_desktop.png) | ![Scheduled Tests](docs/assets/ux/after/schedules_desktop.png) |

| Bug Tracker (`1440×900`) | Before/After Audit |
| :---: | :---: |
| ![Bug Tracker](docs/assets/ux/after/bug_tracker_desktop.png) | See [docs/GUI_GUIDELINES.md §8](docs/GUI_GUIDELINES.md#8-cycle-2-visual-accessibility--blob-cleanup-hardening-2026-12-23) |

---

## Key Features (All 18 Pages Database-Backed)

- **Authentication & 4-Role RBAC:** Argon2id password hashing, HS256 JWT access tokens (`in-memory`), SHA-256-hashed rotating refresh tokens in `HttpOnly` `SameSite=Lax` cookies, CSRF `Origin`/`Referer` checks, `admin`/`tester`/`developer`/read-only `viewer` roles (`QA-BUG-006` closed), and cross-user `403` isolation.
- **Projects, Test Suites & Test Cases:** CRUD, archiving, member assignment, statistics, unique `{KEY}-TC-{NNN}` codes, duplication, search/filter/sort/pagination, formula-safe CSV import/export, and versioned **JSON `1.0`** import/export with preview, schema validation, duplicate detection, and transactional rollback (`FR-016`, `QA-BUG-007` closed).
- **Requirements & Traceability Matrix (RTM):** Requirement management linked many-to-many to test cases (`Requirement → Test Case → Run → Result → Defect`), live design/execution/verification coverage formulas, and CSV/PDF export (`0009_requirements_rtm`).
- **Automated Testing Engine & Reliability:** Background execution (`202 Accepted`), cooperative cancellation, bounded retries (`0..3`), `Idempotency-Key` protection, `MAX_CONCURRENT_RUNS=2` semaphore, explicit `interrupted` recovery on restart (`0013_run_reliability`), execution logs, PNG failure screenshots, and strict allowlists (zero arbitrary shell/Python execution).
- **Real-Time Monitoring (SSE, `FR-043`):** Authenticated `GET /api/v1/runs/{run_id}/events` stream with `RunEventBroker` ring buffer (`256`), secret scrubbing, heartbeats, `Last-Event-ID` catch-up, unbuffered Nginx proxy, and polling fallback (`LiveRunMonitor`).
- **Scheduled Test Execution (`FR-026`):** Single-worker persistent scheduler supporting `once`, `daily`, `weekly`, `interval`, and validated 5-field `cron`, timezone selection, overlap prevention, missed-run recovery, manual `run-now`, execution logs, and `ScheduledTestsPage` (`0012_scheduled_runs`).
- **Interactive Manual Test Execution:** Step-by-step manual sessions with preconditions, actual results, notes, PNG/JPEG/WebP evidence uploads, pause/resume/retest, mixed-suite semantics, and direct defect filing from failed steps (`0010_manual_execution`).
- **Postman-Inspired API Testing:** `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, query params, headers, Bearer/API-Key auth (stripped before persisting), `1 MiB` response cap, SSRF `URLGuard` (with IPv4-mapped IPv6/metadata hardening & fail-closed DNS, `SEC-201`), 5 assertions, collections, redacted history, and one-click save-as-test-case.
- **Low-Code Web Automation (Playwright Chromium, Firefox & WebKit):** 13 validated actions in isolated contexts with per-engine viewport/mode, installation checks, live screenshot timelines, side-by-side comparisons, and analytics/PDF exports. See [browser setup](docs/DEPLOYMENT.md#playwright-engines).
- **Defect Tracking:** Unique `{KEY}-BUG-{NNN}` IDs, 7-state lifecycle (`New → Open → In Progress → Resolved → Retest → Closed`, plus `Reopened`), Table & 7-column Kanban views, comments, activity history, PNG/JPEG/WebP screenshot uploads (magic-byte validated, `5 MiB` cap), and two-step user-confirmed auto-draft from failed runs.
- **AI Test Case Generator (Optional Gemini API):** Uses `google-genai 3.12.0` Interactions API `v1` (configurable `GEMINI_MODEL`, default `gemini-helium`, `store=False`), all 4 strategies (EP, BVA, Decision Table, State Transition), requirement linking to RTM, duplicate detection, flat JSON Schema validation, human review before saving strictly as `manual` `draft`, and graceful offline fallback when `GEMINI_API_KEY` is unset.
- **Reports, Analytics & Activity Logs:** Live database aggregations with honest metric formulas (including live RTM coverage), Recharts interactive charts, ReportLab A4 PDF (XML-escaped) & formula-safe CSV exports, and append-only audit logs.

---

## Architecture Overview

TestFlow is implemented as a **Modular Monolith** (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and Mermaid diagrams in [diagrams/](diagrams/README.md)):

```text
Browser (React 19 + TS + Vite 6 + Tailwind v4)
   │  /api/v1/* (Nginx unbuffered SSE proxy in Docker | Vite proxy locally)
   ▼
FastAPI Modular Monolith (backend/app/)
   ├── API Layer       (api/v1/endpoints/* — validated Pydantic v2 schemas)
   ├── Service Layer   (services/* — RBAC, RTM, Scheduler, RunEventBroker, AI, Analytics, ReportLab)
   ├── Execution Layer (executors/* — PlaywrightWebExecutor, ApiTestExecutor, URLGuard)
   ├── Repository/ORM  (repositories/*, models/* — 26 SQLAlchemy 2 async tables)
   └── Core            (config, JSON/text redacted logging, Argon2id/JWT, CSRF, rate limiters)
   │
   ▼
PostgreSQL 16 (Alembic 0001 -> 0013_run_reliability)
  └─ or SQLite demo DB (backend/storage/testflow_demo.db) for zero-Docker demo
```

### Repository Layout
```text
testflow/
├── .github/
│   ├── workflows/          # ci.yml (6-job CI) & release.yml (tag-based draft releases)
│   ├── ISSUE_TEMPLATE/     # Bug report, feature request & config
│   └── pull_request_template.md
├── backend/                # FastAPI, SQLAlchemy 2, Alembic (0001-0013), Pytest, Playwright, Dockerfile
│   ├── app/                # Core, models (26 tables), schemas, repos, services, executors, API
│   ├── demo_target/        # Controlled local sample app (http://127.0.0.1:8001)
│   └── scripts/seed_demo.py# Idempotent [DEMO] data seeder
├── frontend/               # React 19, TypeScript, Vite 6, Tailwind v4, Recharts, Dockerfile, nginx.conf
├── database/               # PostgreSQL init SQL
├── scripts/                # Windows 11 PowerShell scripts (install, start-demo, start-prod-local, migrate, backup, restore, stop-dev, check-env)
├── docs/                   # SRS, Architecture, GUI Guidelines, Reliability, Deployment, Security, Performance, QA Report
├── diagrams/               # Standalone Mermaid (.mmd) diagrams (incl. SSE sequence)
├── design/                 # Locked reference GUI image
├── CONTRIBUTING.md         # Contribution rules, branching, CI matrix & release steps
├── CHANGELOG.md            # Versioned release history (Keep a Changelog)
├── docker-compose.yml      # PostgreSQL + optional full/demo Compose profiles
├── docker-compose.prod.yml # Production-like local hardening override
├── .env.example            # Development env template
└── .env.production.example # Production env template
```

---

## Quick Start on Windows 11 (Zero Paid Cloud Services)

### Prerequisites
Check your environment first:
```powershell
.\scripts\check-env.ps1
```
- **Required for Zero-Docker Demo:** Node.js `22+`, npm `10+`, Python `3.12+`, `uv`.
- **Optional (for full PostgreSQL container deployment):** Docker Desktop (WSL 2) and Git for Windows.

---

### Option 1 — Zero-Docker Local Demo (Fastest, Free)
Uses a local SQLite database (`backend/storage/testflow_demo.db`), the controlled `demo_target` app (`:8001`), the built `frontend/dist` bundle (`:5173`), and clearly labeled **`[DEMO]`** data.

```powershell
# 1. Install dependencies, Playwright browsers, seed [DEMO] DB, and build frontend/dist
.\scripts\install.ps1 -InstallPlaywright -SeedSqliteDemo

# 2. Launch demo_target (:8001), backend (:8000), and built frontend preview (:5173)
.\scripts\start-demo.ps1 -SkipBuild
```
Open **http://localhost:5173** and sign in with any demo account:

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `demo.admin@demo.testflow.org` | `DemoAdmin!2026` |
| **Tester** | `demo.tester@demo.testflow.org` | `DemoTester!2026` |
| **Developer** | `demo.dev@demo.testflow.org` | `DemoDev!2026` |
| **Viewer** | `demo.viewer@demo.testflow.org` | `DemoViewer!2026` |

Stop by pressing `Ctrl+C` in each launched PowerShell window.

---

### Option 2 — Docker Compose Local Production Deployment
```powershell
# 1. Copy production env template and generate a strong SECRET_KEY
Copy-Item .env.production.example .env.production
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Paste into SECRET_KEY= and set a strong POSTGRES_PASSWORD= in .env.production

# 2. Build and launch PostgreSQL 16 + FastAPI backend + Nginx frontend + demo_target
.\scripts\start-prod-local.ps1 -WithDemoTarget -SeedDemo

# 3. Stop (database volume & screenshots preserved)
.\scripts\stop-dev.ps1
```
Open **http://localhost:5173** (`/api/` reverse-proxied to `backend:8000`; `/docs` hidden in `production` mode).

For complete deployment, migration, health-check, logging, and backup/restore documentation, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Backup & Restore (SHA-256 Verified)
```powershell
# Backup zero-Docker demo DB + uploaded screenshots
.\scripts\backup.ps1 -Mode sqlite-demo

# Backup Docker PostgreSQL DB + screenshots
.\scripts\backup.ps1 -Mode docker-postgres -PgUser testflow -PgDatabase testflow_db

# Restore (verifies SHA-256 checksums before overwriting)
.\scripts\restore.ps1 -Mode sqlite-demo -BackupDir .\backups\testflow_backup_YYYYMMDD_HHMMSS
```

---

## Continuous Integration & Release Preparation

GitHub Actions (`.github/workflows/ci.yml`) runs on every push/PR to `main` and `develop` using minimal `contents: read` permissions, frozen lockfiles (`uv sync --frozen --dev`, `npm ci`), caching, and artifact uploads (zero paid services):

| CI Job | Coverage |
| :--- | :--- |
| `backend` | Ruff lint/format, `mypy app`, Playwright Chromium/Firefox/WebKit, Pytest + coverage XML/HTML + JUnit artifact |
| `postgres-migrations` | Live `postgres:16-alpine` service: single-head check, `alembic upgrade head`, `0013 -> 0012 -> 0013` round-trip, 26-table/index verification, idempotent seed, `/health/ready` probe |
| `frontend` | ESLint, Prettier, `tsc -b --noEmit`, Vitest + V8 coverage/JUnit artifacts, Vite production build (`frontend-dist`) |
| `e2e-smoke` | Playwright Chromium smoke suite against built `frontend/dist` + live seeded FastAPI backend |
| `security-audit` | `pip-audit` on frozen production export (flags any new CVE outside documented `CVE-2026-137940`) + `npm audit --omit=dev` |
| `docker-build` | Dev & prod Compose config validation, Buildx builds (`backend` w/o browsers + `frontend`), non-root import probe, `nginx -t` |

Pushing a SemVer tag (`vMAJOR.MINOR.PATCH[-prerelease]`) triggers `.github/workflows/release.yml`, which builds `frontend/dist`, generates `SHA256SUMS.txt`, extracts `CHANGELOG.md` notes, and prepares a **draft** GitHub Release pending manual maintainer approval (no automatic public deployment). See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

### Verified CI Pipeline Results (Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) — Commit `6f5278d`)

| Check | Result |
| :--- | :--- |
| `backend` (`2m22s`) | **PASS** — Ruff clean · `mypy app` (`0` issues in `91` files) · **`72 passed`** · **`88%` coverage** (`7,569` stmts) |
| `postgres-migrations` (`51s`) | **PASS** — `0001→0013` · downgrade/upgrade round-trip · **`26/26` tables, `99` indexes** · `/health/ready` `200 ready` |
| `frontend` (`41s`) | **PASS** — ESLint/Prettier/`tsc -b` clean · **`11/11` files (`33/33` Vitest)** · `69.46%` stmts / `72.56%` branch · `319.56 kB` JS (`98.46 kB` gzip) |
| `e2e-smoke` (`47s`) | **PASS** — Built `frontend/dist` + live seeded FastAPI backend in Playwright Chromium |
| `security-audit` (`31s`) | **PASS** — `npm audit --omit=dev`: `0` vulns · `pip-audit`: only documented `pillow 13.0.0` (`CVE-2026-137940`), `0` new CVEs |
| `docker-build` (`53s`) | **PASS** — Dev/prod Compose configs valid · non-root backend import ok · Nginx `nginx -t` ok |
| Responsive UX Audit (4 viewports × 5 routes) | **0 horizontal overflows · 0 page errors** (`docs/assets/ux/after/`) |

---

## Troubleshooting

| Issue | Fix |
| :--- | :--- |
| `SECRET_KEY must be a strong 32+ char secret in production.` | Set a random 32+ char key in `.env.production` (see `python -c "import secrets; print(secrets.token_urlsafe(48))"`). |
| `/api/v1/health/ready` returns `503` | PostgreSQL isn't running or `DATABASE_URL` is incorrect. Start `docker compose up -d db` or use `.\scripts\start-demo.ps1`. |
| `uv run` fails offline inside restricted networks | Pass `--no-sync` (`uv run --no-sync ...`) once `.venv` is already installed. |
| `alembic upgrade head` fails on SQLite | Alembic migrations `0002–0013` target PostgreSQL; SQLite demo initializes all 26 tables automatically via `backend/scripts/seed_demo.py`. |
| `429 Too Many Requests` during testing | Sliding-window throttles active (`30/60s` auth, `60/60s` API execute, `10/60s` AI). Wait for `Retry-After`. |
| Reset `[DEMO]` database | Stop backend, delete `backend/storage/testflow_demo.db`, and re-run `.\scripts\start-demo.ps1`. |

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#9-troubleshooting) for additional diagnostics.

---

## Documentation Index
- [CONTRIBUTING.md](CONTRIBUTING.md) — Contribution rules, local setup, CI gates & release workflow
- [CHANGELOG.md](CHANGELOG.md) — Versioned release history
- [docs/HANDOFF.md](docs/HANDOFF.md) — Current release state & host notes
- [docs/EXECUTION_RELIABILITY.md](docs/EXECUTION_RELIABILITY.md) — Durable states, restart recovery & concurrency limits
- [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md) — Complete 26-section academic project report
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Full installation, Docker, migrations, logging & backup/restore guide
- [docs/SRS.md](docs/SRS.md) — IEEE 29148-inspired Software Requirements Specification
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Modular monolith design, SOLID principles & diagrams
- [docs/GUI_GUIDELINES.md](docs/GUI_GUIDELINES.md) — Locked dark monochrome design system
- [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) — REST API reference
- [docs/DEFECT_LIFECYCLE.md](docs/DEFECT_LIFECYCLE.md) — 7-state bug tracker workflow
- [docs/AI_MODULE.md](docs/AI_MODULE.md) — Gemini AI integration safeguards & limitations
- [docs/METRICS_AND_REPORTS.md](docs/METRICS_AND_REPORTS.md) — Quality metric formulas & PDF/CSV exports
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) — Independent Senior QA audit & coverage
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) — 12-domain security review & fixes
- [docs/PERFORMANCE_REPORT.md](docs/PERFORMANCE_REPORT.md) — Latency benchmarks & optimizations
- [docs/RELEASE_READINESS_AUDIT.md](docs/RELEASE_READINESS_AUDIT.md) — 19-domain final release-readiness audit
- [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) — Final release & tagging checklist
- [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) — Release notes & SemVer recommendation (`v2.0.0` vs `v1.6.0`)
- [docs/USER_MANUAL.md](docs/USER_MANUAL.md) — Step-by-step end-user manual (4 roles, 18 pages)
- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — Timed 10-minute live viva demonstration script
- [docs/VIVA_QA.md](docs/VIVA_QA.md) — 100 project-specific viva questions & answers (12 topics)
