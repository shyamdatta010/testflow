# TestFlow — 100 Project-Specific University Viva Questions & Answers

**Project:** TestFlow — Automated Software Testing and Quality Assurance Platform (`v2.0.0` Candidate)  
**Companion Report:** [PROJECT_REPORT.md](PROJECT_REPORT.md) · **Audit:** [RELEASE_READINESS_AUDIT.md](RELEASE_READINESS_AUDIT.md)

Every answer reflects the **actual implemented code, verified CI metrics (`51362144942`), and honest limitations** of TestFlow.

---

## 1. Software Engineering Theory (Q1–Q9)

**Q1. What is TestFlow, and what core Software Engineering problem does it solve?**  
TestFlow unifies requirements traceability (RTM), test case authoring (CSV & JSON `1.0`), automated multi-browser web (Playwright) and API (HTTPX) testing, interactive manual sessions, scheduled execution, real-time SSE monitoring, 7-state defect tracking, optional Gemini AI drafting, and live PDF/CSV reporting inside one free, locally deployable modular monolith—eliminating fragmented spreadsheets and disconnected QA tools.

**Q2. Which SDLC model did TestFlow follow and why?**  
An **Iterative and Incremental SDLC** guided by Agile vertical-slice delivery: Cycle 1 locked requirements, design tokens, and architecture before building `v1.0.0` MVP modules end-to-end; Cycle 2 added RTM, manual execution, `Viewer` RBAC, JSON `1.0`, AI auditing, multi-browser runs, scheduling, SSE monitoring, reliability recovery, security audit v2, UX hardening, and 6-job CI.

**Q3. How do Verification and Validation (V&V) differ in TestFlow?**  
*Verification* ("building the product right") covers Ruff, `mypy app`, ESLint, `tsc -b`, unit/integration tests, and migration round-trips. *Validation* ("building the right product") covers RTM linkage against SRS requirements, Playwright E2E smoke tests, responsive visual inspection, and our 10-minute live demo workflow.

**Q4. How did you balance cohesion and coupling across the codebase?**  
High cohesion keeps each module focused on a single job (e.g., `url_guard.py`, `defect_state_machine.py`, `schedule_calculator.py`, `rtm_exporter.py`). Low coupling keeps routers thin, isolates ORM queries in `repositories/`, and hides third-party SDKs (`google-genai`, `playwright`) behind protocols/executors.

**Q5. How does modularity reduce maintenance cost in TestFlow?**  
Because `backend/app/` separates `api`, `schemas`, `services`, `repositories`, `models`, `executors`, and `core`, changing PDF formatting (`report_exporter.py`) or upgrading `google-genai` (`ai_adapter.py`) never forces edits to authentication, scheduling, or React pages.

**Q6. What is Technical Debt, and what technical debt remains in TestFlow?**  
Intentional, documented technical debt includes single-worker in-memory scheduling/SSE/rate limiting (`ADR-013`), `pillow 13.0.0` unreachable transitive advisory (`CVE-2026-137940`), React `act(...)` warning in `AiGenerator.test.tsx`, 4 harmless `Event loop is closed` CI shutdown annotations, and frontend statement coverage at `69.46%` (vs `70%` stretch).

**Q7. How does Configuration Management appear in TestFlow?**  
Git version control with Conventional Commits, locked dependencies (`backend/uv.lock`, `frontend/package-lock.json`), versioned Alembic migrations (`0001`–`0013`), `.env.example` / `.env.production.example` templates, and SemVer Git tag-based draft releases.

**Q8. Explain the difference between Functional and Non-Functional quality attributes.**  
Functional requirements define *what* TestFlow does (e.g., `FR-045` CRUD requirements, `FR-026` scheduled runs). Non-functional requirements define *how well* it performs (e.g., Argon2id hashing, `≤ 300 ms` p95 CRUD target, `202` async execution, SSRF defense, locked dark monochrome GUI).

**Q9. How did TestFlow stay completely free and open-source?**  
All stack libraries are FOSS (React, Vite, Tailwind, FastAPI, SQLAlchemy, Alembic, PostgreSQL/SQLite, Playwright, HTTPX, ReportLab, Pytest, Vitest). Zero paid cloud services are required, CI runs on free GitHub-hosted runners, and core features work offline without `GEMINI_API_KEY`.

---

## 2. Project Architecture (Q10–Q18)

**Q10. Why did you choose a Layered Modular Monolith over Microservices (`ADR-001`)?**  
Microservices add service discovery, network latency, distributed transactions, and heavy DevOps overhead disproportionate to an academic project. A modular monolith enforces crisp internal layer boundaries so heavy subsystems (like Playwright workers) can be extracted later if scale demands it.

