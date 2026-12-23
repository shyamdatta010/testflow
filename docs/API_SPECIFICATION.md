# API Specification — TestFlow (`/api/v1`)

**Version:** 1.5.0 (Implemented — Alembic Head `0011_viewer_role`, Upgraded Gemini AI Generator)  
**Last Updated:** 2026-12-23  
**Base URL (Local Dev):** `http://localhost:8000/api/v1`  
**Interactive Docs (Dev only; `404` in Prod):** `http://localhost:8000/docs` (Swagger UI) & `/redoc`

---

## 1. Conventions

### 1.1 Authentication & RBAC (`0011_viewer_role`, `QA-BUG-006`)
- Protected endpoints require `Authorization: Bearer <access_token>` (JWT).
- Refresh flow exchanges an HttpOnly/SameSite refresh cookie (or explicit refresh payload) for a fresh access token.
- Four roles enforced server-side (`users.role` & `project_members.project_role`): `admin`, `tester`, `developer`, and read-only `viewer`.
- **`Member` (read):** `ProjectService.get_project_authorized` — allows `admin`, owner, and assigned members (incl. `viewer`). Returns `403` for unassigned projects (including `GET /analytics/summary?project_id=<foreign>`).
- **`Write Member`:** `ProjectService.ensure_project_write_access` — blocks global `viewer` everywhere (even originally owned projects) and blocks `project_role='viewer'` on that project with `403 Forbidden`. All mutating, execution, AI, and API Testing (credential-adjacent) routes enforce `Write Member`.

### 1.2 Pagination Envelope
List endpoints accept `?page=1&page_size=20` (max `page_size=100`) and return:
```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}
```

### 1.3 Standard Error Envelope
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable explanation.",
    "details": {}
  }
}
```

---

## 2. Planned Endpoints

### 2.1 Health
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Public | Confirms FastAPI process is running. |
| `GET` | `/health/ready` | Public | Verifies PostgreSQL connectivity (`503` if unavailable). |

### 2.2 Auth & Users *(Implemented in Phase 3)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Register `tester` or `developer` account (Argon2 hash; rejects `admin` self-assignment, duplicate email `409`, weak password `422`). |
| `POST` | `/auth/login` | Public | Authenticate credentials; returns short-lived JWT `access_token` + sets HttpOnly `testflow_refresh` cookie (`401` generic error on failure). |
| `POST` | `/auth/refresh` | Refresh Cookie/Body | Rotates refresh token (`refresh_tokens` table) and issues fresh access + refresh tokens; rejects replayed/revoked tokens (`401`). |
| `POST` | `/auth/logout` | Auth | Revokes active refresh token server-side and clears `testflow_refresh` cookie. |
| `GET` | `/auth/me` | Auth | Return authenticated user profile & role (never exposes `password_hash`). |
| `PATCH` | `/auth/me` | Auth | Update current user profile (`full_name`). |
| `POST` | `/auth/change-password` | Auth | Verify current password, update Argon2 hash, and revoke all existing refresh tokens for the user. |
| `GET` | `/users` | `admin` | List users (paginated). Returns `403` for non-admin roles. |
| `PATCH` | `/users/{user_id}` | `admin` | Update user global role (`admin` \| `tester` \| `developer`) or `is_active` status. |

### 2.3 Projects & Members *(Implemented in Phase 3 — Cross-User Isolation Active)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/projects` | Auth | List projects owned by or shared with current user (`admin` sees all). |
| `POST` | `/projects` | `admin` / `tester` / `developer` | Create project (`name`, `key`, `base_url`, `description`); auto-enrolls creator as member. |
| `GET` | `/projects/{project_id}` | Member / Owner / Admin | Get project details (`403` if user belongs to another project). |
| `PATCH` | `/projects/{project_id}` | Owner / Admin | Update project metadata / `base_url` / `status`. |
| `DELETE` | `/projects/{project_id}` | Owner / Admin | Delete project (`204 No Content`). |
| `GET` | `/projects/{project_id}/members` | Member / Owner / Admin | List project members (`403` for non-members). |
| `POST` | `/projects/{project_id}/archive` | Owner / Admin | Archive project (`status = archived`). |
| `GET` | `/projects/{project_id}/stats` | Member / Owner / Admin | Live project KPIs (`total_suites`, `total_cases`, `automated_cases`, `manual_cases`, `total_runs`, `pass_rate`, `open_defects`, `member_count`). |
| `GET` | `/projects/{project_id}/activity` | Member / Owner / Admin | Recent `activity_logs` scoped to project, suites, and test cases. |
| `GET` | `/projects/{project_id}/members` | Member / Owner / Admin | List project members with `full_name` and `email` (`403` for non-members). |
| `POST` | `/projects/{project_id}/members` | Owner / Admin | Add or update project member role (`admin` \| `tester` \| `developer`). |
| `DELETE` | `/projects/{project_id}/members/{user_id}` | Owner / Admin | Remove member from project (blocks removing project owner). |

