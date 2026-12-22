# Quality Metrics & Reporting Specification — TestFlow

**Last Updated:** 2026-12-22  
**Data Policy:** All metrics are calculated live from persisted database tables (`projects`, `test_cases`, `test_runs`, `test_results`, `defects`, `activity_logs`). **No code coverage, requirements coverage, or synthetic quality scores are ever fabricated.**

---

## 1. Exact Metric Definitions

| Metric Key | Display Name | Formula / Calculation | Edge Case (`0` rows) |
| :--- | :--- | :--- | :--- |
| `total_projects` | Total Projects | Count of accessible `projects` rows matching the user's membership (all rows for `admin`). | `0` |
| `total_test_cases` | Total Test Cases | Count of `test_cases` rows matching `project_id`, `suite_id`, and `category` filters. | `0` |
| `total_test_runs` | Total Test Runs | Count of `test_runs` rows matching `project_id`, `suite_id`, and date-range filters. | `0` |
| `total_test_executions` | Total Test Executions | Count of `test_results` rows matching all active filters. | `0` |
| `passed_tests` | Passed Tests | Count of filtered `test_results` where `status = 'passed'`. | `0` |
| `failed_tests` | Failed Tests | Count of filtered `test_results` where `status = 'failed'`. | `0` |
| `error_tests` | Error Tests | Count of filtered `test_results` where `status = 'error'` (timeout, blocked target, invalid step). | `0` |
| `skipped_tests` | Skipped Tests | Count of filtered `test_results` where `status = 'skipped'`. | `0` |
| `test_pass_percentage` | Test Pass Percentage | `round((passed / (passed + failed + error)) * 100, 1)` — skipped tests are excluded from the denominator so unrun manual tests do not artificially depress pass rate. | `null` (`N/A`) |
| `open_defects` | Open Defects | Count of `defects` in active statuses: `new`, `open`, `in_progress`, `retest`, or `reopened`. (`resolved` and `closed` are excluded.) | `0` |
| `defects_by_severity` | Defects by Severity | Grouped counts across `critical`, `high`, `medium`, and `low` within filtered projects and date range. | All zeros |
| `average_execution_duration_ms` | Avg Execution Duration | Arithmetic mean of `test_results.duration_ms` across filtered executions, rounded to 1 decimal. | `0.0 ms` |
| `execution_coverage_pct` | Test Case Execution Coverage | `round((distinct test_case_id in filtered test_results / total_test_cases) * 100, 1)`. | `null` (`N/A`) |
| `automation_coverage_pct` | Automation Coverage | `round((test_cases where execution_type = 'automated' / total_test_cases) * 100, 1)`. | `null` (`N/A`) |
| `requirements_coverage` | Requirements Coverage | Explicitly returned as `{ available: false, percentage: null }` because no requirements traceability table is linked in this release. | `Unavailable` |

---

## 2. Exported Report Contents (PDF & CSV)

Generated reports store an immutable JSON snapshot inside the `reports` table (`format` constrained to `json | csv | html | pdf`) and stream formatted downloads via `GET /api/v1/reports/{report_id}/download?format=pdf|csv`:

1. **Project information:** Report code (`{KEY}-RPT-{NNN}`), title, project name/key, base URL, and UTC generation timestamp.
2. **Execution summary:** Exact KPI table matching Section 1 above.
3. **Defect summary:** Counts grouped by severity (`critical`, `high`, `medium`, `low`) plus total open defects.
4. **Failed & errored test cases:** Dedicated section highlighting code, title, status, and error message.
5. **Detailed test results:** Full table of run name, case code, title, category, status, duration (`ms`), and error message.
6. **Integrity notice:** Explains the Pass % formula and states no coverage scores are fabricated.

- **PDF Engine:** Pure-Python **ReportLab** (`A4`, styled tables, clean typography).
- **CSV Security:** Neutralizes spreadsheet formula injection (`=`, `+`, `-`, `@`, `\t`, `\r` prefixed with `'`).

