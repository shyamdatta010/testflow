# Defect Lifecycle & Tracking Guide — TestFlow

**Last Updated:** 2026-12-22  
**Module:** Defect Tracking (`backend/app/services/defect_state_machine.py`, `defect_service.py`, `frontend/src/features/bug-tracker/BugTrackerPage.tsx`)

---

## 1. Canonical Defect Lifecycle

```text
New → Open → In Progress → Resolved → Retest → Closed
                              │          │        │
                              ▼          ▼        ▼
                           Reopened  Reopened  Reopened
                              │
                              └──→ Open | In Progress
```

Every transition is strictly validated by `DefectStateMachine` on the backend. Invalid jumps (for example `New → Closed` or `Open → Resolved`) return **`409 Conflict`** with the allowed next states. Direct status edits via `PATCH /defects/{id}` are disallowed so lifecycle integrity is always enforced.

### Allowed Transitions Matrix

| Current Status | Allowed Next Statuses | Typical Trigger / Meaning |
| :--- | :--- | :--- |
| `new` (`New`) | `open` | Newly filed bug (manual or user-confirmed from failed run) awaiting triage. |
| `open` (`Open`) | `in_progress` | Triaged, confirmed, and picked up by the assigned developer. |
| `in_progress` (`In Progress`) | `resolved` | Code fix implemented and ready for QA verification. |
| `resolved` (`Resolved`) | `retest`, `reopened` | Ready for QA retest, or immediately reopened if incomplete. |
| `retest` (`Retest`) | `closed`, `reopened` | Re-test passed → `closed`; re-test failed → `reopened`. |
| `reopened` (`Reopened`) | `open`, `in_progress` | Failed retest or regression; re-enters triage or active fixing. |
| `closed` (`Closed`) | `reopened` | Verified closed; can still be reopened if the bug recurs later. |

---

## 2. Human-in-the-Loop Defect Creation from Failed Runs

TestFlow never files duplicate noise bugs automatically without user review:

1. From **Test Execution**, a tester clicks **Create Defect** on any `failed` or `error` result.
2. The UI calls `GET /api/v1/results/{result_id}/defect-draft` (read-only; writes zero rows). It pre-fills title, description, steps to reproduce (from test steps or API `request_config`), expected vs. actual behavior, suggested severity/priority, linked `test_case_id` / `test_run_id` / `test_result_id`, and available failure screenshot IDs.
3. The tester reviews/edits the draft inside a confirmation modal and clicks **Confirm & Create Defect**.
4. Only then does `POST /api/v1/results/{result_id}/create-defect` persist the new `Defect` (in `new` status with a unique `{KEY}-BUG-{NNN}` code), optionally copy failure screenshots into `defect_attachments`, and record a `defect.created_from_result` entry in `activity_logs`.

---

## 3. Security Controls for Attachments & Authorization

- **Project isolation:** All defect, comment, attachment, and draft endpoints authorize membership via `ProjectService.get_project_authorized` (`403 Forbidden` for outsiders).
- **Safe uploads:** Screenshot attachments accept only `image/png`, `image/jpeg`, and `image/webp`, verify **magic-byte signatures**, enforce a **5 MiB size limit**, store files under random UUID filenames inside `artifact_storage_dir/defects/`, and guard downloads against path traversal (`is_relative_to(storage_root)`).
- **Audit trail:** Creation, updates, status transitions, comments, and attachment uploads/deletions are persisted in `activity_logs` and displayed inside each defect's Activity History panel.

