# Test Case Import & Export User Guide — TestFlow (`v1.4.0`)

TestFlow supports **both versioned JSON (`schema_version: "1.0"`) and CSV** test case import and export (`FR-016`, `QA-BUG-007`).

---

## 1. Supported Scopes & Formats

| Scope | Format | Endpoint | Allowed Roles |
| :--- | :---: | :--- | :--- |
| **Individual Test Case** | JSON | `GET /api/v1/test-cases/{case_id}/export.json` | Admin, Tester, Developer, Viewer (assigned) |
| **Test Suite** | JSON | `GET /api/v1/suites/{suite_id}/export.json` | Admin, Tester, Developer, Viewer (assigned) |
| **Bulk Selected Cases** | JSON | `POST /api/v1/projects/{project_id}/test-cases/export-bulk.json` | Admin, Tester, Developer, Viewer (assigned) |
| **Full Project** | JSON | `GET /api/v1/projects/{project_id}/test-cases/export.json` *(optional `?suite_id=...&ids=...`)* | Admin, Tester, Developer, Viewer (assigned) |
| **Full / Filtered Project** | CSV | `GET /api/v1/projects/{project_id}/test-cases/export.csv` *(optional `?suite_id=...&ids=...`)* | Admin, Tester, Developer, Viewer (assigned) |
| **Preview & Validate JSON** | JSON | `POST /api/v1/projects/{project_id}/test-cases/import-json/preview` | Admin, Tester, Developer *(Viewer `403`)* |
| **Import JSON** | JSON | `POST /api/v1/projects/{project_id}/test-cases/import-json?atomic=true\|false&duplicate_strategy=skip\|create_new` | Admin, Tester, Developer *(Viewer `403`)* |
| **Import CSV** | CSV | `POST /api/v1/projects/{project_id}/test-cases/import-csv` | Admin, Tester, Developer *(Viewer `403`)* |
| **Example Templates** | JSON / CSV | `GET /api/v1/test-cases/templates/json`, `.../csv` | Public / All |

---

## 2. Versioned JSON Schema (`1.0`)

```json
{
  "schema_version": "1.0",
  "format": "testflow.test_cases",
  "exported_at": "2026-12-23T12:00:00+00:00",
  "scope": "bulk",
  "source_project_key": "EXAMPLE",
  "source_suite_name": null,
  "test_case_count": 3,
  "test_cases": [
    {
      "code": "EX-TC-001",
      "title": "Health endpoint returns 200 OK",
      "description": "Validates /health within 500 ms.",
      "suite": "API Smoke Suite",
      "type": "api",
      "category": "smoke",
      "execution_type": "automated",
      "priority": "critical",
      "status": "active",
      "tags": ["api", "smoke"],
      "preconditions": "Target running; zero secrets in file.",
      "expected_result": "HTTP 200 application/json.",
      "request_config": {
        "method": "GET",
        "path": "/health",
        "params": {},
        "headers": { "Accept": "application/json" },
        "body": null,
        "timeout_seconds": 10,
        "assertions": [
          { "type": "status_code", "expected": 200 },
          { "type": "response_time_ms", "expected": 500 }
        ]
      },
      "steps": []
    }
  ]
}
```

### Preserved Fields
- **Metadata:** `title`, `description`, `suite` (auto-created inside the import transaction if missing), `type` (`manual` | `api` | `web`), `category` (`functional` | `regression` | `smoke` | `integration`), `execution_type` (`manual` | `automated`), `priority` (`critical` | `high` | `medium` | `low`), `status` (`draft` | `active` | `deprecated`), `tags`, `preconditions`, `expected_result`.
- **Web Automation:** Ordered `steps` (`step_order`, `action`, `selector`, `input_value`, `expected_value`, `timeout_ms` `500–30000 ms`).
- **API Testing:** `request_config` (`method`, `path`, `params`, sanitized `headers`, `body`, `assertions`, `timeout_seconds` `1–30 s`).

---

## 3. Security, Limits & Validation Guarantees

- **Zero Secrets Exported or Persisted:** Recursively strips sensitive keys (`auth_config`, `password`, `secret`, `api_key`, `token`, `access_token`, `refresh_token`, `bearer`, `cookie`, `credential`, `private_key`), redacts sensitive headers via `sanitize_headers` (`[REDACTED]`), and masks inline token patterns (`Bearer ...`, `AIza...`, `sk-...`, `ghp_...`). Warnings appear in the preview panel whenever redaction occurs.
- **CSV Formula Injection Defense:** Exported CSV cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are neutralized with a leading single quote.
- **Hard Limits:**
  - Maximum upload size: **`2 MiB`** (`413 Payload Too Large` for both JSON and CSV).
  - Maximum test cases per JSON import: **`500`** (`400 Bad Request`).
  - Maximum steps per test case: **`100`**.
- **Strict Action / Method Allowlists:**
  - Web cases only allow TestFlow's 13 validated Playwright actions (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_visible`, `assert_text`, `assert_url`, `assert_title`, `screenshot`). Disallowed actions such as `exec_shell` or `eval` are rejected.
  - API cases only allow `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD` and `timeout_seconds` `1–30`.
- **Atomic Transactions:** With **Atomic (all-or-nothing)** enabled (default), if **any** record fails validation, the entire import rolls back (`400`, zero test cases and zero auto-created suites persisted). Unchecking Atomic imports valid items while reporting invalid entries in the summary.
- **Duplicate Detection:** Matches existing project cases by `code` or case-insensitive `(suite, title)` (including intra-file duplicates). Choose **`Duplicates: Skip`** (default) or **`Duplicates: Create New`**.

---

## 4. UI Walkthrough

1. Open **Test Cases (`/test-cases`)**.
2. **Individual export:** Click the JSON icon button on any test case row.
3. **Suite export:** Open **Test Suites (`/test-suites`)** and click the JSON icon button on any suite row.
4. **Bulk export:** Check the rows you want on **Test Cases**, click **`JSON (N)`**, then choose **`Export Selected (N)`**.
5. **Templates & Import:** Click **`JSON I/O`** to download **JSON Template** or **CSV Template**, choose a `.json` file to trigger automatic **Preview & Validate** (zero writes), inspect counts/warnings/errors, pick duplicate strategy & atomic mode, and click **`Commit JSON Import`**.
6. **CSV:** Direct **`Import CSV`** and **`Export CSV`** buttons remain right next to **`JSON I/O`**.