### 2.4 Test Suites & Test Cases
### 2.4 Test Suites & Test Cases *(Implemented in Phase 4)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/projects/{project_id}/suites` | Member | List test suites in project. |
| `POST` | `/projects/{project_id}/suites` | Tester+ | Create test suite. |
| `PATCH` | `/suites/{suite_id}` | Tester+ | Update test suite. |
| `DELETE` | `/suites/{suite_id}` | QA Lead+ | Delete suite (cases may become ungrouped). |
| `GET` | `/projects/{project_id}/test-cases` | Member | Filter/search/paginate test cases (`type`, `priority`, `status`, `suite_id`, `source`, `q`). |
| `POST` | `/projects/{project_id}/test-cases` | Tester+ | Create test case (with optional steps or `request_config`). |
| `GET` | `/test-cases/{case_id}` | Member | Retrieve test case with ordered steps. |
| `PATCH` | `/test-cases/{case_id}` | Tester+ | Update test case fields. |
| `DELETE` | `/test-cases/{case_id}` | QA Lead+ | Delete test case. |
| `PUT` | `/test-cases/{case_id}/steps` | Tester+ | Replace ordered test steps atomically. |
| `POST` | `/projects/{project_id}/test-cases/import` | Tester+ | Import validated JSON test cases. |
| `GET` | `/projects/{project_id}/suites` | Member | List suites with `case_count` and `last_run_status` (search & paginated). |
| `POST` | `/projects/{project_id}/suites` | Member | Create suite (`409` on duplicate name inside project). |
| `PATCH` | `/suites/{suite_id}` | Member | Rename/update suite. |
| `DELETE` | `/suites/{suite_id}` | Member | Delete suite (cases become ungrouped). |
| `GET` | `/suites/{suite_id}/runs` | Member | Suite execution history (`test_runs` scoped to `suite_id`). |
| `GET` | `/projects/{project_id}/test-cases` | Member | Search, filter (`suite_id`, `type`, `category`, `execution_type`, `priority`, `status`, `source`), sort (`code`, `title`, `priority`, `created_at`, `updated_at`), and paginate. |
| `POST` | `/projects/{project_id}/test-cases` | Member | Create test case with auto-assigned unique `{KEY}-TC-{NNN}` code and ordered steps. |
| `GET` | `/test-cases/{case_id}` | Member | Get single test case with ordered steps. |
| `PATCH` | `/test-cases/{case_id}` | Member | Update test case fields and replace steps atomically. |
| `POST` | `/test-cases/{case_id}/duplicate` | Member | Duplicate test case + steps into a new `{KEY}-TC-{NNN}` draft case. |
| `DELETE` | `/test-cases/{case_id}` | Member | Delete test case and cascade-delete its steps. |
| `GET` | `/test-cases/templates/json` | Public | Downloadable versioned JSON (`1.0`) example template (manual, API & web cases; zero secrets). |
| `GET` | `/test-cases/templates/csv` | Public | Downloadable CSV example template. |
| `GET` | `/test-cases/{case_id}/export.json` | Member | Export single test case (secret-scrubbed JSON `1.0`). |
| `GET` | `/suites/{suite_id}/export.json` | Member | Export all test cases in a suite (secret-scrubbed JSON `1.0`). |
| `GET` | `/projects/{project_id}/test-cases/export.json` | Member | Export project/filtered test cases (`?suite_id=...&ids=...`, secret-scrubbed JSON `1.0`). |
| `POST` | `/projects/{project_id}/test-cases/export-bulk.json` | Member | Bulk export selected `{ test_case_ids: [...] }` (secret-scrubbed JSON `1.0`). |
| `POST` | `/projects/{project_id}/test-cases/import-json/preview` | Write Member | Zero-write validation, secret scrubbing, duplicate detection & per-item preview (`403` for Viewer, `413` > `2 MiB`). |
| `POST` | `/projects/{project_id}/test-cases/import-json` | Write Member | Import JSON (`?atomic=true\|false&duplicate_strategy=skip\|create_new`); rolls back entire batch on invalid items when `atomic=true` (`400`). |
| `GET` | `/projects/{project_id}/test-cases/export.csv` | Member | Export project/filtered CSV (`?suite_id=...&ids=...`, formula-injection neutralized). |
| `POST` | `/projects/{project_id}/test-cases/import-csv` | Write Member | Import CSV (`text/plain`, `2 MiB` cap), auto-create missing suites, report per-row errors. |

