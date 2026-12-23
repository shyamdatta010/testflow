# Changelog

All notable changes to **TestFlow** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

- Pending post-release tasks: approved live Gemini API smoke call (`GEMINI_API_KEY`), local Windows 11 WSL 2 `EXPLAIN ANALYZE` + Docker named-volume restore drill, and `schedulesApi.ts` unit coverage expansion (`69.46%` → `70%+`).

## [2.0.0] — 2026-12-23

> Marks the completion of Cycle 2 hardening relative to the `v1.0.0` academic baseline (`19 → 26` tables, 4-role RBAC `viewer` constraint, `interrupted` run status, fail-closed `URLGuard`/CSRF hardening, lazy Nginx DNS, and default `GEMINI_MODEL=gemini-helium`). Alternative conservative version if cutting strictly from `v1.5.0`: `v1.6.0` (see [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md)).

### Added
- **Final Academic Release Package:**
  - Added [docs/RELEASE_READINESS_AUDIT.md](docs/RELEASE_READINESS_AUDIT.md) (19-domain audit matrix with honest pending/deferred/unavailable disclosures), [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) (timed 10-minute live demo), [docs/USER_MANUAL.md](docs/USER_MANUAL.md) (all 18 pages & 4 roles), [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md), and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md).
  - Updated all **17** Mermaid diagrams ([diagrams/](diagrams/README.md)), `docs/ARCHITECTURE.md` (§19), `docs/DECISIONS.md` (`ADR-014`, 13 web actions in `ADR-011`, `viewer` in `ADR-010`), 26-section `docs/PROJECT_REPORT.md`, and expanded `docs/VIVA_QA.md` from 50 to **100** Q&As across 12 topics.
  - Verified clean scratch SQLite install/seed idempotency (×2), API probes (`/health/live`, `/health/ready`, login, analytics, RTM), and backup/restore SHA-256 round-trip (`532,480` B).
- **GitHub Actions CI/CD & Repository Governance (`64a58f3`, `6f5278d`, `c7364ad`):**
  - Expanded `.github/workflows/ci.yml` to 6 jobs (`backend`, `postgres-migrations`, `frontend`, `e2e-smoke`, `security-audit`, `docker-build`) under minimal `contents: read` permissions, frozen lockfiles, caching, and artifact uploads — **6/6 green** in Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942).
  - Added `.github/workflows/release.yml` (SemVer tag-triggered **draft** GitHub Releases with `SHA256SUMS.txt` and `CHANGELOG.md` notes, manual approval required), `CONTRIBUTING.md`, `CHANGELOG.md`, `.github/ISSUE_TEMPLATE/*`, and `.github/pull_request_template.md`.
- **Cycle 2 UX, Accessibility & Blob-Cleanup Hardening (`9aab573`, `9fe5856`):**
  - Added `useObjectUrlPreview` hook and zoomable `ScreenshotPreviewModal`, `Modal` unique `useId()` + focus restoration, `Notification` timer cleanup + assertive `role="alert"`, `DataTable` `aria-sort` + staggered skeletons, `Dropdown` roving arrow/`Home`/`End` navigation, `.tf-wrap` / `scroll-padding-top`, `UiPrimitivesA11y.test.tsx`, and responsive before/after screenshots (`docs/assets/ux/{before,after}/`).
- **Execution Engine Reliability & Restart Recovery (`9e18a34`, migration `0013_run_reliability`):**
  - Explicit `interrupted` run status, startup `recover_interrupted_runs()`, `Idempotency-Key` uniqueness, `MAX_CONCURRENT_RUNS=2` semaphore, bounded retries (`0..3`), `worker_heartbeat_at`, graceful shutdown, and `docs/EXECUTION_RELIABILITY.md`.
- **Real-Time Execution Monitoring via SSE (`342edb8`, `e6c600b`, `FR-043`):**
  - Authenticated `GET /api/v1/runs/{run_id}/events`, `RunEventBroker` ring buffer (`256`), secret scrubbing, heartbeats, `Last-Event-ID`, unbuffered Nginx proxy, and `LiveRunMonitor` polling fallback.
- **Scheduled Test Execution (`3272282`, migration `0012_scheduled_runs`, `FR-026`):**
  - Single-worker persistent scheduler (`once`, `daily`, `weekly`, `interval`, 5-field `cron`), timezone selection, overlap lock, missed-run recovery, `run-now`, execution logs, and `ScheduledTestsPage`.
- **Multi-Browser Isolated Web Execution (`ea6d968`):**
  - Chromium (default), Firefox, and WebKit profiles with per-engine viewport/mode, installation detection, side-by-side comparison, and analytics/PDF exports.

### Changed & Security
- **Second Security Audit (`68aa6e3`, `SEC-201`–`SEC-204`):** Hardened `URLGuard` (IPv4-mapped IPv6/metadata blocking + fail-closed DNS), `Referer` CSRF fallback, Docker `FORWARDED_ALLOW_IPS` / `cap_drop: ALL` / `no-new-privileges`, and `http_runner.py` error redaction.
- **Nginx Lazy DNS (`6f5278d`):** Configured `resolver 127.0.0.11 valid=30s ipv6=off;` + variable `proxy_pass` in `frontend/nginx.conf`.

### Fixed
- Updated stale `frontend/e2e/smoke.spec.ts` for unauthenticated Dashboard sign-in gate and authenticated navigation.
- Fixed PG16 CI inline verification import (`app.core.database`) and Prettier formatting on new UX primitives.

## [1.5.0] — 2026-12-23
- Audited and upgraded Gemini AI Test Case Generator (`c920567`) to `google-genai 3.12.0` (`interactions_v1`, default `gemini-helium`), flat JSON Schema, `decision_table`/`state_transition`, RTM linking, duplicate detection, and `502`/`503`/`504`/`429` error handling.

## [1.4.0] — 2026-12-22
- Versioned JSON (`1.0`) import/export with preview, schema validation, dedup, and transactional rollback alongside CSV (`cd02f1d`, `FR-016`, closed `QA-BUG-007`).

## [1.3.0] — 2026-12-22
- Read-only `Viewer` RBAC role enforced on backend and frontend (`923d748`, `0011_viewer_role`, closed `QA-BUG-006`).

## [1.2.0] — 2026-12-22
- Interactive Manual Test Execution & mixed-suite `pending_manual` semantics (`0010_manual_execution`).

## [1.1.0] — 2026-12-22
- Requirements Management and live end-to-end Requirements Traceability Matrix (`0009_requirements_rtm`).

## [1.0.0] — 2026-12-22
- Initial modular monolith release: Auth & 3-role RBAC, Projects/Suites/Cases, CSV I/O, Playwright Chromium & HTTPX engines, 7-state Defect Tracker, offline-safe Gemini AI baseline, Analytics/PDF/CSV exports, Activity Logs, Settings, Docker Compose, Windows 11 scripts, and academic docs.
