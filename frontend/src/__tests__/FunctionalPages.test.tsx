import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../app/AuthContext";
import { ConfirmDialog, Dropdown, Input, Modal, NotificationProvider } from "../components/ui";
import { AiTestGeneratorPage } from "../features/ai-generator/AiTestGeneratorPage";
import { ApiTestingPage } from "../features/api-testing/ApiTestingPage";
import { BugTrackerPage } from "../features/bug-tracker/BugTrackerPage";
import { ProjectDetailsPage } from "../features/projects/ProjectDetailsPage";
import { ProjectsPage } from "../features/projects/ProjectsPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { TestCasesPage } from "../features/test-cases/TestCasesPage";
import { TestExecutionPage } from "../features/test-execution/TestExecutionPage";
import { TestSuitesPage } from "../features/test-suites/TestSuitesPage";
import { WebAutomationPage } from "../features/web-automation/WebAutomationPage";
import type { SystemHealthSnapshot } from "../types/health";

const MOCK_USER = {
  id: "u-1",
  email: "tester@demo.testflow.org",
  full_name: "Audit Tester",
  role: "admin" as const,
  is_active: true,
  created_at: "2026-12-22T00:00:00Z",
  updated_at: "2026-12-22T00:00:00Z",
};

const MOCK_PROJECT = {
  id: "p-1",
  name: "Demo Shop",
  key: "SHOP",
  description: "Controlled demo app",
  base_url: "http://127.0.0.1:8001",
  status: "active" as const,
  created_by: "u-1",
  created_at: "2026-12-22T00:00:00Z",
  updated_at: "2026-12-22T00:00:00Z",
};

const MOCK_HEALTH: SystemHealthSnapshot = {
  live: {
    status: "ok",
    service: "TestFlow",
    version: "1.0.0",
    environment: "development",
    timestamp: "2026-12-22T00:00:00Z",
  },
  ready: {
    status: "ready",
    service: "TestFlow",
    version: "1.0.0",
    timestamp: "2026-12-22T00:00:00Z",
    database: { status: "up", detail: "SQLite connection verified." },
    ai_provider: { status: "not_configured", detail: "GEMINI_API_KEY not set." },
  },
  error: null,
  checkedAt: "2026-12-22T00:00:00Z",
  liveLatencyMs: 2,
  readyLatencyMs: 4,
};

function makeJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function installAuthedFetch() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = init?.method ?? "GET";

    if (url.includes("/auth/refresh")) {
      return makeJson({
        access_token: "tok-refresh",
        token_type: "bearer",
        expires_at: "2026-12-22T02:00:00Z",
        user: MOCK_USER,
      });
    }
    if (url.includes("/auth/me") && method === "PATCH") {
      return makeJson({ ...MOCK_USER, full_name: "Updated Tester" });
    }
    if (url.includes("/auth/change-password")) {
      return makeJson({ status: "password_updated" });
    }
    if (url.includes("/auth/logout")) {
      return makeJson({ status: "logged_out" });
    }
    if (url.includes("/projects/p-1/stats")) {
      return makeJson({
        project_id: "p-1",
        total_suites: 1,
        total_cases: 2,
        automated_cases: 1,
        manual_cases: 1,
        total_runs: 1,
        latest_pass_rate: 100,
        open_defects: 1,
        member_count: 1,
      });
    }
    if (url.includes("/projects/p-1/members")) {
      return makeJson([
        {
          project_id: "p-1",
          user_id: "u-1",
          project_role: "admin",
          full_name: "Audit Tester",
          email: "tester@demo.testflow.org",
          joined_at: "2026-12-22T00:00:00Z",
        },
      ]);
    }
    if (url.includes("/projects/p-1/activity")) {
      return makeJson([]);
    }
    if (url.includes("/projects/p-1/suites") && method === "GET") {
      return makeJson({
        items: [
          {
            id: "s-1",
            project_id: "p-1",
            name: "Smoke Suite",
            description: "Core smoke",
            case_count: 1,
            latest_run_status: "completed",
            latest_run_at: "2026-12-22T00:00:00Z",
            created_by: "u-1",
            created_at: "2026-12-22T00:00:00Z",
            updated_at: "2026-12-22T00:00:00Z",
          },
        ],
        total: 1,
        page: 1,
        page_size: 100,
      });
    }
    if (url.includes("/projects/p-1/test-cases") && method === "GET") {
      return makeJson({
        items: [
          {
            id: "tc-1",
            project_id: "p-1",
            suite_id: "s-1",
            suite_name: "Smoke Suite",
            code: "SHOP-TC-001",
            title: "Login smoke",
            description: "Checks login",
            type: "web",
            category: "smoke",
            execution_type: "automated",
            priority: "high",
            status: "active",
            source: "manual",
            tags: ["smoke"],
            preconditions: "",
            expected_result: "Welcome shown",
            request_config: null,
            steps: [
              {
                id: "st-1",
                step_order: 1,
                action: "goto",
                selector: "",
                input_value: "http://127.0.0.1:8001/login",
                expected_value: "",
                timeout_ms: 5000,
              },
            ],
            created_by: "u-1",
            created_at: "2026-12-22T00:00:00Z",
            updated_at: "2026-12-22T00:00:00Z",
          },
        ],
        total: 1,
        page: 1,
        page_size: 10,
      });
    }
    if (url.includes("/projects/p-1/requirements")) {
      return makeJson({ items: [], total: 0, page: 1, page_size: 200 });
    }
    if (url.includes("/projects/p-1/runs")) {
      return makeJson({ items: [], total: 0, page: 1, page_size: 10 });
    }
    if (url.includes("/projects/p-1/api-collections")) return makeJson([]);
    if (url.includes("/projects/p-1/api-requests")) return makeJson([]);
    if (url.includes("/projects/p-1/api-history")) return makeJson([]);
    if (url.includes("/web-automation/actions")) {
      return makeJson({
        actions: [
          {
            id: "goto",
            label: "Navigate to URL",
            needs_selector: false,
            needs_input: true,
            needs_expected: false,
            description: "Open URL",
          },
        ],
        supported_browsers: ["chromium"],
      });
    }
    if (url.includes("/projects/p-1/defects")) {
      return makeJson({
        items: [
          {
            id: "d-1",
            project_id: "p-1",
            code: "SHOP-BUG-001",
            title: "Login flash bug",
            description: "Flashes briefly",
            steps_to_reproduce: "Open /login",
            expected_behavior: "No flash",
            actual_behavior: "Flashes",
            severity: "high",
            priority: "p2",
            status: "new",
            test_case_id: "tc-1",
            test_run_id: null,
            test_result_id: null,
            reported_by: "u-1",
            assigned_to: null,
            reporter_name: "Audit Tester",
            assignee_name: null,
            allowed_transitions: ["open"],
            comment_count: 0,
            attachment_count: 0,
            created_at: "2026-12-22T00:00:00Z",
            updated_at: "2026-12-22T00:00:00Z",
          },
        ],
        total: 1,
        page: 1,
        page_size: 50,
      });
    }
    if (url.includes("/ai/status")) {
      return makeJson({ configured: false, model: "gemini-4-hydrogen", rate_limit_per_minute: 10 });
    }
    if (url.includes("/projects/p-1/ai/jobs")) return makeJson([]);
    if (url.includes("/projects/p-1") && method === "GET") return makeJson(MOCK_PROJECT);
    if (url.includes("/projects") && method === "POST") {
      return makeJson({ ...MOCK_PROJECT, id: "p-2", key: "NEWP", name: "New Project" }, 201);
    }
    if (url.includes("/projects") && method === "GET") {
      return makeJson({ items: [MOCK_PROJECT], total: 1, page: 1, page_size: 50 });
    }
    return makeJson({});
  });
}

function wrap(ui: React.ReactElement, route = "/") {
  return render(
    <NotificationProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
      </AuthProvider>
    </NotificationProvider>,
  );
}

