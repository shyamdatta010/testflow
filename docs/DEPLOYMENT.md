# TestFlow Deployment, Operations & Backup Guide

**Version:** `1.0.0`  
**Target OS:** Windows 11 (local zero-cost deployment; no paid cloud services required)  
**Optional Container Runtime:** Docker Desktop (WSL 2) + Docker Compose v2

> **Important:** Do **not** deploy TestFlow publicly on the open internet without an HTTPS/TLS reverse proxy, `COOKIE_SECURE=true`, `ALLOW_LOCAL_TARGETS=false`, strong randomly generated secrets, and PostgreSQL egress isolation.

---

## 1. Deployment Options Overview

| Option | Cost | Prerequisites | Database | Best For |
| :--- | :---: | :--- | :--- | :--- |
| **A. Zero-Docker Local Demo** (`start-demo.ps1`) | Free | Node.js 22+, Python 3.12+, `uv` | Local SQLite (`backend/storage/testflow_demo.db`) | Instant Windows 11 viva demo without Docker/PostgreSQL |
| **B. Docker Compose Full Stack** (`start-prod-local.ps1`) | Free | Docker Desktop (WSL 2) | PostgreSQL 16 container (`pgdata` volume) | Clean, isolated, production-like local deployment |
| **C. Native PostgreSQL + PowerShell** | Free | Node 22+, Python 3.12+, `uv`, PostgreSQL 16/17 | Native PostgreSQL service | Local Windows dev/testing without Docker |

---

## 2. Option A — Zero-Docker Local Windows 11 Demo (Fastest)

1. **Install dependencies & build production frontend:**
   ```powershell
   .\scripts\install.ps1 -InstallPlaywright -SeedSqliteDemo
   ```
   - Safely copies `.env.example` → `.env` with a newly generated 48-byte `SECRET_KEY` (never printed).
   - Runs `uv sync` in `backend/` and installs Chromium, Firefox and WebKit (for live Web Automation).
   - Runs `alembic upgrade head` on `backend/storage/testflow_demo.db` and seeds `[DEMO]` data via `backend/scripts/seed_demo.py`.
   - Builds the production SPA bundle into `frontend/dist/`.

2. **Start Demo Target, Backend, and Built Frontend Preview:**
   ```powershell
   .\scripts\start-demo.ps1 -SkipBuild
   ```
   Services launched:
   - Controlled Demo Target: `http://127.0.0.1:8001`
   - FastAPI Backend: `http://127.0.0.1:8000` (API: `/api/v1`, Docs: `/docs`)
   - Built React SPA (`vite preview` proxying `/api/` → `:8000`): `http://localhost:5173`

3. **Demo Accounts (strictly local demonstration data):**

| Role | Email | Password |
| :--- | :--- | :--- |
| Admin | `demo.admin@demo.testflow.org` | `DemoAdmin!2026` |
| Tester | `demo.tester@demo.testflow.org` | `DemoTester!2026` |
| Developer | `demo.dev@demo.testflow.org` | `DemoDev!2026` |

4. **Stop:** Press `Ctrl+C` in each launched PowerShell window.

---

## 3. Option B — Docker Compose Local Production Deployment

1. **Create `.env.production` (never commit this file):**
   ```powershell
   Copy-Item .env.production.example .env.production
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Paste the generated value into `SECRET_KEY=` and set a strong `POSTGRES_PASSWORD=`. Match `DATABASE_URL` with the same password.

2. **Start the full stack (`db` + `backend` + `frontend`, optional `demo_target`):**
   ```powershell
   .\scripts\start-prod-local.ps1 -WithDemoTarget -SeedDemo
   ```
   Or manually:
   ```powershell
   docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml --profile full --profile demo up -d --build
   ```

3. **What runs automatically:**
   - `db`: PostgreSQL 16 (`127.0.0.1:5432` only in prod override) with `pg_isready` health check.
   - `backend`: Non-root `testflow` user, Python 3.12 + Playwright browsers, `docker-entrypoint.sh` executes `alembic upgrade head` automatically, starts Uvicorn with `--workers 1` (required for the single-worker `FR-026` scheduler loop), JSON logging, and `/docs` disabled in `production`.

   **Scheduler Environment Variables (`FR-026`):**
   - `SCHEDULER_ENABLED=true` (enables the in-process `asyncio` scheduler loop with startup missed-run recovery)
   - `SCHEDULER_POLL_SECONDS=30` (minimum `5s` poll interval)
   - `MAX_SCHEDULES_PER_PROJECT=50` (per-project schedule resource cap)
   - `MAX_CONCURRENT_RUNS=2` (semaphore cap on simultaneous background runs; startup recovery automatically marks stale `queued`/`running` rows as `interrupted`)
   - `frontend`: Multi-stage Nginx 1.27 serving gzipped static `dist/` with immutable asset caching, OWASP headers, `6m` upload cap, `/healthz` probe, and `/api/` reverse proxy to `backend:8000`.

4. **Verify status & logs:**
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
   docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f backend
   ```

