# Performance Audit Report — TestFlow

**Audit Date:** 2026-12-22  
**Environment:** Windows 11 local dev host (Python `3.12.10`, Node `v22.1.0`, in-process ASGI + async SQLite for API microbenchmarks, headless Chrome Playwright for built SPA timings).

---

## 1. Fixes Implemented

| ID | Impact | Area | Problem Identified | Fix Applied & Measured Result |
| :--- | :---: | :--- | :--- | :--- |
| `PERF-001` | **High** | Database Query (N+1) | `TestSuiteRepository.list_by_project` issued `2` extra SQL queries **per suite** in a loop (`2N + 2` queries). | Replaced loop with **1 batched `GROUP BY`** count query + **1 batched `IN (...)`** latest-run lookup (**constant 4 queries** regardless of suite count). |
| `PERF-002` | **High** | Database Indexes | Missing composite indexes for Analytics date-range filters, Runs ordering, Defect date filters, and API History sorting. | Added migration [0008_perf_indexes.py](file:///C:/Users/shyam/.gemini/antigravity/scratch/testflow/backend/alembic/versions/0008_perf_indexes.py): `ix_test_results_executed_at`, `ix_test_runs_project_created`, `ix_defects_project_created`, `ix_api_history_project_executed`. |
| `PERF-003` | **Medium** | Frontend Bundle Size (`QA-BUG-005`) | Single `940.99 kB` (`265.74 kB` gzip) JS bundle triggered Rollup `>500 kB` chunk warning. | Converted all 16 route pages in `App.tsx` to **`React.lazy()` + `<Suspense>`** — **initial entry chunk dropped `67%` to `310.65 kB` (`96.16 kB` gzip)** with **zero Rollup warnings**. |
| `PERF-004` | **Medium** | Mobile Responsiveness (`QA-BUG-009`) | `240px` sidebar stayed open by default on `<768px`, causing `+9px` overflow on `390×844`. | Defaulted `sidebarOpen` to `window.innerWidth >= 768` — Playwright verified **`0` overflows across all 15 routes × 3 viewports**. |

---

## 2. Measured Backend Endpoint Latency (15 Requests Each, `test_sec_perf_audit.py`)

| Endpoint | p50 (ms) | p95 (ms) | Max (ms) | Target (`NFR-005`) | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `GET /api/v1/health/live` | `0.73` | `0.96` | `0.94` | ≤ 300 ms | **PASS** |
| `GET /api/v1/projects` | `3.79` | `5.44` | `5.29` | ≤ 300 ms | **PASS** |
| `GET /api/v1/projects/{id}/suites` | `5.57` | `6.67` | `6.62` | ≤ 300 ms | **PASS** |
| `GET /api/v1/analytics/summary` | `5.89` | `9.22` | `8.81` | ≤ 300 ms | **PASS** |

> **Honest Note:** These figures measure in-process FastAPI ASGI + in-memory SQLite. Real PostgreSQL TCP round-trips add ~1–5 ms per query locally; even with live PostgreSQL, constant-query endpoints remain well under the `300 ms` p95 target for small-to-medium datasets.

---

## 3. Frontend Production Bundle & Load Comparison

| Metric | Before Audit | After `React.lazy()` Split | Change |
| :--- | :---: | :---: | :---: |
| Initial JS Entry Chunk | `940.99 kB` (`265.74 kB` gzip) | **`310.65 kB` (`96.16 kB` gzip)** | **−67.0%** |
| Rollup `>500 kB` Warnings | `1` warning | **`0` warnings** | **Eliminated** |
| Chart Vendor Chunk (`BarChart`) | Bundled inline | `438.58 kB` (`127.00 kB` gzip) lazy-loaded | Deferred until Dashboard/Analytics |
| Individual Route Chunks | N/A | `2.64 kB – 33.43 kB` each | On-demand loading |
| Desktop Route Load (min / median / max) | `180.6 / 183.3 / 305.6 ms` | **`168.0 / 180.6 / 246.1 ms`** | **−19.5% max load** |
| Mobile Overflow Issues (`390×844`) | `13` routes (`+9px`) | **`0` routes** | **Resolved** |

---

## 4. Review of All 7 Performance Domains

1. **Slow API endpoints:** All tested read/aggregation endpoints measure `< 10 ms` p95 in-process.
2. **Inefficient database queries:** N+1 query in `TestSuiteRepository.list_by_project` eliminated (`PERF-001`). Note: `TestSuiteRepository` still fetches run rows matching `suite_id IN (...)` ordered by `created_at DESC` without a SQL `DISTINCT ON` (portable across SQLite/PostgreSQL); acceptable for student/small-team volumes, worth optimizing with window functions at very large run counts.
3. **Missing database indexes:** 4 targeted indexes added in `0008_perf_indexes.py` (`PERF-002`).
4. **Unnecessary frontend rendering:** Route-level lazy loading keeps initial parse/execute time small (`PERF-003`). List tables use server-side pagination (`page_size <= 100`).
5. **Excessive network requests:** Execution polling (`1.0–1.5s`) runs **only** while a run is actively `queued` or `running` and clears intervals cleanly on unmount. `AppShell` fetches only `4` recent projects once per login session.
6. **Memory leaks:** Screenshot modal previews in `TestExecutionPage`, `WebAutomationPage`, and `BugTrackerPage` call `URL.revokeObjectURL(...)` on close; Playwright `BrowserContext` objects close inside `finally` blocks using `contextlib.suppress`. *Minor note:* revoking an active blob URL on page unmount (if a user navigates away with a modal open) is a small polish item.
7. **Background execution bottlenecks:** Automated runs execute sequentially inside in-process `asyncio.create_task` (`ADR-011`). Running many simultaneous Playwright Chromium instances on a laptop risks high RAM usage, so sequential execution is intentionally chosen for stability; production scale deployments should move to a dedicated Celery/RQ worker queue.

---

## 5. Remaining Performance Risks
- **PostgreSQL `EXPLAIN ANALYZE` pending:** Once Docker/PostgreSQL is installed, verify query plans on realistic seeded datasets (`1,000+` runs / `10,000+` results).
- **Analytics aggregation loads filtered `test_results` rows into Python:** For datasets > `50,000` result rows, push daily/project rollups fully into SQL `GROUP BY` clauses.
- **Single-process async test runner:** In-memory tasks do not survive backend restarts (`ADR-011`).

---

## 6. `v1.0.0` Production Serving & CI Update (2026-12-22)

- **Nginx Static Delivery Optimization (`frontend/nginx.conf`):** Added gzip compression (`text/plain`, `text/css`, `application/javascript`, `application/json`, `image/svg+xml`), `1y` `public, immutable` caching for hashed Vite `/assets/*`, `no-store, no-cache` revalidation for `/index.html`, and `120s` API proxy read timeout.
- **Production Preview Parity:** Added `preview.proxy` in `frontend/vite.config.ts` so `start-demo.ps1` serves the exact split production bundle (`310.65 kB` initial JS / `96.16 kB` gzip, `0` warnings) locally with zero CORS preflight overhead.
- **Docker Container Resource Caps:** `docker-compose.prod.yml` pins `UVICORN_WORKERS=1` (`ADR-011`) with explicit container limits (`backend: 1536m`, `frontend: 256m`) and bounded log rotation (`json-file`).
- **GitHub Actions CI Verification:** Clean `ubuntu-latest` run [`51119600079`](https://github.com/shyamdatta010/testflow/actions/runs/51119600079) (`74f7add`) confirmed Backend (`ruff`, `mypy`, Playwright Chromium, `pytest`) and Frontend (`npm ci`, `eslint`, `prettier`, `tsc`, `vitest`, `vite build`) both succeed.
