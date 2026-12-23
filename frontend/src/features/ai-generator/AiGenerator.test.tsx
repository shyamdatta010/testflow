import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NotificationProvider } from "../../components/ui";
import type { SystemHealthSnapshot } from "../../types/health";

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

const mockStatus = vi.fn();
const mockListJobs = vi.fn();
const mockGenerate = vi.fn();
const mockAccept = vi.fn();
const mockListProjects = vi.fn();
const mockListSuites = vi.fn();
const mockListReqs = vi.fn();

vi.mock("../../lib/aiGeneratorApi", () => ({
  aiGeneratorApi: {
    getStatus: (...args: unknown[]) => mockStatus(...args),
    listJobs: (...args: unknown[]) => mockListJobs(...args),
    generate: (...args: unknown[]) => mockGenerate(...args),
    accept: (...args: unknown[]) => mockAccept(...args),
  },
}));

vi.mock("../../lib/workspaceApi", () => ({
  workspaceApi: {
    listProjects: (...args: unknown[]) => mockListProjects(...args),
    listSuites: (...args: unknown[]) => mockListSuites(...args),
  },
}));

vi.mock("../../lib/requirementsApi", () => ({
  requirementsApi: {
    list: (...args: unknown[]) => mockListReqs(...args),
  },
}));

import { AiTestGeneratorPage } from "./AiTestGeneratorPage";

const offlineHealth: SystemHealthSnapshot = {
  error: null,
  checkedAt: "2026-12-23T00:00:00Z",
  liveLatencyMs: 5,
  readyLatencyMs: 8,
  live: {
    status: "ok",
    service: "TestFlow",
    version: "1.0.0",
    environment: "test",
    timestamp: "2026-12-23T00:00:00Z",
  },
  ready: {
    status: "ready",
    service: "TestFlow",
    version: "1.0.0",
    timestamp: "2026-12-23T00:00:00Z",
    database: { status: "up", detail: "Connected" },
    ai_provider: { status: "not_configured", detail: "GEMINI_API_KEY not set" },
  },
};

function renderPage() {
  return render(
    <MemoryRouter>
      <NotificationProvider>
        <AiTestGeneratorPage health={offlineHealth} />
      </NotificationProvider>
    </MemoryRouter>,
  );
}

describe("AiTestGeneratorPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuthState = { ...mockAuthState, isViewer: false, isAuthenticated: true };
    mockStatus.mockResolvedValue({
      configured: false,
      model: "gemini-helium",
      rate_limit_requests: 10,
      rate_limit_window_seconds: 60,
      notice: "GEMINI_API_KEY is not set in your local backend .env file.",
      sdk_version: "3.12.0",
      api_surface: "interactions_v1",
      supported_techniques: [
        "equivalence_partitioning",
        "boundary_value_analysis",
        "decision_table",
        "state_transition",
        "general",
      ],
      supported_scenarios: ["positive", "negative", "boundary", "edge_case"],
    });
    mockListProjects.mockResolvedValue({
      items: [{ id: "p-1", key: "SHOP", name: "DemoShop" }],
      total: 1,
    });
    mockListSuites.mockResolvedValue({ items: [{ id: "s-1", name: "Auth Suite" }], total: 1 });
    mockListJobs.mockResolvedValue([]);
    mockListReqs.mockResolvedValue({
      items: [{ id: "r-1", code: "SHOP-FR-001", title: "Login Policy" }],
      total: 1,
    });
  });

  it("renders all strategies, offline notice, duplicate warning, and requirement-linked save", async () => {
    mockGenerate.mockResolvedValue({
      id: "job-1",
      project_id: "p-1",
      user_id: "u-1",
      input_type: "software_requirement",
      source_summary: "Login policy",
      model_name: "gemini-helium",
      techniques_json: ["decision_table", "state_transition"],
      scenario_types_json: ["positive", "negative"],
      status: "completed",
      generated_count: 2,
      accepted_count: 0,
      duplicate_count: 1,
      duplicate_matches: [
        {
          draft_index: 0,
          existing_case_id: "tc-1",
          existing_code: "SHOP-TC-001",
          existing_title: "Valid login succeeds",
          reason: "existing_project_case",
        },
      ],
      drafts_json: [
        {
          title: "Valid login succeeds",
          description: "Duplicate case",
          preconditions: "",
          steps: [{ step_number: 1, action: "Submit", input_data: "", expected_outcome: "200" }],
          input_data: "",
          expected_result: "Logs in",
          priority: "high",
          category: "smoke",
          scenario_type: "positive",
          technique: "decision_table",
          analysis_note: "R1",
          requirement_codes: ["SHOP-FR-001"],
        },
        {
          title: "State transition locked account denied",
          description: "Unique case",
          preconditions: "",
          steps: [{ step_number: 1, action: "Submit", input_data: "", expected_outcome: "403" }],
          input_data: "",
          expected_result: "Denied",
          priority: "high",
          category: "regression",
          scenario_type: "edge_case",
          technique: "state_transition",
          analysis_note: "LOCKED -> login",
          requirement_codes: ["SHOP-FR-001"],
        },
      ],
      error_message: null,
      created_at: new Date().toISOString(),
    });
    mockAccept.mockResolvedValue({
      job_id: "job-1",
      accepted_count: 1,
      created_codes: ["SHOP-TC-002"],
      created_ids: ["tc-2"],
      skipped_count: 0,
      skipped_titles: [],
      linked_requirement_count: 1,
    });

    renderPage();

    expect(await screen.findByText(/Offline · gemini-helium/i)).toBeInTheDocument();
    expect(screen.getByText(/google-genai 3\.12\.0/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Decision Table Testing" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "State Transition Testing" })).toBeInTheDocument();

    const reqBtn = await screen.findByRole("button", { name: "SHOP-FR-001" });
    fireEvent.click(reqBtn);

    fireEvent.change(screen.getByPlaceholderText(/Paste requirements, constraints/i), {
      target: { value: "Users must authenticate and locked accounts stay locked." },
    });
    fireEvent.click(screen.getByRole("button", { name: /Generate Drafts/i }));

    expect(await screen.findByText(/Duplicate of SHOP-TC-001/i)).toBeInTheDocument();
    expect(screen.getByText("1 duplicate(s) flagged")).toBeInTheDocument();
    expect(screen.getByText(/Human Review Drafts \(1\/2 selected\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Approve & Save/i }));
    await waitFor(() => {
      expect(mockAccept).toHaveBeenCalledWith(
        "mock-token",
        "job-1",
        expect.objectContaining({
          requirement_ids: ["r-1"],
          duplicate_strategy: "skip",
          approved_cases: [
            expect.objectContaining({ title: "State transition locked account denied" }),
          ],
        }),
      );
    });
  });

  it("blocks Viewer role with ForbiddenState (403)", () => {
    mockAuthState = { ...mockAuthState, isViewer: true };
    renderPage();
    expect(screen.getByText(/AI Test Case Generator Restricted \(403\)/i)).toBeInTheDocument();
  });
});