### 2.5 Test Runs, Results & Artifacts *(Implemented in Phase 5–6)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/projects/{project_id}/runs` | Member | Queue individual, suite, or batch run asynchronously (`202 Accepted`). Supports `step_timeout_seconds` (1–30), `run_timeout_seconds` (5–120), `headless`. |
| `GET` | `/projects/{project_id}/runs` | Member | List historical runs (paginated, filterable by `status` / `suite_id`). |
| `GET` | `/runs/{run_id}` | Member | Get live execution status, counts (`passed_count`, `failed_count`, `skipped_count`), and `duration_ms`. |
| `GET` | `/runs/{run_id}/results` | Member | List per-test results with expected vs. actual output, error messages, and artifact IDs. |
| `POST` | `/runs/{run_id}/cancel` | Member | Request cooperative cancellation of a `queued` or `running` execution. |
| `POST` | `/runs/{run_id}/retry-failed` | Member | Queue a new run (`202 Accepted`) containing only `failed`/`error` cases from a prior run. |
| `GET` | `/runs/{run_id}/events` | Member | **Server-Sent Events (`text/event-stream`, `FR-043`)** live monitoring stream (Bearer header auth, never URL query secrets). Emits `run.started`, `case.started`, `step.progress`, `case.completed`, `run.failure`, `run.log`, `run.cancelled`, `run.completed`, plus `: heartbeat` comments every `15s`. Supports `Last-Event-ID` replay from a bounded ring buffer (`256` events), redacts sensitive strings, sends DB snapshot for post-restart completed runs, and never interrupts execution when clients disconnect. |
| `GET` | `/artifacts/{artifact_id}` | Member | Authorized, path-traversal-protected download/inline view of PNG screenshot or log artifacts (`403` for non-members). |

### 2.5b API Testing Module — Postman-Inspired *(Implemented)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET/POST` | `/projects/{project_id}/api-collections` | Member | List or create API request collections (`409` on duplicate name). |
| `DELETE` | `/api-collections/{collection_id}` | Member | Delete collection (saved requests remain ungrouped). |
| `GET/POST` | `/projects/{project_id}/api-requests` | Member | List or save reusable API requests (raw Bearer/API-key secrets stripped before DB persistence). |
| `DELETE` | `/api-requests/{request_id}` | Member | Delete saved API request. |
| `POST` | `/projects/{project_id}/api-testing/execute` | Member | Execute `GET`/`POST`/`PUT`/`PATCH`/`DELETE` via shared `URLGuard` + `1 MiB` response cap + timeout (`1–30 s`), evaluate all 5 assertions (`status_code`, `response_time_ms`, `json_key`, `body_contains`, `content_type`), and persist sanitized history. |
| `GET` | `/projects/{project_id}/api-history` | Member | List sanitized API request execution history (newest first). |
| `POST` | `/projects/{project_id}/api-testing/save-as-test-case` | Member | Convert any API request + assertions into a real automated `test_cases` record executable by TestFlow's automated engine, reports & analytics. |