describe("Cycle 2 QA Functional & Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("QA-A11Y-001: Input auto-associates label htmlFor with generated id", () => {
    render(<Input label="Project name" placeholder="Enter name" />);
    const input = screen.getByLabelText("Project name");
    expect(input).toHaveAttribute("placeholder", "Enter name");
    expect(input.id).toBeTruthy();
  });

  it("QA-FUNC-001 & 002: AuthContext restores session on mount and Settings saves profile", async () => {
    installAuthedFetch();
    wrap(<SettingsPage health={MOCK_HEALTH} onRefreshHealth={vi.fn()} />);
    expect(await screen.findByText("Profile Details")).toBeInTheDocument();
    expect(screen.getByText("SQLite connection verified.")).toBeInTheDocument();
    expect(screen.getByText("Database (/api/v1/health/ready)")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Full Name"), { target: { value: "Updated Tester" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Profile" }));
    expect(await screen.findByText("Profile updated")).toBeInTheDocument();
  });

  it("QA-FUNC-002b: Settings validates mismatched password before API call", async () => {
    installAuthedFetch();
    wrap(<SettingsPage health={MOCK_HEALTH} onRefreshHealth={vi.fn()} />);
    expect(await screen.findByText("Change Password")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Current Password"), {
      target: { value: "OldPass123" },
    });
    fireEvent.change(screen.getByLabelText("New Password"), { target: { value: "NewPass123" } });
    fireEvent.change(screen.getByLabelText("Confirm New Password"), {
      target: { value: "Different123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update Password" }));
    expect(await screen.findByText("New passwords do not match.")).toBeInTheDocument();
  });

  it("QA-FUNC-003: ProjectsPage emits projects-changed event on project create", async () => {
    installAuthedFetch();
    const listener = vi.fn();
    window.addEventListener("testflow:projects-changed", listener);
    wrap(<ProjectsPage />);

    expect(await screen.findByText("Demo Shop")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "New Project" }));
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "New Project" } });
    fireEvent.change(screen.getByLabelText("Key"), { target: { value: "NEWP" } });
    fireEvent.change(screen.getByLabelText("Target Base URL"), {
      target: { value: "http://127.0.0.1:8001" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Project" }));

    await waitFor(() => expect(listener).toHaveBeenCalledTimes(1));
    window.removeEventListener("testflow:projects-changed", listener);
  });

  it("renders ProjectDetailsPage, TestSuitesPage, and TestCasesPage with live data", async () => {
    installAuthedFetch();
    wrap(
      <Routes>
        <Route path="/projects/:projectId" element={<ProjectDetailsPage />} />
      </Routes>,
      "/projects/p-1",
    );
    expect(await screen.findByText("Demo Shop")).toBeInTheDocument();
    expect(screen.getByText("Audit Tester")).toBeInTheDocument();

    wrap(<TestSuitesPage />);
    expect(await screen.findByText("Smoke Suite")).toBeInTheDocument();

    wrap(<TestCasesPage />);
    expect(await screen.findByText("Login smoke")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export CSV" })).toBeInTheDocument();
  });

  it("renders BugTrackerPage Kanban, TestExecutionPage, ApiTestingPage, WebAutomationPage, AiTestGeneratorPage", async () => {
    installAuthedFetch();

    wrap(<BugTrackerPage />);
    expect(await screen.findByText("SHOP-BUG-001")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Kanban" }));
    expect(screen.getAllByText("Reopened").length).toBeGreaterThanOrEqual(1);

    wrap(<TestExecutionPage />);
    expect(await screen.findByText("Test Execution")).toBeInTheDocument();

    wrap(<ApiTestingPage />);
    expect(await screen.findByText("API Testing")).toBeInTheDocument();

    wrap(<WebAutomationPage />);
    expect(await screen.findByText("Web Automation")).toBeInTheDocument();

    wrap(<AiTestGeneratorPage health={MOCK_HEALTH} />);
    expect(await screen.findByText("AI Test Generator")).toBeInTheDocument();
    expect(await screen.findByText(/Gemini API key is not configured/i)).toBeInTheDocument();
  });

  it("exercises Modal, ConfirmDialog, and Dropdown interactions", () => {
    const onClose = vi.fn();
    const onConfirm = vi.fn();
    const onSelect = vi.fn();
    render(
      <div>
        <Modal open title="Sample Modal" onClose={onClose}>
          <p>Modal content</p>
        </Modal>
        <ConfirmDialog
          open
          title="Delete item?"
          description="Cannot undo"
          confirmLabel="Confirm Delete"
          onConfirm={onConfirm}
          onClose={onClose}
        />
        <Dropdown
          trigger={<button type="button">Menu</button>}
          items={[{ id: "a", label: "Action A", onSelect }]}
        />
      </div>,
    );
    expect(screen.getByText("Sample Modal")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm Delete" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getAllByRole("button", { name: "Menu" })[0]);
    fireEvent.click(screen.getByText("Action A"));
    expect(onSelect).toHaveBeenCalledTimes(1);
  });
});
