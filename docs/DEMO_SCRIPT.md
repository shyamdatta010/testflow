# TestFlow — 10-Minute Live Academic Demonstration Script

**Goal:** Showcase the complete end-to-end QA lifecycle live against **zero-cost local `[DEMO]` data** and the controlled `demo_target` app (`http://127.0.0.1:8001`).

## Pre-Demo Checklist (5 Minutes Before Viva)
1. Use a **fresh demo DB** (do not delete an existing DB unless you approve resetting it; alternatively start with a fresh `DATABASE_URL` or run `scripts/seed_demo.py` into a clean file).
2. Start services via `.\scripts\start-demo.ps1 -SkipBuild` (opens `demo_target :8001`, backend `:8000`, frontend `:5173`).
3. Open **http://localhost:5173** and verify `/api/v1/health/ready` reports `ready`.
4. Keep demo credentials handy on a note card (never paste real production secrets):
   - **Admin:** `demo.admin@demo.testflow.org` / `DemoAdmin!2026`
   - **Tester:** `demo.tester@demo.testflow.org` / `DemoTester!2026`
   - **Developer:** `demo.dev@demo.testflow.org` / `DemoDev!2026`
   - **Viewer (Read-Only):** `demo.viewer@demo.testflow.org` / `DemoViewer!2026`

---

## Timed Walkthrough (10:00 Total)

### `0:00 – 1:00` | Sign-In, Architecture & Dashboard Overview
- Show the **unauthenticated Dashboard** honest sign-in gate (`API: Online`, `DB: Connected`).
- Sign in as **Admin** (`demo.admin@demo.testflow.org`).
- Highlight the locked dark monochrome UI, semantic KPI left-accent bars (`Passed`, `Skipped`, `Failed / Error`), blue bar chart, and explain the **modular monolith** (`26` tables, `94` OpenAPI paths, `18` lazy pages).

### `1:00 – 2:15` | Requirement Creation & Live RTM (`Requirements` Page)
- Open **Requirements** → select `[DEMO] TaskPulse REST API` (or `ShopFlow Storefront`).
- Show the live RTM metrics: **Test-Design Coverage**, **Execution Coverage**, and strict **Verification Coverage** (explain why merely linking a test case does *not* mark it verified).
- Click **+ New Requirement** → create `REQ-VIVA-001` (`Functional`, `Must Have`, e.g., *"Health endpoint shall return HTTP 200 with healthy status"*).

### `2:15 – 3:30` | Test Case Authoring, AI Offline Safety & JSON `1.0` Exchange
- Open **Tests** → create or link a case to `REQ-VIVA-001` (or show existing `[DEMO] GET /health`).
- Briefly open **AI Test Generator** → point out the honest `Offline · gemini-helium` fallback banner, all 4 strategies (`EP`, `BVA`, `Decision Table`, `State Transition`), requirement linking chips, and explain why **no API key is required** and AI drafts are **never auto-executed**.
- Click **Import/Export** → show **CSV** and versioned **JSON `1.0`** template/export preview.

### `3:30 – 5:15` | Automated API + Multi-Browser Web Execution & Live SSE Monitor
- Open **API** tab → execute `GET http://127.0.0.1:8001/health` (show formatted JSON, status code, response time, and 5 assertions passing).
- Open **Runs** (`Test Execution`) → trigger a run against `demo_target` (or select Chromium + another installed engine if present).
- Watch the **Live Run Monitor** (`FR-043` SSE stream, heartbeats, live step logs, pass/fail counters, and cancellation button).
- Point out an intentional failure (`GET /api/fail`) and open its **zoomable failure screenshot / log preview** (`ScreenshotPreviewModal`: `+`, `-`, `0`, Download).

### `5:15 – 6:15` | Interactive Manual Test Execution (Mixed Suite)
- Switch to the **Manual Execution** tab on `Test Execution`.
- Start or open a manual session → show **Preconditions**, mark Step 1 `Passed` with actual result, mark Step 2 `Failed`, show **Pause/Resume** timer, and explain **mixed-suite `pending_manual` semantics** (manual tests never auto-pass).

### `6:15 – 7:45` | Defect Auto-Draft, 7-State Kanban & Developer Resolution
- From the failed result (or failed manual step), click **Create Defect** → review the **two-step confirmation modal** (auto-populated title, repro steps, expected vs actual, screenshot attachment checkbox).
- Open **Bugs** (`Bug Tracker`) → toggle **Table ↔ 7-Column Kanban** (`New → Open → In Progress → Resolved → Retest → Closed`, plus `Reopened`).
- Advance the defect to `Open → In Progress → Resolved` (mention `DefectStateMachine` rejects illegal jumps with `409 Conflict`).

### `7:45 – 8:45` | Retesting, Closing & Viewer Read-Only Check
- Re-run the passing case (or mark **Retest** passed in Manual Execution) → move the defect `Resolved → Retest → Closed`.
- *(Optional 20s bonus)* Switch to **Viewer** (`demo.viewer@demo.testflow.org`) → show read-only access with mutating buttons hidden and backend `403` enforcement.

### `8:45 – 10:00` | Final Analytics, PDF/CSV Reports, Schedules & CI Proof
- Open **Requirements** → show `REQ-VIVA-001` status/trace chain (`Requirement → Case → Run → Result → Defect`).
- Open **Schedules** (`FR-026`) → briefly explain `once`/`daily`/`weekly`/`interval`/`cron` + overlap lock.
- Open **Analytics** & **Reports** → export a live **A4 PDF report** (ReportLab, XML-escaped) and show **Activity Logs**.
- Close on the GitHub Actions **6/6 green CI run** (`51362144942`) verifying live **PostgreSQL 16 (`26` tables, `99` indexes)**, **Pytest (`72/72`, `88%`)**, **Vitest (`33/33`)**, **Playwright E2E**, **Security Audits**, and **Docker builds**.

## Contingency / Fallback Plan
- If a live browser run takes longer than expected, show the pre-seeded completed/failed `[DEMO]` runs, failure evidence modal, and 7-column Kanban board immediately.
- Keep the refreshed `docs/assets/ux/after/*.png` screenshots open as backup if localhost port `5173` is blocked.
