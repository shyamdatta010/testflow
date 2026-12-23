import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../app/AuthContext";
import { NotificationProvider } from "../components/ui";
import { AnalyticsPage } from "../features/analytics/AnalyticsPage";
import { RequirementsPage } from "../features/requirements/RequirementsPage";

const MOCK_USER = {
  id: "u-1",
  email: "tester@demo.testflow.org",
  full_name: "RTM Tester",
  role: "admin" as const,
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

function makeJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function wrap(ui: React.ReactElement) {
  return render(
    <NotificationProvider>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </NotificationProvider>,
  );
}

describe("Requirements & Traceability Matrix UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows honest sign-in gate when unauthenticated", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(makeJson({}, 401));
    wrap(<RequirementsPage />);
    expect(await screen.findByText("Sign in to view Requirements & RTM")).toBeInTheDocument();
  });

  it("renders live RTM metrics, trace chain modal, and requirements manager CRUD", async () => {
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
      if (url.includes("/projects/p-1/members")) return makeJson([]);
      if (url.includes("/projects/p-1/test-cases")) {
        return makeJson({ items: [], total: 0, page: 1, page_size: 100 });
      }
      if (url.includes("/projects/p-1/requirements/matrix")) {
        return makeJson({
          project_id: "p-1",
          project_key: "SHOP",
          project_name: "Demo Shop",
          generated_at: "2026-12-23T00:00:00Z",
          summary: {
            total_requirements: 2,
            deprecated_count: 1,
            wont_have_count: 0,
            with_linked_tests_count: 1,
            executed_requirements_count: 1,
            verified_requirements_count: 1,
            untested_requirements_count: 1,
            failing_requirements_count: 0,
            unresolved_defect_requirements_count: 0,
            test_design_coverage_pct: 50.0,
            execution_coverage_pct: 50.0,
            verification_coverage_pct: 50.0,
            denominator_note: "Denominator = active requirements.",
          },
          rows: [
            {
              requirement_id: "r-1",
              project_id: "p-1",
              code: "SHOP-FR-001",
              title: "User login flow",
              description: "Allows valid login",
              category: "functional",
              acceptance_criteria: "Shows welcome banner",
              priority: "critical",
              moscow: "must_have",
              status: "implemented",
              version: "1.0",
              owner_id: "u-1",
              owner_name: "RTM Tester",
              linked_test_cases: [
                {
                  id: "tc-1",
                  code: "SHOP-TC-001",
                  title: "Login smoke",
                  type: "web",
                  execution_type: "automated",
                  priority: "high",
                  status: "active",
                  latest_result: {
                    id: "res-1",
                    test_run_id: "run-1",
                    run_name: "Smoke Run",
                    run_status: "completed",
                    status: "passed",
                    duration_ms: 420,
                    executed_at: "2026-12-23T00:00:00Z",
                    error_message: null,
                  },
                  defects: [],
                },
              ],
              linked_defects: [],
              latest_execution_summary: "1/1 exec · 1 passed",
              coverage_status: "fully_executed",
              verification_status: "verified",
            },
          ],
          metric_definitions: [
            {
              key: "requirements_verification_coverage_pct",
              label: "Requirements Verification Coverage",
              formula: "all linked tests passed & 0 unresolved defects",
            },
          ],
        });
      }
      if (url.includes("/projects/p-1/requirements") && method === "POST") {
        return makeJson(
          {
            id: "r-2",
            project_id: "p-1",
            code: "SHOP-NFR-001",
            title: "Mobile viewport",
            description: "Zero overflow",
            category: "non_functional",
            acceptance_criteria: "scrollWidth <= innerWidth",
            priority: "medium",
            moscow: "should_have",
            status: "approved",
            version: "1.0",
            owner_id: "u-1",
            owner_name: "RTM Tester",
            created_by: "u-1",
            linked_test_case_count: 0,
            linked_test_cases: [],
            created_at: "2026-12-23T00:00:00Z",
            updated_at: "2026-12-23T00:00:00Z",
          },
          201,
        );
      }
      if (url.includes("/projects/p-1/requirements")) {
        return makeJson({
          items: [
            {
              id: "r-1",
              project_id: "p-1",
              code: "SHOP-FR-001",
              title: "User login flow",
              description: "Allows valid login",
              category: "functional",
              acceptance_criteria: "Shows welcome banner",
              priority: "critical",
              moscow: "must_have",
              status: "implemented",
              version: "1.0",
              owner_id: "u-1",
              owner_name: "RTM Tester",
              created_by: "u-1",
              linked_test_case_count: 1,
              linked_test_cases: [],
              created_at: "2026-12-23T00:00:00Z",
              updated_at: "2026-12-23T00:00:00Z",
            },
          ],
          total: 1,
          page: 1,
          page_size: 200,
        });
      }
      if (url.includes("/projects")) {
        return makeJson({ items: [MOCK_PROJECT], total: 1, page: 1, page_size: 50 });
      }
      return makeJson({});
    });

    wrap(<RequirementsPage />);
    expect(await screen.findByText("SHOP-FR-001")).toBeInTheDocument();
    expect(screen.getByText("SHOP-TC-001")).toBeInTheDocument();
    expect(screen.getAllByText("Verified").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Test-Design (1/2)")).toBeInTheDocument();

    // Open Traceability Chain modal
    fireEvent.click(screen.getByRole("button", { name: "Trace" }));
    expect(await screen.findByText("Traceability Chain — SHOP-FR-001")).toBeInTheDocument();
    expect(screen.getByText("Smoke Run")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));

    // Create new requirement
    fireEvent.click(screen.getByRole("button", { name: "New Requirement" }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Mobile viewport" } });
    fireEvent.click(screen.getByRole("button", { name: "Create Requirement" }));
    await waitFor(() => expect(screen.getByText("Created SHOP-NFR-001")).toBeInTheDocument());
  });

  it("AnalyticsPage displays live RTM Requirements Coverage card instead of Unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/auth/refresh")) {
        return makeJson({
          access_token: "tok",
          token_type: "bearer",
          expires_at: "2026-12-23T02:00:00Z",
          user: MOCK_USER,
        });
      }
      if (url.includes("/analytics/summary")) {
        return makeJson({
          generated_at: "2026-12-23T00:00:00Z",
          total_projects: 1,
          total_test_cases: 2,
          total_test_runs: 1,
          total_test_executions: 2,
          passed_tests: 1,
          failed_tests: 1,
          error_tests: 0,
          skipped_tests: 0,
          test_pass_percentage: 50.0,
          open_defects: 1,
          defects_by_severity: [],
          average_execution_duration_ms: 100,
          execution_trends: [],
          project_quality_trends: [],
          requirements_coverage: {
            available: true,
            percentage: 50.0,
            note: "Live DB",
            execution_coverage_pct: 100.0,
            automation_coverage_pct: 50.0,
            total_requirements: 4,
            verified_requirements_count: 2,
            req_test_design_coverage_pct: 75.0,
            req_execution_coverage_pct: 75.0,
            req_verification_coverage_pct: 50.0,
            untested_requirements_count: 1,
            failing_requirements_count: 1,
          },
          recent_results: [],
          metric_definitions: [],
        });
      }
      return makeJson({ items: [MOCK_PROJECT], total: 1, page: 1, page_size: 50 });
    });

    wrap(<AnalyticsPage />);
    expect(await screen.findByText("Live DB")).toBeInTheDocument();
    expect(screen.getByText(/50% verified \(2\/4\)/)).toBeInTheDocument();
    expect(screen.queryByText("Unavailable")).not.toBeInTheDocument();
  });
});

