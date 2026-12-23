import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NotificationProvider } from "../../components/ui";

let mockAuthState = {
  accessToken: "mock-token",
  isAuthenticated: true,
  isViewer: false,
  user: {
    id: "u-1",
    email: "tester@testflow.org",
    full_name: "Tester",
    role: "tester",
    is_active: true,
  },
};

vi.mock("../../app/AuthContext", () => ({
  useAuth: () => mockAuthState,
}));

const mockListTimezones = vi.fn();
const mockList = vi.fn();
const mockCreate = vi.fn();
const mockToggle = vi.fn();
const mockRunNow = vi.fn();
const mockHistory = vi.fn();
const mockRemove = vi.fn();
const mockListProjects = vi.fn();
const mockListSuites = vi.fn();
const mockListTestCases = vi.fn();

vi.mock("../../lib/schedulesApi", () => ({
  schedulesApi: {
    listTimezones: () => mockListTimezones(),
    list: (...args: unknown[]) => mockList(...args),
    create: (...args: unknown[]) => mockCreate(...args),
    update: vi.fn(),
    toggle: (...args: unknown[]) => mockToggle(...args),
    runNow: (...args: unknown[]) => mockRunNow(...args),
    history: (...args: unknown[]) => mockHistory(...args),
    remove: (...args: unknown[]) => mockRemove(...args),
  },
}));

vi.mock("../../lib/workspaceApi", () => ({
  workspaceApi: {
    listProjects: (...args: unknown[]) => mockListProjects(...args),
    listSuites: (...args: unknown[]) => mockListSuites(...args),
    listTestCases: (...args: unknown[]) => mockListTestCases(...args),
  },
}));

import { ScheduledTestsPage } from "./ScheduledTestsPage";

const SAMPLE_SCHEDULE = {
  id: "sch-1",
  project_id: "p-1",
  created_by: "u-1",
  name: "Nightly Smoke",
  description: "Automated nightly regression",
  target_type: "suite",
  test_case_id: null,
  test_case_code: null,
  test_case_title: null,
  suite_id: "s-1",
  suite_name: "Smoke Suite",
  schedule_type: "daily",
  run_at: null,
  time_of_day: "09:30",
  days_of_week: [],
  interval_minutes: null,
  cron_expression: null,
  timezone_name: "Asia/Kolkata",
  environment_url: "http://127.0.0.1:8000",
  step_timeout_seconds: 15,
  run_timeout_seconds: 90,
  headless: true,
  enabled: true,
  allow_overlap: false,
  missed_run_policy: "skip",
  grace_period_minutes: 15,
  last_run_at: "2026-12-22T04:00:00Z",
  next_run_at: "2026-12-24T04:00:00Z",
  last_run_id: "run-1",
  last_status: "completed",
  missed_run_count: 1,
  total_triggers: 5,
  created_at: "2026-12-20T00:00:00Z",
  updated_at: "2026-12-22T04:00:00Z",
};

function renderPage() {
  return render(
    <MemoryRouter>
      <NotificationProvider>
        <ScheduledTestsPage />
      </NotificationProvider>
    </MemoryRouter>,
  );
}

describe("ScheduledTestsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuthState = { ...mockAuthState, isViewer: false, isAuthenticated: true };
    mockListTimezones.mockResolvedValue(["UTC", "Asia/Kolkata"]);
    mockListProjects.mockResolvedValue({
      items: [{ id: "p-1", key: "SHOP", name: "DemoShop" }],
      total: 1,
    });
    mockListSuites.mockResolvedValue({ items: [{ id: "s-1", name: "Smoke Suite" }], total: 1 });
    mockListTestCases.mockResolvedValue({
      items: [{ id: "tc-1", code: "SHOP-TC-001", title: "Health API" }],
      total: 1,
    });
    mockList.mockResolvedValue([SAMPLE_SCHEDULE]);
    mockRunNow.mockResolvedValue({
      schedule_id: "sch-1",
      outcome: "triggered",
      test_run_id: "run-2",
      detail: "Queued 1 test attempt(s) via manual trigger.",
      next_run_at: "2026-12-24T04:00:00Z",
    });
    mockHistory.mockResolvedValue([
      {
        id: "log-1",
        schedule_id: "sch-1",
        project_id: "p-1",
        test_run_id: "run-1",
        trigger_source: "scheduled",
        outcome: "triggered",
        scheduled_for: "2026-12-22T04:00:00Z",
        executed_at: "2026-12-22T04:00:05Z",
        detail: "Queued 1 test attempt(s) via scheduled trigger.",
      },
    ]);
  });

  it("renders schedules, triggers Run Now, and opens Execution History", async () => {
    renderPage();

    expect(await screen.findByText("Nightly Smoke")).toBeInTheDocument();
    expect(screen.getByText("1 missed")).toBeInTheDocument();
    expect(screen.getByText("Daily at 09:30")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Run Nightly Smoke now" }));
    await waitFor(() => {
      expect(mockRunNow).toHaveBeenCalledWith("mock-token", "sch-1");
    });

    fireEvent.click(screen.getByRole("button", { name: "History for Nightly Smoke" }));
    expect(await screen.findByText(/Execution History — Nightly Smoke/i)).toBeInTheDocument();
    expect(screen.getByText("View Runs →")).toBeInTheDocument();
  });

  it("hides mutating actions for read-only Viewer role", async () => {
    mockAuthState = { ...mockAuthState, isViewer: true };
    renderPage();

    expect(await screen.findByText("Nightly Smoke")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /New Schedule/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run Nightly Smoke now" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "History for Nightly Smoke" })).toBeInTheDocument();
  });
});