5. **Stop (preserving database volume and screenshots):**
   ```powershell
   .\scripts\stop-dev.ps1
   # Or remove containers while keeping volumes:
   .\scripts\stop-dev.ps1 -RemoveContainers
   ```

---

## 4. Database Migrations (`scripts/migrate.ps1`)

```powershell
# Upgrade PostgreSQL (uses DATABASE_URL from .env)
.\scripts\migrate.ps1 -Action upgrade -Target head

# Upgrade zero-Docker SQLite demo DB
.\scripts\migrate.ps1 -Action upgrade -Target head -UseSqliteDemo

# Check current revision
.\scripts\migrate.ps1 -Action current -UseSqliteDemo

# View full migration history (0001 -> 0008_perf_indexes)
.\scripts\migrate.ps1 -Action history

# Rollback one revision (explicit confirmation required)
.\scripts\migrate.ps1 -Action downgrade -Target -1 -ConfirmDowngrade -UseSqliteDemo
```

Current migration chain (`backend/alembic/versions/`):
`0001_initial_schema` → `0002_test_case_category_exec` → `0003_api_testing_tables` → `0004_web_step_timeout` → `0005_defect_module_upgrade` → `0006_ai_generation_jobs` → `0007_report_format_pdf` → `0008_perf_indexes` (head, 19 tables).

---

## 5. Health-Check Endpoints

| Service | Endpoint | Expected HTTP | Purpose |
| :--- | :--- | :---: | :--- |
| Backend Liveness | `GET /api/v1/health/live` | `200 OK` | Confirms FastAPI process is alive |
| Backend Readiness | `GET /api/v1/health/ready` | `200 OK` / `503` | Verifies DB connectivity (`SELECT 1`) & honest AI key state |
| Frontend (Nginx) | `GET /healthz` | `200 OK` | Container liveness probe (`ok`) |
| Demo Target | `GET http://127.0.0.1:8001/health` | `200 OK` | Controlled sample app health probe |

---

## 6. Logging Configuration

Configured via `backend/app/core/logging.py` and environment variables:
- `LOG_FORMAT=text` (default in `.env.example` for readable local dev) or `LOG_FORMAT=json` (single-line UTC JSON logs in production / Docker).
- `LOG_FILE=./logs/testflow.log` enables automatic rotating file output (`5 MiB` max per file, `5` rotated backups). Leave empty in Docker to stream to stdout for Docker's `json-file` log driver.
- `RedactingFilter` automatically redacts credential-like key/value pairs (`authorization`, `password`, `secret`, `api_key`, `token`) in both text and JSON formats.

---

## 7. Backup & Restore Procedures

### Create Backup (with SHA-256 checksum manifest)
```powershell
# Zero-Docker SQLite demo database + screenshots/artifacts
.\scripts\backup.ps1 -Mode sqlite-demo

# PostgreSQL inside Docker Compose container
.\scripts\backup.ps1 -Mode docker-postgres -PgUser testflow -PgDatabase testflow_db

# Native PostgreSQL installation
.\scripts\backup.ps1 -Mode postgres -PgUser testflow -PgDatabase testflow_db
```
Backups are stored under `backups/testflow_backup_YYYYMMDD_HHMMSS/` (gitignored) with `checksums.sha256`.

