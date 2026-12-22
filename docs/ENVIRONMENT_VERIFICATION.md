# Phase 12: Environment & Deployment Verification — TestFlow

**Verification Date:** `2026-12-22`  
**Project Version:** `1.0.0` (Development Cycle 2 — Baseline Verification)  
**Host OS:** Microsoft Windows 11 Home Single Language (`10.0.26300`, Build `26300`, 64-bit)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (Public, `main`)

> **Integrity Statement:** Every version, hardware figure, HTTP status, table count, commit SHA, and CI run below was measured live on `2026-12-22`. Docker Desktop, WSL 2, PostgreSQL 16, and Git for Windows are **not installed** on this host; therefore **none** of the Docker/PostgreSQL steps were executed or claimed as passed. No system-level software was installed without user approval.

---

## 1. Windows 11 Host System Resources

| Resource | Measured Value | Sufficient for Docker + PG16 + Playwright? |
| :--- | :--- | :---: |
| **OS** | Microsoft Windows 11 Home Single Language (`Build 26300`, 64-bit) | Yes (WSL 2 supported) |
| **CPU** | `12` logical cores (`1` physical processor) | Yes |
| **RAM** | **`15.71 GB`** total (`6.72 GB` currently free) | Yes (limit WSL 2 to ~4–6 GB via `.wslconfig`) |
| **Drive `C:`** | **`54.08 GB`** free / `237.18 GB` total (`183.09 GB` used) | Yes (recommend ~20–25 GB headroom) |
| **Drive `D:`** | **`209.43 GB`** free / `912.62 GB` total (`703.19 GB` used) | Yes (optional Docker disk location) |

---

## 2. Installed & Missing Toolchain Status

| Tool | Status | Exact Path / Version | Notes |
| :--- | :---: | :--- | :--- |
| **Node.js** | **OK** | `C:\Program Files\nodejs\node.exe` (`v22.1.0`) | Ready |
| **npm** | **OK** | `C:\Program Files\nodejs\npm.ps1` (`10.7.0`) | Ready |
| **Python** | **OK** | `C:\Users\shyam\AppData\Local\Programs\Python\Python312\python.exe` (`3.12.10`) | Ready |
| **`uv`** | **OK** | `C:\Users\shyam\.local\bin\uv.exe` (`0.12.10`) | Ready |
| **`winget`** | **OK** | `C:\Users\shyam\AppData\Local\Microsoft\WindowsApps\winget.exe` | Can install approved tools cleanly |
| **`gh` CLI** | **OK** | Antigravity GitHub plugin (`C:\Users\shyam\.gemini\antigravity\bin\gh.cmd`) | Authenticated as `shyamdatta010` |
| **Google Chrome** | **OK** | `C:\Program Files\Google\Chrome\Application\chrome.exe` | Used by Playwright Chromium tests |
| **Playwright Python pkg** | **OK** | Installed in `backend/.venv` | Works with system Chrome |
| **Bundled `ms-playwright` Chromium** | **Missing (Optional)** | `%LOCALAPPDATA%\ms-playwright` absent | Optional: `uv run --no-sync playwright install chromium` |
| **Git for Windows** | **MISSING** | Not on `PATH` or `C:\Program Files\Git\cmd\git.exe` | **Blocker** for local Git history / `git clone` / branch tracking |
| **WSL 2** | **MISSING** | `wsl.exe` stub exists; `wsl --status` reports WSL **not installed** | **Blocker** for Docker Desktop (WSL 2 backend) |
| **Docker Desktop** | **MISSING** | Not on `PATH` or `C:\Program Files\Docker\Docker\Docker Desktop.exe` | **Blocker** for Docker image builds & Compose PG16 |
| **PostgreSQL (`psql` / `pg_isready`)** | **MISSING** | Not on `PATH` or `C:\Program Files\PostgreSQL` | **Blocker** for native PostgreSQL verification |

---

## 3. Official Download Links & Approved Installation Instructions

> **Do NOT install automatically without explicit user approval.** Run these commands in an **Administrator PowerShell** window if you approve installation:

