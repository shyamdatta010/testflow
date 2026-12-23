# Changelog

All notable changes to **TestFlow** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **GitHub Actions CI & Release Preparation:**
  - Upgraded `.github/workflows/ci.yml` with minimal `contents: read` permissions, concurrency cancellation, frozen lockfile installs (`uv sync --frozen --dev`, `npm ci`), caching (`uv`, `npm`, Playwright browsers, Buildx `gha`), JUnit & coverage artifact uploads, live **PostgreSQL 16** migration/rollback/seed validation, **Playwright E2E smoke** against the built SPA + live seeded backend, **dependency security audits** (`pip-audit` + `npm audit --omit=dev`), and **Docker build + Compose config verification**.
  - Added `.github/workflows/release.yml` to build release archives, generate `SHA256SUMS.txt`, extract matching `CHANGELOG.md` notes, and create **draft** GitHub Releases from `v*` Git tags pending manual maintainer approval.
  - Added `CONTRIBUTING.md`, `CHANGELOG.md`, `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}`, and `.github/pull_request_template.md`.
- **Cycle 2 UX, Accessibility & Blob-Cleanup Hardening (`9aab573`, `9fe5856`):**
  - Added `useObjectUrlPreview` hook and zoomable `ScreenshotPreviewModal` across `BugTrackerPage`, `TestExecutionPage`, and `WebAutomationPage`.
  - Upgraded `Modal` (`useId()` ARIA IDs, `aria-describedby`, focus restoration, scrollable body), `Notification` (tracked timers, assertive `role="alert"` for failures), `DataTable` (`aria-sort`, staggered skeletons), `Dropdown` (arrow/`Home`/`End` roving focus), and `.tf-wrap` / `scroll-padding-top`.
  - Added 5-test accessibility & blob cleanup suite (`UiPrimitivesA11y.test.tsx`) and responsive before/after screenshots (`docs/assets/ux/{before,after}/`).
- **Second Security Audit (`68aa6e3`):**
  - Hardened `URLGuard` against IPv4-mapped IPv6/metadata SSRF bypasses and fail-closed DNS (`SEC-201`), added `Referer` CSRF fallback and prod startup warnings (`SEC-202`), tightened Docker `FORWARDED_ALLOW_IPS`/`cap_drop: ALL`/`no-new-privileges` (`SEC-203`), and redacted `http_runner.py` errors (`SEC-204`).
- **Execution Engine Reliability & Restart Recovery (`9e18a34`, migration `0013_run_reliability`):**
  - Added explicit `interrupted` run status, startup `recover_interrupted_runs()`, `Idempotency-Key` uniqueness, `MAX_CONCURRENT_RUNS=2` semaphore, bounded retries (`max_retries` `0..3`), `worker_heartbeat_at`, graceful shutdown, and `docs/EXECUTION_RELIABILITY.md`.
- **Real-Time Execution Monitoring via SSE (`342edb8`, `e6c600b`, `FR-043`):**
  - Added authenticated `GET /api/v1/runs/{run_id}/events` with `RunEventBroker` bounded ring buffer (`256`), secret scrubbing, heartbeats, `Last-Event-ID` catch-up, unbuffered Nginx proxy, and `LiveRunMonitor` polling fallback.
- **Scheduled Test Execution (`3272282`, migration `0012_scheduled_runs`, `FR-026`):**
  - Added single-worker persistent scheduler supporting `once`, `daily`, `weekly`, `interval`, and validated 5-field `cron`, timezone selection, overlap prevention, missed-run recovery, manual `run-now`, execution logs, and `ScheduledTestsPage`.
- **Multi-Browser Isolated Web Execution (`ea6d968`):**
  - Added Chromium (default), Firefox, and WebKit execution profiles with per-engine viewport/mode selection, installation detection, side-by-side comparison, and analytics/report breakdowns.

### Fixed
- Updated stale `frontend/e2e/smoke.spec.ts` to test the real unauthenticated Dashboard sign-in gate and authenticated navigation across core routes with zero page errors.

## [1.5.0] — 2026-12-23

### Added
- Audited and upgraded the Gemini AI Test Case Generator (`c920567`) to `google-genai 3.12.0` (`interactions_v1`, configurable default `gemini-helium`), flat provider JSON Schema, `decision_table` and `state_transition` strategies, requirement-linked RTM creation, live duplicate detection, and distinct `502`/`503`/`504`/`429` error handling.

## [1.4.0] — 2026-12-22

### Added
- Versioned JSON (`1.0`) import/export with preview, schema validation, duplicate detection, and transactional rollback alongside CSV (`cd02f1d`, `FR-016`, closed `QA-BUG-007`).

## [1.3.0] — 2026-12-22

### Added
- Read-only `Viewer` RBAC role enforced on backend and frontend (`923d748`, migration `0011_viewer_role`, closed `QA-BUG-006`).

## [1.2.0] — 2026-12-22

### Added
- Interactive Manual Test Execution & mixed-suite result semantics (migration `0010_manual_execution`).

## [1.1.0] — 2026-12-22

### Added
- Requirements Management and live end-to-end Requirements Traceability Matrix (migration `0009_requirements_rtm`).

## [1.0.0] — 2026-12-22

### Added
- Initial full-stack modular monolith release: Auth & RBAC (`admin`/`tester`/`developer`), Projects/Suites/Cases, CSV I/O, Automated API & Playwright Web execution engine, 7-state Defect Tracker, Gemini AI Generator (offline-safe), Live Analytics/Reports/PDF/CSV exports, Activity Logs, Settings, Docker Compose, Windows 11 scripts, and academic documentation.