**Q11. Name the 5 layers of TestFlow's FastAPI backend and their allowed dependency direction.**  
`api/v1/endpoints` → `services` → `repositories` → `models`, supported by `core` (config, security, database, logging, exceptions) and pluggable `executors` / `ai_adapter` / exporters. Routers never execute raw ORM queries directly.

**Q12. How is the frontend structured architecturally?**  
React 19 + TypeScript SPA with `18` lazy-loaded feature pages (`src/features/*`), a locked dark monochrome UI primitive library (`src/components/ui/*`), `AppShell` layout chrome, `AuthContext` (in-memory JWT), `NotificationProvider`, and `13` typed `fetch` API clients (`src/lib/*`).

**Q13. Why is Nginx placed in front of FastAPI in Docker Compose?**  
Nginx `1.27-alpine` serves the static Vite `dist/` bundle with immutable hashed asset caching (`1y`), enforces OWASP security headers, sets `client_max_body_size 6m`, and reverse-proxies `/api/` to `backend:8000` (same-origin, eliminating CORS overhead) with unbuffered SSE proxying for live execution streams.

**Q14. Why does `frontend/nginx.conf` use `resolver 127.0.0.11 valid=30s ipv6=off;` and a variable `proxy_pass` (`ADR-014`)?**  
Static `proxy_pass http://backend:8000;` resolves DNS eagerly at Nginx startup, causing standalone `nginx -t` to fail and Nginx to crash if `backend` restarts. Using Docker's embedded DNS resolver with `set $backend_upstream http://backend:8000;` defers resolution to request time.

**Q15. What are TestFlow's 4 trust boundaries (`ADR-008`)?**  
**B1:** Browser ↔ API (JWT, HttpOnly cookie, CSRF `Origin`/`Referer`, rate limits). **B2:** API ↔ DB & Files (parameterized ORM, UUID filenames, magic-byte checks, `is_relative_to()`). **B3:** Runner ↔ Target SUT (`URLGuard`, disabled redirects/proxies, isolated contexts). **B4:** AI Service ↔ Gemini API (backend-only key, `store=False`, prompt delimiters, schema validation).

**Q16. Why keep `UVICORN_WORKERS=1` in production Compose (`ADR-013`)?**  
Because the single-worker `asyncio` scheduler, `RunEventBroker` SSE ring buffer, `_CANCEL_EVENTS` map, and sliding-window rate limiters live in process memory. Multiple workers would duplicate schedules, split SSE streams, and multiply rate limits.

**Q17. How would you scale TestFlow to multiple worker replicas in the future?**  
Replace `_spawn_run_task()` with a PostgreSQL-backed durable queue using `SELECT ... FOR UPDATE SKIP LOCKED` (zero extra broker needed) or Redis/Celery at multi-region scale, and add Redis pub/sub for SSE fan-out and rate limiters.

**Q18. What is `backend/demo_target/app.py`, and why is it included?**  
It is a self-owned controlled FastAPI target (`/health`, `/login`, `/playground`, `/api/items`, `/api/fail`, `/api/slow`, `/api/secure-bearer`, `/api/secure-apikey`, `/api/large`) ensuring automated system tests and live viva demos stay deterministic and never strike unauthorized third-party sites.

---

## 3. Design Patterns & SOLID (Q19–Q27)

**Q19. Where is the Strategy Pattern implemented?**  
In `backend/app/executors/`: `TestExecutor` defines a common execution contract implemented by `ApiTestExecutor`, `PlaywrightWebExecutor`, and `ManualSkipExecutor`. Adding a new runner requires zero changes to `runner.py`.

**Q20. Where is the State Pattern implemented?**  
In `defect_state_machine.py` (`DefectStateMachine`), enforcing valid transitions across all 7 states (`new`, `open`, `in_progress`, `resolved`, `retest`, `closed`, `reopened`) and returning HTTP `409 Conflict` for illegal jumps.

**Q21. Where is the Adapter Pattern implemented?**  
In `ai_adapter.py`: `GeminiTestGenerator` adapts the external `google-genai 3.12.0` Interactions API behind the internal `AITestGenerator` protocol, decoupling AI business logic from vendor SDK types.

**Q22. Where is the Repository Pattern implemented?**  
In `backend/app/repositories/`, isolating SQLAlchemy 2 async queries (`ProjectRepository`, `TestingRepository`, `DefectRepository`, etc.) from service rules so database access stays centralized and optimized.

