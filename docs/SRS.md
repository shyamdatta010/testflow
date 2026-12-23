# Software Requirements Specification (SRS)
## TestFlow — Automated Software Testing and Quality Assurance Platform

| Metadata Field | Value |
| :--- | :--- |
| **Document ID** | `TF-SRS-001` |
| **Standard Inspiration** | ISO/IEC/IEEE 29148:2018 (tailored for a university Software Engineering project) |
| **Version** | `1.0.0` (Complete Specification — Pending Stakeholder Sign-Off) |
| **Date** | `2026-12-22` |
| **Version** | `1.1.0` (Implemented Baseline + Requirements & RTM Module) |
| **Date** | `2026-12-23` |
| **Project Duration** | 12 Weeks (Windows 11 Development Host) |
| **Status** | Draft for Supervisor / User Approval (No implementation started) |
| **Status** | Implemented (`v1.0.0` + Cycle 2 RTM Module; Alembic Head `0009_requirements_rtm`) |
| **Related Documents** | [ARCHITECTURE.md](ARCHITECTURE.md), [API_SPECIFICATION.md](API_SPECIFICATION.md), [GUI_GUIDELINES.md](GUI_GUIDELINES.md), [ROADMAP.md](ROADMAP.md), [DECISIONS.md](DECISIONS.md) |

---

## Revision History

| Version | Date | Author | Summary of Changes |
| :---: | :---: | :--- | :--- |
| `0.1.0` | `2026-12-22` | TestFlow Team | Initial baseline SRS outline created during Phase 1 scaffolding. |
| `1.0.0` | `2026-12-22` | TestFlow Team | Full IEEE 29148-inspired SRS with uniquely numbered FR/NFR catalog, MoSCoW prioritization, RBAC matrix, use cases, Given/When/Then acceptance criteria, RTM, feasibility analysis, and risk register. |
| `1.1.0` | `2026-12-23` | TestFlow Team | Updated status to implemented baseline and added `FR-045`–`FR-050` for Requirements Management & live database-backed Requirements Traceability Matrix (`0009_requirements_rtm`). |
| `1.6.0` | `2026-12-23` | TestFlow Team | Implemented `FR-026` Scheduled Test Execution (`0012_scheduled_runs`): one-time, daily, weekly, interval, and 5-field cron schedules, timezone validation, overlap prevention, missed-run recovery (`skip` / `run_once`), manual run-now, history, and activity log integration. |

---

