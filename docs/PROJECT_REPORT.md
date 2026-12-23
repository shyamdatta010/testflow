# Academic Project Report
## TestFlow — Automated Software Testing and Quality Assurance Platform

| Metadata | Value |
| :--- | :--- |
| **Document ID** | `TF-REPORT-001` |
| **Release Candidate / Recommended Version** | **`v2.0.0`** (Final Academic Release after Cycle 2; `v1.6.0` alternative noted in [RELEASE_NOTES.md](RELEASE_NOTES.md)) |
| **Date** | `2026-12-23` |
| **Target Platform** | Windows 11 (Zero-Docker SQLite Demo & Docker Compose PostgreSQL 16) + Linux GitHub Actions CI |
| **Project Duration** | 12-Week University Software Engineering Project + Cycle 2 Hardening |
| **Architecture Style** | Layered Modular Monolith (FastAPI + React 19 SPA + PostgreSQL 16) |
| **Verified CI Run** | GitHub Actions [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) — **6 / 6 jobs `success`** (commit `6f5278d`) |
| **Companion Documents** | [RELEASE_READINESS_AUDIT.md](RELEASE_READINESS_AUDIT.md), [VIVA_QA.md](VIVA_QA.md) (100 Q&As), [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [USER_MANUAL.md](USER_MANUAL.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md), [SRS.md](SRS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY_AUDIT.md](SECURITY_AUDIT.md), [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) |

> **Academic Integrity Statement:** Every count, commit hash, database table, API endpoint, test result, coverage figure, screenshot link, and CI job result in this report comes directly from the implemented TestFlow repository and verified tool runs. Unavailable or unverified items (live Gemini API key call, local Windows 11 WSL 2 Docker drill) are explicitly disclosed as **Pending / Deferred**.

---

## Table of Contents
1. [Abstract](#1-abstract)
2. [Introduction](#2-introduction)
3. [Problem Statement](#3-problem-statement)
4. [Project Objectives](#4-project-objectives)
5. [Literature Review](#5-literature-review)
6. [Existing and Proposed Systems](#6-existing-and-proposed-systems)
7. [Feasibility Study](#7-feasibility-study)
8. [Software Development Methodology](#8-software-development-methodology)
9. [Software Requirements Specification Summary](#9-software-requirements-specification-summary)
10. [System Analysis](#10-system-analysis)
11. [System Architecture](#11-system-architecture)
12. [UML Diagrams](#12-uml-diagrams)
13. [Database Design](#13-database-design)
14. [Module Descriptions](#14-module-descriptions)
15. [Implementation Details](#15-implementation-details)
16. [Software Testing Methodologies](#16-software-testing-methodologies)
17. [Test Cases and Results](#17-test-cases-and-results)
18. [Software Quality Assurance](#18-software-quality-assurance)
19. [Risk Management](#19-risk-management)
20. [Project Scheduling and Estimation](#20-project-scheduling-and-estimation)
21. [User Interface Screenshots](#21-user-interface-screenshots)
22. [Results and Discussion](#22-results-and-discussion)
23. [Limitations](#23-limitations)
24. [Future Enhancements](#24-future-enhancements)
25. [Conclusion](#25-conclusion)
26. [References](#26-references)

---

## 1. Abstract

Modern web applications require continuous verification across user interfaces, REST APIs, requirements, and defect lifecycles, yet academic teams and small organizations frequently rely on fragmented spreadsheets, manual clicking, and disconnected bug trackers. **TestFlow** is an open-source, full-stack **Automated Software Testing and Quality Assurance Platform** developed and hardened across two engineering cycles. Built as a **layered modular monolith** using **React 19, TypeScript, Vite 6, and Tailwind CSS v4** on the frontend, **Python 3.12 and FastAPI** on the backend, **SQLAlchemy 2 async ORM** with **PostgreSQL 16** (plus a zero-Docker SQLite demo mode), **Playwright (Chromium, Firefox, and WebKit)** for isolated multi-browser automation, **HTTPX** for SSRF-guarded API testing, **ReportLab** for PDF report exports, and the optional **Google GenAI SDK (`google-genai 3.12.0`, default `gemini-helium`)** for structured AI-assisted test drafting. The implemented platform comprises **26 relational tables** across **13 Alembic migrations (`0001`–`0013_run_reliability`)**, **94 OpenAPI paths (120 HTTP operations)**, **18 lazy-loaded React pages**, **13 validated low-code web actions**, **91 backend Python files (`18,512` LOC)**, **72 frontend TypeScript/TSX files (`18,952` LOC)**, and **17 standalone Mermaid diagrams**. Continuous verification via a **6-job GitHub Actions CI pipeline** (Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942)) passed **6/6 jobs**, achieving **72/72 passing Pytest tests (`88%` coverage across `7,569` statements)**, **0 Ruff/mypy issues across `91` files**, **26/26 tables and 99 indexes verified live on PostgreSQL 16**, **33/33 passing Vitest tests (`69.46%` stmts / `72.56%` branch locally)**, **passing Playwright E2E smoke**, **0 production npm vulnerabilities**, **0 new Python CVEs** (only documented unreachable transitive `pillow 13.0.0` `CVE-2026-137940`), and **verified backend/frontend Docker builds**.

---

## 2. Introduction

Software Quality Assurance (SQA) determines whether delivered software satisfies functional requirements, non-functional quality attributes, and user expectations. TestFlow consolidates the end-to-end QA lifecycle into a single free, locally deployable platform:

- Requirements management and live end-to-end **Requirements Traceability Matrix (RTM)**.
- Test suite & test case authoring with formula-safe **CSV** and versioned **JSON `1.0`** import/export.
- **Interactive manual test execution** with evidence attachments and mixed-suite result semantics.
- Automated **multi-browser Web UI testing** (Chromium, Firefox, WebKit) via 13 validated actions.
- **Postman-inspired API testing** with 5 assertion evaluators, collections, and redacted history.
- **Scheduled execution (`FR-026`)**, **real-time SSE monitoring (`FR-043`)**, and **restart-safe reliability (`0013`)**.
- **7-state defect tracking** (Table + Kanban) with two-step user-confirmed auto-draft from failed runs.
- Optional **Gemini AI test drafting** (EP, BVA, Decision Table, State Transition) with offline fallback.
- Live database-backed **analytics, A4 PDF (ReportLab), and CSV reports** plus **append-only audit logs**.

---

## 3. Problem Statement

Student developers and small software teams encounter five recurring QA bottlenecks:
1. **Fragmented Tooling:** Requirements, spreadsheets, API clients, UI scripts, and bug trackers live in separate tools, severing traceability from requirement to defect.
2. **High Automation Barrier:** Writing raw Playwright/Selenium code slows down manual testers.
3. **Unsafe Test Runners:** Executing arbitrary scripts or unguarded URLs risks RCE and SSRF.
4. **Incomplete Test Design & Flaky Execution:** Manually enumerating EP/BVA/decision-table scenarios is error-prone, and in-memory runners lose state on crashes or restarts.
5. **Fabricated or Stale Reporting:** Static slides drift rapidly from actual execution outcomes.

---

## 4. Project Objectives

1. Automate end-to-end QA workflows inside a single cohesive modular monolith.
2. Enforce strict **4-role RBAC** (`admin`, `tester`, `developer`, read-only `viewer`) and project isolation.
3. Execute safe, allowlisted multi-browser Web and HTTP API tests protected by hardened `URLGuard`.
4. Provide genuine database-backed **Requirements Traceability** (`Requirement → Test Case → Run → Result → Defect`).
5. Support both **automated** and **interactive manual** execution inside mixed suites without false passes.
6. Integrate **Gemini AI** safely behind an inverted protocol with mandatory human review and offline mode.
7. Guarantee reproducible **CI/CD verification**, zero paid cloud dependencies, and honest academic reporting.

---

## 5. Literature Review

- **ISO/IEC/IEEE 29148:2018** — structured, uniquely identified, verifiable requirements and RTM practices (`TF-SRS-001`, `FR-001`–`FR-056`, `NFR-001`–`NFR-017`).
- **Myers, Sandler & Badgett, *The Art of Software Testing* (3rd ed.)** — black-box design techniques: Equivalence Partitioning, Boundary Value Analysis, Decision Table, and State Transition testing.
- **Gamma et al., *Design Patterns* (1994)** — Strategy (`TestExecutor`), State (`DefectStateMachine`), Adapter (`GeminiTestGenerator`), Repository, and Factory (`create_app()`).
- **Robert C. Martin, *Clean Architecture* & SOLID** — unidirectional layering (`api → services → repositories → models`) and Dependency Inversion.
- **Roy Fielding (2000)** — REST constraints reflected across `94` `/api/v1/*` paths (`120` HTTP operations).
- **OWASP Top 10 / ASVS, RFC 9106 (Argon2id), RFC 7519 (JWT)** — memory-hard password hashing, in-memory access tokens + rotated SHA-256 `HttpOnly` refresh cookies, CSRF `Origin`/`Referer` validation, SSRF defense, and XML/CSV injection neutralization.
- **Pressman & Maxim / Sommerville** — iterative SDLC, MoSCoW scoping, risk management, and SQA auditing.

---

## 6. Existing and Proposed Systems

| Criterion | Fragmented Legacy Approach | TestFlow (`v2.0.0` Candidate) |
| :--- | :--- | :--- |
| **Requirements & Traceability** | Unlinked docs/spreadsheets | `requirements` + `requirement_test_cases` live RTM with strict verification formula & PDF/CSV export |
| **Test Case Exchange** | Ad-hoc CSVs, brittle copy-paste | Formula-safe CSV **plus** versioned JSON `1.0` with preview, schema check, dedup & atomic rollback |
| **Web Automation** | Hand-coded scripts | 13 validated actions across Chromium, Firefox & WebKit with isolated contexts & screenshots |
| **API Testing** | Separate desktop client | Built-in HTTPX tester, 5 assertions, `1 MiB` cap, hardened `URLGuard`, Save-as-Test-Case |
| **Manual Execution** | Untracked checklists | Pause/resume/retest sessions, per-step outcomes, evidence uploads, mixed-suite `pending_manual` |
| **Monitoring & Scheduling** | Manual CLI polling | Single-worker `FR-026` scheduler (5 types incl. cron) + `FR-043` SSE live monitor w/ polling fallback |
| **Reliability** | Orphaned stuck runs on crash | `interrupted` startup recovery, `Idempotency-Key`, semaphore (`2`), bounded retries (`0..3`), heartbeat |
| **Defect Lifecycle** | Disconnected issue tickets | 7-state `DefectStateMachine`, Table + Kanban, magic-byte uploads, user-confirmed auto-draft |
| **AI Drafting** | Unvalidated chatbot copy-paste | `google-genai 3.12.0` (`gemini-helium`, `store=False`), 4 strategies, RTM link, dedup, human review |
| **Cost & CI/CD** | Paid SaaS licenses | $0 FOSS stack + 6-job GitHub Actions CI + tag-based draft release workflow |

---

## 7. Feasibility Study

- **Technical:** Verified across Python `3.12`, FastAPI, SQLAlchemy 2, Alembic (`0001`–`0013`), PostgreSQL 16 (CI), SQLite (demo), Playwright (3 engines), React 19, Vite 6, Tailwind v4, and Docker Buildx.
- **Economic:** **$0** required infrastructure/licensing; optional Gemini API key is completely decoupled so the core platform runs offline.
- **Operational:** 4-role RBAC, low-code builder, Kanban board, PowerShell scripts, and [USER_MANUAL.md](USER_MANUAL.md) minimize onboarding friction.
- **Schedule:** MoSCoW prioritization kept Cycle 1 (`v1.0.0`) inside 12 weeks and Cycle 2 cleanly delivered RTM, Manual Execution, `Viewer`, JSON `1.0`, AI audit, Multi-browser, Scheduler, SSE, Reliability, Security v2, UX Refinement, and 6-job CI.
- **Legal & Ethical:** Open-source dependencies, authorized self-owned `demo_target` app, redacted logs/history, and mandatory human approval for AI drafts and defect creation.

---

## 8. Software Development Methodology

Iterative and Incremental SDLC with Agile vertical-slice delivery and strict document-first gating:
- **Cycle 1 (`v1.0.0`):** SRS, pixel-sampled locked GUI guidelines, architecture & diagrams, Auth/RBAC (3 roles), Projects/Suites/Cases, Execution Engine, API Testing, Web Automation, 7-State Defects, Gemini AI baseline, Analytics/PDF/CSV, initial QA/Security/Performance audits.
- **Cycle 2 (`v1.1.0`–`v2.0.0` candidate):**
  - `v1.1.0` — Requirements & live RTM (`0009_requirements_rtm`)
  - `v1.2.0` — Manual Test Execution & mixed suites (`0010_manual_execution`)
  - `v1.3.0` — Read-only `Viewer` role (`0011_viewer_role`, closed `QA-BUG-006`)
  - `v1.4.0` — Versioned JSON `1.0` import/export (`cd02f1d`, closed `QA-BUG-007`)
  - `v1.5.0` — Gemini AI audit & upgrade (`c920567`, `gemini-helium`, 4 strategies, RTM links, dedup)
  - Multi-browser isolated profiles (`ea6d968`), Scheduled Execution (`3272282`, `0012`), SSE Live Monitoring (`342edb8`/`e6c600b`), Reliability & Restart Recovery (`9e18a34`, `0013`), Security Audit v2 (`68aa6e3`, `SEC-201`–`SEC-204`), UX/A11y/Blob Cleanup (`9aab573`/`9fe5856`), 6-job CI & Draft Release pipeline (`64a58f3`/`6f5278d`).

---

## 9. Software Requirements Specification Summary

Full specification: [docs/SRS.md](SRS.md) (`FR-001`–`FR-056`, **`56` FRs**; `NFR-001`–`NFR-017`, **`17` NFRs**).
- `QA-BUG-006` (missing `Viewer` role) — **CLOSED** (`923d748`, `0011_viewer_role`).
- `QA-BUG-007` (missing JSON import/export `FR-016`) — **CLOSED** (`cd02f1d`).
- `FR-026` (scheduled runs) — **IMPLEMENTED & VERIFIED** (`3272282`, `0012_scheduled_runs`).
- `FR-043` (SSE live monitoring) — **IMPLEMENTED & VERIFIED** (`342edb8`, `e6c600b`).
- `FR-045`–`FR-050` (Requirements & RTM) — **IMPLEMENTED & VERIFIED** (`0009_requirements_rtm`).
- `FR-051`–`FR-056` (Manual Execution & mixed suites) — **IMPLEMENTED & VERIFIED** (`0010_manual_execution`).
- See [RELEASE_READINESS_AUDIT.md](RELEASE_READINESS_AUDIT.md) for the complete 19-domain status matrix (including deferred/unavailable items).

---

## 10. System Analysis

- **4 RBAC Roles:** `admin` (global user/role management + all projects), `tester` (full QA authoring, execution, schedules, AI, defects on assigned projects), `developer` (read/run scoped resources, resolve assigned defects), `viewer` (strict read-only on explicitly assigned projects; blocked `403` from mutations, executions, credentials, and AI).
- **13 Core Use Cases (`UC-01`–`UC-13`):** Auth, Projects/Members, Suites/Cases/CSV+JSON, Requirements/RTM, API Testing, Multi-Browser Web Automation, Manual Sessions, Live SSE Monitoring, Scheduled Runs, 7-State Defects, AI Draft Generation, Live Analytics/PDF/CSV Reports, Admin Role & Audit Management (see [diagrams/05_use_case.mmd](../diagrams/05_use_case.mmd)).

---

## 11. System Architecture

Layered **Modular Monolith** (`ADR-001`–`ADR-014` in [DECISIONS.md](DECISIONS.md), [ARCHITECTURE.md](ARCHITECTURE.md)):
- **Presentation:** React 19 SPA (`18` lazy-loaded pages, `72` TS/TSX files, `18,952` LOC), locked dark monochrome Tailwind v4 design tokens, native typed `fetch` clients (no external state bloat).
- **Reverse Proxy:** Nginx `1.27-alpine` with lazy Docker DNS (`resolver 127.0.0.11 valid=30s ipv6=off;`), unbuffered SSE route (`/api/v1/runs/[^/]+/events`), OWASP headers, and `6m` upload cap.
- **Backend API & Services:** FastAPI (`94` OpenAPI paths, `120` HTTP operations, `91` `.py` files, `18,512` LOC) with Pydantic v2 validation, Strategy `TestExecutor`, State `DefectStateMachine`, Adapter `GeminiTestGenerator`, `RunEventBroker`, single-worker `ScheduleService`, and ReportLab exporters.
- **Persistence & Storage:** PostgreSQL 16 (`26` ORM tables, `99` indexes, Alembic `0001`–`0013`) + portable SQLite demo DB + UUID-named artifact/evidence storage with `is_relative_to()` path-traversal defense.
- **Trust Boundaries (`ADR-008`):** `B1` Browser↔API, `B2` API↔DB/Files, `B3` Runner↔SUT (`URLGuard`), `B4` AI↔Gemini (`store=False`, prompt delimiters).

---

## 12. UML Diagrams

All **17 standalone Mermaid diagrams** live in [diagrams/](../diagrams/README.md) and are synchronized with the actual implemented codebase:
- Architecture & Components: `01_high_level_architecture.mmd`, `02_backend_component.mmd`, `03_frontend_component.mmd`
- Database ER (`26` tables): `04_database_er.mmd`
- Behavioral & Structural UML: `05_use_case.mmd`, `06_class_diagram.mmd`, `07_seq_auth_flow.mmd`, `08_seq_test_execution.mmd`, `09_seq_ai_generation.mmd`, `10_activity_test_run.mmd`, `11_activity_defect_lifecycle.mmd`, `15_api_communication_flow.mmd`, `16_execution_lifecycle.mmd`, `17_sse_monitoring_sequence.mmd`
- Deployment & Data Flow: `12_deployment.mmd`, `13_dfd_level_0.mmd`, `14_dfd_level_1.mmd`

---

## 13. Database Design

**26 normalized SQLAlchemy 2 ORM tables** using portable `Uuid(as_uuid=True)` and `JSON().with_variant(JSONB(), "postgresql")`:
- **Identity (2):** `users`, `refresh_tokens`
- **Workspace (2):** `projects`, `project_members`
- **Authoring & Exchange (3):** `test_suites`, `test_cases`, `test_steps`
- **Requirements & RTM (2):** `requirements`, `requirement_test_cases`
- **Automated Execution & Reliability (3):** `test_runs` (incl. `idempotency_key`, `attempt_count`, `max_retries`, `error_message`, `worker_heartbeat_at`), `test_results`, `artifacts`
- **Manual Execution (3):** `manual_execution_sessions`, `manual_step_results`, `manual_evidence_attachments`
- **Scheduling (2):** `test_schedules`, `schedule_execution_logs`
- **API Testing (3):** `api_collections`, `api_saved_requests`, `api_request_history`
- **Defects (3):** `defects`, `defect_comments`, `defect_attachments`
- **AI & Reporting/Audit (3):** `ai_generation_jobs`, `reports`, `activity_logs`

**Verified live on PostgreSQL 16 (CI Run `51362144942`):** single head `0013_run_reliability`, full `0001→0013` upgrade, reversible `0013→0012→0013` round-trip, **`26/26` tables, `99` indexes**, idempotent `[DEMO]` seed ×2, and `/api/v1/health/ready` `200 ready`.

---

## 14. Module Descriptions

1. **Auth & RBAC (`auth.py`, `users.py`, `auth_service.py`):** Argon2id, in-memory JWT, rotating SHA-256 `HttpOnly` refresh cookies, CSRF `Origin`/`Referer` guard, 4-role RBAC (`admin`, `tester`, `developer`, `viewer`).
2. **Workspace & Case Exchange (`projects.py`, `suites.py`, `test_cases.py`, `test_case_exchange.py`):** CRUD, archiving, members, stats, search/filter/sort/pagination, formula-safe CSV & versioned JSON `1.0` I/O with preview/dedup/rollback.
3. **Requirements & RTM (`requirements.py`, `requirement_service.py`, `rtm_exporter.py`):** Live many-to-many traceability, design/execution/verification formulas, PDF/CSV matrix export.
4. **Automated Execution Engine (`runs.py`, `runner.py`, `browser_service.py`):** Async `202`, `Idempotency-Key`, `MAX_CONCURRENT_RUNS=2`, retries (`0..3`), `interrupted` startup recovery, cooperative cancel, Chromium/Firefox/WebKit profiles.
5. **Real-Time Monitoring (`runs.py` `/events`, `RunEventBroker`, `LiveRunMonitor.tsx`):** Authenticated SSE stream, bounded `256` ring buffer, secret scrubbing, heartbeats, `Last-Event-ID`, polling fallback.
6. **Scheduled Execution (`schedules.py`, `schedule_calculator.py`, `schedule_service.py`):** Single-worker persistent scheduler (`once`, `daily`, `weekly`, `interval`, 5-field `cron`), timezone support, overlap lock, missed-run recovery, `run-now`, logs.
7. **Manual Execution (`manual_execution.py`, `manual_execution_service.py`):** Step-by-step sessions, pause/resume/retest, evidence uploads, deterministic outcome rules, `pending_manual` mixed-suite integration, defect creation from failed steps.
8. **API Testing (`api_testing.py`, `http_runner.py`, `url_guard.py`):** `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, 5 assertions, `1 MiB` cap, `URLGuard` SSRF defense (`SEC-201`), collections, redacted history, Save-as-Test-Case.
9. **Web Automation (`web_automation.py`, `web_executor.py`):** 13 allowlisted actions, isolated contexts, per-step timeouts, PNG screenshots, route-level `URLGuard`, multi-browser comparison.
10. **Defect Tracking (`defects.py`, `defect_state_machine.py`, `defect_service.py`):** 7-state lifecycle, Table + Kanban views, magic-byte uploads (`5 MiB`), comments, activity trail, two-step auto-draft.
11. **AI Test Generator (`ai.py`, `ai_adapter.py`, `ai_service.py`, `ai_rate_limiter.py`):** `google-genai 3.12.0` (`gemini-helium`, `store=False`), 4 strategies (EP/BVA/Decision Table/State Transition), flat JSON Schema, RTM links, dedup, offline fallback.
12. **Analytics, Reports & Audit Logs (`analytics_reports.py`, `analytics_service.py`, `report_exporter.py`):** Live SQL metrics (incl. RTM & browser comparisons), Recharts, XML-escaped ReportLab PDFs, formula-safe CSVs, append-only audit logs.

---

## 15. Implementation Details

- **Frontend Design System & A11y (`9aab573`, `9fe5856`):** Locked dark monochrome palette (`#09090B` canvas, `#18181A` sidebar/header, `#28282A` active, `#27272A` borders, `#2063EF` bars, `#22A04F`/`#E9A119`/`#D02C2B` semantic KPI accents). `useObjectUrlPreview` eliminates blob URL leaks; `ScreenshotPreviewModal` adds Fit/`100%–250%` zoom & keyboard controls; `Modal` uses unique `useId()` IDs & focus restoration; `Notification` clears timers and marks errors `role="alert"`; `DataTable` sets `aria-sort`; `Dropdown` supports arrow/`Home`/`End` roving focus.
- **Security Hardening (`SEC-001`–`SEC-005`, `SEC-201`–`SEC-204`):** PDF XML escaping, Argon2id, HttpOnly refresh cookie + `Origin`/`Referer` CSRF, fail-fast production `SECRET_KEY`, rate limiters (`30/60s` auth, `60/60s` API, `10/60s` AI), IPv4-mapped IPv6/metadata blocking + fail-closed DNS, `cap_drop: ALL`, `no-new-privileges:true`, `FORWARDED_ALLOW_IPS`, error redaction.
- **Code Metrics:** `91` backend Python files (`18,512` LOC); `72` frontend TS/TSX files (`18,952` LOC); `319.56 kB` initial JS chunk (`98.46 kB` gzip) with route-level `React.lazy()`.

---

## 16. Software Testing Methodologies

- **Levels:** Unit, Integration, API, System, E2E Smoke (Playwright), Security, Performance, Accessibility, Responsive UI, Clean-Install, Migration & Backup/Restore SHA-256 verification.
- **Black-Box Techniques:** Equivalence Partitioning, Boundary Value Analysis, Decision Table (`7 × 7 = 49` defect transitions), State Transition (`test_runs` & `manual_execution_sessions` lifecycles).
- **White-Box Techniques:** Statement/branch coverage (`pytest-cov`, `@vitest/coverage-v8`), static sink scans, strict `mypy` type checking (`91` files), route-guard interceptor verification.
- **Automation & CI:** Deterministic controlled-clock scheduler tests, mocked AI adapter tests, controlled loopback `demo_target` tests, and 6-job GitHub Actions CI.

---

## 17. Test Cases and Results

| Verification Suite / Check | Actual Result | Evidence |
| :--- | :--- | :--- |
| **Backend Ruff Lint & Format** | **0 errors** | CI Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) |
| **Backend `mypy app` (strict)** | **0 issues in `91` source files** | CI Run `51362144942` |
| **Backend Pytest + `pytest-cov`** | **`72 passed`, `22` warnings (`74.02s`) · `88%` coverage (`7,569` stmts, `919` missed)** | CI Run `51362144942` (`backend-coverage-and-junit` artifact) |
| **PostgreSQL 16 Migrations & Seed** | **PASS — `0001→0013`, `0013→0012→0013`, `26/26` tables, `99` indexes, idempotent seed ×2, `/health/ready` `200 ready`** | CI Run `51362144942` |
| **Frontend ESLint, Prettier & `tsc -b`** | **0 errors** | Local + CI Run `51362144942` |
| **Frontend Vitest + V8 Coverage** | **`11/11` files, `33/33` passed · `69.46%` stmts / `72.56%` branch** | Local + CI Run `51362144942` (`frontend-coverage-and-junit` artifact) |
| **Playwright E2E Smoke (Built SPA)** | **PASS — login gate, auth, Dashboard, Projects, Schedules, Bug Tracker, `0` page errors** | CI Run `51362144942` (`playwright-smoke-report` artifact) |
| **Responsive UX Audit (4 viewports × 5 routes)** | **`PAGE_ERRORS: []`, `OVERFLOWS: []`** | `docs/assets/ux/after/` |
| **Dependency Security Audits** | **`npm audit --omit=dev`: `0` vulns · `pip-audit`: only documented `pillow 13.0.0` (`CVE-2026-137940`)** | CI Run `51362144942` (`security-audit-reports` artifact) |
| **Docker Compose & Buildx Verification** | **PASS — dev/prod configs valid, non-root backend import ok, Nginx `nginx -t` ok** | CI Run `51362144942` |
| **Clean-Env SQLite & Backup SHA-256 Drill** | **PASS — fresh seed ×2, `/health/live` `ok`, `/health/ready` `ready`, `2` projects, `12` cases, `18` runs, `rtm_avail=True`, SHA-256 exact match (`532,480` B)** | Verified `2026-12-23` in scratch env |

---

## 18. Software Quality Assurance

- **Independent Audits:** Functional Audit ([FUNCTIONAL_AUDIT.md](FUNCTIONAL_AUDIT.md)), Senior QA Audit ([TEST_REPORT.md](TEST_REPORT.md)), Security Audits 1 & 2 ([SECURITY_AUDIT.md](SECURITY_AUDIT.md)), Performance Audit ([PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md)), UX/A11y Audit ([GUI_GUIDELINES.md §8](GUI_GUIDELINES.md#8-cycle-2-visual-accessibility--blob-cleanup-hardening-2026-12-23)), Release Readiness Audit ([RELEASE_READINESS_AUDIT.md](RELEASE_READINESS_AUDIT.md)).
- **Code Review & Governance:** `CONTRIBUTING.md`, `CHANGELOG.md`, issue/PR templates, Conventional Commits, frozen lockfiles (`uv.lock`, `package-lock.json`), minimal CI permissions (`contents: read`), and draft-only tag releases.

---

## 19. Risk Management

| Risk | Likelihood | Impact | Mitigation / Residual Status |
| :--- | :---: | :---: | :--- |
| SSRF / Metadata access via API or browser runner | Medium | Critical | Hardened `URLGuard` (`SEC-201`), fail-closed DNS, `follow_redirects=False`, route guard; residual DNS-rebinding window noted in `SECURITY_AUDIT.md`. |
| Backend restart interrupting in-flight runs | Medium | High | Startup `recover_interrupted_runs()`, `interrupted` state, `worker_heartbeat_at` (`0013_run_reliability`). |
| Pillow transitive CVE (`CVE-2026-137940`) | Low | Low | Unreachable via ReportLab code paths; pinned `pip-audit` gate fails CI on any *new* CVE. |
| Single-worker process scaling ceiling | Low (academic) | Medium | Intentional (`ADR-013`); documented migration path to Postgres `FOR UPDATE SKIP LOCKED`. |
| Unavailable live `GEMINI_API_KEY` | High (student budget) | Low | Graceful offline fallback banner + mocked tests; core platform 100% functional without AI. |
| Pre-existing local `testflow_demo.db` schema drift | Low | Low | Older local DB predates `0011_viewer_role`; fresh DBs seed cleanly with all 26 tables. |

---

## 20. Project Scheduling and Estimation

- **Original Plan:** 12-week student schedule using MoSCoW scoping (Cycle 1 delivered full `v1.0.0` MVP).
- **Cycle 2 Hardening:** Executed sequentially as verified checkpoint commits (`c920567` → `ea6d968` → `3272282` → `342edb8`/`e6c600b` → `9e18a34` → `68aa6e3` → `9aab573`/`9fe5856` → `64a58f3`/`6f5278d` → `c7364ad`), each gated by automated tests and green GitHub Actions runs.

---

## 21. User Interface Screenshots

All screenshots were captured directly from the live production build (`frontend/dist`) against seeded `[DEMO]` data (`docs/assets/ux/after/` and `docs/assets/`):
- **Dashboard:** [Desktop `1440×900`](assets/ux/after/dashboard_desktop.png) · [Laptop `1280×720`](assets/ux/after/dashboard_laptop.png) · [Tablet `768×1024`](assets/ux/after/dashboard_tablet.png) · [Mobile `390×844`](assets/ux/after/dashboard_mobile.png)
- **Feature Views:** [Test Execution](assets/ux/after/test_execution_desktop.png) · [Scheduled Tests](assets/ux/after/schedules_desktop.png) · [Bug Tracker](assets/ux/after/bug_tracker_desktop.png) · [AI Test Generator (Offline Safe)](assets/ux/after/ai_generator_desktop.png) · [Login](assets/login-preview.png) · [Project Details](assets/project-details-preview.png) · [Analytics](assets/analytics-preview.png)

---

## 22. Results and Discussion

TestFlow demonstrates that a single student-feasible **modular monolith** can match key workflow capabilities of commercial QA suites without microservices or paid cloud infrastructure. Moving from Cycle 1 (`v1.0.0`, `19` tables, `43/43` tests, `71.9%` backend coverage, 2-job CI) to the Final Academic Release candidate (`v2.0.0`, **`26` tables, `94` paths / `120` ops, `18` pages, `72/72` backend tests @ `88%` coverage, `33/33` frontend tests @ `69.46%` stmts / `72.56%` branch, 6/6 green CI jobs on live PG16 + Docker + E2E**) substantially elevated correctness, security, observability, and maintainability.

---

## 23. Limitations

1. **No Live Gemini Call Yet:** Verified strictly with mocked `google-genai` responses; live verification awaits a local `GEMINI_API_KEY` and explicit user approval.
2. **Local Windows 11 Docker/WSL 2 Drill Pending:** PG16 migrations and Docker builds passed in **Linux GitHub Actions CI**, but Windows 11 `EXPLAIN ANALYZE` and Docker volume backup/restore await local WSL 2 enablement.
3. **Single-Worker Architecture:** `UVICORN_WORKERS=1` is required (`ADR-013`) while scheduler, rate limiters, and SSE broker reside in process memory.
4. **Frontend Statement Coverage:** `69.46%` stmts (`72.56%` branch) sits slightly below the `70%` stretch goal (`schedulesApi.ts` untested in isolation).
5. **Headless Browser Scope:** Mobile viewport presets resize CSS dimensions without physical touch/device-pixel-ratio/user-agent emulation; headed browser mode was not run in CI.
6. **Residual Advisory & Warnings:** `pillow 13.0.0` (`CVE-2026-137940`, unreachable transitive dep); 4 harmless `Event loop is closed` PG16 CI shutdown annotations; minor `PytestCollectionWarning` and `httpx` deprecation warnings.
7. **DNS Rebinding Window:** App-level `URLGuard` checks DNS before connect; kernel/egress-proxy firewall rules are recommended if ever exposed beyond local/controlled networks.

---

## 24. Future Enhancements

- Externalize execution queue, SSE broker, scheduler leader lock, and rate limiters using **PostgreSQL `FOR UPDATE SKIP LOCKED`** (or Redis/Celery only at multi-node scale).
- Add real **mobile device emulation** (touch, DPR, UA) and visual regression diffing.
- Expand **frontend unit coverage** above `75%` statements (starting with `schedulesApi.ts`).
- Upgrade `reportlab` / `pillow` once upstream ships a clean patched release resolving `CVE-2026-137940`.
- Complete **one approved live Gemini API smoke test** and **Windows 11 WSL 2 `EXPLAIN ANALYZE` + Docker volume restore drill**.
- Integrate external **CI/CD webhook triggers** (GitHub Actions / Jenkins invoking TestFlow runs).

---

## 25. Conclusion

TestFlow fulfills its academic Software Engineering objectives across requirements engineering, modular architecture, full-stack implementation, automated and manual QA workflows, security hardening, and reproducible CI/CD. Every completed feature is backed by persistent database storage and automated verification, every remaining gap or host-gated item is honestly documented, and the platform stands ready for university viva defense and final release tagging pending maintainer approval.

---

## 26. References

1. ISO/IEC/IEEE 29148:2018 — *Systems and software engineering — Life cycle processes — Requirements engineering*.
2. Myers, G. J., Sandler, C., & Badgett, T. (2011). *The Art of Software Testing* (3rd ed.). Wiley.
3. Gamma, E., Helm, R., Johnson, R., & Vlissides, J. (1994). *Design Patterns: Elements of Reusable Object-Oriented Software*. Addison-Wesley.
4. Martin, R. C. (2017). *Clean Architecture: A Craftsman's Guide to Software Structure and Design*. Prentice Hall.
5. Fielding, R. T. (2000). *Architectural Styles and the Design of Network-based Software Architectures* (Doctoral dissertation, UC Irvine).
6. Pressman, R. S., & Maxim, B. R. (2019). *Software Engineering: A Practitioner's Approach* (9th ed.). McGraw-Hill.
7. Sommerville, I. (2015). *Software Engineering* (10th ed.). Pearson.
8. Birgisson, A., et al. (2021). *RFC 9106: Argon2 Memory-Hard Function for Password Hashing*. IETF.
9. Jones, M., Bradley, J., & Sakimura, N. (2015). *RFC 7519: JSON Web Token (JWT)*. IETF.
10. OWASP Foundation — *OWASP Top 10 & Application Security Verification Standard (ASVS)* (https://owasp.org/).
11. Official Documentation: FastAPI (https://fastapi.tiangolo.com/), SQLAlchemy 2 (https://docs.sqlalchemy.org/), Alembic (https://alembic.sqlalchemy.org/), React 19 (https://react.dev/), Vite (https://vite.dev/), Tailwind CSS v4 (https://tailwindcss.com/), Playwright (https://playwright.dev/), Google GenAI SDK (`google-genai`), ReportLab (https://www.reportlab.com/), GitHub Actions (https://docs.github.com/actions).