**Q23. Where is the Factory Pattern used?**  
`create_app()` in `backend/app/main.py` assembles the configured FastAPI instance cleanly per environment (`development`, `testing`, `production`), enabling clean test isolation and fail-fast production startup checks.

**Q24. Give an example of Single Responsibility Principle (SRP) on the frontend.**  
`useObjectUrlPreview.ts` owns only `blob:` URL revocation lifecycle on replace/close/unmount; `ScreenshotPreviewModal.tsx` owns only zoomable preview presentation and keyboard controls; `BrowserSettings.tsx` owns engine profile selection.

**Q25. How does TestFlow demonstrate Open/Closed Principle (OCP) and Liskov Substitution (LSP)?**  
New execution engines implement `TestExecutor` without editing the orchestrator (OCP), and `ApiTestExecutor`, `PlaywrightWebExecutor`, and `ManualSkipExecutor` are interchangeable wherever `TestExecutor` is expected (LSP).

**Q26. How does TestFlow demonstrate Interface Segregation (ISP) and Dependency Inversion (DIP)?**  
Narrow protocols (`AITestGenerator`, `TestExecutor`) prevent forcing unused methods on implementations (ISP). `ai_service.py` depends on `AITestGenerator` rather than importing `google.genai` directly, allowing deterministic unit tests with fakes (DIP).

**Q27. Why is `http_runner.py` shared between API Testing and `ApiTestExecutor`?**  
To satisfy **DRY** and guarantee security parity: both ad-hoc API studio requests and automated API test cases inherit identical `URLGuard` checks, `1 MiB` caps, `follow_redirects=False`, error redaction, timeouts, and assertion evaluators.

---

## 4. Database Design & Migrations (Q28–Q36)

**Q28. How many tables exist in TestFlow's schema, and how are they grouped?**  
**26 normalized ORM tables**: Identity (`2`), Workspace (`2`), Authoring (`3`), Requirements/RTM (`2`), Automated Execution (`3`), Manual Execution (`3`), Scheduling (`2`), API Testing (`3`), Defects (`3`), AI Jobs (`1`), Reports & Audit Logs (`2`).

**Q29. Why use UUID v4 primary keys instead of auto-increment integers (`ADR-007`)?**  
Sequential integers leak entity counts and simplify IDOR/enumeration attacks (`/projects/1`, `/projects/2`). UUID v4 identifiers resist guessing and merge cleanly across backups.

**Q30. How do your SQLAlchemy models support both PostgreSQL 16 and SQLite?**  
By using portable `Uuid(as_uuid=True)` and `JSON().with_variant(JSONB(), "postgresql")`. PostgreSQL stores native `UUID`/`JSONB` with `99` indexes, while fast unit tests and zero-Docker demos run on async SQLite (`PRAGMA foreign_keys=ON`).

**Q31. Trace the evolution of Alembic migrations from `0001` to `0013`.**  
`0001_initial_schema` → `0002_test_case_category_exec` → `0003_api_testing_tables` → `0004_web_step_timeout` → `0005_defect_module_upgrade` → `0006_ai_generation_jobs` → `0007_report_format_pdf` → `0008_perf_indexes` → `0009_requirements_rtm` → `0010_manual_execution` → `0011_viewer_role` → `0012_scheduled_runs` → `0013_run_reliability`.

**Q32. How do you ensure migrations stay reversible and match ORM models?**  
CI runs a real `postgres:16-alpine` service executing `alembic upgrade head`, checking single head count, testing `alembic downgrade 0012_scheduled_runs` → `alembic upgrade head`, and asserting all `26/26` tables and `99` indexes exist.

**Q33. Why does `seed_demo.py` use SQLAlchemy `create_all` on SQLite rather than Alembic?**  
Several PostgreSQL migrations emit direct `ALTER TABLE ... ADD CONSTRAINT` DDL unsupported by SQLite outside full copy-and-move batch rewrites. `seed_demo.py` builds the exact 26-table schema directly on fresh SQLite demo DBs, while PostgreSQL always runs Alembic `0001→0013`.

**Q34. How did you fix the N+1 query bottleneck (`PERF-001`)?**  
`TestSuiteRepository.list_by_project` previously issued `2N + 2` queries in a loop. Replacing it with 1 batched `GROUP BY` count query plus 1 batched `IN (...)` latest-run query kept total DB queries constant at **4** regardless of suite count.

