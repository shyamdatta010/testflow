# System Architecture Specification — TestFlow

| Metadata Field | Value |
| :--- | :--- |
| **Document ID** | `TF-ARCH-001` |
| **Version** | `1.0.0` (Complete Architecture Design — Pending User Approval) |
| **Date** | `2026-12-22` |
| **Version** | `1.1.0` (Implemented Modular Monolith + Requirements & RTM Module; 21 Tables) |
| **Date** | `2026-12-23` |
| **Architecture Style** | Layered **Modular Monolith** + Decoupled React SPA |
| **Aligned With** | [SRS.md](SRS.md) (`TF-SRS-001 v1.0.0`), [GUI_GUIDELINES.md](GUI_GUIDELINES.md), [API_SPECIFICATION.md](API_SPECIFICATION.md), [DECISIONS.md](DECISIONS.md) |
| **Standalone Diagrams** | All 16 Mermaid sources saved in [`../diagrams/`](../diagrams/README.md) |
| **Status** | Draft for Approval (No implementation started) |
| **Aligned With** | [SRS.md](SRS.md) (`TF-SRS-001 v1.1.0`), [GUI_GUIDELINES.md](GUI_GUIDELINES.md), [API_SPECIFICATION.md](API_SPECIFICATION.md), [DECISIONS.md](DECISIONS.md) |
| **Standalone Diagrams** | All 16 Mermaid sources saved in [`../diagrams/`](../diagrams/README.md) (updated for `0009_requirements_rtm`) |
| **Status** | Implemented (`v1.0.0` + Cycle 2 Requirements & RTM; Alembic Head `0009_requirements_rtm`) |

---