### 2.5c Web Automation Module — Low-Code Playwright *(Implemented)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/web-automation/actions` | Public / Auth | Return the validated low-code action catalog (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, `screenshot`) and supported browser engines (`chromium`, `firefox`, `webkit`) with executable availability and installation notes. |
| `POST` | `/projects/{project_id}/web-automation/validate` | Member | Validate ordered web steps against the action allowlist, required fields, `timeout_ms` bounds (`500–30000 ms`), `URLGuard`, and authorized project origin. |
| `POST` | `/projects/{project_id}/web-automation/execute` | Member | Validate and queue an isolated Playwright run (`202 Accepted`) for a saved `type="web"` test case, producing step-by-step telemetry, per-step duration, PNG screenshots (explicit & on failure), and console logs. |

### 2.6 Defects *(Implemented)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/defects/lifecycle` | Public | Return canonical states (`new` → `open` → `in_progress` → `resolved` → `retest` → `closed` + `reopened`) and allowed transition map. |
| `GET` | `/projects/{project_id}/defects` | Member | List/filter defects (`status`, `severity`, `priority`, `assigned_to` incl. `unassigned`, `search`, paginated). |
| `POST` | `/projects/{project_id}/defects` | Member | Create defect in `new` state with unique `{KEY}-BUG-{NNN}` code, expected/actual behaviour, steps, and optional case/run links. |
| `GET` | `/results/{result_id}/defect-draft` | Member | Read-only auto-draft preview from a failed/errored test result (requires confirmation before creation). |
| `POST` | `/results/{result_id}/create-defect` | Member | Confirm and persist defect from failed result, optionally copying failure screenshots into `defect_attachments`. |
| `GET` | `/defects/{defect_id}` | Member | Full defect detail with comments, screenshot attachments, linked case/run, and `activity_logs` history. |
| `PATCH` | `/defects/{defect_id}` | Member | Update metadata/assignee/links (cannot bypass lifecycle state machine). |
| `POST` | `/defects/{defect_id}/transition` | Member | Validate & apply `DefectStateMachine` transition (`409` on invalid jump) with optional transition comment. |
| `DELETE` | `/defects/{defect_id}` | Member | Delete defect and clean up attachment files safely. |
| `POST` | `/defects/{defect_id}/comments` | Member | Add comment and record audit entry. |
| `POST` | `/defects/{defect_id}/attachments` | Member | Upload PNG/JPEG/WebP screenshot (magic-byte validated, `5 MiB` cap, UUID filename). |
| `GET` | `/defect-attachments/{attachment_id}` | Member | Authorized inline download (`403` for non-members, path-traversal protected). |
| `DELETE` | `/defect-attachments/{attachment_id}` | Member | Delete attachment record and file safely. |

### 2.7 AI Test Case Generation — Gemini API *(Audited & Upgraded `v1.5.0`)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/ai/status` | Public | Report AI readiness (`configured`, default model `gemini-helium`, `sdk_version`, `api_surface: "interactions_v1"`, `supported_techniques`, `supported_scenarios`, `default_model_note`, rate limits) without ever exposing `GEMINI_API_KEY`. |
| `POST` | `/projects/{project_id}/ai/generate-test-cases` | Write Member | Accepts `software_requirement` / `user_story` / `feature_description` / `acceptance_criteria` / `api_spec`, optional `requirement_ids` (same-project validated `400`), all 4 scenarios (`positive`, `negative`, `boundary`, `edge_case`), and 4 strategies (`equivalence_partitioning`, `boundary_value_analysis`, `decision_table`, `state_transition`). Enforces per-user rate limit (`429` + `Retry-After`), calls Gemini Interactions API (`v1`, `store=False`, flat JSON schema), validates strict Pydantic output, computes live duplicate matches, and maps errors cleanly (`503` unconfigured/model/outage, `502` auth/malformed, `504` timeout, `429` quota). |
| `GET` | `/projects/{project_id}/ai/jobs` | Write Member | List persisted AI generation job history with live `duplicate_matches` / `duplicate_count` (newest first; `403` for `viewer`). |
| `POST` | `/ai/jobs/{job_id}/accept` | Write Member | Save human-reviewed/edited drafts as manual `DRAFT` test cases (`source="ai_generated"`, `type="manual"`, `execution_type="manual"`, `status="draft"`). Supports `duplicate_strategy` (`skip` \| `create_new`) and auto-links `requirement_ids` / draft `requirement_codes` in `requirement_test_cases`. Never auto-executed. |