**Q35. How is `Idempotency-Key` enforced at the database layer (`0013_run_reliability`)?**  
`test_runs.idempotency_key` carries a `UNIQUE` constraint so retried HTTP `POST /projects/{id}/runs` requests carrying the same key return the existing run instead of spawning duplicate browser executions.

**Q36. Why are `requirements` and `test_cases` joined via `requirement_test_cases`?**  
A single requirement can be verified by multiple test cases (positive, negative, edge), and one regression test case can verify multiple requirements—a classic **many-to-many (M:N)** relationship normalized with a composite PK `(requirement_id, test_case_id)`.

---

## 5. REST APIs & SSE (Q37–Q45)

**Q37. How many REST paths and operations does TestFlow expose?**  
**94 OpenAPI paths** and **120 HTTP operations** under `/api/v1/*`, automatically documented via OpenAPI/Swagger (`/docs` enabled in dev, hidden in `production`).

**Q38. Why does triggering an automated run return `202 Accepted` instead of `200 OK`?**  
Playwright and multi-case batch runs can take tens of seconds. Returning `202 Accepted` immediately persists `status="queued"` and hands off execution asynchronously without blocking FastAPI workers or hitting HTTP timeouts.

**Q39. Why did TestFlow choose Server-Sent Events (SSE) over WebSockets for `FR-043`?**  
Live execution monitoring is **unidirectional** (server → browser). SSE runs over standard HTTP/1.1 with native `Last-Event-ID` reconnection, zero WebSocket upgrade complexity, simple Bearer header auth via `fetch` streaming, and clean compatibility with Nginx `proxy_buffering off`.

**Q40. How does `RunEventBroker` prevent memory leaks and secret leaks on SSE streams?**  
Each run uses a bounded ring buffer (`256` events), scrubs sensitive patterns before publishing, emits `: heartbeat` keep-alives, disconnects cleanly on client abort, and cleans up completed buffers while `LiveRunMonitor.tsx` falls back to polling if streaming drops.

**Q41. Why does an invalid Gemini API key return HTTP `502` instead of `401`?**  
The frontend `AuthContext` interprets HTTP `401` as an expired user JWT and tries refreshing/signing out. Mapping upstream Gemini auth failures to `502 Bad Gateway` cleanly distinguishes third-party credential errors from user session expiration.

**Q42. What HTTP status codes signal domain validation vs state conflicts vs rate limits?**  
`422 Unprocessable Entity` for Pydantic schema/input errors (normalized via `jsonable_encoder` in `exceptions.py`), `409 Conflict` for illegal defect transitions or duplicate keys, `403 Forbidden` for RBAC/cross-project denials, and `429 Too Many Requests` with `Retry-After` for rate limits.

**Q43. Explain the difference between `/api/v1/health/live` and `/api/v1/health/ready`.**  
`/health/live` is a lightweight liveness probe confirming the FastAPI process is responsive (never fails on transient DB issues). `/health/ready` runs `SELECT 1` against the database and reports honest `ai_provider` readiness (`not_configured` if `GEMINI_API_KEY` is unset).

**Q44. How does pagination protect API endpoints?**  
List endpoints enforce bounded `page` and `page_size` parameters (`1..100`) and return `{items, total, page, page_size}`, preventing unbounded full-table dumps in JSON responses.

**Q45. How are `DELETE` vs archive semantics handled for projects?**  
Projects support soft archiving (`POST /projects/{id}/archive`) to preserve historical runs, defects, reports, and RTM audit trails while also offering controlled deletion guarded by role/ownership authorization.

---

## 6. Testing Methodologies & Automation (Q46–Q54)

**Q46. Which black-box test design techniques are applied in TestFlow?**  
**Equivalence Partitioning** (auth schemes, MIME types, roles), **Boundary Value Analysis** (`timeout_ms`, `page_size`, password length, AI `max_cases`), **Decision Table Testing** (`7 × 7 = 49` defect state transitions), and **State Transition Testing** (`test_runs` and `manual_execution_sessions` lifecycles).

**Q47. Which white-box techniques are applied?**  
Statement and branch coverage (`pytest-cov`, `@vitest/coverage-v8`), strict static typing (`mypy --strict` across `91` files), static sink scans for `eval`/`dangerouslySetInnerHTML`/raw SQL, and route-interceptor inspection.

