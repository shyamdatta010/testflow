# 12-Week SDLC Roadmap — TestFlow

**Start Date:** 2026-12-22  
**Duration:** 12 Weeks  
**Target OS:** Windows 11  
**Current Phase:** Phase 1 — Requirements & Planning (Documentation Baseline Complete)

---

## Timeline Overview

```mermaid
flowchart LR
    P1["W1: Requirements & Docs"] --> P2["W2: Setup & DB"]
    P2 --> P3["W3: Auth & RBAC"]
    P3 --> P4["W4-5: Projects & Cases"]
    P4 --> P5["W6: API Runner"]
    P5 --> P6["W7: Playwright Runner"]
    P6 --> P7["W8: Defects"]
    P7 --> P8["W9: Gemini AI"]
    P8 --> P9["W10: Analytics & Reports"]
    P9 --> P10["W11: QA & Docker"]
    P10 --> P11["W12: Final Docs & Viva"]
```

---

## Weekly Milestones & Exit Criteria

| Week | Phase | Key Deliverables | Exit Criteria | Status |
| :---: | :--- | :--- | :--- | :---: |
| **1** | Requirements & Planning | Workspace inspection, repo scaffold, 12 baseline docs, `SRS.md`, `ARCHITECTURE.md`, `API_SPECIFICATION.md`, GUI reference token extraction (`GUI_GUIDELINES.md`), local tool setup (`git`, Docker) | Plan approved, reference GUI extracted, Git & Docker ready | In Progress |
| **2** | Architecture & Setup | `docker-compose.yml` (PostgreSQL), FastAPI skeleton, SQLAlchemy 2 + Alembic init, React + Vite + TypeScript + Tailwind shell matching reference GUI, CI workflow | `GET /health/ready` returns 200 against PostgreSQL; frontend shell renders reference theme | Pending |
| **3** | Auth & RBAC | `users` model & migration, Argon2 hashing, JWT access/refresh, login/register UI, protected routes, RBAC dependencies, Pytest auth suite | Full auth lifecycle verified by automated tests | Pending |
| **4** | Projects & Members | `projects` & `project_members` models, CRUD API, UI views with search/empty/loading/error states | Users can create projects and manage members | Pending |
| **5** | Test Suites & Cases | `test_suites`, `test_cases`, `test_steps` models, CRUD API, filter/search/pagination, step editor, JSON import/export | QA user can author Web & API test cases cleanly | Pending |
| **6** | API Test Runner | `TestExecutor` interface, `ApiTestExecutor` (`httpx`), `url_guard.py`, async run orchestrator, `test_runs`/`test_results`/`artifacts`, Run Viewer UI | Real HTTP tests execute, assert, and store sanitized logs | Pending |
| **7** | Web Test Runner | `PlaywrightWebExecutor` (Chromium headless), isolated `BrowserContext`, failure screenshots, console log capture, step builder polish | Real browser tests execute and attach screenshots on failure | Pending |
| **8** | Defect Management | `defects` & `defect_comments`, validated state machine, one-click defect creation from failed test results, Defect UI | Failed test results raise linked defects through full lifecycle | Pending |
| **9** | AI Test Case Generator | `AITestGenerator` protocol, `GeminiTestGenerator` (`google-genai` structured JSON), `ai_generation_jobs`, human-in-the-loop review modal | Prompt yields schema-validated drafts selectable for import | Pending |
| **10** | Analytics & Reports | Live PostgreSQL aggregate queries, Recharts dashboards (trends, pass rate, severity breakdown), JSON/CSV/HTML-PDF report exports | Charts reflect live DB data; exports download cleanly | Pending |
| **11** | QA Hardening & Docker | Pytest coverage audit, Vitest tests, Playwright E2E suite testing TestFlow itself, full Docker Compose build, security review, bug fixes | All CI checks green; full stack runs cleanly via Docker | Pending |
| **12** | Final Docs & Viva Prep | Demo seed script (`seed_demo.py`), final `TEST_REPORT.md`, `PROGRESS.md`, `HANDOFF.md`, `README.md`, viva Q&A walkthrough | Submission-ready and demo-rehearsed | Pending |

---

## Scope Discipline
- **MVP Core (Weeks 1–8):** Complete, end-to-end automated QA platform without AI or fancy analytics.
- **Differentiators (Weeks 9–10):** Gemini AI generator + live analytics/exports.
- **Polish & Verification (Weeks 11–12):** E2E tests, Dockerization, security pass, viva prep.