## Table of Contents
1. [Introduction](#1-introduction)
2. [Purpose and Scope](#2-purpose-and-scope)
3. [Problem Statement](#3-problem-statement)
4. [Existing System and Proposed System](#4-existing-system-and-proposed-system)
5. [Stakeholder Analysis](#5-stakeholder-analysis)
6. [Functional Requirements](#6-functional-requirements)
7. [Non-Functional Requirements](#7-non-functional-requirements)
8. [User Roles and Permissions](#8-user-roles-and-permissions)
9. [Hardware and Software Requirements](#9-hardware-and-software-requirements)
10. [System Constraints](#10-system-constraints)
11. [Assumptions and Dependencies](#11-assumptions-and-dependencies)
12. [Use Case Descriptions](#12-use-case-descriptions)
13. [Acceptance Criteria](#13-acceptance-criteria)
14. [Requirements Traceability Matrix (RTM)](#14-requirements-traceability-matrix-rtm)
15. [Feasibility Analysis](#15-feasibility-analysis)
16. [Project Risks](#16-project-risks)

---

## 1. Introduction

### 1.1 Document Overview
This Software Requirements Specification (SRS) defines the complete behavioral, quality, interface, constraint, and verification requirements for **TestFlow — Automated Software Testing and Quality Assurance Platform**. It acts as the formal agreement between the student developer, academic supervisor, and evaluators, and serves as the baseline input for system design, test planning, and university viva defense.

### 1.2 Requirement Conventions & Prioritization
- **Requirement Statement Style:** Following ISO/IEC/IEEE 29148 guidance, mandatory requirements use **"shall"** (binding), recommended items use **"should"**, and optional items use **"may"**.
- **Unique Identifiers:**
  - `FR-xxx`: Functional Requirement
  - `NFR-xxx`: Non-Functional Requirement
  - `UC-xx`: Use Case
  - `AC-xxx`: Acceptance Criterion
  - `CON-xxx`: System Constraint
  - `ASM-xxx`: Assumption / Dependency
  - `RSK-xxx`: Project Risk
- **MoSCoW Prioritization:**
  - **Must Have (M):** Non-negotiable core capabilities required for a passing, working 12-week MVP release.
  - **Should Have (S):** High-value features expected in the target release if schedule remains healthy.
  - **Could Have (C):** Desirable enhancements delivered only after all Must and Should items are verified.
  - **Won't Have (W):** Explicitly excluded from the 12-week release to prevent scope creep (may be noted as future work).

### 1.3 Definitions, Acronyms, and Abbreviations
| Term | Definition |
| :--- | :--- |
| **API** | Application Programming Interface (REST over HTTP/HTTPS using JSON). |
| **ADR** | Architecture Decision Record (captured in `docs/DECISIONS.md`). |
| **DTO** | Data Transfer Object (Pydantic v2 request/response schema). |
| **FOSS** | Free and Open-Source Software. |
| **GUI** | Graphical User Interface. |
| **JWT** | JSON Web Token used for stateless API authentication. |
| **ORM** | Object-Relational Mapping (SQLAlchemy 2). |
| **QA** | Quality Assurance. |
| **RBAC** | Role-Based Access Control. |
| **RTM** | Requirements Traceability Matrix. |
| **SDLC** | Software Development Life Cycle. |
| **SPA** | Single-Page Application (React + Vite + TypeScript). |
| **SSRF** | Server-Side Request Forgery (security vulnerability where a server fetches unintended internal URLs). |
| **SUT** | System Under Test (the external/local web app or API being tested by TestFlow). |
| **UUID** | Universally Unique Identifier (v4). |

### 1.4 References
- ISO/IEC/IEEE 29148:2018 — *Systems and software engineering — Life cycle processes — Requirements engineering*
- OWASP ASVS / Top 10 (security baseline for web applications and password hashing)
- FastAPI, SQLAlchemy 2, Alembic, Playwright, Pytest, React, Vite, Tailwind CSS, and Google GenAI SDK (`google-genai`) official documentation

---

## 2. Purpose and Scope

### 2.1 Purpose
The purpose of TestFlow is to provide a unified, open-source, self-hostable web platform that automates repetitive web and API testing workflows, centralizes test asset and defect management, accelerates test authoring via human-reviewed AI generation, and surfaces accurate, database-backed quality metrics.

### 2.2 Product Scope
TestFlow covers the end-to-end QA workflow for small-to-medium software projects within a single modular platform:

| In Scope (12-Week Release) | Out of Scope (Explicitly Excluded) |
| :--- | :--- |
| User authentication, RBAC, and project membership management | Enterprise SSO/OAuth, LDAP/SAML federation |
| Project, test suite, and test case CRUD (Web, API, Manual) | Native mobile app automation (iOS/Android Appium) |
| Automated REST API testing (`httpx`) with assertions and logs | Distributed load/stress/chaos testing clusters |
| Automated browser testing (`Playwright` Chromium, Firefox and WebKit) with failure screenshots | Cross-browser device-farm grids (BrowserStack-style SaaS) |
| Defect lifecycle tracking linked to failed test results | Two-way commercial integrations (Jira, Azure DevOps, Slack bots) |
| AI-assisted test case drafting via Gemini API with human review | Autonomous AI self-healing test execution without human approval |
| Live PostgreSQL-backed QA dashboard KPIs and run report exports | Multi-tenant SaaS billing, subscriptions, and 99.99% HA clustering |

---

## 3. Problem Statement
Student teams and small software engineering organizations routinely rely on fragmented tools—spreadsheets for test cases, ad-hoc scripts or Postman collections for API checks, manual browser clicks for regression testing, separate chat/email threads for bug reporting, and manually compiled slide decks for QA status updates. This fragmentation causes:

1. **Lack of traceability:** Failed test runs are disconnected from the defect tickets raised to fix them.
2. **Slow, error-prone authoring:** Writing comprehensive positive, negative, and boundary test cases manually from requirements consumes significant engineering time.
3. **Unreliable evidence:** Manual testers frequently fail to capture reproducible request payloads, console logs, or screenshots at the moment of failure.
4. **Stale reporting:** QA metrics compiled in spreadsheets quickly fall out of sync with the true state of builds and defects.
5. **High tool cost/complexity:** Commercial enterprise QA suites are costly and overly complex for academic teams and small projects.

TestFlow addresses these problems by integrating project/test management, automated API and browser execution, linked defect tracking, human-reviewed AI test case generation, and live analytics in a single free/open-source web platform.

---

## 4. Existing System and Proposed System

### 4.1 Existing System (Fragmented Manual / Multi-Tool Approach)
In a typical university or small-team QA workflow, teams combine Excel/Google Sheets, Postman, standalone Pytest/Playwright CLI scripts, GitHub Issues or emails, and manual PowerPoint summaries. Data lives in disconnected silos, requires manual copying between tools, lacks standardized access control, and provides no single source of truth for execution history or defect traceability.

### 4.2 Proposed System (TestFlow)
TestFlow replaces scattered workflows with one modular, PostgreSQL-backed platform:
- Centralized repositories for projects, suites, and structured Web/API/manual test cases.
- Built-in asynchronous executors for both **API (`httpx`)** and **Web (`Playwright`)** tests with automatic evidence capture.
- Validated defect lifecycle state machine with **one-click defect creation** directly from failed test results.
- Backend-isolated **Gemini API** assistant producing schema-validated draft test cases reviewed by a human before persistence.
- Real-time, query-driven QA dashboards and downloadable execution reports.

### 4.3 Side-by-Side Comparison
| Dimension | Existing Fragmented Workflow | Proposed TestFlow Platform |
| :--- | :--- | :--- |
| **Test Case Storage** | Spreadsheets / scattered docs | Centralized PostgreSQL database with suites, tags, search & pagination |
| **API & Web Execution** | Separate CLI scripts / manual clicks | Unified async runner (`httpx` + `Playwright`) triggered from the UI |
| **Failure Evidence** | Manual screenshots & copy-pasted logs | Automatic capture of response JSON, console errors & failure screenshots |
| **Defect Traceability** | Weak / manual links to test runs | Direct relational foreign key linking `defects` to `test_results` |
| **Test Authoring Speed** | Fully manual | AI-assisted structured drafting via Gemini API with human review |
| **QA Analytics & Reports** | Manually assembled charts | Live SQL aggregations + downloadable JSON/CSV/HTML-PDF reports |
| **Access Control & Security** | Shared files / uncontrolled access | Argon2 auth, JWT, server-side RBAC, SSRF URL guard |
| **Cost** | Paid SaaS tools or high setup effort | Free and open-source stack (plus optional Gemini API free tier) |

---

## 5. Stakeholder Analysis

| Stakeholder | Role / Relationship | Primary Goals & Expectations | Interest | Influence | Engagement Strategy |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Student Developer (Owner)** | Architect, developer, tester | Complete a clean, working, well-documented system on schedule and defend decisions in viva | High | High | Iterative weekly milestones, ADRs, continuous testing |
| **Academic Supervisor / Examiner** | Project evaluator | Verify SDLC rigor, SRS traceability, working automation, security hygiene, and viva mastery | High | High | Clear IEEE-style docs, RTM, reproducible demo & test report |
| **QA Lead / Project Manager** | End user persona | Organize suites, oversee run pass rates, manage defect triage and reports | High | Medium | Role-scoped dashboards, exportable reports, RBAC controls |
| **QA Tester / Developer** | Primary end user persona | Author/generate test cases quickly, trigger automated runs, inspect failure evidence, log bugs | High | Medium | Streamlined step/API editors, one-click defect logging, honest errors |
| **Project Viewer (Stakeholder)** | Read-only end user persona | Monitor quality health without risk of accidental edits or test triggers | Medium | Low | Read-only RBAC permissions and clear visual status indicators |
| **AI Coding Assistant** | Development collaborator | Follow `AGENTS.md`, preserve GUI reference theme, update docs & run tests after every task | Medium | Low | Explicit rules in `AGENTS.md`, plan approval gates |

---

## 6. Functional Requirements

> **Achievability Note (12-Week Scope):** All **Must Have (`M`)** requirements fit strictly within Weeks 1–10 of the 12-week schedule for a solo university student with AI development assistance, leaving Weeks 11–12 for QA hardening, Docker verification, documentation, and viva preparation.

### 6.1 Authentication & User Management
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-001` | The system shall allow new users to register an account using full name, unique email address, and password validated for minimum strength, hashing passwords with Argon2 prior to storage. | **M** | Auth |
| `FR-002` | The system shall authenticate registered users via email and password and issue a short-lived JWT access token along with a refresh token mechanism. | **M** | Auth |
| `FR-003` | The system shall allow authenticated users to refresh expired access tokens and log out cleanly, clearing or invalidating session credentials. | **M** | Auth |
| `FR-004` | The system shall expose the authenticated user's profile and enforce role-based and project-membership authorization on all protected backend endpoints. | **M** | Auth / RBAC |
| `FR-005` | The system should allow Administrators to list platform users (paginated) and update global user roles or active status. | **S** | Users |
| `FR-006` | The system won't provide third-party OAuth/SSO login (e.g., Google, GitHub, SAML) in the 12-week release. | **W** | Auth |

### 6.2 Project & Member Management
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-007` | The system shall allow authorized users (`Admin`, `QA Lead`) to create software projects containing a name, unique short key (e.g., `TF`), description, and validated target `base_url`. | **M** | Projects |
| `FR-008` | The system shall allow authorized users to view, update, and delete/archive projects, requiring explicit confirmation prior to destructive deletion. | **M** | Projects |
| `FR-009` | The system shall allow `Admin` and `QA Lead` users to add existing users to a project with a project-level role, update their role, and remove them from the project. | **M** | Projects |

### 6.3 Test Suite & Test Case Management
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-010` | The system shall allow `Tester` and higher roles to create, view, rename/update, and delete test suites belonging to a project. | **M** | Suites |
| `FR-011` | The system shall allow `Tester` and higher roles to create, view, update, and delete test cases with unique project code (e.g., `TC-001`), title, description, type (`web`, `api`, `manual`), priority (`critical`, `high`, `medium`, `low`), status (`draft`, `active`, `deprecated`), tags, preconditions, and expected result. | **M** | Test Cases |
| `FR-012` | The system shall support authoring and atomic replacement of ordered `web` test steps (`goto`, `click`, `fill`, `select`, `press`, `wait_for`, `assert_visible`, `assert_text`, `assert_url`, `assert_title`) with selector, input value, and expected value fields. | **M** | Test Cases |
| `FR-013` | The system shall support declarative `api` test configuration (`request_config` JSONB) specifying HTTP method, endpoint path, headers, query parameters, JSON body, and assertions (status code, response time threshold, JSON field/substring checks). | **M** | Test Cases |
| `FR-014` | The system shall provide server-side search, filtering (by type, priority, status, suite, source), and pagination (default 20, max 100 items) on test case listings. | **M** | Test Cases |
| `FR-015` | The system shall record and display test case provenance (`source`: `manual` or `ai_generated`) on every test case. | **M** | Test Cases |
| `FR-016` | The system shall allow exporting individual, suite, bulk-selected, and full-project test cases in **versioned JSON (`schema_version: "1.0"`)** and CSV formats (zero secrets exported), and importing validated JSON/CSV with preview, duplicate detection, atomic rollback, `2 MiB` cap, and downloadable example templates. | **S** | Test Cases |
| `FR-017` | The system may allow users to duplicate/clone an existing test case (including its steps or API configuration) into the same or another suite. | **C** | Test Cases |

### 6.4 Automated Test Execution Engine
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-018` | The system shall allow `Tester` and higher roles to trigger an asynchronous test run for a single test case, a test suite, or a selected list of cases, immediately persisting status `queued` and returning `202 Accepted` with the run ID. | **M** | Runs |
| `FR-019` | The system shall execute `api` test cases asynchronously via an `ApiTestExecutor` (`httpx`), evaluating all configured assertions and recording pass/fail/error status, duration in milliseconds, and sanitized request/response details. | **M** | Executor |
| `FR-020` | The system shall execute `web` test cases asynchronously via a `PlaywrightWebExecutor` (Chromium by default, Firefox and WebKit selectable) using an isolated `BrowserContext` per case and engine, executing ordered steps deterministically. | **M** | Executor |
| `FR-021` | The system shall capture execution evidence as linked `artifacts`, including API response logs, browser console errors, and PNG screenshots upon `web` test failures. | **M** | Artifacts |
| `FR-022` | The system shall validate every target URL via `url_guard` prior to execution, allowing only `http`/`https` schemes, enforcing configured timeouts and host rules, and blocking loopback/private network addresses unless `ALLOW_LOCAL_TARGETS=true`. | **M** | Security / Executor |
| `FR-023` | The system shall display historical test runs with summary counts (`total`, `passed`, `failed`, `skipped`), duration, live polling status updates, and per-test result details. | **M** | Runs |
| `FR-024` | The system should allow `Tester` and higher roles to cancel a `queued` or `running` test run safely. | **S** | Runs |
| `FR-025` | The system shall serve stored artifacts exclusively through an authorized endpoint (`GET /api/v1/artifacts/{id}`) enforcing project membership and path-traversal protection. | **M** | Artifacts |
| `FR-026` | The system may support scheduling recurring automated test runs using a cron expression per project suite. | **C** | Runs |
| `FR-027` | The system won't perform distributed load/stress testing, chaos testing, or native mobile automation in the 12-week release. | **W** | Executor |

### 6.5 Defect Detection, Reporting & Tracking
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-028` | The system shall allow `Tester` and higher roles to create, view, update, and (`QA Lead`/`Admin`) delete defects containing project code (e.g., `BUG-001`), title, description, severity (`critical`, `high`, `medium`, `low`), priority (`p1`–`p4`), steps to reproduce, reporter, and optional assignee. | **M** | Defects |
| `FR-029` | The system shall allow one-click defect creation from any failed `test_result`, automatically linking `test_result_id` and pre-populating title, error details, and reproduction context. | **M** | Defects |
| `FR-030` | The system shall enforce a validated defect lifecycle state machine (`open` → `in_progress` → `resolved` → `verified` → `closed`, and `reopened` from `resolved`/`verified`/`closed`), rejecting invalid status transitions with HTTP `409`/`422`. | **M** | Defects |
| `FR-031` | The system shall provide server-side search, filtering (by status, severity, priority, assignee), and pagination for defect lists. | **M** | Defects |
| `FR-032` | The system should allow authorized project members to post and read timestamped comments on defects. | **S** | Defects |

### 6.6 AI-Assisted Test Case Generation (Gemini API)
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-033` | The system shall allow `Tester` and higher roles to submit feature descriptions, user stories, or API specifications to generate structured draft test cases via the backend Gemini API adapter (`google-genai` SDK). | **M** | AI |
| `FR-034` | The system shall validate every AI response strictly against a Pydantic JSON schema before returning draft test cases to the frontend. | **M** | AI |
| `FR-035` | The system shall present generated drafts in a human-in-the-loop review interface allowing users to edit, select, or discard drafts, persisting only accepted drafts to PostgreSQL with `source = "ai_generated"`. | **M** | AI |
| `FR-036` | The system should log each AI generation request in `ai_generation_jobs` with prompt summary, configured model name, generated/accepted counts, status, and sanitized error details. | **S** | AI |
| `FR-037` | The system shall return honest, actionable errors (`503` when `GEMINI_API_KEY` is missing, `429` on rate limit, `502` on upstream schema failure) and never fabricate fake AI output. | **M** | AI |

### 6.7 Analytics, Reporting & Auditing
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-038` | The system shall compute and display live project KPIs directly from PostgreSQL queries (total test cases, total runs, overall pass rate, and open defect count). | **M** | Analytics |
| `FR-039` | The system should visualize historical pass/fail execution trends over time and defect distributions grouped by severity and status using open-source charting (`Recharts`). | **S** | Analytics |
| `FR-040` | The system shall allow authorized users to export a completed test run report in **JSON** and **CSV** formats. | **M** | Reports |
| `FR-041` | The system should allow authorized users to export a styled **printable HTML/PDF** summary report for a completed test run. | **S** | Reports |
| `FR-042` | The system should record critical state-changing actions (auth events, project deletion, run triggers, defect transitions, AI draft acceptance) in `audit_logs`. | **S** | Audit |
| `FR-043` | The system may stream live test run progress events via Server-Sent Events (SSE) instead of HTTP polling. | **C** | Runs |
| `FR-044` | The system won't include multi-tenant billing, subscription plans, or two-way commercial integrations (Jira/Slack) in the 12-week release. | **W** | Platform |

### 6.7b Requirements Management & Traceability Matrix (RTM) *(Added v1.1.0 — Cycle 2)*
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-045` | The system shall allow project members to create, read, update, and delete functional (`FR`) and non-functional (`NFR`) requirements with unique per-project IDs, title, description, acceptance criteria, priority, MoSCoW classification, status, version, and owner. | **M** | Requirements |
| `FR-046` | The system shall enforce many-to-many links between requirements and test cases within the same project (`requirement_test_cases`), rejecting cross-project links (`400`) and preserving test cases when a requirement is deleted. | **M** | RTM |
| `FR-047` | The system shall construct end-to-end traceability chains (`Requirement → Test Case → Test Run → Test Result → Defect`) scoped by project membership (`403` for non-members). | **M** | RTM |
| `FR-048` | The system shall compute test-design coverage, execution coverage, strict verification coverage, untested requirements, failing requirements, and unresolved-defect requirements using explicit active denominators (excluding `status = 'deprecated'`). A requirement shall **never** be marked `verified` merely because a test case exists. | **M** | RTM / Analytics |
| `FR-049` | The system shall support filtering, searching, and exporting the Requirements Traceability Matrix in formula-safe CSV and landscape A4 ReportLab PDF formats. | **S** | RTM / Reports |
| `FR-050` | The system shall integrate live RTM metrics into Project Details, Test Case Management (bidirectional linking), Dashboard, Analytics (replacing `unavailable`), and exported QA Reports. | **M** | Integration |

### 6.7c Manual Test Execution & Mixed Suites *(Added v1.2.0 — Cycle 2)*
| ID | Requirement Statement | MoSCoW | Module |
| :--- | :--- | :---: | :--- |
| `FR-051` | The system shall allow project members to start, pause, resume, cancel, and complete interactive manual test execution sessions displaying test preconditions, expected summary, tester identity, and active elapsed duration (excluding paused idle time). | **M** | Manual Execution |
| `FR-052` | The system shall record step-by-step manual outcomes (`pending`, `passed`, `failed`, `blocked`, `skipped`), tester-entered actual results, and step/session notes, synthesizing a default `manual_verify` step when a test case defines zero steps. | **M** | Manual Execution |
| `FR-053` | The system shall calculate manual final results deterministically (`failed` > `blocked` > `passed` with zero pending > `skipped`) and preserve retesting history via `retest_of_session_id` lineage. | **M** | Manual Execution |
| `FR-054` | The system shall support PNG/JPEG/WebP screenshot evidence attachments on manual sessions/steps using magic-byte validation, `5 MiB` cap, UUID storage paths, and authorized path-traversal-protected downloads. | **M** | Manual Execution / Security |
| `FR-055` | The system shall allow filing a linked defect directly from any `failed` or `blocked` manual step, pre-populating reproduction steps and copying attached step evidence into `defect_attachments`. | **M** | Manual Execution / Defects |
| `FR-056` | The system shall flag manual cases encountered in automated/mixed batch runs as `manual_pending` and transition parent runs to `pending_manual` (never falsely `completed`/`passed`) until linked manual sessions are completed and synced back to `test_runs`, RTM, Analytics, and Reports. | **M** | Execution / RTM / Analytics |

### 6.8 Requirement Count Summary
| MoSCoW Category | Functional (`FR`) | Non-Functional (`NFR`) | Total |
| :--- | :---: | :---: | :---: |
| **Must Have (M)** | 41 | 12 | 53 |
| **Should Have (S)** | 9 | 4 | 13 |
| **Could Have (C)** | 3 | 0 | 3 |
| **Won't Have (W)** | 3 | 1 | 4 |
| **Total** | **56** | **17** | **73** |

---

## 7. Non-Functional Requirements

| ID | Category | Requirement Statement & Measurable Target | MoSCoW |
| :--- | :--- | :--- | :---: |
| `NFR-001` | Security (Crypto) | Passwords shall be hashed using Argon2 (`argon2-cffi`); plaintext passwords shall never be stored, returned, or logged. | **M** |
| `NFR-002` | Security (Secrets) | All secrets (`SECRET_KEY`, `GEMINI_API_KEY`, DB credentials) shall reside exclusively in backend environment variables (`.env`, gitignored); frontend bundles shall contain zero backend secrets. | **M** |
| `NFR-003` | Security (Access & Data) | All endpoints shall use parameterized SQLAlchemy queries, server-side RBAC/project-membership checks, UUID v4 primary keys, strict CORS (`CORS_ORIGINS`), and path-traversal validation for artifact files. | **M** |
| `NFR-004` | Security (Execution) | Automated test execution shall enforce `url_guard` SSRF checks, per-step timeouts (default ≤ 30 s), per-run timeouts (default ≤ 120 s), and isolated Playwright browser contexts. | **M** |
| `NFR-005` | Performance (CRUD) | Standard paginated API CRUD endpoints should achieve p95 latency ≤ 300 ms under local single-user/small-team load against PostgreSQL. | **S** |
| `NFR-006` | Performance (Async) | `POST /api/v1/projects/{id}/runs` shall queue execution and return HTTP `202 Accepted` within ≤ 500 ms without blocking on test completion. | **M** |
| `NFR-007` | Reliability | The system shall handle database, target-app, and Gemini API failures gracefully using structured JSON error envelopes (`{ error: { code, message, details } }`) without exposing raw stack traces in non-debug mode. | **M** |
| `NFR-008` | Data Integrity | PostgreSQL shall enforce foreign keys, unique constraints, NOT NULL constraints, and UTC timestamps; all schema changes shall be managed exclusively via versioned Alembic migrations. | **M** |
| `NFR-009` | Data Authenticity | Completed production UI screens shall contain zero hardcoded mock arrays or fake KPI numbers; every data view shall render live database data or honest loading/empty/error states. | **M** |
| `NFR-010` | UI Fidelity | The frontend shall preserve the exact color palette, typography, spacing, and layout of the user's approved reference GUI image documented in `docs/GUI_GUIDELINES.md`. | **M** |
| `NFR-011` | Usability & Accessibility | The UI should support keyboard navigation with visible focus indicators, semantic HTML landmarks, readable contrast (target WCAG AA 4.5:1 for text), tabular numerals for KPIs/tables, and status labels paired with icons (never color alone). | **S** |
| `NFR-012` | Maintainability | Code shall follow a layered modular architecture, SOLID principles, strict TypeScript (`tsc --noEmit` clean), Python type annotations (`mypy`), and zero lint errors (`ruff` / `eslint`). | **M** |
| `NFR-013` | Testability | Automated test suites should achieve ≥ 70% coverage on backend domain services and validate core user journeys with Pytest, Vitest, and Playwright E2E. | **S** |
| `NFR-014` | Portability | The system shall run locally on Windows 11 and in Linux containers via Docker Compose using cross-platform paths (`pathlib.Path`) and reproducible lockfiles (`uv.lock`, `package-lock.json`). | **M** |
| `NFR-015` | Observability | The backend should expose `/health/live` and `/health/ready` (checking PostgreSQL) endpoints and emit structured logs with sensitive headers/tokens redacted. | **S** |
| `NFR-016` | Licensing | All core runtime and testing libraries shall use free and open-source licenses (MIT/BSD/Apache 2.0/PostgreSQL License) wherever possible; paid cloud SaaS dependencies shall not be mandatory. | **M** |
| `NFR-017` | Availability | Multi-region failover, zero-downtime blue/green deployment, and 99.99% commercial SLA targets won't be implemented in the university 12-week scope. | **W** |

---

## 8. User Roles and Permissions

Permissions are checked server-side on every API request using both global role and project membership.

**Implemented 4-Role Model (`v1.3.0`, Alembic `0011_viewer_role`, `QA-BUG-006` CLOSED):** Both global `users.role` and project-level `project_members.project_role` enforce `admin`, `tester`, `developer`, and read-only `viewer`. A globally demoted `viewer` is read-only everywhere (even on previously owned projects); a `tester`/`developer` assigned as `project_role = 'viewer'` is read-only on that project.

| Module / Capability | Admin | Tester | Developer | Viewer (Read-Only) |
| :--- | :---: | :---: | :---: | :---: |
| Auth: Register (excl. `admin`), login, refresh, logout, own profile & password | Yes | Yes | Yes | Yes |
| Users: List users & manage global roles / active status (`FR-005`) | Yes | No (`403`) | No (`403`) | No (`403`) |
| Projects: View accessible projects, stats, activity & members | All | Member / Owner | Member / Owner | Assigned only (`403` others) |
| Projects: Create new project (`FR-007`) | Yes | Yes | Yes | No (`403`) |
| Projects: Edit, archive, delete, add/remove members (`FR-008`–`FR-009`) | Yes | Owner only | Owner only | No (`403`) |
| Test Suites: View suites & suite run history | All | Member | Member | Assigned only |
| Test Suites: Create, edit, delete (`FR-010`) | All | Write member | Write member | No (`403`) |
| Test Cases: View cases & export CSV (`FR-014`–`FR-016`) | All | Member | Member | Assigned only (Export OK) |
| Test Cases: Create, edit, duplicate, delete, import CSV | All | Write member | Write member | No (`403`) |
| Requirements & RTM: View matrix, trace chain, export CSV/PDF (`FR-045`–`FR-050`) | All | Member | Member | Assigned only (Export OK) |
| Requirements & RTM: Create, edit, delete, link/unlink/sync | All | Write member | Write member | No (`403`) |
| Automated Runs: View runs, results & artifacts (`FR-023`, `FR-025`) | All | Member | Member | Assigned only |
| Automated Runs: Trigger, cancel & retry-failed (`FR-018`, `FR-024`) | All | Write member | Write member | No (`403`) |
| Manual Execution: View session history & evidence (`FR-051`–`FR-054`) | All | Member | Member | Assigned only |
| Manual Execution: Start, update step/notes, pause/resume/cancel/complete, retest, upload/delete evidence, create defect | All | Write member | Write member | No (`403`) |
| API Testing Studio & Request Credentials: List, save, delete, execute, history, save-as-case | All | Write member | Write member | **Blocked (`403`, zero cred access)** |
| Web Automation Builder: Validate & execute Playwright runs | All | Write member | Write member | No (`403`) |
| Defects: View table, Kanban, detail & screenshot attachments | All | Member | Member | Assigned only |
| Defects: Create, auto-draft, edit, transition, comment, upload/delete attachments, delete (`FR-028`–`FR-032`) | All | Write member | Write member | No (`403`) |
| AI Test Generator: `GET /ai/status` (boolean only, zero key) | Yes | Yes | Yes | Yes |
| AI Test Generator: List jobs, generate drafts, accept drafts (`FR-033`–`FR-035`) | All | Write member | Write member | No (`403`) |
| Analytics: View live summary scoped to authorized projects (`FR-038`–`FR-039`) | All | Member | Member | Assigned only (`403` foreign `project_id`) |
| Reports: List & download existing PDF/CSV snapshots (`FR-040`–`FR-041`) | All | Member | Member | Assigned only |
| Reports: Generate new persisted report snapshot (`POST /reports/generate`) | All | Write member | Write member | No (`403`) |
| Activity Logs: View own audit log (`GET /activity-logs`) | All users | Own only | Own only | Own only |

---

## 9. Hardware and Software Requirements

### 9.1 Hardware Requirements
| Environment | Minimum | Recommended |
| :--- | :--- | :--- |
| **Developer Workstation (Windows 11)** | 4-core CPU, 8 GB RAM, 20 GB free SSD | 6–8 core CPU, 16 GB RAM (for Docker + Chromium), 40 GB free SSD |
| **Container / Local Runtime Host** | 2 vCPU, 4 GB RAM, 10 GB free disk | 4 vCPU, 8 GB RAM, 20 GB free disk |
| **End-User Client Machine** | Any desktop/laptop capable of running a modern Chromium/Firefox/Edge browser | 1280×720+ display resolution (responsive down to tablet/laptop viewports) |

### 9.2 Software & Environment Requirements
| Layer / Tool | Requirement | Local Status (Inspected 2026-12-22) |
| :--- | :--- | :--- |
| **Operating System** | Windows 11 (64-bit) with PowerShell 5.1+ | Ready |
| **Node.js / npm** | Node.js 22+ LTS, npm 10+ | Ready (`v22.1.0` / `10.7.0`) |
| **Python / Package Manager** | Python 3.12+, `uv` | Ready (`3.12.10` / `0.12.10`) |
| **Frontend Stack** | React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form + Zod, Lucide React, Recharts | Installed in Phase 2 |
| **Backend Stack** | FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, SQLAlchemy 2 (async), `asyncpg`, Alembic, `argon2-cffi`, `httpx`, `google-genai` | Installed in Phase 2 |
| **Testing Stack** | Pytest, `pytest-asyncio`, Vitest, React Testing Library, Playwright (Chromium, Firefox, WebKit) | Installed in Phase 2+ |
| **Database** | PostgreSQL 16 or 17 | **Pending** (Docker Desktop recommended or native installer) |
| **Version Control** | Git for Windows & GitHub | **Pending** (`git` not found) |
| **Containerization** | Docker Desktop with WSL 2 backend | **Pending** (`docker` not found) |
| **Browser (Client)** | Latest Chrome, Edge, or Firefox | Ready |

---

## 10. System Constraints

| ID | Constraint Category | Description |
| :--- | :--- | :--- |
| `CON-001` | **Schedule** | Total development duration is strictly **12 weeks** from project start (`2026-12-22`). |
| `CON-002` | **Platform** | Development and primary viva demonstration occur on **Windows 11**. Asyncio must remain compatible with `WindowsProactorEventLoopPolicy` required by Playwright subprocesses. |
| `CON-003` | **GUI Theme** | The interface must preserve the exact theme of the user's provided reference image and shall not be redesigned without explicit user approval. |
| `CON-004` | **Technology Stack** | Stack is fixed to React/TS/Vite/Tailwind, Python/FastAPI, PostgreSQL, Playwright, Pytest, Gemini API, Git/GitHub, and Docker. |
| `CON-005` | **Zero Hardcoded Data** | Completed production features shall not rely on hardcoded mock data, dummy KPIs, or fake AI outputs. |
| `CON-006` | **Secrets Policy** | API keys, passwords, and JWT secrets shall never be committed to Git, embedded in frontend code, or written to logs. |
| `CON-007` | **Safety Policy** | Destructive filesystem, Git, database, or Docker commands shall not execute without explicit user approval. |
| `CON-008` | **Cost / Licensing** | Free and open-source technologies shall be used wherever possible; optional external AI calls depend on the user's Gemini API key / free tier. |
| `CON-009` | **Documentation Governance** | All 12 required project docs (`AGENTS.md`, `README.md`, and `docs/*.md`) must be kept current after every development task. |

---

## 11. Assumptions and Dependencies

### 11.1 Assumptions
| ID | Assumption |
| :--- | :--- |
| `ASM-001` | The developer/user will install Git for Windows and Docker Desktop (or native PostgreSQL) before Phase 2 database integration. |
| `ASM-002` | The user will provide a GUI reference image before frontend theme tokens are finalized in `docs/GUI_GUIDELINES.md`. |
| `ASM-003` | The user possesses (or will create) a valid Gemini API key for live testing of `FR-033`; automated CI tests will mock the `AITestGenerator` adapter. |
| `ASM-004` | Target applications tested during the viva demo are reachable over HTTP/HTTPS (either public test targets or an explicit local demo target with `ALLOW_LOCAL_TARGETS=true`). |
| `ASM-005` | A single university student working with AI development assistance can complete 30 focused Must-Have functional requirements across 10 coding weeks (~3 core FRs/week average). |

### 11.2 External Dependencies
- **PostgreSQL** availability for persistence, migrations, and analytics aggregations.
- **Playwright browser binaries** for selected engines for automated browser execution.
- **Google Gemini API (`google-genai` SDK)** network access and free-tier rate limits for live AI test drafting.
- **GitHub** remote repository availability for version control and GitHub Actions CI.

---

## 12. Use Case Descriptions

### 12.1 Actor-to-Use-Case Overview

```mermaid
flowchart LR
    Admin["Admin"]
    Lead["QA Lead"]
    Tester["Tester"]
    Viewer["Viewer"]
    Gemini["Gemini API (External)"]
    SUT["Target Web/API App (SUT)"]

    UC01["UC-01: Register & Sign In"]
    UC02["UC-02: Manage Projects & Members"]
    UC03["UC-03: Author Suites & Test Cases"]
    UC04["UC-04: Run Automated API Test"]
    UC05["UC-05: Run Automated Web Test"]
    UC06["UC-06: Raise & Track Defect"]
    UC07["UC-07: Generate AI Test Cases"]
    UC08["UC-08: View Analytics & Export Report"]
    UC09["UC-09: Manage Users & Roles"]
    UC10["UC-10: Import/Export Test Cases JSON"]

    Admin --> UC01
    Admin --> UC02
    Admin --> UC09
    Lead --> UC01
    Lead --> UC02
    Lead --> UC03
    Lead --> UC04
    Lead --> UC05
    Lead --> UC06
    Lead --> UC07
    Lead --> UC08
    Lead --> UC10
    Tester --> UC01
    Tester --> UC03
    Tester --> UC04
    Tester --> UC05
    Tester --> UC06
    Tester --> UC07
    Tester --> UC08
    Tester --> UC10
    Viewer --> UC01
    Viewer --> UC08

    UC04 --> SUT
    UC05 --> SUT
    UC07 --> Gemini
```

### 12.2 Detailed Use Case Specifications

#### `UC-01`: Register & Sign In
- **Primary Actor:** All Users (`Admin`, `QA Lead`, `Tester`, `Viewer`)
- **Linked Requirements:** `FR-001`, `FR-002`, `FR-003`, `FR-004`, `NFR-001`, `NFR-002`
- **Preconditions:** User has access to the TestFlow web interface.
- **Trigger:** User submits the Registration or Login form.
- **Main Flow:**
  1. User enters full name (register), email, and password.
  2. Backend validates input via Pydantic and checks email uniqueness (register) or verifies Argon2 password hash (login).
  3. Backend issues short-lived JWT access token and refresh token.
  4. Frontend stores auth session safely and loads the user's dashboard.
- **Alternative / Exception Flows:**
  - Duplicate email on registration → HTTP `409 Conflict` with clear error message.
  - Invalid credentials on login → HTTP `401 Unauthorized` (generic message to avoid user enumeration).
  - Expired access token → Frontend invokes refresh flow; if refresh fails, redirects to Login.
- **Postconditions:** Authenticated session active; audit event recorded (when `FR-042` enabled).

#### `UC-02`: Manage Projects & Members
- **Primary Actor:** `Admin`, `QA Lead`
- **Linked Requirements:** `FR-007`, `FR-008`, `FR-009`, `NFR-003`
- **Preconditions:** Actor is authenticated with `Admin` or `QA Lead` role.
- **Trigger:** Actor clicks "New Project" or opens Project Settings.
- **Main Flow:**
  1. Actor enters project name, short key (e.g., `SHOP`), description, and `base_url`.
  2. Backend validates `base_url` format (HTTP/HTTPS) and uniqueness of project key.
  3. Project is persisted in PostgreSQL; creator is assigned owner/member.
  4. Actor adds registered users to the project with assigned project roles.
- **Alternative / Exception Flows:**
  - Duplicate project key → HTTP `409 Conflict`.
  - Non-authorized `Tester`/`Viewer` attempts creation/deletion → HTTP `403 Forbidden`.
  - Deleting a project requires explicit user confirmation modal in UI.
- **Postconditions:** Project and memberships stored; project appears in members' dashboards.

#### `UC-03`: Author Test Suites & Test Cases
- **Primary Actor:** `Tester`, `QA Lead`
- **Linked Requirements:** `FR-010`, `FR-011`, `FR-012`, `FR-013`, `FR-014`, `FR-015`
- **Preconditions:** Actor is a member of the target project with `Tester`+ role.
- **Trigger:** Actor creates a suite or adds/edits a test case.
- **Main Flow:**
  1. Actor creates or selects a test suite.
  2. Actor specifies test case metadata (title, type, priority, status, tags, preconditions, expected result).
  3. If `web`, actor builds ordered `test_steps`; if `api`, actor defines `request_config` and assertions.
  4. Backend validates schema, assigns unique project code (`TC-xxx`) and `source = "manual"`, and persists to PostgreSQL.
- **Alternative / Exception Flows:**
  - Missing required fields or malformed JSON assertions → HTTP `422 Unprocessable Entity` with field-level details.
- **Postconditions:** Test case is immediately searchable, filterable, and eligible for execution.

#### `UC-04`: Execute Automated API Test Run
- **Primary Actor:** `Tester`, `QA Lead` | **Secondary Actor:** Target API (`SUT`)
- **Linked Requirements:** `FR-018`, `FR-019`, `FR-021`, `FR-022`, `FR-023`, `FR-025`, `NFR-004`, `NFR-006`
- **Preconditions:** Project has at least one `api` test case; `base_url` passes `url_guard`.
- **Trigger:** Actor clicks "Run" on a test case, suite, or selection.
- **Main Flow:**
  1. Backend creates `test_runs` record (`status = queued`) and returns `202 Accepted`.
  2. Background executor validates each resolved URL with `url_guard`.
  3. `ApiTestExecutor` sends HTTP request via `httpx` with configured timeout and evaluates assertions (status, latency, JSON checks).
  4. Executor saves `test_results` and sanitized request/response artifact JSON.
  5. Run totals and final status (`completed`/`failed`) are persisted; UI updates via polling.
- **Alternative / Exception Flows:**
  - Blocked URL (e.g., `file://`, unauthorized private IP when `ALLOW_LOCAL_TARGETS=false`) → test result marked `error` with security explanation; no outbound call made.
  - Target timeout / connection refused → result marked `failed`/`error` with timeout message; remaining cases continue.
- **Postconditions:** Complete execution record and sanitized artifacts are stored and inspectable.

#### `UC-05`: Execute Automated Web Test Run
- **Primary Actor:** `Tester`, `QA Lead` | **Secondary Actor:** Target Web App (`SUT`)
- **Linked Requirements:** `FR-018`, `FR-020`, `FR-021`, `FR-022`, `FR-023`, `FR-025`, `NFR-004`
- **Preconditions:** Each selected Playwright engine is installed; project has `web` test case with ordered `test_steps`.
- **Trigger:** Actor triggers execution of a `web` test case or suite.
- **Main Flow:**
  1. Backend queues run and returns `202 Accepted`.
  2. `PlaywrightWebExecutor` launches an isolated `BrowserContext` per test case and selected browser.
  3. Executor validates navigation URLs via `url_guard` and executes ordered actions/assertions sequentially.
  4. On failure, executor captures a full-page/viewport PNG screenshot and browser console error logs as UUID-named `artifacts`.
  5. Context is closed reliably in a `finally` block; result and totals are saved.
- **Alternative / Exception Flows:**
  - Selector not found within step timeout → step fails, screenshot captured, result marked `failed`.
  - User requests cancellation (`FR-024`) → remaining steps abort cleanly; run marked `cancelled`.
- **Postconditions:** Browser context disposed (no leaked processes); evidence accessible via `GET /api/v1/artifacts/{id}`.

#### `UC-06`: Raise & Track Defect from Failed Test Result
- **Primary Actor:** `Tester`, `QA Lead`
- **Linked Requirements:** `FR-028`, `FR-029`, `FR-030`, `FR-031`, `FR-032`
- **Preconditions:** A `test_result` exists with status `failed` or `error` (or actor reports a bug manually).
- **Trigger:** Actor clicks "Create Defect" on a failed test result or "New Defect".
- **Main Flow:**
  1. System opens defect form pre-populated with error summary, reproduction steps, and linked `test_result_id`.
  2. Actor sets severity, priority, and assignee, then submits.
  3. Backend generates `BUG-xxx` code and persists defect with initial status `open`.
  4. Team progresses defect via validated state-machine transitions (`open` → `in_progress` → `resolved` → `verified` → `closed`).
  5. Members add discussion comments as needed (`FR-032`).
- **Alternative / Exception Flows:**
  - Invalid transition attempted (e.g., `open` → `closed` or `open` → `verified`) → HTTP `409 Conflict` explaining allowed transitions.
- **Postconditions:** Defect is tracked and reflected live in project analytics KPIs.

#### `UC-07`: Generate AI-Assisted Test Cases
- **Primary Actor:** `Tester`, `QA Lead` | **Secondary Actor:** Gemini API
- **Linked Requirements:** `FR-015`, `FR-033`, `FR-034`, `FR-035`, `FR-036`, `FR-037`, `NFR-002`
- **Preconditions:** Actor is authenticated (`Tester`+); `GEMINI_API_KEY` is configured on backend.
- **Trigger:** Actor pastes feature requirements/user stories or OpenAPI description and clicks "Generate Drafts".
- **Main Flow:**
  1. Backend invokes `AITestGenerator` (`GeminiTestGenerator` using `google-genai`).
  2. Gemini returns structured JSON conforming to the server's Pydantic draft schema.
  3. Backend logs job metadata in `ai_generation_jobs` and returns draft candidates to the UI.
  4. Actor reviews, optionally edits, checks desired drafts, and clicks "Accept Selected".
  5. Backend persists only selected drafts into `test_cases` with `source = "ai_generated"` and updates `accepted_count`.
- **Alternative / Exception Flows:**
  - Missing `GEMINI_API_KEY` → HTTP `503 Service Unavailable` with clear setup hint (no fake drafts).
  - Rate limit exceeded → HTTP `429 Too Many Requests`.
  - Malformed AI output failing schema validation → HTTP `502 Bad Gateway`; job marked `failed`.
- **Postconditions:** Only human-approved test cases enter the project's test repository.

#### `UC-08`: View Analytics & Export Run Report
- **Primary Actor:** All Project Members (`Admin`, `QA Lead`, `Tester`, `Viewer`)
- **Linked Requirements:** `FR-038`, `FR-039`, `FR-040`, `FR-041`, `NFR-009`
- **Preconditions:** Project exists (with or without runs).
- **Trigger:** Actor opens Dashboard/Analytics or clicks Export on a test run.
- **Main Flow:**
  1. Backend executes live SQL aggregations on PostgreSQL for KPI cards and trend/severity charts.
  2. If no runs exist, UI displays an honest empty state with a CTA to create/run tests (no fake metrics).
  3. Actor selects a completed run and exports report as JSON, CSV, or printable HTML/PDF.
- **Alternative / Exception Flows:**
  - Non-member attempts to fetch analytics/report → HTTP `403 Forbidden`.
- **Postconditions:** Report file downloads cleanly matching exact database run results.

#### `UC-09`: Manage Platform Users & Roles *(Should Have)*
- **Primary Actor:** `Admin`
- **Linked Requirements:** `FR-005`, `NFR-003`
- **Preconditions:** Actor authenticated with global `admin` role.
- **Main Flow:** Admin views paginated users list, searches by email/name, and updates role or active status.
- **Exception Flow:** Non-admin receives HTTP `403 Forbidden`; admin cannot silently deactivate the sole remaining active admin.

#### `UC-10`: Import / Export Test Cases JSON *(Should Have)*
- **Primary Actor:** `Tester`, `QA Lead`
- **Linked Requirements:** `FR-016`
- **Main Flow:** Actor downloads project test cases as JSON or uploads a validated JSON bundle to create new cases cleanly inside a database transaction.
- **Exception Flow:** Invalid schema rolls back transaction atomically and returns line/field validation errors.

---

## 13. Acceptance Criteria

| ID | Linked Req | Given / When / Then (Test-Ready Acceptance Criterion) |
| :--- | :--- | :--- |
| `AC-001` | `FR-001` | **Given** an unregistered email and strong password, **When** `POST /auth/register` is called, **Then** HTTP `201` is returned, the database stores an Argon2 hash (never plaintext), and `password_hash` is absent from the response. |
| `AC-002` | `FR-002`, `FR-003` | **Given** valid credentials, **When** the user logs in, waits or refreshes token, and logs out, **Then** access token authorizes `/auth/me`, refresh rotates a new access token, and logout clears/invalidates the session. |
| `AC-003` | `FR-004`, `NFR-003` | **Given** a `Viewer` member or non-member, **When** they attempt `POST /projects/{id}/test-cases` or access another project's data, **Then** the backend returns HTTP `403 Forbidden`. |
| `AC-004` | `FR-007`–`FR-009` | **Given** an `Admin`/`QA Lead`, **When** they create a project with unique key and valid `base_url` and add a `Tester`, **Then** the project persists in PostgreSQL and appears in the tester's project list. |
| `AC-005` | `FR-010`–`FR-014` | **Given** a `Tester`, **When** they create suites, a `web` test case with 3 ordered steps, and an `api` test case with assertions, **Then** filtering by `type=api` and searching by title returns paginated exact matches from PostgreSQL. |
| `AC-006` | `FR-018`, `FR-019`, `NFR-006` | **Given** an `api` test case asserting HTTP `200` and a JSON key, **When** a run is triggered, **Then** the API responds `202` in ≤ 500 ms and the background run records `passed` with duration and sanitized response artifact. |
| `AC-007` | `FR-020`, `FR-021` | **Given** a `web` test case against a local demo page where an assertion intentionally fails, **When** executed by Playwright, **Then** the result is `failed`, a PNG screenshot artifact is saved on disk, and the browser context is closed cleanly. |
| `AC-008` | `FR-022`, `NFR-004` | **Given** `ALLOW_LOCAL_TARGETS=false` (or a `file://` URL), **When** a run targets `http://127.0.0.1:8000` or `file:///etc/passwd`, **Then** `url_guard` blocks the request before any network call and records a clear error. |
| `AC-009` | `FR-025` | **Given** a screenshot artifact belonging to Project A, **When** a user outside Project A calls `GET /artifacts/{id}` or attempts `../` path traversal, **Then** access is denied (`403`/`404`). |
| `AC-010` | `FR-029`, `FR-030` | **Given** a failed `test_result`, **When** the user clicks "Create Defect", **Then** a `BUG-xxx` record is created linked to `test_result_id` with status `open`; transitioning directly `open → verified` returns `409 Conflict`, while `open → in_progress → resolved → verified → closed` succeeds. |
| `AC-011` | `FR-033`–`FR-035`, `FR-015` | **Given** a valid requirements prompt (or stubbed adapter in tests), **When** the user generates drafts and accepts 2 of 4, **Then** only the 2 selected cases persist with `source = "ai_generated"` and `ai_generation_jobs` records counts. |
| `AC-012` | `FR-037` | **Given** `GEMINI_API_KEY` is unset, **When** `POST /projects/{id}/ai/generate-test-cases` is called, **Then** HTTP `503` is returned with a clear configuration message and zero fake draft cases. |
| `AC-013` | `FR-038`, `NFR-009` | **Given** a newly created project with 0 runs, **When** the Dashboard loads, **Then** all KPIs show `0` / empty state from PostgreSQL (zero hardcoded sample values); after 1 passed run, pass rate updates to `100%`. |
| `AC-014` | `FR-040` | **Given** a completed test run, **When** the user exports JSON and CSV reports, **Then** downloaded files match the exact persisted `test_results` rows and metadata. |
| `AC-015` | `NFR-010`, `NFR-014` | **Given** the approved reference GUI image, **When** the frontend is built and deployed via Docker Compose, **Then** the UI matches `docs/GUI_GUIDELINES.md` and `GET /health/ready` reports PostgreSQL healthy. |

---

## 14. Requirements Traceability Matrix (RTM)

| Project Objective | Use Case | Requirement ID(s) | MoSCoW | Acceptance Criterion | Planned Phase / Week | Verification Method |
| :--- | :--- | :--- | :---: | :--- | :---: | :--- |
| Secure Multi-User Access | `UC-01` | `FR-001`–`FR-004`, `NFR-001`–`NFR-003` | **M** | `AC-001`–`AC-003` | Phase 3 / W3 | Pytest unit + integration, security check |
| Admin Governance | `UC-09` | `FR-005` | **S** | — | Phase 3 / W3 | Pytest RBAC test |
| Manage Software Projects | `UC-02` | `FR-007`–`FR-009` | **M** | `AC-004` | Phase 4 / W4 | Pytest CRUD + UI test |
| Manage Test Cases & Suites | `UC-03` | `FR-010`–`FR-015` | **M** | `AC-005` | Phase 4 / W5 | Pytest + Vitest + E2E |
| Bulk Test Portability | `UC-10` | `FR-016` | **S** | — | Phase 4 / W5 | Pytest transaction test |
| Automate API Tests | `UC-04` | `FR-018`, `FR-019`, `FR-021`–`FR-023`, `FR-025`, `NFR-004`, `NFR-006` | **M** | `AC-006`, `AC-008`, `AC-009` | Phase 5 / W6 | Pytest + `httpx` local target |
| Automate Web Tests | `UC-05` | `FR-020`, `FR-021`–`FR-023`, `FR-025`, `NFR-004` | **M** | `AC-007`–`AC-009` | Phase 6 / W7 | Playwright integration test |
| Run Control | `UC-04`, `UC-05` | `FR-024` | **S** | — | Phase 5–6 / W6–7 | Integration test |
| Detect & Track Defects | `UC-06` | `FR-028`–`FR-031` | **M** | `AC-010` | Phase 7 / W8 | Pytest state-machine tests + E2E |
| Defect Collaboration | `UC-06` | `FR-032` | **S** | — | Phase 7 / W8 | Pytest + UI test |
| AI-Assisted Test Generation | `UC-07` | `FR-033`–`FR-035`, `FR-037`, `FR-015`, `NFR-002` | **M** | `AC-011`, `AC-012` | Phase 8 / W9 | Pytest (stubbed adapter) + live manual check |
| AI Auditability | `UC-07` | `FR-036` | **S** | `AC-011` | Phase 8 / W9 | Pytest DB assertion |
| QA Reports & Analytics | `UC-08` | `FR-038`, `FR-040`, `NFR-009` | **M** | `AC-013`, `AC-014` | Phase 9 / W10 | Pytest aggregation + UI test |
| Trend Charts & HTML/PDF | `UC-08` | `FR-039`, `FR-041`, `FR-042` | **S** | — | Phase 9 / W10 | Manual + integration check |
| Quality, Theme & Docker | All | `NFR-007`, `NFR-008`, `NFR-010`, `NFR-012`, `NFR-014`, `NFR-016` | **M** | `AC-015` | Phase 10 / W11 | CI (`ruff`, `mypy`, `eslint`, `tsc`, E2E, Docker build) |
| Perf / A11y / Coverage / Ops | All | `NFR-005`, `NFR-011`, `NFR-013`, `NFR-015` | **S** | — | Phase 10 / W11 | Coverage report, Lighthouse/axe check, health check |

---

## 15. Feasibility Analysis

| Feasibility Dimension | Assessment | Justification |
| :--- | :---: | :--- |
| **Technical** | **High** | Python 3.12, `uv`, Node 22, and npm are already verified on Windows 11. FastAPI, SQLAlchemy 2, Playwright, React, and `google-genai` are mature, well-documented technologies with strong compatibility. Main setup tasks are installing Git for Windows and Docker Desktop. |
| **Economic / Financial** | **High** | **\$0 mandatory licensing cost.** Every core tool (React, Vite, Tailwind, FastAPI, PostgreSQL, Playwright, Pytest, Recharts, Docker Desktop Personal/academic use) is free and open-source/free-tier. Gemini API offers a free tier for development; unit tests use stubbed adapters so testing costs nothing. |
| **Operational** | **High** | Simple browser-based UI with clear RBAC, live loading/empty/error states, and Docker Compose startup reduces onboarding friction for evaluators and QA users. |
| **Schedule (12 Weeks)** | **Medium–High** | Core MVP (**Must Have**) sits comfortably inside Weeks 1–10 with AI assistance, reserving Weeks 11–12 for testing, Docker hardening, and viva prep. **Should/Could** items serve as safe shock absorbers if unexpected delays (e.g., Windows/WSL2 setup) arise. |
| **Legal & Ethical** | **High** | Uses permissive FOSS licenses. Security guardrails (`url_guard`), Argon2 hashing, human-in-the-loop AI review, honest error handling, and strict `.env` secret isolation reduce ethical, privacy, and misuse risks. |

---

## 16. Project Risks

| ID | Risk Description | Prob. | Impact | Rating | Mitigation Strategy | Contingency Plan |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| `RSK-001` | **Missing local tools (`git`, Docker, PostgreSQL)** delaying Phase 2 setup | High | High | **High** | Install Git for Windows and Docker Desktop (WSL 2) immediately in Week 1. | Use native PostgreSQL 16/17 installer temporarily while resolving WSL 2 / Docker issues. |
| `RSK-002` | **Delayed GUI reference image** stalling frontend layout & styling | Medium | Medium | **Medium** | Complete backend/DB scaffolding and SRS/API design in parallel while awaiting image. | Build headless API-verified frontend logic first only with explicit approval, then apply reference tokens. |
| `RSK-003` | **Windows 11 asyncio + Playwright subprocess issue** (`NotImplementedError`) | Medium | High | **High** | Keep default `WindowsProactorEventLoopPolicy` and run an early Playwright smoke test in Week 2/6–7. | Run Playwright executor inside the Linux Docker container or a dedicated subprocess worker. |
| `RSK-004` | **Gemini API free-tier quota limit or outage** during development/viva | Medium | Medium | **Medium** | Keep `GEMINI_MODEL` configurable via `.env`, handle `429`/`503` gracefully, and test via deterministic fake `AITestGenerator`. | Record a live demo video backup and explain architecture/tests honestly during viva if quota hits. |
| `RSK-005` | **Scope creep beyond 12 weeks** | High | High | **High** | Enforce strict MoSCoW gating: finish all **M** items before starting **S**/**C** items; freeze features by end of Week 10. | Defer **C** items (`FR-017`, `FR-026`, `FR-043`) and low-priority **S** items to "Future Work". |
| `RSK-006` | **Flaky Playwright tests against live external sites** during demo | Medium | Medium | **Medium** | Use explicit waits (`wait_for`) and auto-retrying locators; separate TestFlow from external site instability. | Test against a small, deterministic local target app during viva (`ALLOW_LOCAL_TARGETS=true`). |
| `RSK-007` | **SSRF or unintended local network probing** via user-supplied test URLs | Low | High | **Medium** | Enforce `url_guard.py` (scheme allowlist, host rules, timeouts, explicit local flag) on both API and Web executors. | Default `ALLOW_LOCAL_TARGETS=false` in containerized/production profiles. |
| `RSK-008` | **Accidental secret / API key leak to GitHub** | Low | High | **Medium** | Maintain `.gitignore`, `.env.example`, zero frontend secret exposure, and pre-commit `git diff` review. | Immediately revoke/rotate any exposed key and scrub history (with explicit approval). |
| `RSK-009` | **Data loss or broken database migrations** | Low | High | **Medium** | Use versioned Alembic migrations tested on a throwaway test DB; prohibit destructive commands without approval. | Restore from local migration base + optional demo seed script (`seed_demo.py`). |
| `RSK-010` | **Time pressure on final QA & viva preparation** | Medium | Medium | **Medium** | Update `PROGRESS.md`, `DECISIONS.md`, and `TEST_REPORT.md` after every task rather than cramming in Week 12. | Reserve Weeks 11–12 strictly for E2E verification, bug fixing, and demo rehearsal. |

---

## Approval Gate
- [ ] Academic Supervisor / User review of `FR-001`–`FR-044` and `NFR-001`–`NFR-017`.
- [ ] Confirmation of printable HTML/PDF vs. server-side binary `.pdf` report preference (`FR-041`).
- [ ] Receipt of reference GUI image to finalize [GUI_GUIDELINES.md](GUI_GUIDELINES.md).
- [ ] Local installation of Git for Windows and Docker Desktop (or native PostgreSQL) prior to Phase 2 coding.