**Q48. List all 13 validated low-code web automation actions.**  
`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, and `screenshot`.

**Q49. How does multi-browser execution work without duplicating runs (`ADR-012`)?**  
`browser_service.py` validates that every requested engine (Chromium default, Firefox, WebKit) is installed, then expands each web case across selected profiles inside **one** `TestRun`. Manual and API cases stay single; each attempt saves its engine profile inside `TestResult.actual_output` for side-by-side comparison and analytics.

**Q50. How do mixed suites handle manual test cases without falsely reporting them as passed?**  
Manual cases encountered in automated/mixed runs transition the run to `pending_manual` rather than `completed`, creating interactive `manual_execution_sessions`. Final suite results apply deterministic precedence (`failed` > `blocked` > `passed` > `skipped`).

**Q51. How are scheduled tests (`FR-026`) tested deterministically without real waiting?**  
`test_schedules.py` injects a controlled clock into `schedule_calculator.py` / `schedule_service.py`, testing `once`, `daily`, `weekly`, `interval`, 5-field `cron`, DST/timezone offsets, overlap locks, and missed-run policies (`skip` vs `run_once`) in milliseconds.

**Q52. How does execution retry differ from manual rerun?**  
Automatic bounded crash retries (`max_retries` `0..3`) inside `runner.py` re-execute transient executor crashes while tracking `attempt_count`. `POST /runs/{id}/retry-failed` creates a targeted follow-up run covering only failed cases (preserving browser engine identity).

**Q53. What happens if the backend crashes mid-run (`0013_run_reliability`)?**  
On the next boot, `recover_interrupted_runs()` scans `test_runs` still in `queued` or `running`, marks them explicitly as **`interrupted`** (never falsely `passed` or stuck forever), logs the recovery message, and frees concurrency slots.

**Q54. How are unit tests kept isolated from live external Gemini API costs?**  
`ai_service.py` accepts any `AITestGenerator` implementation. All CI/unit tests inject a stubbed adapter returning deterministic valid and malformed JSON payloads, verifying schema rejection, duplicate detection, and `502`/`503`/`504`/`429` error handling offline.

---

## 7. Requirements Engineering & RTM (Q55–Q62)

**Q55. Why follow an IEEE 29148-inspired SRS (`docs/SRS.md`)?**  
Unique IDs (`FR-001`–`FR-056`, `NFR-001`–`NFR-017`), testable "shall/should/may" language, MoSCoW prioritization, and Given/When/Then acceptance criteria eliminate ambiguity and enable objective verification.

**Q56. How does MoSCoW prioritization protect software delivery?**  
By sorting requirements into Must Have, Should Have, Could Have, and Won't Have, Cycle 1 guaranteed the core platform shipped in 12 weeks, and Cycle 2 systematically burned down deferred Must/Could items (`Viewer`, JSON `1.0`, RTM, Manual Execution, Scheduler, SSE).

**Q57. Explain TestFlow's Requirements Traceability chain.**  
`Requirement → Test Case → Test Run → Test Result → Defect` (`FR-045`–`FR-050`), allowing teams to trace backward from a failing bug to the impacted SRS requirement or forward from a requirement to verification evidence.

**Q58. How does TestFlow avoid fake "100% verified" coverage metrics?**  
It separates **three distinct formulas**: *Test-Design Coverage* (has ≥1 linked test case), *Execution Coverage* (has ≥1 executed result), and strict *Verification Coverage* (latest linked execution passed with zero open/reopened linked defects). Merely linking a test case never counts as verified.

**Q59. Which SRS defects from Cycle 1 were closed in Cycle 2?**  
`QA-BUG-006` (missing read-only `Viewer` role) was closed in `923d748` (`0011_viewer_role`). `QA-BUG-007` (missing JSON import/export for `FR-016`) was closed in `cd02f1d` (versioned JSON `1.0` with preview/dedup/rollback).

**Q60. How does AI Test Generation integrate with Requirements Management?**  
Users can attach project requirements directly when prompting the AI generator; accepted drafts automatically populate `requirement_test_cases` links while staying strictly `manual` `draft` for human review.

**Q61. How do CSV and JSON `1.0` import/export prevent corrupted databases?**  
`test_case_exchange.py` validates every row/item against strict versioned Pydantic schemas, previews valid/duplicate/invalid counts, rejects unsupported execution actions and oversized files, strips secrets, and wraps persistence inside a single atomic DB transaction (all-or-nothing rollback).

**Q62. How does TestFlow handle traceability for manual vs automated tests?**  
Both automated `test_results` and completed `manual_execution_sessions` write linked execution outcomes into `test_results`, so RTM verification coverage accurately reflects both testing modes.

---

## 8. Software Quality Assurance & Audits (Q63–Q70)

**Q63. What are TestFlow's latest verified backend and frontend test counts & coverage?**  
GitHub Actions Run `51362144942`: **`72/72` Pytest passed (`88%` coverage across `7,569` statements)**, `0` Ruff errors, `0` `mypy` issues (`91` files); Frontend **`11/11` files / `33/33` Vitest passed (`69.46%` stmts / `72.56%` branch locally)**.

**Q64. Why is statement coverage alone insufficient to prove software quality?**  
High line coverage only proves code ran, not that assertions verified edge cases or security invariants. That is why TestFlow pairs coverage with boundary-value tests, negative RBAC `403` tests, SSRF bypass tests, Playwright E2E smoke tests, and independent security/UX audits.

**Q65. What frontend optimization delivered the biggest load-time improvement (`PERF-003`)?**  
Route-level `React.lazy()` + `<Suspense>` code splitting reduced the initial JS bundle by ~**66%** (from `940.99 kB` monolith to `319.56 kB` / `98.46 kB` gzip across `18` lazy pages).

**Q66. How was the `blob:` URL memory leak identified and fixed?**  
Previously, `BugTrackerPage`, `TestExecutionPage`, and `WebAutomationPage` only revoked object URLs inside `Modal.onClose`, leaking memory on preview replacement or page unmount. Centralizing cleanup in `useObjectUrlPreview` guarantees `URL.revokeObjectURL()` on replace, close, and unmount (verified by `UiPrimitivesA11y.test.tsx`).

**Q67. Which accessibility (a11y) improvements were implemented in Cycle 2?**  
Unique `useId()` ARIA IDs + `aria-describedby` + focus restoration in `Modal`, `role="alert"` / `aria-live="assertive"` for error toasts vs polite `role="status"`, `aria-sort` in `DataTable`, arrow/`Home`/`End` roving focus in `Dropdown`, keyboard zoom shortcuts in `ScreenshotPreviewModal`, and `scroll-padding-top` for sticky headers.

**Q68. What responsive viewports were verified with zero horizontal overflow?**  
Desktop (`1440×900`), Laptop (`1280×720`), Tablet (`768×1024`), and Mobile (`390×844`) — `PAGE_ERRORS: []`, `OVERFLOWS: []`, archived under `docs/assets/ux/{before,after}/`.

**Q69. How does TestFlow guard against regression when fixing bugs?**  
Every fix ships with targeted regression tests (`test_security_audit_v2.py`, `UiPrimitivesA11y.test.tsx`, etc.) and triggers the full 6-job CI pipeline on `push`/`pull_request`.

**Q70. How did you verify report integrity across PDF and CSV exports?**  
ReportLab PDFs XML-escape all dynamic text (`_pdf_text`, preventing markup crashes/injection `SEC-001`); CSV exports neutralize spreadsheet formula prefixes (`=`, `+`, `-`, `@`, `	`, ``).

---

## 9. Security & OWASP Defenses (Q71–Q80)

**Q71. Why use Argon2id over bcrypt or SHA-256 for passwords?**  
SHA-256 is far too fast for passwords (GPU brute force), and bcrypt caps input at 72 bytes. **Argon2id** (RFC 9106) is memory-hard, resisting both GPU/ASIC cracking and side-channel attacks.

**Q72. Why combine in-memory access JWTs with rotated SHA-256 refresh cookies?**  
`localStorage` JWTs are vulnerable to XSS theft; pure stateless JWTs cannot be revoked on logout. Keeping access JWTs strictly in JS memory while storing SHA-256 hashes of opaque refresh tokens in `HttpOnly`, `SameSite=Lax` cookies enables instant server-side revocation and token rotation.

**Q73. How is CSRF mitigated on cookie-authenticated endpoints (`SEC-003`, `SEC-202`)?**  
`SameSite=Lax` cookies, explicit `Authorization: Bearer` headers on regular endpoints, plus `_verify_cookie_csrf_origin` checking `Origin` and falling back to `Referer` (`SEC-202`) against `CORS_ORIGINS` on `/auth/refresh`.

**Q74. How did Security Audit v2 harden SSRF defense (`SEC-201`)?**  
`URLGuard` blocks non-HTTP(S) schemes, cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), **IPv4-mapped IPv6** addresses (`::ffff:127.0.0.1`, `::ffff:169.254.169.254`), and RFC1918/loopback IPs when `ALLOW_LOCAL_TARGETS=false` — and **fails closed** when DNS resolution fails.

**Q75. Why are arbitrary Python or shell scripts forbidden in automated test execution?**  
Running untrusted user code on the host enables immediate Remote Code Execution (RCE). Allowlisted declarative steps (`13` web actions, `5` HTTP methods/assertions) eliminate RCE while keeping automation practical (`ADR-011`).

**Q76. How are uploaded screenshots and manual evidence secured?**  
Allowlist (`image/png`, `image/jpeg`, `image/webp`), binary magic-byte inspection, `5 MiB` cap, random UUID storage filenames, and `path.is_relative_to(storage_root)` download checks preventing path traversal.

**Q77. How does TestFlow enforce least-privilege RBAC for the `Viewer` role?**  
Every mutating, executing, AI, schedule, and credential endpoint checks role + project membership on the backend (returning `403 Forbidden`); hiding buttons in React is purely UX polish, never the security boundary.

**Q78. How does TestFlow prevent AI prompt injection from compromising the app?**  
User-supplied specs are wrapped in `UNTRUSTED DATA` delimiters, sent with `store=False`, validated strictly via Pydantic against a flat JSON Schema (`_build_provider_json_schema()`), never auto-executed, and saved strictly as `manual` `draft` awaiting human approval.

**Q79. What container hardening exists in `docker-compose.prod.yml` (`SEC-203`)?**  
Non-root `testflow` user inside `backend/Dockerfile`, `cap_drop: [ALL]`, `no-new-privileges:true`, pinned `FORWARDED_ALLOW_IPS` (`127.0.0.1` default), localhost-bound PostgreSQL port, resource memory limits (`1536m` backend, `256m` frontend), and JSON log rotation.

**Q80. How are secrets prevented from leaking into Git history, logs, and API responses?**  
`.env*` is gitignored, `RedactingFilter` masks keys/tokens/passwords in text & JSON logs, `api_testing` strips Bearer/API-key auth before persisting history, `http_runner.py` redacts error details (`SEC-204`), CI masks ephemeral tokens via `::add-mask::`, and a Git history secret scan confirmed **0 real secrets committed**.

---

## 10. Git, Release Engineering & CI/CD (Q81–Q88)

**Q81. Why use 6 parallel/staged jobs in `.github/workflows/ci.yml`?**  
Parallelizing `backend`, `postgres-migrations`, `frontend`, `security-audit`, and `docker-build` cuts total wall-clock time (~`2m22s`), while `e2e-smoke` depends on `frontend` (`needs: [frontend]`) to test the exact uploaded `frontend-dist` artifact.

**Q82. How do you guarantee reproducible installs in CI?**  
Backend runs `uv sync --frozen --dev` against `backend/uv.lock`; frontend runs `npm ci` against `frontend/package-lock.json`.

**Q83. How does `security-audit` handle `pillow==13.0.0` (`CVE-2026-137940`) safely?**  
`pip-audit` runs on the frozen production export (`uv export --frozen --no-dev`), uploads `pip-audit-report.json` as an artifact, marks only the documented unreachable advisory `CVE-2026-137940`, and **fails CI immediately** if any *new* CVE appears. `npm audit --omit=dev` fails on any `high`/`critical` advisory (currently `0` total).

**Q84. What principle governs GitHub Actions permissions in TestFlow?**  
**Least Privilege:** `ci.yml` sets top-level `permissions: contents: read`. Only the draft-release job inside `release.yml` elevates to `permissions: contents: write`.

**Q85. How does `.github/workflows/release.yml` enforce human approval before publishing?**  
Pushing a `v*` SemVer tag triggers build verification, packages `frontend/dist` + `SHA256SUMS.txt`, extracts matching `CHANGELOG.md` notes, and calls `gh release create --draft` — requiring explicit manual maintainer review before publishing.

**Q86. Why did commit `6f5278d` follow `64a58f3`?**  
Run `51361004199` (`64a58f3`) passed 4/6 jobs but caught two real bugs: an inline import typo (`app.db.session` instead of `app.core.database`) in the PG16 script, and eager DNS resolution in `frontend/nginx.conf`. Commit `6f5278d` fixed both, turning Run `51362144942` **6/6 green**.

**Q87. Why do you follow Conventional Commits (`feat:`, `fix:`, `security:`, `ci:`, `docs:`)?**  
They make `git log` searchable, map directly to SemVer version bumps (`fix` → patch, `feat` → minor, breaking change → major), and simplify generating `CHANGELOG.md` and release notes.

**Q88. Why avoid force-pushing (`git push --force`) on `main`?**  
Force-pushing destroys shared history, invalidates CI audit trails, and risks overwriting peer or automated commits. All fixes ship as clean forward commits.

---

## 11. Implementation Decisions & Trade-offs (Q89–Q94)

**Q89. Why switch the default Gemini model from `gemini-4-hydrogen` to `gemini-helium`?**  
During the `v1.5.0` audit against official Google documentation for `google-genai 3.12.0`, `gemini-helium` was recommended for new workloads on Interactions API `v1`, while `GEMINI_MODEL` remains fully env-configurable so `gemini-4-hydrogen` stays selectable without code changes.

**Q90. Why send a flat provider JSON Schema to Gemini (`_build_provider_json_schema()`)?**  
Official `TextResponseFormat` docs warn nested `maxItems` constraints can trigger HTTP `400 INVALID_ARGUMENT`. Sending a flat schema without `$defs`/`$ref`/`maxItems` avoids provider rejections while backend Pydantic validation (`AIGeneratedBatch.model_validate_json()`) strictly enforces every constraint.

**Q91. Why use native `fetch` API clients instead of Axios or TanStack Query?**  
Zero extra runtime dependency footprint, transparent 401 refresh-retry handling inside `apiClient.ts`, direct `ReadableStream` support for authenticated SSE (which browser `EventSource` cannot authorize with `Bearer` headers), and smaller bundle size.

**Q92. Why preserve the locked dark monochrome GUI across all 18 pages?**  
Visual consistency builds user trust and honors an explicit design constraint (`docs/GUI_GUIDELINES.md`). Using shared `@theme` tokens prevents visual drift across modules built across multiple weeks.

**Q93. Why keep `ALLOW_LOCAL_TARGETS` explicit and defaulted to `false` in production?**  
Students need `localhost:8001` (`demo_target`) enabled during local testing/demos, while real production deployments must block loopback/private targets to prevent SSRF into internal services.

**Q94. Why choose `v2.0.0` (with `v1.6.0` noted) as the recommended final release tag?**  
Relative to the initial Cycle 1 academic baseline (`v1.0.0`), Cycle 2 expanded `19 → 26` tables, added 4-role RBAC (`viewer` CHECK constraint), added `interrupted` run status, tightened `URLGuard`/CSRF behavior, and updated default `GEMINI_MODEL` to `gemini-helium` — warranting major SemVer **`v2.0.0`** (whereas `v1.6.0` fits if versioning strictly from `v1.5.0`).

---

## 12. Project Limitations & Future Work (Q95–Q100)

**Q95. Has live Gemini AI generation been verified against Google's servers?**  
No — honestly disclosed as **Pending / Unavailable** until the maintainer configures a local `GEMINI_API_KEY` in `.env` and explicitly approves one low-cost live test call. All AI logic is verified via mocked adapter tests and offline fallback checks.

**Q96. What is still pending on the local Windows 11 host for Phase 12 Docker verification?**  
Enabling WSL 2 (`wsl --install --no-distribution` + reboot) and starting Docker Desktop to run local Windows `EXPLAIN ANALYZE` and named-volume backup/restore drills. *(PG16 migrations, schema, seeding, readiness, and Docker image builds are already verified live in Linux GitHub Actions CI Run `51362144942`.)*

**Q97. What are the limitations of TestFlow's mobile browser presets?**  
The mobile preset (`390×844`) resizes CSS viewport dimensions for responsive layout verification without emulating physical touch events, device-pixel-ratio scaling, or mobile user-agent strings.

**Q98. What is the remaining DNS-rebinding limitation of application-level `URLGuard`?**  
App-level pre-flight DNS validation checks resolved IPs before HTTPX/Playwright connects, leaving a narrow theoretical TOCTOU window if an attacker controls a short-TTL DNS record. Full production multi-tenant hosting should pair `URLGuard` with kernel/egress-firewall rules.

**Q99. Why is `frontend` statement coverage `69.46%` rather than `100%`?**  
Prioritizing high-value behavioral assertions (auth flows, Viewer RBAC, RTM, manual sessions, JSON exchange, AI offline fallback, blob cleanup, modal ARIA) over artificial getters achieved **`72.56%` branch coverage**; adding unit tests for `schedulesApi.ts` will push statements past `70%`.

**Q100. What three enhancements offer the highest real-world ROI next?**  
1. Move execution dispatch to a **PostgreSQL `FOR UPDATE SKIP LOCKED` durable queue** for multi-worker scaling without Redis.  
2. Complete **one approved live Gemini test** + **Windows WSL 2 `EXPLAIN ANALYZE` & artifact-volume restore drill**.  
3. Add **CI/CD webhook triggers** and upgrade `reportlab`/`pillow` once upstream ships a patch for `CVE-2026-137940`.