### A. Git for Windows
- **Official Link:** https://git-scm.com/download/win
- **`winget` Command:**
  ```powershell
  winget install --id Git.Git -e --source winget
  ```
- **Verify (new PowerShell window):**
  ```powershell
  git --version
  git config --global user.name "Your Name"
  git config --global user.email "your-github-noreply@users.noreply.github.com"
  ```

### B. WSL 2 (Required by Docker Desktop on Windows 11)
- **Official Docs:** https://learn.microsoft.com/en-us/windows/wsl/install
- **Command (Admin PowerShell, requires reboot):**
  ```powershell
  wsl --install
  # After reboot, confirm WSL 2 default:
  wsl --status
  ```

### C. Docker Desktop for Windows
- **Official Link:** https://www.docker.com/products/docker-desktop/
- **`winget` Command (after WSL 2 + reboot):**
  ```powershell
  winget install --id Docker.DockerDesktop -e --source winget
  ```
- **Verify:**
  ```powershell
  docker --version
  docker compose version
  ```

### D. Native PostgreSQL 16 (Optional — only if NOT using Docker PG16)
- **Official Link:** https://www.postgresql.org/download/windows/
- **`winget` Command:**
  ```powershell
  winget install --id PostgreSQL.PostgreSQL.16 -e --source winget
  ```

### E. Optional Bundled Playwright Chromium (for standalone execution without system Chrome)
```powershell
cd "C:\Users\shyam\.gemini\antigravity\scratch\testflow\backend"
uv run --no-sync playwright install chromium
```

---

## 4. GitHub Repository & Local-vs-Remote Verification

- **Repository:** https://github.com/shyamdatta010/testflow (**Public**, `main`)
- **Local `.git` directory:** **Absent** (cannot run `git status`, `git branch -vv`, or `git diff` until Git for Windows is installed).
- **Remote Commit History (verified via `gh api`):**

| Commit | Date (UTC) | Message | CI Run / Status |
| :---: | :---: | :--- | :---: |
| `2a387b1` | `2026-12-22T17:40:14Z` | `fix(ux,demo): swap Import/Export CSV icons and fix demo seed emails` | `51125881358` — **`success`** |
| `d11825d` | `2026-12-22T17:20:39Z` | `docs(audit): sync TEST_REPORT, SECURITY_AUDIT, PERFORMANCE_REPORT, and HANDOFF for v1.0.0` | `51121591287` — **`success`** |
| `74f7add` | `2026-12-22T17:11:47Z` | `fix(ci): format backend/frontend and install Playwright Chromium in CI` | `51119600079` — **`success`** |
| `9dd22d1` | `2026-12-22T17:00:24Z` | `feat: initial upload of TestFlow v1.0.0` | `51117058789` — `failure` (fixed in `74f7add`) |
| `318e6ac` | `2026-12-22T16:56:28Z` | `Initial commit` | — |

- **Local vs. Remote File Tree Comparison (`2a387b1`):**
  - Remote blobs: **`244`** | Local clean blobs: **`244`**
  - `ONLY_LOCAL`: **`[]`** | `ONLY_REMOTE`: **`[]`**
  - Genuine content diff: **`AGENTS.md` only** (Cycle 2 permanent rules added locally) + this Phase 12 doc checkpoint.
  - Other 9 SHA-1 differences (`.gitkeep` files, `testing.py`, `project_repo.py`, `project_service.py`) are strictly **Windows CRLF (`\r\n`) vs GitHub LF (`\n`)** line endings (normalized automatically by `.gitattributes` once Git is installed).
- **`.gitignore` & Secrets Verification:**
  - `.env` does **not** exist locally. Zero `.env`, `.env.production`, `.db`, `.sqlite`, `.dump`, `backups/`, `logs/`, `node_modules/`, or `.venv/` files exist in any remote commit.
  - Deep regex content scan across all `244` files found **`0`** exposed API keys, GitHub/AWS/OpenAI tokens, private keys, or real JWTs.

### Safe Procedure to Attach Local Folder to Existing Remote (Once Git Is Installed)
**Do NOT run `git init && git commit && git push --force`.** Instead, attach cleanly preserving existing remote history and local untracked runtime files (`testflow_demo.db`, `node_modules`, `.venv`):

