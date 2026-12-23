# TestFlow — End-User Manual

**Platform:** TestFlow Automated Software Testing & QA Platform (`v2.0.0` Candidate)  
**Target OS:** Windows 11 (Zero-Docker SQLite demo or Docker Compose + PostgreSQL 16)

---

## 1. Quick Installation & Startup

### Option A — Zero-Docker Local Demo (Recommended for Quick Evaluation)
Prerequisites: Python `3.12+`, `uv`, Node.js `22+`, `npm 10+`.
```powershell
.\scripts\check-env.ps1
.\scripts\install.ps1 -InstallPlaywright -SeedSqliteDemo
.\scripts\start-demo.ps1 -SkipBuild
```
Open **http://localhost:5173**. Press `Ctrl+C` in each launched window to stop.

### Option B — Docker Compose + PostgreSQL 16 (Production-Like Local)
Requires Docker Desktop with WSL 2.
```powershell
Copy-Item .env.production.example .env.production
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Paste generated secret into SECRET_KEY= and set POSTGRES_PASSWORD= in .env.production
.\scripts\start-prod-local.ps1 -WithDemoTarget -SeedDemo
# Stop later (volumes preserved):
.\scripts\stop-dev.ps1
```

### Demo Accounts (Zero-Docker / Seeded Data Only)
| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Admin** | `demo.admin@demo.testflow.org` | `DemoAdmin!2026` | Full platform access + user/role management |
| **Tester** | `demo.tester@demo.testflow.org` | `DemoTester!2026` | Author cases, run tests, schedules, AI, defects |
| **Developer** | `demo.dev@demo.testflow.org` | `DemoDev!2026` | Inspect runs/logs, triage & resolve assigned defects |
| **Viewer** | `demo.viewer@demo.testflow.org` | `DemoViewer!2026` | Strict read-only access on assigned projects |

---

## 2. Role & Navigation Guide (All 18 Pages)

- **Public pages:** `/login`, `/register`.
- **Sidebar navigation:** `Search`, `Dashboard`, `Projects` (+ `Project Details`), `Requirements` (live RTM), `Schedules`, `Reports`, `Analytics`, `Activity Logs`, `Settings`, plus `Open AI Generator`.
- **Topbar project tabs:** `Overview`, `RTM`, `Suites`, `Tests`, `Runs`, `API`, `Web`, `Bugs`, plus `+ New Run` CTA.

---

## 3. Core Workflows

### 3.1 Projects, Suites & Test Cases (CSV / JSON `1.0`)
1. Open **Projects** → create a project with a unique key (e.g., `SHOP`) and assign members with roles.
2. Open **Suites** → group cases logically (e.g., `Smoke`, `Regression`, `Auth`).
3. Open **Tests** → create manual, API, or web cases (unique `{KEY}-TC-{NNN}` codes).
4. Use **Import / Export** to download CSV or versioned **JSON `1.0`** templates, preview valid/duplicate/invalid items, and import atomically (rollbacks on failure).

### 3.2 Requirements & Traceability Matrix (RTM)
1. Open **Requirements** → add `Functional` or `Non-Functional` requirements with MoSCoW priority and acceptance criteria.
2. Link one or more test cases to each requirement.
3. Inspect live **Test-Design**, **Execution**, and strict **Verification Coverage** (a requirement only counts as *Verified* when its latest linked test passed with no open defects). Export as **CSV** or **PDF**.

### 3.3 Automated API Testing
1. Open **API** tab → select HTTP method (`GET`/`POST`/`PUT`/`PATCH`/`DELETE`), URL, query params, headers, JSON body, and optional auth (credentials are stripped before persistence).
2. Add assertions (`status_code`, `response_time_ms`, `json_key`, `body_contains`, `content_type`).
3. Execute against an authorized target (e.g., `http://127.0.0.1:8001/health`). Click **Save as Test Case** to reuse in automated runs.

### 3.4 Low-Code Multi-Browser Web Automation
1. Open **Web** tab → build steps using the 13 validated actions (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, `screenshot`).
2. Choose one or more installed engines (**Chromium** default, **Firefox**, **WebKit**), viewport preset (`Desktop` / `Mobile`), and launch mode.
3. Execute and inspect per-step results, browser comparisons, and zoomable screenshots (`+`, `-`, `0`, `Escape`, Download).

### 3.5 Interactive Manual Execution & Mixed Suites
1. Open **Runs** → switch to **Manual Execution** (or click a `pending_manual` run triggered from a mixed suite).
2. Record actual results, notes, and `passed`/`failed`/`blocked`/`skipped` outcomes per step.
3. Upload PNG/JPEG/WebP evidence (`≤ 5 MiB`). Use **Pause / Resume**, **Complete Session**, or **Retest**.
4. Click **Create Defect** on any failed/blocked step to file a linked bug.

### 3.6 Live Monitoring (SSE) & Scheduled Runs (`FR-026`)
- **Runs (`LiveRunMonitor`):** Shows live step progress, counters, logs, heartbeat indicator, and **Cancel**. Falls back automatically to polling if SSE disconnects.
- **Schedules:** Create `once`, `daily`, `weekly`, `interval`, or 5-field `cron` schedules with timezone selection, overlap lock, missed-run recovery (`skip`/`run_once`), manual **Run Now**, and execution history logs.

### 3.7 Defect Tracking (7-State Kanban & Table)
- Open **Bugs** → switch between **Table** and **7-column Kanban** (`New → Open → In Progress → Resolved → Retest → Closed`, plus `Reopened`).
- Filter by severity, priority, assignee, or status. Add comments, inspect activity history, and attach validated PNG/JPEG/WebP screenshots.
- Failed automated runs offer a **two-step auto-draft** confirmation dialog before persisting a bug.

### 3.8 AI Test Case Generator (Optional Gemini API)
- Works **offline gracefully** when `GEMINI_API_KEY` is unset (amber banner shown).
- To enable locally, copy `.env.example` → `backend/.env` and set `GEMINI_API_KEY` (never commit or paste into chat). Default model: `gemini-helium` (configurable via `GEMINI_MODEL`).
- Select scenario types + strategies (`EP`, `BVA`, `Decision Table`, `State Transition`), optionally link project requirements, generate drafts, review duplicates, and approve strictly as `manual` `draft` cases.

### 3.9 Reports, Analytics & Activity Logs
- **Analytics:** Live DB KPIs, execution trends, defect severity breakdowns, browser comparisons, and RTM metrics.
- **Reports:** Export A4 **PDF** (ReportLab) or **CSV** snapshots.
- **Activity Logs:** Append-only audit trail of project, case, run, defect, and schedule events.

---

## 4. Backup, Restore & Troubleshooting
```powershell
.\scripts\backup.ps1 -Mode sqlite-demo
.\scripts\restore.ps1 -Mode sqlite-demo -BackupDir .\backups\testflow_backup_YYYYMMDD_HHMMSS
```
- **`403 Forbidden`:** Expected for `Viewer` attempting mutations or users accessing non-member projects.
- **`429 Too Many Requests`:** Rate limits active (`30/60s` auth, `60/60s` API, `10/60s` AI); wait for `Retry-After`.
- **`503` on `/health/ready`:** Start PostgreSQL (`docker compose up -d db`) or use `.\scripts\start-demo.ps1`.
- **Stuck old demo DB schema:** Pre-`0011` `backend/storage/testflow_demo.db` files lack the `viewer` constraint; back up and delete it (with your approval) to re-seed cleanly.
