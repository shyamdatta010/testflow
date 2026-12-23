import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../app/AuthContext";
import { NotificationProvider } from "../components/ui";
import { TestExecutionPage } from "../features/test-execution/TestExecutionPage";

const MOCK_USER = {
  id: "u-1",
  email: "tester@demo.testflow.org",
  full_name: "Manual Tester",
  role: "tester" as const,
  is_active: true,
  created_at: "2026-12-23T00:00:00Z",
  updated_at: "2026-12-23T00:00:00Z",
};

const MOCK_PROJECT = {
  id: "p-1",
  name: "Demo Shop",
  key: "SHOP",
  description: "Demo",
  base_url: "http://127.0.0.1:8001",
  status: "active" as const,
  created_by: "u-1",
  created_at: "2026-12-23T00:00:00Z",
  updated_at: "2026-12-23T00:00:00Z",
};

const MOCK_SESSION = {
  id: "ms-1",
  project_id: "p-1",
  test_case_id: "tc-man",
  test_case_code: "SHOP-TC-006",
  test_case_title: "Manual accessibility check",
  test_run_id: null,
  test_result_id: null,
  retest_of_session_id: null,
  tester_id: "u-1",
  tester_name: "Manual Tester",
  status: "in_progress" as const,
  final_result: null,
  computed_duration_ms: 4000,
  step_count: 1,
  completed_step_count: 0,
  started_at: "2026-12-23T00:00:00Z",
  paused_at: null,
  completed_at: null,
  created_at: "2026-12-23T00:00:00Z",
  preconditions_snapshot: "User is logged in.",
  expected_result_snapshot: "Focus ring visible on all buttons.",
  notes: "",
  accumulated_duration_ms: 0,
  resumed_at: "2026-12-23T00:00:00Z",
  computed_final_result: "skipped",
  step_results: [
    {
      id: "st-1",
      session_id: "ms-1",
      test_step_id: null,
      step_order: 1,
      action: "Tab across login form",
      selector: "",
      input_value: "",
      expected_result: "Visible focus ring",
      actual_result: "",
      status: "pending" as const,
      notes: "",
      executed_at: null,
    },
  ],
  evidence_attachments: [],
  final_result_rule: "1) failed > 2) blocked > 3) passed (0 pending) > 4) skipped.",
};

function makeJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Manual Test Execution UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows Pending Manual badge on mixed run and runs interactive manual session", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = init?.method ?? "GET";
      if (url.includes("/auth/refresh")) {
        return makeJson({
          access_token: "tok",
          token_type: "bearer",
          expires_at: "2026-12-23T02:00:00Z",
          user: MOCK_USER,
        });
      }
      if (url.includes("/projects/p-1/suites")) {
        return makeJson({ items: [], total: 0, page: 1, page_size: 100 });
      }
      if (url.includes("/projects/p-1/test-cases")) {
        return makeJson({
          items: [
            {
              id: "tc-man",
              project_id: "p-1",
              suite_id: null,
              suite_name: null,
              code: "SHOP-TC-006",
              title: "Manual accessibility check",
              description: "",
              type: "manual",
              category: "functional",
              execution_type: "manual",
              priority: "medium",
              status: "active",
              tags: [],
              source: "manual",
              preconditions: "User is logged in.",
              expected_result: "Focus ring visible on all buttons.",
              request_config: null,
              created_by: "u-1",
              created_at: "2026-12-23T00:00:00Z",
              updated_at: "2026-12-23T00:00:00Z",
              steps: [],
            },
          ],
          total: 1,
          page: 1,
          page_size: 100,
        });
      }
      if (url.includes("/projects/p-1/runs")) {
        return makeJson({
          items: [
            {
              id: "run-mix",
              project_id: "p-1",
              suite_id: null,
              name: "Mixed Suite Run",
              trigger_type: "manual",
              environment_url: "http://127.0.0.1:8001",
              status: "pending_manual",
              total_count: 2,
              passed_count: 1,
              flaky_count: 0,
              failed_count: 0,
              skipped_count: 1,
              duration_ms: 400,
              started_at: "2026-12-23T00:00:00Z",
              finished_at: "2026-12-23T00:00:00Z",
              created_at: "2026-12-23T00:00:00Z",
              triggered_by: "u-1",
            },
          ],
          total: 1,
          page: 1,
          page_size: 10,
        });
      }
      if (url.includes("/runs/run-mix/results")) {
        return makeJson([
          {
            id: "res-man",
            test_run_id: "run-mix",
            test_case_id: "tc-man",
            test_case_code: "SHOP-TC-006",
            test_case_title: "Manual accessibility check",
            status: "skipped",
            duration_ms: 0,
            error_message: null,
            actual_output: {
              manual_pending: true,
              expected: "Focus ring visible",
              actual: "Awaiting manual tester execution",
            },
            executed_at: "2026-12-23T00:00:00Z",
            artifacts: [],
          },
        ]);
      }
      if (url.includes("/projects/p-1/manual-sessions") && method === "POST") {
        return makeJson(MOCK_SESSION, 201);
      }
      if (url.includes("/projects/p-1/manual-sessions")) {
        return makeJson({ items: [], total: 0, page: 1, page_size: 10 });
      }
      if (url.includes("/manual-sessions/ms-1/steps/st-1")) {
        return makeJson({
          ...MOCK_SESSION,
          computed_final_result: "passed",
          step_results: [{ ...MOCK_SESSION.step_results[0], status: "passed" }],
        });
      }
      if (url.includes("/manual-sessions/ms-1/complete")) {
        return makeJson({
          ...MOCK_SESSION,
          status: "completed",
          final_result: "passed",
          step_results: [{ ...MOCK_SESSION.step_results[0], status: "passed" }],
        });
      }
      if (url.includes("/projects")) {
        return makeJson({ items: [MOCK_PROJECT], total: 1, page: 1, page_size: 50 });
      }
      return makeJson({});
    });

    render(
      <NotificationProvider>
        <AuthProvider>
          <MemoryRouter>
            <TestExecutionPage />
          </MemoryRouter>
        </AuthProvider>
      </NotificationProvider>,
    );

    expect(await screen.findByText("Pending Manual")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Mixed Suite Run"));
    expect(await screen.findByText("Awaiting Manual")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Execute Manually" }));

    expect(await screen.findByText("Manual Session — SHOP-TC-006")).toBeInTheDocument();
    expect(screen.getByText("User is logged in.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "passed" }));
    await waitFor(() =>
      expect(screen.getAllByText(/^passed$/i).length).toBeGreaterThanOrEqual(2),
    );
    fireEvent.click(screen.getByRole("button", { name: "Complete Session" }));
    expect(await screen.findByText("Manual session completed: PASSED")).toBeInTheDocument();
  });
});