```powershell
cd "C:\Users\shyam\.gemini\antigravity\scratch\testflow"
git init -b main
git remote add origin https://github.com/shyamdatta010/testflow.git
git fetch origin
# Attach main to exact remote commit WITHOUT overwriting local untracked files or AGENTS.md:
git reset --mixed origin/main
git branch --set-upstream-to=origin/main main
# Inspect exact diff before committing anything:
git status
git diff
```

---

## 5. Zero-Docker SQLite Demo Verification (LIVE & HEALTHY)

Verified on `2026-12-22` while all 3 demo servers were running:

| Check | Endpoint / Target | Result |
| :--- | :--- | :---: |
| Controlled Demo Target | `http://127.0.0.1:8001/health` | **HTTP 200** (`{"status":"healthy","service":"demo-shop"}`) |
| Backend Liveness | `http://127.0.0.1:8000/api/v1/health/live` | **HTTP 200** (`version: "1.0.0"`, `status: "ok"`) |
| Backend Readiness | `http://127.0.0.1:8000/api/v1/health/ready` | **HTTP 200** (`status: "ready"`, DB `up`, AI `not_configured`) |
| Built Frontend Preview | `http://localhost:5173/` | **HTTP 200** (`dist/index.html`, dark shell) |
| SQLite Schema & Data | `backend/storage/testflow_demo.db` | **`19` tables intact** (`users: 3`, `projects: 2`, `test_suites: 4`, `test_cases: 12`, `test_steps: 27`, `test_runs: 6`, `test_results: 18`, `defects: 7`, `defect_comments: 7`, `api_collections: 2`, `api_saved_requests: 4`, `api_request_history: 4`, `ai_generation_jobs: 1`, `reports: 2`, `activity_logs: 21`) |

*(Minor observation noted previously: `/api/v1/health/ready` hardcodes `"PostgreSQL connection verified."` even on SQLite demo mode — good candidate for a small Cycle 2 polish task.)*

---

## 6. Docker & PostgreSQL 16 Verification Checklist (BLOCKED PENDING INSTALL)

| Step | Required Action | Status | Blocker |
| :--- | :--- | :---: | :--- |
| 6.1 | Build `backend` & `frontend` Docker images | **BLOCKED** | Docker Desktop + WSL 2 not installed |
| 6.2 | Start PostgreSQL 16 container (`docker compose up -d db`) | **BLOCKED** | Docker Desktop + WSL 2 not installed |
| 6.3 | Execute Alembic migrations `0001` → `0008_perf_indexes` on live PG16 | **BLOCKED** | PostgreSQL 16 not available |
| 6.4 | Verify all 19 tables, constraints & 4 composite indexes in `pg_indexes` | **BLOCKED** | PostgreSQL 16 not available |
| 6.5 | Test FastAPI + Nginx ↔ PG16 container connectivity | **BLOCKED** | Docker Desktop not installed |
| 6.6 | Execute `EXPLAIN ANALYZE` on representative queries | **BLOCKED** | PostgreSQL 16 not available |
| 6.7 | Verify `backup.ps1` / `restore.ps1` in `-Mode docker-postgres` | **BLOCKED** | Docker PG16 not running *(SQLite mode verified earlier)* |
| 6.8 | Run production smoke tests against Docker stack | **BLOCKED** | Docker Desktop not installed *(local SQLite prod-mode smoke passed)* |

---

## 7. Next Action Required (User Approval)
Please confirm which system tools you approve installing on this Windows 11 laptop:
1. **Git for Windows** (`winget install --id Git.Git -e --source winget`)
2. **WSL 2 + Reboot** (`wsl --install`)
3. **Docker Desktop** (`winget install --id Docker.DockerDesktop -e --source winget`)
4. *(Optional)* Bundled Playwright Chromium (`uv run --no-sync playwright install chromium`)

Once installed and Docker Desktop is running, Phase 12 steps **6.1–6.8** will be executed immediately, actual outputs recorded here, and a verified local Git checkpoint pushed to `main`.
