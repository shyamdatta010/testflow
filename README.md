# TestFlow — Automated Software Testing and Quality Assurance Platform

**Version:** `1.0.0` · **License:** Academic / University Software Engineering Project  
**Deployment:** Zero-cost local Windows 11 (Zero-Docker SQLite demo **or** Docker Compose + PostgreSQL 16)

TestFlow unifies software project management, test case authoring, automated Playwright web and HTTPX API test execution, 7-state defect tracking, Gemini AI-assisted test generation, and live QA analytics/PDF reporting inside a single dark-mode modular monolith.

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

## Key Features (All 16 Pages Database-Backed)

- **Authentication & RBAC:** Argon2id password hashing, HS256 JWT access tokens (`in-memory`), SHA-256-hashed rotating refresh tokens in `HttpOnly` `SameSite=Lax` cookies, CSRF `Origin` checks, `admin`/`tester`/`developer` roles, and cross-user `403` isolation.
- **Projects, Test Suites & Test Cases:** CRUD, archiving, member assignment, statistics, unique `{KEY}-TC-{NNN}` codes, duplication, search/filter/sort/pagination, and formula-safe CSV import/export.
- **Automated Testing Engine:** Background execution (`202 Accepted`), cooperative cancellation, retry failed tests, timeouts, execution logs, PNG failure screenshots, and strict allowlists (zero arbitrary shell/Python execution).
- **Postman-Inspired API Testing:** `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, query params, headers, Bearer/API-Key auth (stripped before persisting), `1 MiB` response cap, SSRF `URLGuard`, 5 assertions (`status_code`, `response_time_ms`, `json_key`, `body_contains`, `content_type`), collections, sanitized history, and one-click save-as-test-case.
- **Low-Code Web Automation (Playwright Chromium, Firefox and WebKit):** 13 validated actions (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, `screenshot`) in isolated contexts with per-step timeouts and live screenshot timelines. In Web Automation or Test Execution, select one or more engines and set each viewport and launch mode. Chromium is the default. Compare outcomes and durations in run details, analytics and PDF/CSV reports. See [browser setup](docs/DEPLOYMENT.md#playwright-engines).
- **Defect Tracking:** Unique `{KEY}-BUG-{NNN}` IDs, 7-state lifecycle (`New → Open → In Progress → Resolved → Retest → Closed`, plus `Reopened`), Table & 7-column Kanban views, comments, activity history, PNG/JPEG/WebP screenshot uploads (magic-byte validated, `5 MiB` cap), and two-step user-confirmed auto-draft from failed runs.
- **AI Test Case Generator (Optional Gemini API):** Uses `google-genai` Interactions API (`gemini-4-hydrogen`, `store=False`), Equivalence Partitioning & Boundary Value Analysis, JSON Schema output validation, prompt-injection delimiters, human review before saving strictly as `manual` `draft`, and graceful offline fallback when `GEMINI_API_KEY` is unset.
- **Reports, Analytics & Activity Logs:** Live database aggregations with honest metric formulas (zero fabricated code/requirements coverage), Recharts interactive charts, ReportLab A4 PDF (XML-escaped) & formula-safe CSV exports, and append-only audit logs.

---

## Architecture Overview

TestFlow is implemented as a **Modular Monolith** (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and 16 Mermaid diagrams in [diagrams/](diagrams/README.md)):

```text
Browser (React 19 + TS + Vite 6 + Tailwind v4)
   │  /api/v1/* (Nginx proxy in Docker | Vite proxy locally)
   ▼
FastAPI Modular Monolith (backend/app/)
   ├── API Layer       (api/v1/endpoints/* — validated Pydantic v2 schemas)
   ├── Service Layer   (services/* — RBAC, DefectStateMachine, AI, Analytics, ReportLab)
   ├── Execution Layer (executors/* — PlaywrightWebExecutor, ApiTestExecutor, URLGuard)
   ├── Repository/ORM  (repositories/*, models/* — 19 SQLAlchemy 2 async tables)
   └── Core            (config, JSON/text redacted logging, Argon2id/JWT, rate limiters)
   │
   ▼
PostgreSQL 16 (Alembic 0001 -> 0008_perf_indexes)
  └─ or SQLite demo DB (backend/storage/testflow_demo.db) for zero-Docker demo
```

### Repository Layout
```text
testflow/
├── backend/                # FastAPI, SQLAlchemy 2, Alembic (0001-0008), Pytest, Playwright, Dockerfile
│   ├── app/                # Core, models (19 tables), schemas, repos, services, executors, API
│   ├── demo_target/        # Controlled local sample app (http://127.0.0.1:8001)
│   └── scripts/seed_demo.py# Idempotent [DEMO] data seeder
├── frontend/               # React 19, TypeScript, Vite 6, Tailwind v4, Recharts, Dockerfile, nginx.conf
├── database/               # PostgreSQL init SQL
├── scripts/                # Windows 11 PowerShell scripts (install, start-demo, start-prod-local, migrate, backup, restore, stop-dev, check-env)
├── docs/                   # SRS, Architecture, GUI Guidelines, Deployment, Security, Performance, QA Report
├── diagrams/               # 16 standalone Mermaid (.mmd) diagrams
├── design/                 # Locked reference GUI image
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

## Verified Quality, Security & Performance Snapshot

| Check | Result |
| :--- | :--- |
| Backend Lint (`ruff check app tests demo_target scripts`) | **0 errors** |
| Backend Typecheck (`mypy app`) | **0 errors (73 source files)** |
| Backend Tests & Coverage (`pytest --cov=app`) | **43 / 43 passed · 71.9% coverage (`3,153 / 4,388` statements)** |
| Frontend Lint & Typecheck (`eslint .`, `tsc -b`) | **0 errors** |
| Frontend Tests (`vitest run`) | **6 / 6 passed** |
| Frontend Prod Bundle (`vite build`) | **`310.65 kB` initial JS (`96.16 kB` gzip) · 0 warnings** |
| Dependency Audit (`npm audit --omit=dev`) | **0 vulnerabilities (47 prod packages)** |
| Production Smoke Test (`APP_ENV=production`) | **`/health/live` 200 · `/health/ready` 200 · `/docs` 404 · 0 console/page errors** |
| Responsive Playwright Audit (15 routes × 3 viewports) | **0 horizontal overflows · 0 mock leaks** |

---

## Troubleshooting

| Issue | Fix |
| :--- | :--- |
| `SECRET_KEY must be a strong 32+ char secret in production.` | Set a random 32+ char key in `.env.production` (see `python -c "import secrets; print(secrets.token_urlsafe(48))"`). |
| `/api/v1/health/ready` returns `503` | PostgreSQL isn't running or `DATABASE_URL` is incorrect. Start `docker compose up -d db` or use `.\scripts\start-demo.ps1`. |
| `uv run` fails offline inside restricted networks | Pass `--no-sync` (`uv run --no-sync ...`) once `.venv` is already installed. |
| `alembic upgrade head` fails on SQLite | Alembic migrations `0002–0007` target PostgreSQL; SQLite demo initializes all 19 tables automatically via `backend/scripts/seed_demo.py`. |
| `429 Too Many Requests` during testing | Sliding-window throttles active (`30/60s` auth, `60/60s` API execute, `10/60s` AI). Wait for `Retry-After`. |
| Reset `[DEMO]` database | Stop backend, delete `backend/storage/testflow_demo.db`, and re-run `.\scripts\start-demo.ps1`. |

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#9-troubleshooting) for additional diagnostics.

---

## Documentation Index
- [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md) — Complete 26-section academic project report
- [docs/VIVA_QA.md](docs/VIVA_QA.md) — 50 project-specific viva questions & detailed answers
- [docs/HANDOFF.md](docs/HANDOFF.md) — Current release state & host notes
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