### 2.8 Analytics, Reports & Activity Logs *(Implemented — Zero Mock Data)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/analytics/summary` | Auth | Live DB aggregations across authorized projects (`?project_id`, `suite_id`, `category`, `status`, `date_from`, `date_to`), returning KPIs, daily trends, project quality trends, defect severity counts, honest `requirements_coverage`, recent results & exact metric formulas. |
| `POST` | `/reports/generate` | Member | Build & persist an immutable QA report snapshot (`format`: `pdf` or `csv`) from real DB records matching selected filters. |
| `GET` | `/reports` | Auth | List generated report snapshots for accessible projects. |
| `GET` | `/reports/{report_id}/download?format=pdf\|csv` | Member | Stream ReportLab A4 **PDF** or formula-safe **CSV** report (`403` for non-members). |
| `GET` | `/activity-logs` | Auth | Paginated, searchable, entity-filterable audit log (`admin` sees all; members see their own). |

### 2.9 Requirements Management & Traceability Matrix (`RTM`) *(Implemented — Migration `0009`)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/projects/{project_id}/requirements` | Member | Paginated list of project requirements (`?category`, `moscow`, `status`, `priority`, `owner_id`, `search`). |
| `POST` | `/projects/{project_id}/requirements` | Member | Create FR/NFR requirement (auto-generates `{KEY}-FR-{NNN}` / `{KEY}-NFR-{NNN}` when `code` omitted; `409` on duplicate code; optional `test_case_ids`). |
| `GET` | `/requirements/{requirement_id}` | Member | Retrieve requirement detail with linked test cases. |
| `PATCH` | `/requirements/{requirement_id}` | Member | Update requirement metadata (title, description, category, acceptance criteria, priority, MoSCoW, status, version, owner). |
| `DELETE` | `/requirements/{requirement_id}` | Member | Delete requirement and its RTM join links (preserves linked test cases). |
| `POST` | `/requirements/{requirement_id}/test-cases` | Member | Link one or more same-project test cases (`400` on cross-project attempt). |
| `DELETE` | `/requirements/{requirement_id}/test-cases/{test_case_id}` | Member | Unlink a test case from a requirement. |
| `GET` | `/test-cases/{case_id}/requirements` | Member | List requirements linked to a test case (bidirectional lookup). |
| `PUT` | `/test-cases/{case_id}/requirements` | Member | Sync linked requirements for a test case (`400` on cross-project attempt). |
| `GET` | `/projects/{project_id}/requirements/matrix` | Member | Full RTM trace chain (`Requirement → Test Case → Test Run → Test Result → Defect`), strict verification status, portfolio summary KPIs, and metric definitions. Active denominator excludes `status = 'deprecated'`. |
| `GET` | `/projects/{project_id}/requirements/matrix/export.csv` | Member | Formula-safe CSV export of summary KPIs and filtered RTM rows. |
| `GET` | `/projects/{project_id}/requirements/matrix/export.pdf` | Member | Landscape A4 ReportLab PDF export of KPIs, strict verification policy, and filtered RTM table. |

