# TestFlow Release Notes — Recommended Version **`v2.0.0`**

**Release Date:** `2026-12-23` *(DRAFT — pending maintainer approval before tagging)*  
**Verified CI Run:** [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) — **6 / 6 jobs `success`** (commit `6f5278d`)

---

## Semantic Versioning Recommendation

| Option | Version | Rationale |
| :--- | :---: | :--- |
| **Recommended** | **`v2.0.0`** | Marks the **Final Academic Release** after Cycle 2 vs the Cycle 1 `v1.0.0` baseline: expands schema `19 → 26` tables (`0009`–`0013`), adds 4-role RBAC (`viewer` CHECK constraint), adds `interrupted` run status, tightens `URLGuard` (fail-closed DNS + IPv4-mapped IPv6 blocking) and `Referer` CSRF checks, switches Nginx to lazy DNS, and updates default `GEMINI_MODEL` to `gemini-helium`. No prior Git tags exist on `origin`. |
| **Conservative Alternative** | `v1.6.0` | Appropriate if versioning strictly from the documented `v1.5.0` line in `CHANGELOG.md` and treating Alembic upgrades/security tightening as backward-compatible. |

---

## Highlights Included in This Release (Since `v1.0.0`)

### Major New Capabilities
- **Requirements Management & Live RTM (`0009_requirements_rtm`, `FR-045`–`FR-050`):** Full CRUD, M:N linking, end-to-end trace chain, strict verification coverage, and CSV/PDF matrix exports.
- **Interactive Manual Test Execution (`0010_manual_execution`, `FR-051`–`FR-056`):** Pause/resume/retest step sessions, evidence uploads, defect creation from failed steps, and `pending_manual` mixed-suite semantics.
- **Read-Only `Viewer` RBAC Role (`0011_viewer_role`, `QA-BUG-006` CLOSED):** Backend + frontend enforcement across all modules.
- **Versioned JSON `1.0` Import/Export (`cd02f1d`, `FR-016`, `QA-BUG-007` CLOSED):** Preview, schema validation, duplicate detection, and atomic rollback alongside CSV.
- **Gemini AI Audit & Upgrade (`v1.5.0`, `c920567`):** `google-genai 3.12.0` (`gemini-helium`), Decision Table & State Transition strategies, RTM linking, duplicate detection, flat schema, distinct `502`/`503`/`504`/`429` error handling.
- **Multi-Browser Isolated Web Automation (`ea6d968`):** Chromium (default), Firefox, and WebKit profiles with side-by-side comparisons and analytics/PDF exports.
- **Scheduled Test Execution (`0012_scheduled_runs`, `FR-026`):** Single-worker scheduler (`once`, `daily`, `weekly`, `interval`, 5-field `cron`), timezone selection, overlap lock, missed-run recovery, and execution logs.
- **Real-Time SSE Monitoring (`342edb8`, `e6c600b`, `FR-043`):** Authenticated event stream, `RunEventBroker` ring buffer (`256`), secret scrubbing, heartbeats, `Last-Event-ID`, polling fallback.
- **Execution Engine Reliability (`0013_run_reliability`, `ADR-013`):** Explicit `interrupted` startup recovery, `Idempotency-Key` uniqueness, concurrency semaphore (`2`), bounded crash retries (`0..3`), `worker_heartbeat_at`, graceful shutdown.
- **6-Job GitHub Actions CI & Draft Release Workflow (`64a58f3`, `6f5278d`):** Backend, live PostgreSQL 16 migrations, Frontend coverage, Playwright E2E smoke, `pip-audit` + `npm audit`, Docker Buildx + Nginx validation, plus `CONTRIBUTING.md`, `CHANGELOG.md`, and issue/PR templates.

### Security, UX & Reliability Fixes
- **Second Security Audit (`68aa6e3`, `SEC-201`–`SEC-204`):** IPv4-mapped IPv6/metadata blocking + fail-closed DNS, `Referer` CSRF fallback, Docker `cap_drop: ALL` / `no-new-privileges` / `FORWARDED_ALLOW_IPS`, `http_runner.py` error redaction.
- **Cycle 2 UX, A11y & Blob Cleanup (`9aab573`, `9fe5856`):** `useObjectUrlPreview`, zoomable `ScreenshotPreviewModal`, `Modal` unique `useId()` + focus restoration, `Notification` timer cleanup + assertive alerts, `DataTable` `aria-sort`, `Dropdown` roving arrow focus, `.tf-wrap`, zero overflows across 4 viewports.
- **Nginx Lazy DNS (`6f5278d`):** `resolver 127.0.0.11 valid=30s ipv6=off;` fixes standalone `nginx -t` and backend-restart resilience.

---

## Known Limitations & Post-Release Notes
- **Live Gemini API call** awaits user configuring `GEMINI_API_KEY` locally and approving a single low-cost test call.
- **Local Windows 11 WSL 2 Docker/PG16 drill** (`EXPLAIN ANALYZE` + volume backup/restore) remains pending host setup (PG16 migrations & Docker builds passed in Linux CI).
- **`pillow==13.0.0`** (`CVE-2026-137940`) is a documented unreachable transitive dependency of `reportlab`; CI fails immediately on any *new* CVE.
- **Single-worker constraint (`UVICORN_WORKERS=1`)** applies until future PostgreSQL `SKIP LOCKED` queue extraction.
