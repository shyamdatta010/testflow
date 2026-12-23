# Shared Project Handoff — TestFlow (Cycle 2: CI/CD, UX, Security & Reliability)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\Desktop\testflow`  
**GitHub Repository:** `https://github.com/shyamdatta010/testflow` (public, branch `main`)  
**Latest Pushed Commit:** `c7364ad` (`docs: record verified 6-job CI run 51362144942 in HANDOFF and README`)
**Final Academic Release Prep:** **READY FOR APPROVAL** (recommended tag: **`v2.0.0`**; alt: `v1.6.0`) — final release docs prepared locally, **no tag created and no final push executed yet pending explicit user approval**  
**Latest Green CI Run:** [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) — **6 / 6 jobs `success`**

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, requirements management & live RTM, CSV & versioned JSON (`1.0`) import/export (`FR-016`), 4-role RBAC incl. read-only `Viewer` (`QA-BUG-006`), interactive manual test execution, automated web (Playwright Chromium, Firefox & WebKit) and API (HTTPX) execution, scheduled test execution (`FR-026`), real-time SSE monitoring (`FR-043`), restart-safe execution reliability (`0013`), 7-state defect tracking, audited Gemini AI test generation (`gemini-helium`), and live database-backed analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Final Academic Release Preparation Complete — Awaiting Tag & Push Approval.** All 19 audit domains, 17 Mermaid diagrams, 26-section academic report, 100 viva Q&As, 10-minute demo script, user manual, release checklist, release notes, clean scratch SQLite install/API probe, and backup/restore SHA-256 round-trip are verified. No release tag has been created.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, Playwright E2E, ESLint, Prettier (`18` lazy-loaded pages, `72` TS/TSX files, `18,952` LOC).
- **Backend:** Python `3.12`, `uv` (`uv.lock`), FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic (`0001`–`0013`), HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium, Firefox, WebKit), `google-genai==3.12.0` (`interactions_v1`, default `gemini-helium`), `reportlab==5.1.3`, Pytest + `pytest-cov`, `pip-audit`, Ruff, mypy (`91` `.py` files, `18,512` LOC, `94` OpenAPI paths / `120` ops).
- **Database:** PostgreSQL 16 (**verified live in CI**: `26/26` tables, `99` indexes, `0013_run_reliability` head) + portable async SQLite for tests and zero-Docker local demo.
- **CI / Release:** GitHub Actions (`ubuntu-latest`, zero paid services, `contents: read` default), `ci.yml` (6 jobs), `release.yml` (SemVer tag-triggered **draft** GitHub Releases).