### Restore Backup (verifies SHA-256 checksums before overwriting)
```powershell
# Stop backend first to avoid open SQLite/DB writes during restore!
.\scripts\restore.ps1 -Mode sqlite-demo -BackupDir .\backups\testflow_backup_20261222_170000

# Docker PostgreSQL
.\scripts\restore.ps1 -Mode docker-postgres -BackupDir .\backups\testflow_backup_20261222_170000
```
Pass `-Yes` only in automated scripts; interactively, type `RESTORE` to confirm.

### Recommended Backup Schedule
- Before running major Alembic migrations (`alembic upgrade head`).
- Daily automated Task Scheduler backup if used for continuous team QA.
- Periodically verify restores on a test copy (never trust unverified backups).

---

## 8. Production Environment Checklist
- [ ] `APP_ENV=production` and `APP_DEBUG=false` (hides `/docs`, `/redoc`, `/openapi.json`).
- [ ] Strong random `SECRET_KEY` (32+ chars; backend refuses to start in production if weak/default).
- [ ] `CORS_ORIGINS` set strictly to the exact frontend origin (no `*`).
- [ ] `COOKIE_SECURE=true` once HTTPS/TLS termination is active.
- [ ] `ALLOW_LOCAL_TARGETS=false` unless testing a controlled local demo app.
- [ ] `UVICORN_WORKERS=1` until rate limiters & background execution move to Redis/Celery (`ADR-011`).
- [ ] `GEMINI_API_KEY` kept strictly on the backend (optional; core platform runs without it).
- [ ] Regular backups verified with `restore.ps1`.
- [ ] Reverse proxy / firewall limits access to PostgreSQL port `5432`.

---

## 9. Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `RuntimeError: SECRET_KEY must be a strong 32+ char secret in production.` | Using placeholder/short `SECRET_KEY` with `APP_ENV=production` | Generate key via `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `/api/v1/health/ready` returns `503` | PostgreSQL stopped or wrong `DATABASE_URL` | Start DB (`docker compose up -d db`) or switch to SQLite demo (`start-demo.ps1`) |
| `429 Too Many Requests` on login/register/API execute | Hit sliding-window rate limiter (`30/60s` auth, `60/60s` API, `10/60s` AI) | Wait for `Retry-After` header duration |
| Playwright browser fails to launch | Missing browser binary, runtime dependency or display | See [Playwright engines](#playwright-engines) |
| `403` when targeting `http://127.0.0.1:8001` | `ALLOW_LOCAL_TARGETS=false` | Set `ALLOW_LOCAL_TARGETS=true` strictly in local demo `.env` |
| Port `5173`, `8000`, or `8001` already in use | Previous dev/demo server still running | Close the existing PowerShell window or inspect via `Get-NetTCPConnection -LocalPort 8000` |
| Frontend cannot reach backend API in `vite preview` | `VITE_API_BASE_URL` points to wrong host | Rebuild with `VITE_API_BASE_URL=/api/v1` (uses `vite.config.ts` `preview.proxy`) |
| Reset demo data cleanly | Need fresh `[DEMO]` records | Stop backend, delete `backend/storage/testflow_demo.db`, re-run `.\scripts\start-demo.ps1` |

## Playwright engines

From the repository root in PowerShell run

```powershell
Set-Location backend
uv sync --dev
uv run playwright install chromium firefox webkit
```

Use the backend service account and the same PLAYWRIGHT_BROWSERS_PATH for installation and runtime. Reinstall after upgrading Playwright. Use the full Chromium installation including the regular executable. The Windows installer with -InstallPlaywright, Docker backend with INSTALL_PLAYWRIGHT=true and Linux CI install all three. On Linux use `uv run playwright install --with-deps chromium firefox webkit` with permission to install system dependencies. Use headless mode on servers without a graphical display.

Check GET /api/v1/web-automation/actions or the web browser selector. Availability checks for the expected executable file. Actual launch also requires OS libraries and a compatible host. A missing selected engine returns 503 before queueing. Run `uv run playwright install firefox` or the corresponding engine command and refresh. A failure on launch records an error. TestFlow never substitutes another engine.

Use only authorized targets. The automated test fixture starts its own loopback demo with local targets enabled just for the tests. Keep production target validation enabled.