### 2.10 Manual Test Execution (`Manual Execution`) *(Implemented — Migration `0010`)*
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/projects/{project_id}/manual-sessions` | Member | Start a manual test session for a test case (optionally linked to a `test_run_id`/`test_result_id` from a mixed batch run). Creates synthetic `manual_verify` step when the test case has zero predefined steps. |
| `GET` | `/projects/{project_id}/manual-sessions` | Member | Paginated list of manual execution sessions (`?test_case_id`, `status`, `final_result`, `page`, `page_size`). |
| `GET` | `/manual-sessions/{session_id}` | Member | Full session detail including preconditions snapshot, live active duration, step results, evidence attachments, and computed final result preview. |
| `PATCH` | `/manual-sessions/{session_id}/steps/{step_id}` | Member | Record step outcome (`pending`/`passed`/`failed`/`blocked`/`skipped`), tester-entered actual result, and step notes. |
| `PATCH` | `/manual-sessions/{session_id}/notes` | Member | Save overall manual execution session notes. |
| `POST` | `/manual-sessions/{session_id}/pause` | Member | Pause active session and accumulate active elapsed milliseconds (excluding future idle time). |
| `POST` | `/manual-sessions/{session_id}/resume` | Member | Resume a paused session and reset `last_resumed_at`. |
| `POST` | `/manual-sessions/{session_id}/cancel` | Member | Cancel an active/paused session without recording a false pass. |
| `POST` | `/manual-sessions/{session_id}/complete` | Member | Complete session deterministically (`failed > blocked > passed (0 pending) > skipped`; supports `skip_pending`), sync linked `TestResult` & parent `TestRun` (`pending_manual → completed/failed`), and propagate to RTM/Analytics/Reports. |
| `POST` | `/manual-sessions/{session_id}/retest` | Member | Start a new manual session linked via `retest_of_session_id` preserving full execution history. |
| `POST` | `/manual-sessions/{session_id}/evidence` | Member | Upload PNG/JPEG/WebP screenshot evidence via raw body + `X-Filename` / `Content-Type` headers + optional `?step_result_id=` (magic-byte validated, `5 MiB` cap, UUID path). |
| `GET` | `/manual-evidence/{evidence_id}` | Member | Authorized inline download of manual evidence attachment (`403` for non-members, path-traversal protected). |
| `DELETE` | `/manual-evidence/{evidence_id}` | Member | Delete manual evidence record and underlying file safely. |
| `POST` | `/manual-sessions/{session_id}/steps/{step_id}/create-defect` | Member | Create a linked defect directly from a `failed` or `blocked` manual step, auto-copying step evidence to `defect_attachments`. |

### 2.11 Scheduled Test Execution (`FR-026`, Migration `0012_scheduled_runs`)
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/schedules/timezones` | Public | Return curated IANA timezones supported across Windows and Linux (`zoneinfo` + fixed-offset fallback). |
| `GET` | `/projects/{project_id}/schedules` | Member | List project schedules (supports `?enabled=true\|false`; `viewer` read-only allowed). |
| `POST` | `/projects/{project_id}/schedules` | Write Member | Create schedule for an automated `test_case` or `suite` (`once`, `daily`, `weekly`, `interval`, `cron`; rejects manual-only targets `400`, invalid cron/tz/past `run_at` `422`). |
| `GET` | `/schedules/{schedule_id}` | Member | Retrieve schedule configuration, `next_run_at`, `last_run_at`, `missed_run_count`, and `last_status`. |
| `PATCH` | `/schedules/{schedule_id}` | Write Member | Update schedule rule, timezone, policies, timeouts, or target; recomputes `next_run_at`. |
| `POST` | `/schedules/{schedule_id}/toggle` | Write Member | Enable or disable a schedule (`enabled=false` clears `next_run_at`; `enabled=true` recomputes it). |
| `POST` | `/schedules/{schedule_id}/run-now` | Write Member | Manually trigger an immediate run (`trigger_source="manual"`) without shifting `next_run_at`. |
| `GET` | `/schedules/{schedule_id}/history` | Member | Retrieve `schedule_execution_logs` (triggers, overlap skips, missed-run skips, catch-ups). |
| `DELETE` | `/schedules/{schedule_id}` | Write Member | Delete schedule and its execution logs (preserves historical `test_runs`). |

## Cross-browser run options

POST /api/v1/projects/{project_id}/runs accepts the following example with a real suite UUID substituted. POST /api/v1/projects/{project_id}/web-automation/execute accepts the same browsers array with test_case_id and optional run_name instead of suite_id and name.

```json
{
  "name": "Checkout comparison",
  "suite_id": "11111111-1111-4111-8111-111111111111",
  "browsers": [
    {"browser":"chromium","width":1280,"height":720,"headless":true},
    {"browser":"firefox","width":1280,"height":720,"headless":true},
    {"browser":"webkit","width":1280,"height":720,"headless":true}
  ]
}
```

Alternatively send a single browser string, e.g. `"browser":"firefox"`. Omission defaults to Chromium. Width and height are integers from 240 through 2560. Per-profile headless overrides the request default (true). Unknown or duplicate engines, empty arrays, conflicting selections and over 50 expanded attempts return 422. Missing requested binaries return 503. GET /runs/{run_id}/results exposes actual_output.browser, actual_output.profile and the measured actual_output.viewport when available. GET /analytics/summary and generated report snapshots include browser_comparison.