## 4. Approved Architectural Decisions & Recent Milestones
| Commit | Summary | CI Run |
| :--- | :--- | :--- |
| `6f5278d` | Fixed `app.core.database` import in PG16 check & lazy Docker DNS (`resolver 127.0.0.11`) in `frontend/nginx.conf` | [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) (**6/6 GREEN**) |
| `64a58f3` | Upgraded `.github/workflows/ci.yml` (6 jobs), added `release.yml`, `CONTRIBUTING.md`, `CHANGELOG.md`, issue/PR templates, updated `smoke.spec.ts` & `README.md` | [`51361004199`](https://github.com/shyamdatta010/testflow/actions/runs/51361004199) (4/6; caught PG16 import + Nginx DNS) |
| `9fe5856` | Prettier formatting fix on new UX primitives & test | [`51358943052`](https://github.com/shyamdatta010/testflow/actions/runs/51358943052) (**2/2 GREEN**) |
| `9aab573` | Cycle 2 UX, a11y, `Modal` focus restoration, `Notification` timer/alert, `ScreenshotPreviewModal`, `useObjectUrlPreview` blob cleanup, before/after screenshots | [`51357585145`](https://github.com/shyamdatta010/testflow/actions/runs/51357585145) (Backend green; format fixed in `9fe5856`) |
| `68aa6e3` | Second independent security audit (`SEC-201`–`SEC-204`: `URLGuard` IPv4-mapped/metadata/fail-closed DNS, `Referer` CSRF, Docker hardening, `http_runner` redaction) | [`51353711592`](https://github.com/shyamdatta010/testflow/actions/runs/51353711592) (**2/2 GREEN**) |
| `9e18a34` | Async execution reliability & restart recovery (`0013_run_reliability`, `interrupted` state, `Idempotency-Key`, semaphore, retries, heartbeat) | [`51350877337`](https://github.com/shyamdatta010/testflow/actions/runs/51350877337) (**2/2 GREEN**) |
| `e6c600b` / `342edb8` | Real-time execution monitoring via SSE (`FR-043`, `RunEventBroker`, `Last-Event-ID`, `LiveRunMonitor` polling fallback) | [`51348758485`](https://github.com/shyamdatta010/testflow/actions/runs/51348758485) (**2/2 GREEN**) |
| `3272282` | Scheduled test execution (`FR-026`, `0012_scheduled_runs`, single-worker scheduler, overlap protection, missed-run recovery) | [`51346435764`](https://github.com/shyamdatta010/testflow/actions/runs/51346435764) (**2/2 GREEN**) |
| `ea6d968` | Isolated Chromium/Firefox/WebKit browser profiles & comparisons | [`51339973929`](https://github.com/shyamdatta010/testflow/actions/runs/51339973929) (**2/2 GREEN**) |
| `c920567` | Gemini AI Test Case Generator audit & upgrade (`v1.5.0`, `google-genai 3.12.0`, `gemini-helium`, 4 strategies, RTM links, duplicate detection) | [`51326578864`](https://github.com/shyamdatta010/testflow/actions/runs/51326578864) (**2/2 GREEN**) |

## 5. Completed Features
- **CI/CD & Repository Governance (latest):** 6-job `.github/workflows/ci.yml` with minimal `contents: read` permissions, concurrency cancellation, frozen lockfile installs (`uv sync --frozen --dev`, `npm ci`), caching (`uv`, `npm`, Playwright, Buildx `gha`), JUnit/coverage/audit/dist artifact uploads, live PostgreSQL 16 migration/rollback/seed check, Playwright E2E smoke test, `pip-audit` + `npm audit --omit=dev`, Docker Buildx + Compose validation, `.github/workflows/release.yml` (tag-triggered **draft** releases with `SHA256SUMS.txt` and `CHANGELOG.md` notes), `CONTRIBUTING.md`, `CHANGELOG.md`, `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}`, `.github/pull_request_template.md`, refreshed `README.md` with CI badge & verified screenshots.
- **Cycle 2 UX & A11y (`9aab573`, `9fe5856`):** Locked palette preserved; `useObjectUrlPreview` + `ScreenshotPreviewModal` fix blob URL leaks; `Modal` unique `useId()` + focus restoration; `Notification` timer cleanup + assertive alerts; `DataTable` `aria-sort` + staggered skeletons; `Dropdown` roving arrow-key navigation; `.tf-wrap`; 4-viewport responsive screenshots in `docs/assets/ux/{before,after}/` (`0` overflows, `0` page errors).
- **Previously Completed (`v1.0.0`–`v1.5.0` + Cycle 2):** `SEC-201`–`SEC-204`, Reliability (`0013`), SSE (`FR-043`), Scheduler (`FR-026`, `0012`), Multi-browser Playwright, Gemini AI audit (`v1.5.0`), JSON `1.0` + CSV I/O (`QA-BUG-007`), `Viewer` RBAC (`QA-BUG-006`), Manual Execution (`0010`), Requirements & RTM (`0009`), full v1.0.0 modular monolith.

## 6. Pending Features / Deferred Backlog
- **Live Gemini API Verification (Awaiting User Approval):** Set `GEMINI_API_KEY` locally in `.env` (never paste in chat) and explicitly approve a single low-cost live test call.
- **Local Windows 11 Docker/PG16 (`EXPLAIN ANALYZE` & volume backup/restore drill):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot) and start Docker Desktop. *(Note: PG16 migration/seed/readiness and Docker image builds are now verified in Linux CI, though local Windows `EXPLAIN ANALYZE` + backup/restore drill remain pending.)*
- **Pre-existing local demo DB:** `backend/storage/testflow_demo.db` was created prior to `0011_viewer_role` (fresh DBs seed cleanly; do not delete user's DB without approval).
- **Minor Non-Blocking Items:** `pillow 13.0.0` (`CVE-2026-137940`, unreachable transitive dep via `reportlab`), frontend stmts `69.46%` vs `70%` stretch (branches `72.56%`), React `act(...)` warning in `AiGenerator.test.tsx`, 4 harmless `Event loop is closed` shutdown annotations on the PG16 inline script in CI, and optional GitHub `v*` tag creation to test draft release workflow once user approves a tag.

## 7. Files Created (This CI/Governance Milestone)
- `.github/workflows/release.yml`
- `.github/ISSUE_TEMPLATE/bug_report.yml`
- `.github/ISSUE_TEMPLATE/feature_request.yml`
- `.github/ISSUE_TEMPLATE/config.yml`
- `.github/pull_request_template.md`
- `CONTRIBUTING.md`
- `CHANGELOG.md`

## 8. Files Modified (This CI/Governance Milestone)
- `.github/workflows/ci.yml` (expanded from 2 jobs to 6 jobs; upgraded actions to Node 24-ready versions)
- `frontend/nginx.conf` (lazy Docker DNS `resolver 127.0.0.11 valid=30s ipv6=off;` + variable `proxy_pass`)
- `frontend/playwright.config.ts` (`E2E_BASE_URL` external server support + HTML report in CI)
- `frontend/e2e/smoke.spec.ts` (updated to test honest unauthenticated sign-in gate + login + core routes)
- `.gitignore` (ignored `junit-*.xml`, `coverage.xml`, `pip-audit-report.json`, `npm-audit-prod.json`, `backend/requirements-prod.txt`, `release-assets/`)
- `README.md` (CI badge, current `v1.5.0+` / 26-table / 17-page / 4-role accuracy, 6-job CI matrix, draft release docs, verified screenshots)
- `docs/HANDOFF.md` (this update)

## 9. Database Changes
None in this milestone. Schema remains at Alembic head **`0013_run_reliability`** with **26 ORM tables** and **99 PostgreSQL 16 indexes** (verified live in CI run `51362144942`).

## 10. API Changes
None in this milestone.

## 11. Commands Executed & Actual Test Results (`2026-12-23`)
- **Local Frontend Verification:** `prettier --check`, `eslint .`, `tsc -b --noEmit`, `vitest run --coverage --reporter=junit` (**11/11 files, 33/33 tests passed; `69.46%` stmts / `72.56%` branch**), `vite build` (`6.24s`, `0` warnings; `index-DpfDH7TJ.js` `319.56 kB` / `98.46 kB` gzip).
- **YAML Validation:** All 5 workflow & issue template YAML files parsed cleanly (`yaml.safe_load`).
- **GitHub Actions Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) (commit `6f5278d`) — ALL 6 / 6 JOBS `success`:**
  - `Backend (Lint, Typecheck, Tests & Coverage)`: `success` (`2m22s`) — Ruff clean, `mypy app` (`0` issues in `91` source files), **`72 passed, 22 warnings in 74.02s`**, **`88%` coverage** (`7,569` stmts, `919` missed).
  - `PostgreSQL 16 Migration & Seed Validation`: `success` (`51s`) — single head `0013_run_reliability`, `0001→0013`, downgrade `0013→0012→0013`, **`26/26 tables and 99 indexes`**, idempotent `[DEMO]` seed x2, `/api/v1/health/ready` `200 ready`.
  - `Frontend (Lint, Format, Typecheck, Coverage & Build)`: `success` (`41s`).
  - `Playwright E2E Smoke (Built SPA + Live Backend)`: `success` (`47s`).
  - `Dependency Security Audits (pip-audit & npm audit)`: `success` (`31s`) — `pip-audit`: only known documented `pillow==13.0.0` (`CVE-2026-137940`), `0` new CVEs; `npm audit --omit=dev`: `0 critical, 0 high, 0 moderate, 0 low`.
  - `Docker Build & Compose Config Verification`: `success` (`53s`) — dev + prod Compose configs valid, non-root backend import ok, frontend Nginx `nginx -t` ok.
- **Uploaded CI Artifacts (`51362144942`):** `backend-coverage-and-junit` (`663,360` B), `frontend-coverage-and-junit` (`893,005` B), `frontend-dist` (`340,408` B), `playwright-smoke-report` (`195,263` B), `security-audit-reports` (`2,094` B), plus 2 Buildx build records.

## 12. Known Bugs / Warnings / Environment Notes
- Harmless `Event loop is closed` annotations (×4) during Python interpreter shutdown in the PG16 CI inline verification step.
- Non-blocking `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` deprecation warning in `22 warnings`.
- Windows `edit_file` intermittently splices/reverts older unsaved buffers on CRLF files — verify `git diff --stat` and run `format:check` before committing.

## 13. Current Blockers
- **Live AI verification:** Awaits user configuring `GEMINI_API_KEY` in local `.env` and approving one low-cost live call.
- **Local Windows Docker/PG16 drill:** Awaits elevated WSL 2 install + reboot + Docker Desktop startup.

## 14. Security Concerns
- All CI secrets (`SECRET_KEY`, ephemeral PG password, demo E2E password) are generated/masked via `::add-mask::`; workflow permissions default to `contents: read` (`contents: write` scoped strictly to `release.yml`'s draft-only job).
- No automatic public deployment, no Docker registry push, no paid services.
- Keep `ALLOW_LOCAL_TARGETS=false` in production; `URLGuard` hardening (`SEC-201`) and `nginx.conf` lazy DNS are active.

## 15. Decisions Requiring User Approval
1. Whether to tag and test a SemVer pre-release (e.g. `v1.6.0-rc1`) to exercise `.github/workflows/release.yml` (creates a **draft** GitHub Release only).
2. Whether to configure `GEMINI_API_KEY` locally for a single approved live AI generation test.
3. Whether to enable WSL 2 + Docker Desktop on Windows 11 for local `EXPLAIN ANALYZE` and backup/restore drills.

## 16. Final Release Preparation Artifacts Added (Uncommitted — Awaiting Approval)
- **Created:** `docs/RELEASE_READINESS_AUDIT.md`, `docs/DEMO_SCRIPT.md`, `docs/RELEASE_CHECKLIST.md`, `docs/USER_MANUAL.md`, `docs/RELEASE_NOTES.md`.
- **Updated:** `diagrams/{02_backend_component,03_frontend_component,04_database_er,05_use_case,12_deployment,14_dfd_level_1,16_execution_lifecycle,README}.md`, `docs/ARCHITECTURE.md` (§19), `docs/DECISIONS.md` (`ADR-010`/`011`/`014`), `docs/PROJECT_REPORT.md` (all 26 sections), `docs/VIVA_QA.md` (100 Q&As across 12 topics), `README.md` (18 pages + release docs), `CHANGELOG.md` (`[2.0.0]` pending tag), `docs/HANDOFF.md`.
- **Clean-Env Verification (`2026-12-23`):** Scratch SQLite seed ×2 idempotent, `/health/live` `ok`, `/health/ready` `ready`, login `200`, `2` projects, `12` cases, `18` runs, `5` open defects, `rtm_avail=True`, backup/restore SHA-256 exact match (`d0c2052898da035b...`, `532,480` B).

## 17. Recommended Next Step (Requires User Approval)
Approve (1) committing and pushing this final academic release checkpoint to `origin/main`, and (2) creating and pushing annotated tag **`v2.0.0`** (or alternative `v1.6.0`) to trigger `.github/workflows/release.yml` and generate the draft GitHub Release for manual review.