## Table of Contents
1. [Architectural Style & Rationale](#1-architectural-style--rationale)
2. [High-Level System Architecture](#2-high-level-system-architecture)
3. [Backend Architecture & Component Diagram](#3-backend-architecture--component-diagram)
4. [Low-Level Module Design](#4-low-level-module-design)
5. [Frontend Component Architecture](#5-frontend-component-architecture)
6. [Database ER Diagram & Schema Rules](#6-database-er-diagram--schema-rules)
7. [Use Case Diagram](#7-use-case-diagram)
8. [Class Diagram](#8-class-diagram)
9. [Sequence Diagrams](#9-sequence-diagrams)
10. [Activity Diagrams](#10-activity-diagrams)
11. [Deployment Diagram](#11-deployment-diagram)
12. [Data Flow Diagrams (Level 0 & Level 1)](#12-data-flow-diagrams-level-0--level-1)
13. [API Communication Flow](#13-api-communication-flow)
14. [Automated Test Execution Lifecycle](#14-automated-test-execution-lifecycle)
15. [Design Patterns, SOLID, Coupling & Cohesion](#15-design-patterns-solid-coupling--cohesion)
16. [Module Dependency Rules & Security Boundaries](#16-module-dependency-rules--security-boundaries)

---

## 1. Architectural Style & Rationale

TestFlow intentionally uses a **modular monolithic architecture** on the backend paired with a decoupled **React + TypeScript Single-Page Application (SPA)** frontend:

- **Why NOT microservices?** Microservices add service discovery, message brokers, distributed transactions, network latency, multiple CI/CD pipelines, and complex Docker debugging—none of which add value for a 12-week university Software Engineering project (`CON-001`, `RSK-005`).
- **Why modular monolith?** Every domain (`auth`, `projects`, `test_cases`, `runs`, `defects`, `ai`, `analytics`, `audit`) lives in cleanly separated modules with strict inward dependency rules. If TestFlow ever needs to scale beyond a single host, the **Test Execution Engine** or **AI Adapter** can be extracted into a standalone worker without rewriting business logic or API contracts.
- **No unnecessary infrastructure:** No Redis, Kafka, Celery, or Kubernetes in the 12-week release. Async background test execution runs via an in-process orchestrator behind a clean interface (`FR-018`, `NFR-006`).

---

## 2. High-Level System Architecture

*Source: [`diagrams/01_high_level_architecture.mmd`](../diagrams/01_high_level_architecture.mmd)*

```mermaid
flowchart LR
    User["QA Engineer / Developer / Viewer"] --> Browser["Modern Web Browser"]
    Browser -->|"HTTPS / HTTP (Vite SPA)"| FE["React + TypeScript + Tailwind SPA"]
    FE -->|"REST JSON + JWT (/api/v1)"| API["FastAPI Modular Monolith"]

    subgraph Platform["TestFlow Platform (Docker Compose / Windows 11)"]
        FE
        API
        DB[("PostgreSQL 16/17")]
        Artifacts[("Artifact Volume (UUID files)")]
        Chromium["Playwright browser engines"]
    end

    API -->|"SQLAlchemy 2 Async"| DB
    API -->|"Authorized File I/O"| Artifacts
    API -->|"Subprocess (Proactor Loop)"| Chromium
    API -->|"HTTPS JSON (API Key in .env)"| Gemini["Google Gemini API"]
    API -->|"HTTPX (URL Guard)"| SUT["Target System Under Test (API / Web)"]
    Chromium -->|"HTTPS / HTTP (URL Guard)"| SUT
```

---

## 3. Backend Architecture & Component Diagram

The FastAPI backend enforces a strict **5-layer unidirectional architecture**:
`API (Routers & Deps)` → `Services (Domain Logic)` → `Repositories (Data Access)` → `Models (ORM)` → `PostgreSQL`, with **pluggable adapters** (`executors/`, `ai/`, `reports/`) injected via Dependency Inversion.

*Source: [`diagrams/02_backend_component.mmd`](../diagrams/02_backend_component.mmd)*

```mermaid
flowchart TD
    subgraph API["API Layer (app/api/v1)"]
        Deps["deps.py (DB Session, Auth, RBAC, DI)"]
        Routers["Domain Routers (auth, projects, suites, cases, runs, defects, ai, analytics, reports)"]
    end

    subgraph Schemas["DTO Layer (app/schemas)"]
        DTO["Pydantic v2 Request / Response Schemas"]
    end

    subgraph Services["Service Layer (app/services)"]
        AuthSvc["AuthService"]
        ProjSvc["ProjectService"]
        CaseSvc["TestCaseService"]
        RunSvc["TestRunService"]
        DefectSvc["DefectService"]
        AISvc["AIGenerationService"]
        AnalyticsSvc["AnalyticsService"]
        AuditSvc["AuditService"]
    end

    subgraph Extensions["Pluggable Core Adapters"]
        Exec["executors/ (TestExecutor, ApiExecutor, PlaywrightWebExecutor, URLGuard)"]
        AI["ai/ (AITestGenerator, GeminiTestGenerator)"]
        Rep["reports/ (ReportExporterFactory: JSON, CSV, HTML)"]
    end

    subgraph Data["Persistence Layer"]
        Repos["repositories/ (SQLAlchemy 2 Async Queries)"]
        Models["models/ (ORM Entities & Constraints)"]
        DB[("PostgreSQL")]
        Store[("storage/ (UUID Artifacts)")]
    end

    subgraph Core["Shared Kernel (app/core)"]
        Cfg["config.py (Settings)"]
        Sec["security.py (Argon2 & JWT)"]
        Log["logging.py (Redacted Logs)"]
        Errors["exceptions.py (Error Envelope)"]
    end

    Routers --> Deps
    Routers --> DTO
    Routers --> Services
    Services --> Repos
    Services --> AuditSvc
    RunSvc --> Exec
    AISvc --> AI
    AnalyticsSvc --> Rep
    Exec --> Store
    Repos --> Models
    Models --> DB
    Deps --> Sec
    Services --> Cfg
    Services --> Errors
    API --> Log
```

---

## 4. Low-Level Module Design

Each module under `backend/app/` has one crisp responsibility and exposes clear Python interfaces:

| Module Path | Key Files / Symbols | Responsibility | SRS Trace |
| :--- | :--- | :--- | :--- |
| `app/core/` | `config.py`, `security.py`, `database.py`, `logging.py`, `exceptions.py` | Environment config (`pydantic-settings`), Argon2 hashing, JWT encode/decode, async SQLAlchemy engine/session maker, secret-redacted logging, domain exceptions → HTTP error envelope | `NFR-001`, `NFR-002`, `NFR-007`, `NFR-015` |
| `app/models/` | `user.py`, `project.py`, `test_suite.py`, `test_case.py`, `test_run.py`, `artifact.py`, `defect.py`, `ai_job.py`, `audit_log.py` | SQLAlchemy 2 declarative ORM tables, UUID v4 PKs, FKs, unique indexes, UTC timestamps | `NFR-008` |
| `app/schemas/` | `common.py`, `auth.py`, `project.py`, `test_case.py`, `run.py`, `defect.py`, `ai.py`, `analytics.py` | Pydantic v2 DTOs (`Create`, `Update`, `Read`), `PaginatedResponse[T]`, `ErrorEnvelope` | `NFR-003`, `NFR-007` |
| `app/repositories/` | `base.py`, `*_repo.py` | Encapsulated async SQL queries, pagination helpers, SQL aggregate metrics; zero HTTP logic | `FR-014`, `FR-031`, `FR-038` |
| `app/services/auth_service.py` | `AuthService` | Register, login, refresh token rotation, logout, role validation | `FR-001`–`FR-005` |
| `app/services/project_service.py` | `ProjectService` | Project CRUD, unique key enforcement, `base_url` validation, membership management | `FR-007`–`FR-009` |
| `app/services/test_case_service.py` | `TestCaseService` | Suite CRUD, case CRUD, atomic step replacement, JSON import/export transaction safety | `FR-010`–`FR-016` |
| `app/services/test_run_service.py` | `TestRunService` | Run queuing, async background orchestration, executor dispatch, cancellation flag map, result rollup | `FR-018`, `FR-023`, `FR-024`, `NFR-006` |
| `app/services/artifact_service.py` | `ArtifactService` | UUID file persistence, path-traversal prevention (`resolve().is_relative_to()`), authorized streaming | `FR-021`, `FR-025`, `NFR-003` |
| `app/services/defect_service.py` | `DefectService`, `DefectStateMachine` | Manual + one-click defect creation, validated status transition graph, comment handling | `FR-028`–`FR-032` |
| `app/services/ai_service.py` | `AIGenerationService` | Prompt guard, invokes `AITestGenerator`, logs `ai_generation_jobs`, saves user-accepted drafts | `FR-033`–`FR-037`, `FR-015` |
| `app/services/analytics_service.py` | `AnalyticsService` | Live KPI & trend/severity SQL queries, dispatches `ReportExporterFactory` | `FR-038`–`FR-041`, `NFR-009` |
| `app/services/audit_service.py` | `AuditService` | Append-only audit events (`audit_logs`) for sensitive actions | `FR-042` |
| `app/executors/` | `base.py`, `url_guard.py`, `api_executor.py`, `web_executor.py` | `TestExecutor` protocol, SSRF guard, `httpx` runner, `Playwright` isolated-context runner | `FR-019`–`FR-022`, `NFR-004` |
| `app/ai/` | `provider.py`, `gemini_adapter.py`, `prompts.py` | `AITestGenerator` protocol, `google-genai` SDK adapter (`client.interactions.create` + JSON schema) | `FR-033`–`FR-034`, `FR-037` |
| `app/reports/` | `base.py`, `json_exporter.py`, `csv_exporter.py`, `html_exporter.py`, `factory.py` | Exporter strategy classes + factory for run report download | `FR-040`, `FR-041` |
| `app/api/v1/` | `router.py`, `deps.py`, `endpoints/*.py` | Thin FastAPI route handlers injecting services & RBAC guards | `FR-004`, `NFR-003` |

---

## 5. Frontend Component Architecture

The frontend strictly preserves the dark monochrome developer-tool shell documented in [GUI_GUIDELINES.md](GUI_GUIDELINES.md) (`#09090B` canvas, `#18181A` sidebar/header, `#28282A` active pills, `#FFFFFF` primary CTA, `#22A04F`/`#E9A119`/`#D02C2B` accents, `#2063EF` bars).

*Source: [`diagrams/03_frontend_component.mmd`](../diagrams/03_frontend_component.mmd)*

```mermaid
flowchart TD
    Main["main.tsx"] --> App["App.tsx"]

    subgraph Providers["App Shell & Providers (src/app)"]
        Router["React Router"]
        QC["TanStack QueryClientProvider"]
        AuthP["AuthProvider (Session & Role)"]
        ErrB["Global ErrorBoundary"]
    end

    App --> ErrB --> QC --> AuthP --> Router

    subgraph Layout["Shared Layout Shell (src/components/layout)"]
        Shell["AppShell"]
        Sidebar["Sidebar (Brand, New AI Session, Nav, Recent Projects/AI, User)"]
        Topbar["Topbar (Breadcrumb, View Tabs, + New Run CTA)"]
        UI["UI Primitives (KpiCard, StatusBadge, DataTable, Modal, EmptyState, Skeleton)"]
    end

    Router -->|"Protected Routes"| Shell
    Shell --> Sidebar
    Shell --> Topbar

    subgraph Features["Feature Slices (src/features)"]
        FAuth["auth/ (Login, Register)"]
        FDash["dashboard/ (KPIs, Runs Chart, Recent Table)"]
        FProj["projects/ (Projects List, Members, Base URL)"]
        FCases["test-cases/ (Suites, Case Table, Step Builder, API Editor)"]
        FRuns["test-runs/ (Trigger Modal, Run History, Result Detail, Artifact Viewer)"]
        FDef["defects/ (Defect Table, State Machine Actions, Comments)"]
        FAI["ai-generator/ (Prompt Form, Draft Review, Selective Accept)"]
        FRep["analytics/ (Recharts Trends, Severity Charts, JSON/CSV/HTML Export)"]
        FSet["settings/ (Profile, Allowlist, Readiness)"]
    end

    Router -->|"Public Routes"| FAuth
    Shell --> FDash
    Shell --> FProj
    Shell --> FCases
    Shell --> FRuns
    Shell --> FDef
    Shell --> FAI
    Shell --> FRep
    Shell --> FSet

    subgraph Lib["Shared Client & Types"]
        Client["lib/apiClient.ts (Typed Fetch, Bearer JWT, Refresh Retry)"]
        Valid["lib/validators.ts (Zod Form Schemas)"]
        Types["types/api.ts (OpenAPI-Aligned Interfaces)"]
    end

    Features --> UI
    Features --> Client
    Features --> Valid
    Client --> Types
    Client -->|"REST JSON (/api/v1)"| Backend["FastAPI Backend"]
```

**State Management Rules:**
- **Server state** (projects, test cases, runs, defects, analytics): managed exclusively by **TanStack Query** (caching, loading/error states, polling running test runs, cache invalidation on mutations).
- **Auth session state**: lightweight **AuthProvider** React context holding in-memory access token + user profile; never exposes secrets.
- **Form state**: **React Hook Form + Zod** mirroring backend Pydantic validation.
- **UI-local state** (sidebar collapsed, active modals, table search/sort): component state / URL query params.

---

## 6. Database ER Diagram & Schema Rules

All 13 tables use UUID v4 primary keys, explicit foreign keys, unique constraints (`users.email`, `projects.key`, `(project_id, test_cases.code)`, `(project_id, defects.code)`), JSONB where structured flexibility is needed (`tags`, `request_config`, `actual_output`, `metadata`), and timezone-aware UTC `TIMESTAMPTZ`.

*Source: [`diagrams/04_database_er.mmd`](../diagrams/04_database_er.mmd)*

```mermaid
erDiagram
    USERS ||--o{ PROJECT_MEMBERS : "joins"
    PROJECTS ||--o{ PROJECT_MEMBERS : "contains"
    USERS ||--o{ PROJECTS : "creates"
    PROJECTS ||--o{ TEST_SUITES : "organizes"
    PROJECTS ||--o{ TEST_CASES : "owns"
    TEST_SUITES |o--o{ TEST_CASES : "groups"
    TEST_CASES ||--o{ TEST_STEPS : "defines"
    PROJECTS ||--o{ TEST_RUNS : "executes"
    TEST_SUITES |o--o{ TEST_RUNS : "scopes"
    USERS ||--o{ TEST_RUNS : "triggers"
    TEST_RUNS ||--o{ TEST_RESULTS : "records"
    TEST_CASES ||--o{ TEST_RESULTS : "evaluated_in"
    TEST_RESULTS ||--o{ ARTIFACTS : "produces"
    PROJECTS ||--o{ DEFECTS : "tracks"
    TEST_RESULTS |o--o{ DEFECTS : "raises"
    USERS ||--o{ DEFECTS : "reports"
    USERS |o--o{ DEFECTS : "assigned"
    DEFECTS ||--o{ DEFECT_COMMENTS : "has"
    USERS ||--o{ DEFECT_COMMENTS : "authors"
    PROJECTS ||--o{ AI_GENERATION_JOBS : "logs"
    USERS ||--o{ AI_GENERATION_JOBS : "initiates"
    USERS |o--o{ AUDIT_LOGS : "performs"
```

*(Full column-level ER diagram with every attribute and PK/FK marker is stored in [`diagrams/04_database_er.mmd`](../diagrams/04_database_er.mmd).)*

**Key Indexing Strategy:**
- `test_cases (project_id, suite_id, type, status, priority)` — supports fast filtered listings (`FR-014`).
- `test_runs (project_id, status, started_at DESC)` — powers live run history and `Runs per day` bar chart.
- `test_results (test_run_id, status)` — accelerates run rollup & result breakdowns.
- `defects (project_id, status, severity, assigned_to)` — accelerates defect triage queries.
- `audit_logs (entity_type, entity_id, created_at DESC)` — accelerates entity audit lookups.

---

## 7. Use Case Diagram

*Source: [`diagrams/05_use_case.mmd`](../diagrams/05_use_case.mmd)*

```mermaid
flowchart LR
    Admin["Admin"]
    Lead["QA Lead"]
    Tester["Tester"]
    Viewer["Viewer"]
    Gemini["Gemini API"]
    SUT["Target App (SUT)"]

    subgraph TestFlow["TestFlow Platform Scope"]
        UC01(["UC-01: Register & Sign In"])
        UC02(["UC-02: Manage Projects & Members"])
        UC03(["UC-03: Author Suites & Test Cases"])
        UC04(["UC-04: Run Automated API Test"])
        UC05(["UC-05: Run Automated Web Test"])
        UC06(["UC-06: Raise & Track Defect"])
        UC07(["UC-07: Generate AI Test Cases"])
        UC08(["UC-08: View Analytics & Export Report"])
        UC09(["UC-09: Manage Platform Users & Roles"])
        UC10(["UC-10: Import / Export Test Cases JSON"])
    end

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

---

## 8. Class Diagram

*Source: [`diagrams/06_class_diagram.mmd`](../diagrams/06_class_diagram.mmd)*

```mermaid
classDiagram
    class TestExecutor {
        <<interface>>
        +supports(case_type: str) bool
        +execute(test_case: TestCase, base_url: str, guard: URLGuard) ExecutionOutcome
    }

    class ApiTestExecutor {
        -timeout_seconds: float
        +supports(case_type: str) bool
        +execute(test_case: TestCase, base_url: str, guard: URLGuard) ExecutionOutcome
        -evaluate_assertions(response, rules) list
    }

    class PlaywrightWebExecutor {
        -headless: bool
        -step_timeout_ms: int
        -storage_dir: Path
        +supports(case_type: str) bool
        +execute(test_case: TestCase, base_url: str, guard: URLGuard) ExecutionOutcome
        -run_step(page, step, guard) void
        -capture_screenshot(page, result_id) ArtifactData
    }

    class URLGuard {
        -allow_local_targets: bool
        -allowed_hosts: set
        +validate(url: str) str
        -is_private_or_loopback(host: str) bool
    }

    class TestRunService {
        -run_repo: TestRunRepository
        -case_repo: TestCaseRepository
        -executors: list~TestExecutor~
        -url_guard: URLGuard
        +queue_run(project_id, payload, user) TestRun
        +execute_run_background(run_id) void
        +cancel_run(run_id, user) TestRun
    }

    class AITestGenerator {
        <<interface>>
        +generate_drafts(prompt: str, context: str) list~DraftTestCase~
    }

    class GeminiTestGenerator {
        -api_key: str
        -model_name: str
        +generate_drafts(prompt: str, context: str) list~DraftTestCase~
    }

    class AIGenerationService {
        -generator: AITestGenerator
        -job_repo: AIJobRepository
        -case_repo: TestCaseRepository
        +generate(project_id, request, user) AIJobDraftResponse
        +accept_drafts(job_id, selected_drafts, user) list~TestCase~
    }

    class DefectStateMachine {
        -allowed_transitions: dict
        +validate_transition(current: str, target: str) void
    }

    class DefectService {
        -defect_repo: DefectRepository
        -state_machine: DefectStateMachine
        +create_from_result(result_id, payload, user) Defect
        +transition_status(defect_id, target, user) Defect
    }

    class ReportExporter {
        <<interface>>
        +content_type() str
        +export(run_data: dict) bytes
    }

    class ReportExporterFactory {
        +create(fmt: str) ReportExporter
    }

    TestExecutor <|.. ApiTestExecutor
    TestExecutor <|.. PlaywrightWebExecutor
    TestRunService o-- TestExecutor
    TestRunService --> URLGuard
    ApiTestExecutor ..> URLGuard
    PlaywrightWebExecutor ..> URLGuard
    AITestGenerator <|.. GeminiTestGenerator
    AIGenerationService o-- AITestGenerator
    DefectService --> DefectStateMachine
    ReportExporterFactory ..> ReportExporter
```

---

## 9. Sequence Diagrams

### 9.1 Authentication, JWT Refresh & RBAC
*Source: [`diagrams/07_seq_auth_flow.mmd`](../diagrams/07_seq_auth_flow.mmd)*

```mermaid
sequenceDiagram
    actor User
    participant FE as React SPA
    participant API as FastAPI /api/v1/auth
    participant Sec as Security (Argon2 & JWT)
    participant DB as PostgreSQL

    User->>FE: Submit email & password
    FE->>API: POST /auth/login
    API->>DB: Lookup user by email
    DB-->>API: User record (password_hash, role)
    API->>Sec: verify_password(plain, hash)
    alt Invalid credentials
        Sec-->>API: False
        API-->>FE: 401 Unauthorized (generic error)
    else Valid credentials
        Sec-->>API: True
        API->>Sec: create_access_token & create_refresh_token
        API-->>FE: 200 OK (access_token + HttpOnly refresh cookie)
        FE->>API: GET /auth/me (Bearer access_token)
        API-->>FE: 200 OK (user profile & role)
    end
    Note over FE,API: When access token expires
    FE->>API: Protected request -> 401 Token Expired
    FE->>API: POST /auth/refresh (refresh cookie)
    API-->>FE: 200 OK (new access_token)
    FE->>API: Retry original protected request -> 200 OK
```

### 9.2 Automated API & Web Test Execution
*Source: [`diagrams/08_seq_test_execution.mmd`](../diagrams/08_seq_test_execution.mmd)*

```mermaid
sequenceDiagram
    actor Tester
    participant FE as React SPA
    participant API as FastAPI Runs Router
    participant Svc as TestRunService
    participant Guard as URLGuard
    participant Exec as ApiExecutor / PlaywrightExecutor
    participant Store as Artifact Storage
    participant DB as PostgreSQL
    participant SUT as Target App (SUT)

    Tester->>FE: Click "+ New Run" & select cases
    FE->>API: POST /api/v1/projects/{id}/runs
    API->>Svc: queue_run(project_id, payload, user)
    Svc->>DB: INSERT test_runs (status=queued)
    API-->>FE: 202 Accepted (run_id)
    par Async Background Task
        Svc->>DB: UPDATE test_runs status=running
        loop Each test case in run
            Svc->>Guard: validate(target_url)
            alt URL blocked
                Guard-->>Svc: SecurityError
                Svc->>DB: INSERT test_result (status=error)
            else URL allowed
                Svc->>Exec: execute(test_case, base_url, guard)
                Exec->>SUT: HTTP request or Playwright actions
                SUT-->>Exec: Response / DOM state / Console logs
                opt Failure screenshot or API log
                    Exec->>Store: Save UUID-named file
                end
                Exec-->>Svc: ExecutionOutcome
                Svc->>DB: INSERT test_results & artifacts
            end
        end
        Svc->>DB: UPDATE test_runs totals & final status
    and UI Polling
        loop Until terminal status
            FE->>API: GET /api/v1/runs/{run_id}
            API-->>FE: Current status & counters
        end
    end
```

### 9.3 AI Test Case Generation (Gemini API)
*Source: [`diagrams/09_seq_ai_generation.mmd`](../diagrams/09_seq_ai_generation.mmd)*

```mermaid
sequenceDiagram
    actor Tester
    participant FE as React SPA (New AI Session)
    participant API as FastAPI AI Router
    participant Svc as AIGenerationService
    participant Adapter as GeminiTestGenerator
    participant Gemini as Google Gemini API
    participant DB as PostgreSQL

    Tester->>FE: Enter requirements / OpenAPI snippet
    FE->>API: POST /api/v1/projects/{id}/ai/generate-test-cases
    API->>Svc: generate(project_id, prompt, user)
    alt GEMINI_API_KEY missing
        Svc-->>API: MissingConfigError
        API-->>FE: 503 Service Unavailable (no fake drafts)
    else Key configured
        Svc->>Adapter: generate_drafts(prompt, context)
        Adapter->>Gemini: interactions.create(model, JSON schema)
        Gemini-->>Adapter: Structured JSON payload
        Adapter->>Adapter: Pydantic schema validation
        Adapter-->>Svc: list[DraftTestCase]
        Svc->>DB: INSERT ai_generation_jobs (completed)
        API-->>FE: 200 OK (job_id, drafts)
        Tester->>FE: Review, edit & select drafts
        FE->>API: POST /api/v1/ai/jobs/{job_id}/accept
        API->>Svc: accept_drafts(job_id, selected, user)
        Svc->>DB: INSERT test_cases (source="ai_generated")
        API-->>FE: 201 Created (persisted test cases)
    end
```

---

## 10. Activity Diagrams

### 10.1 Automated Test Run Workflow
*Source: [`diagrams/10_activity_test_run.mmd`](../diagrams/10_activity_test_run.mmd)*

```mermaid
flowchart TD
    Start(["Start: Trigger Test Run"]) --> CreateRun["Persist test_runs record (status = queued)"]
    CreateRun --> Return202["Return HTTP 202 Accepted to Frontend"]
    Return202 --> MarkRunning["Update status = running & set started_at"]
    MarkRunning --> NextCase{"More test cases in queue?"}
    NextCase -->|"No"| Finalize["Compute totals, duration & final status"]
    Finalize --> End(["End: Persist Completed / Failed / Cancelled"])
    NextCase -->|"Yes"| CheckCancel{"Cancellation requested?"}
    CheckCancel -->|"Yes"| MarkCancelled["Set status = cancelled"] --> End
    CheckCancel -->|"No"| Guard{"URLGuard validates target URL?"}
    Guard -->|"Blocked"| SaveErr["Record result (status = error) with reason"] --> NextCase
    Guard -->|"Allowed"| TypeSwitch{"Test case type?"}
    TypeSwitch -->|"api"| RunApi["ApiTestExecutor: HTTPX request & assertions"]
    TypeSwitch -->|"web"| RunWeb["PlaywrightWebExecutor: Isolated browser steps"]
    RunApi --> SaveApiLog["Save sanitized API log artifact"] --> SaveApiRes["Record API result"] --> NextCase
    RunWeb --> PassedCheck{"All assertions passed?"}
    PassedCheck -->|"Yes"| SavePass["Record result (status = passed)"] --> NextCase
    PassedCheck -->|"No"| Capture["Capture PNG screenshot & console errors"] --> SaveFail["Record failed result + artifacts"] --> OfferDefect["UI offers one-click 'Create Defect'"] --> NextCase
```

### 10.2 Defect Lifecycle State Machine
*Source: [`diagrams/11_activity_defect_lifecycle.mmd`](../diagrams/11_activity_defect_lifecycle.mmd)*

```mermaid
stateDiagram-v2
    [*] --> open : Defect created (manual or from failed test_result)
    open --> in_progress : Assign & start investigation
    in_progress --> resolved : Fix implemented
    resolved --> verified : Re-test passed
    resolved --> reopened : Re-test failed
    verified --> closed : Sign off & close
    verified --> reopened : Regression detected
    closed --> reopened : Issue recurs
    reopened --> in_progress : Re-assign & resume work
    closed --> [*]
```

---

## 11. Deployment Diagram

Single-host Docker Compose topology runs cleanly on **Windows 11 + Docker Desktop (WSL 2)** without cloud spend or Kubernetes overhead.

*Source: [`diagrams/12_deployment.mmd`](../diagrams/12_deployment.mmd)*

```mermaid
flowchart TB
    subgraph ClientTier["Client Tier"]
        Browser["User Browser (Chrome / Edge / Firefox)"]
    end

    subgraph Host["Host Machine (Windows 11 + Docker Desktop / WSL 2)"]
        subgraph Compose["Docker Compose Network (testflow_net)"]
            FE["frontend container (Nginx / Vite build :5173)"]
            BE["backend container (FastAPI + Uvicorn + Playwright :8000)"]
            DB[("db container (PostgreSQL 16/17 :5432)")]
            VolDB[("Volume: pgdata")]
            VolArt[("Volume: artifact_storage")]
        end
        Env[(".env File (Backend Secrets Only)")]
    end

    subgraph External["External Services"]
        Gemini["Google Gemini API (HTTPS)"]
        GitHub["GitHub & Actions CI"]
        SUT["Target Web / API App (SUT)"]
    end

    Browser -->|"HTTP :5173"| FE
    Browser -->|"REST JSON /api/v1 :8000"| BE
    BE -->|"asyncpg :5432"| DB
    DB --- VolDB
    BE --- VolArt
    Env -.->|"Injected at runtime"| BE
    BE -->|"HTTPS (google-genai)"| Gemini
    BE -->|"HTTP / HTTPS (URLGuard)"| SUT
    GitHub -.->|"Source & CI checks"| Host
```

**Windows 11 Local Dev Note:** When running backend outside Docker on Windows 11, Python 3.12's default `WindowsProactorEventLoopPolicy` must remain intact so Playwright can spawn Playwright subprocesses cleanly.

---

## 12. Data Flow Diagrams (Level 0 & Level 1)

### 12.1 DFD Level 0 — Context Diagram
*Source: [`diagrams/13_dfd_level_0.mmd`](../diagrams/13_dfd_level_0.mmd)*

```mermaid
flowchart LR
    User["User (Admin / QA Lead / Tester / Viewer)"]
    Gemini["Google Gemini API"]
    SUT["Target System Under Test (Web / API)"]
    TF(("0.0 TestFlow Platform"))

    User -->|"Credentials, projects, test cases, run triggers, defects, AI prompts"| TF
    TF -->|"Dashboards, live status, screenshots/logs, defects, draft cases, reports"| User
    TF -->|"Sanitized prompt + JSON schema"| Gemini
    Gemini -->|"Structured draft test cases"| TF
    TF -->|"HTTP requests / browser actions"| SUT
    SUT -->|"HTTP responses, DOM state, console logs"| TF
```

### 12.2 DFD Level 1 — System Decomposition
*Source: [`diagrams/14_dfd_level_1.mmd`](../diagrams/14_dfd_level_1.mmd)*

```mermaid
flowchart TB
    User["User (RBAC Role)"]
    Gemini["Gemini API"]
    SUT["Target App (SUT)"]

    P1(("1.0 Auth & RBAC"))
    P2(("2.0 Project & Case Management"))
    P3(("3.0 Automated Test Execution"))
    P4(("4.0 Defect Tracking"))
    P5(("5.0 AI Test Generation"))
    P6(("6.0 Analytics & Reporting"))
    P7(("7.0 Audit Logging"))

    D1[("D1: Users & Memberships")]
    D2[("D2: Projects, Suites & Cases")]
    D3[("D3: Runs, Results & Artifact Meta")]
    D4[("D4: Defects & Comments")]
    D5[("D5: Artifact Files & AI/Audit Logs")]

    User -->|"Credentials"| P1
    P1 <-->|"Hash & role lookup"| D1
    P1 -->|"JWT session"| User

    User -->|"Project/Case CRUD & JSON"| P2
    P2 <-->|"Entities"| D2
    P2 -->|"Audit event"| P7

    User -->|"Run trigger / cancel"| P3
    D2 -->|"Test steps / API config"| P3
    P3 -->|"HTTP / Playwright actions"| SUT
    SUT -->|"Responses / DOM / Console"| P3
    P3 -->|"Runs & results"| D3
    P3 -->|"Screenshots / logs"| D5
    P3 -->|"Audit event"| P7

    User -->|"Defect CRUD & transitions"| P4
    D3 -->|"Failed result evidence"| P4
    P4 <-->|"Defects & comments"| D4
    P4 -->|"Audit event"| P7

    User -->|"Feature prompt / acceptance"| P5
    P5 -->|"Prompt + schema"| Gemini
    Gemini -->|"Structured drafts"| P5
    P5 -->|"Accepted cases (ai_generated)"| D2
    P5 -->|"Job metadata"| D5

    D2 --> P6
    D3 --> P6
    D4 --> P6
    P6 -->|"Live KPIs, charts, JSON/CSV/HTML"| User
    P7 -->|"Append-only records"| D5
```

---

## 13. API Communication Flow

*Source: [`diagrams/15_api_communication_flow.mmd`](../diagrams/15_api_communication_flow.mmd)*

```mermaid
sequenceDiagram
    participant Comp as React Feature Component
    participant TQ as TanStack Query Hook
    participant Client as apiClient.ts
    participant MW as FastAPI Middleware (CORS / Logging)
    participant Deps as FastAPI Deps (JWT + RBAC + DTO)
    participant Svc as Domain Service
    participant Repo as Repository
    participant DB as PostgreSQL

    Comp->>TQ: Invoke query or mutation
    TQ->>Client: apiFetch("/projects/...", options)
    Client->>MW: HTTP Request + Bearer JWT + JSON body
    MW->>Deps: Route matched; validate origin & headers
    Deps->>Deps: Verify JWT, RBAC & Pydantic DTO
    alt Validation or Auth fails
        Deps-->>Client: 401 / 403 / 422 JSON Error Envelope
        Client-->>TQ: Typed ApiError
        TQ-->>Comp: Error banner / field messages
    else Valid request
        Deps->>Svc: Call service method (injected deps)
        Svc->>Repo: Query / persist data
        Repo->>DB: Parameterized SQLAlchemy query
        DB-->>Repo: Rows / committed record
        Repo-->>Svc: ORM entity
        Svc-->>Deps: Pydantic Read DTO
        Deps-->>Client: 200 / 201 / 202 JSON Response
        Client-->>TQ: Typed data payload
        TQ-->>Comp: Re-render UI & invalidate cache
    end
```

---

## 14. Automated Test Execution Lifecycle

*Source: [`diagrams/16_execution_lifecycle.mmd`](../diagrams/16_execution_lifecycle.mmd)*

```mermaid
stateDiagram-v2
    [*] --> queued : POST /projects/{id}/runs (202 Accepted)
    queued --> running : Background worker picks up run
    queued --> cancelled : Cancel requested before start
    running --> completed : All cases finished (all passed or skipped)
    running --> failed : All cases finished with >=1 failed/error
    running --> cancelled : Cancel requested mid-run
    completed --> [*]
    failed --> [*]
    cancelled --> [*]

    state running {
        [*] --> pending_case
        pending_case --> validating_url : Resolve target URL
        validating_url --> executing : URLGuard approved
        validating_url --> case_error : URLGuard blocked
        executing --> capturing_evidence : Response / Failure / Console logs
        capturing_evidence --> case_passed : Assertions passed
        capturing_evidence --> case_failed : Assertion failed
        capturing_evidence --> case_error : Timeout / crash
        case_passed --> [*]
        case_failed --> [*]
        case_error --> [*]
    }
```

---

## 15. Design Patterns, SOLID, Coupling & Cohesion

### 15.1 Design Patterns Used
| Pattern | Location | Purpose / Viva Explanation |
| :--- | :--- | :--- |
| **Layered / Repository Pattern** | `api/` → `services/` → `repositories/` → `models/` | Isolates SQLAlchemy queries from business logic and HTTP routing. |
| **Strategy Pattern** | `TestExecutor` → `ApiTestExecutor`, `PlaywrightWebExecutor` | Swaps execution behavior cleanly by `test_case.type` without `if/elif` bloat in `TestRunService`. |
| **Adapter + Provider Pattern** | `AITestGenerator` → `GeminiTestGenerator` | Isolates `google-genai` SDK specifics so tests inject a deterministic stub and the AI vendor remains replaceable. |
| **Factory Pattern** | `ReportExporterFactory` | Instantiates `JsonReportExporter`, `CsvReportExporter`, or `HtmlReportExporter` based on `?format=`. |
| **State Machine Pattern** | `DefectStateMachine` | Encodes legal defect status transitions declaratively and rejects illegal jumps. |
| **Dependency Injection** | FastAPI `Depends()` in `app/api/deps.py` | Wires DB sessions, authenticated user, RBAC guards, services, and adapters cleanly per request. |
| **DTO Pattern** | Pydantic `Create` / `Update` / `Read` schemas | Prevents mass-assignment bugs and stops internal fields (`password_hash`) from leaking. |

### 15.2 SOLID Principles Mapping
- **Single Responsibility (SRP):** Endpoints handle HTTP, services handle domain rules, repositories handle SQL, `URLGuard` handles SSRF checks, `ArtifactService` handles safe file I/O.
- **Open/Closed (OCP):** New test executors (e.g., future load test runner) or report exporters (e.g., server `.pdf`) register new classes implementing existing protocols without modifying orchestrators.
- **Liskov Substitution (LSP):** Every `TestExecutor` obeys the same `execute() -> ExecutionOutcome` contract; any `AITestGenerator` stub substitutes seamlessly for `GeminiTestGenerator` in tests.
- **Interface Segregation (ISP):** Focused, minimal interfaces (`TestExecutor` has 2 methods, `AITestGenerator` has 1 method, `ReportExporter` has 2 methods).
- **Dependency Inversion (DIP):** `TestRunService`, `AIGenerationService`, and `AnalyticsService` depend on abstract protocols/repositories rather than concrete third-party SDKs.

### 15.3 Coupling & Cohesion Analysis
- **High Cohesion:** Every package groups closely related responsibilities (`defects` logic + state machine together; `executors` + `url_guard` together; frontend feature slices co-locate components, hooks, and schemas).
- **Low Coupling:**
  - Routers **never** import SQLAlchemy ORM models directly for query building.
  - Repositories **never** import FastAPI `Request`/`HTTPException`.
  - Feature slices in `frontend/src/features/` avoid cross-importing internal components from sibling features; shared primitives live in `src/components/` and `src/lib/`.
  - Third-party SDKs (`google-genai`, `playwright`, `httpx`) are quarantined behind thin adapter modules so SDK upgrades stay localized to 1–2 files.

---

## 16. Module Dependency Rules & Security Boundaries

### 16.1 Allowed Dependency Matrix (Backend)
| From \ To | `api/` | `schemas/` | `services/` | `repositories/` | `models/` | `executors/` / `ai/` / `reports/` | `core/` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`api/`** | — | Yes | Yes | No | No | No (DI wiring only) | Yes |
| **`schemas/`** | No | — | No | No | No | No | No |
| **`services/`** | No | Yes | Peer svc only if needed | Yes | Type hints | Yes (via interface) | Yes |
| **`repositories/`** | No | No | No | — | Yes | No | Yes |
| **`models/`** | No | No | No | No | — | No | Base only |
| **`executors/` / `ai/` / `reports/`** | No | Yes | No | No | No | Internal only | Yes |
| **`core/`** | No | No | No | No | No | No | — |

### 16.2 Security Boundaries (Trust Zones)
1. **Boundary B1 — Browser ↔ FastAPI API (Untrusted Internet/Client):**
   - Strictly validated by CORS (`CORS_ORIGINS`), short-lived Bearer JWT + HttpOnly/SameSite refresh cookie, server-side RBAC/project-membership checks, and Pydantic v2 strict input validation.
   - Zero secrets (`GEMINI_API_KEY`, DB password, `SECRET_KEY`) ever cross B1 to the browser.
2. **Boundary B2 — FastAPI Service ↔ PostgreSQL & Artifact Volume (Internal Trusted Data Zone):**
   - Parameterized SQLAlchemy queries prevent SQL injection.
   - Artifact files use UUID v4 names under `backend/storage/`; reads pass `Path.resolve().is_relative_to(STORAGE_ROOT)` and project-membership authorization before streaming.
3. **Boundary B3 — Test Execution Engine ↔ Target SUT (Untrusted External Network):**
   - Every outbound HTTP request and Playwright navigation passes `URLGuard` (allows only `http`/`https`, enforces host/timeout limits, blocks private/loopback IPs unless `ALLOW_LOCAL_TARGETS=true`).
   - Each Playwright test runs in a fresh, isolated `BrowserContext` (cookies, storage, and auth isolated between tests) and disposes cleanly in `finally`.
4. **Boundary B4 — AI Service ↔ Google Gemini API (External Third-Party API):**
   - API key injected from backend `.env` only; prompts exclude credentials/tokens; returned JSON is treated as untrusted input until validated against Pydantic schemas and reviewed by a human user (`FR-034`, `FR-035`).

---

## Approval Gate
- [x] Modular monolith architecture (`TF-ARCH-001 v1.0.0`) approved and core implementation underway through Phase 6.

---

## 17. Execution Engine Architecture & Known Limitations *(Phase 5–6 Implemented)*

- **Components (`backend/app/executors/`):** `base.py` (`TestExecutor` Strategy interface + allowlists), `url_guard.py` (SSRF protection), `api_executor.py` (`httpx` async declarative runner + redacted logs), `web_executor.py` (Playwright isolated `BrowserContext` + PNG failure screenshots + console capture), `runner.py` (async background orchestrator, cooperative cancellation, resource caps).
- **No Arbitrary Code Execution:** Only predefined, allowlisted actions (`ALLOWED_WEB_ACTIONS`, `ALLOWED_HTTP_METHODS`) execute; any unknown action (e.g., `exec_shell`) is rejected immediately as `status = error`.
- **Resource Limits:** Max `50` attempts after browser expansion, `2 MiB` max artifact size, `step_timeout_seconds` ≤ `30 s`, `run_timeout_seconds` ≤ `120 s`, isolated `BrowserContext` closed in `finally`.
- **Controlled Demo Target (`backend/demo_target/app.py`):** Dedicated FastAPI sample app (`/health`, `/login`, `/api/items`, `/api/fail`, `/api/slow`) owned by TestFlow for deterministic testing and viva demos.
- **Known Limitations:**
  1. In-process `asyncio.create_task` + in-memory cancellation map do not survive a server restart mid-run.
  2. Single-host sequential execution per run protects RAM on student laptops (no horizontal scaling yet).
  3. Cooperative cancellation aborts at step/case boundaries rather than killing blocked C-level syscalls immediately.
  4. On Windows 11, Python 3.12 must keep its default `ProactorEventLoop` for Playwright subprocesses.

## 18. Cross-browser execution

The web builder and suite runner share a browser profile schema. Each profile specifies a unique engine, headless mode and CSS viewport in pixels. Chromium defaults to 1280 x 720. A mobile preset sets 390 x 844. This tests responsive layouts without changing touch, user agent or device scale.

1. After project write authorization, the browser service expands each web case across the selected profiles. Manual and API cases stay single. Before creating a run it checks the expanded limit and the selected Playwright executable paths. A missing installation rejects the entire request.
2. The in-process runner executes sequentially within a shared timeout budget. A fresh engine and context handle each attempt using the same 13 actions, guarded requests, origin validation, blocked service workers, disabled downloads and cancellation checks. A launch error stays on that engine.
3. Each attempt owns a TestResult with its own duration, status, step timeline and artifact IDs. The existing JSON actual_output stores browser, profile and observed viewport when available. Retry reads failed profiles individually. No schema migration is needed. PNGs above 2 MiB are recaptured as a bounded clip to avoid corrupting evidence.
4. Per-case comparisons group by case ID within a run. Analytics projects the browser field from filtered result rows. Reports compute the browser summary from the same snapshot as the detail rows. Historical rows without engine metadata remain unclassified.

---

## 19. Cycle 2 Final Release Alignment (`0009`–`0013`, SSE, Scheduler, Security v2 & 6-Job CI)

The modular monolith architecture (`TF-ARCH-001`) remained intact through Cycle 2 and now comprises **26 SQLAlchemy 2 ORM tables** (`0001_initial_schema` → `0013_run_reliability`), **94 OpenAPI paths (120 HTTP operations)**, **18 lazy-loaded React pages**, and **17 standalone Mermaid diagrams** in [diagrams/](../diagrams/README.md).

- **Requirements & RTM (`0009_requirements_rtm`):** `requirements` + `requirement_test_cases` join table with bidirectional `Requirement ↔ Test Case ↔ Run ↔ Result ↔ Defect` traceability and live design/execution/verification formulas (`rtm_exporter.py`).
- **Manual Execution & Mixed Suites (`0010_manual_execution`):** `manual_execution_sessions`, `manual_step_results`, and `manual_evidence_attachments` with deterministic outcome precedence, pause/resume/retest, and `pending_manual` run state.
- **4-Role RBAC (`0011_viewer_role`):** Read-only `viewer` enforced in FastAPI dependencies and frontend UI (`QA-BUG-006` closed).
- **Scheduled Execution (`0012_scheduled_runs`, `FR-026`):** `test_schedules` + `schedule_execution_logs` driven by a single-worker `asyncio` scheduler (`once`, `daily`, `weekly`, `interval`, 5-field `cron`, timezone resolution, overlap prevention, missed-run recovery).
- **Real-Time SSE Monitoring (`FR-043`):** `RunEventBroker` bounded ring buffer (`256`), secret scrubbing, `: heartbeat`, `Last-Event-ID` catch-up, unbuffered Nginx proxy (`diagrams/17_sse_monitoring_sequence.mmd`), and polling fallback (`LiveRunMonitor.tsx`).
- **Reliability & Restart Recovery (`0013_run_reliability`, `ADR-013`):** Explicit `interrupted` state, startup `recover_interrupted_runs()`, `Idempotency-Key` uniqueness, `asyncio.Semaphore(MAX_CONCURRENT_RUNS=2)`, bounded retries (`0..3`), `worker_heartbeat_at`, and graceful shutdown.
- **Security Hardening v2 & Lazy Nginx DNS (`SEC-201`–`SEC-204`, `ADR-014`):** IPv4-mapped IPv6/metadata blocking and fail-closed DNS in `URLGuard`, `Referer` CSRF fallback, `cap_drop: ALL` / `no-new-privileges` / `FORWARDED_ALLOW_IPS`, `http_runner.py` error redaction, and `resolver 127.0.0.11` in `frontend/nginx.conf`.
- **CI/CD:** 6-job `.github/workflows/ci.yml` (`backend`, `postgres-migrations`, `frontend`, `e2e-smoke`, `security-audit`, `docker-build`) verified green in Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) plus tag-triggered draft-only `.github/workflows/release.yml`.
