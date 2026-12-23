import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiTestRun, RunStreamOptions } from "../../lib/executionApi";

const mockStream = vi.fn();
const mockGetRun = vi.fn();

vi.mock("../../lib/executionApi", async () => {
  const actual =
    await vi.importActual<typeof import("../../lib/executionApi")>("../../lib/executionApi");
  return {
    ...actual,
    streamRunEvents: (...args: unknown[]) => mockStream(...args),
    executionApi: {
      ...actual.executionApi,
      getRun: (...args: unknown[]) => mockGetRun(...args),
    },
  };
});

import { LiveRunMonitor } from "./LiveRunMonitor";

const SAMPLE_RUN: ApiTestRun = {
  id: "run-1",
  project_id: "proj-1",
  suite_id: null,
  name: "Smoke SSE Run",
  trigger_type: "manual",
  environment_url: "http://127.0.0.1:8000",
  status: "running",
  total_count: 2,
  passed_count: 0,
  flaky_count: 0,
  failed_count: 0,
  skipped_count: 0,
  duration_ms: 0,
  started_at: "2026-12-23T12:00:00Z",
  finished_at: null,
  created_at: "2026-12-23T12:00:00Z",
};

describe("LiveRunMonitor (FR-043 SSE)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetRun.mockResolvedValue({
      ...SAMPLE_RUN,
      status: "failed",
      failed_count: 1,
      passed_count: 1,
    });
  });

  it("renders live SSE progress, current step, failure notification, and final summary", async () => {
    mockStream.mockImplementation(
      async (_token: string, _runId: string, opts: RunStreamOptions) => {
        opts.onStateChange?.("live");
        opts.onEvent({
          seq: 1,
          type: "case.started",
          test_case_code: "SHOP-TC-001",
          test_case_title: "Checkout flow",
          completed: 0,
          remaining: 2,
          total_count: 2,
          passed_count: 0,
          failed_count: 0,
          elapsed_ms: 1200,
          message: "Running SHOP-TC-001",
        });
        opts.onEvent({
          seq: 2,
          type: "step.progress",
          step: 2,
          action: "click",
          status: "failed",
          message: "[SHOP-TC-001] Step 2: click -> failed",
        });
        opts.onEvent({
          seq: 3,
          type: "run.failure",
          test_case_code: "SHOP-TC-001",
          message: "Button not visible",
        });
        opts.onEvent({
          seq: 4,
          type: "run.completed",
          status: "failed",
          completed: 2,
          remaining: 0,
          total_count: 2,
          passed_count: 1,
          failed_count: 1,
          elapsed_ms: 5200,
          message: "Run failed: 1 passed, 1 failed",
        });
      },
    );

    render(<LiveRunMonitor token="tok" run={SAMPLE_RUN} />);

    expect(await screen.findByText("SSE Live")).toBeInTheDocument();
    expect(screen.getByText(/SHOP-TC-001 Checkout flow/i)).toBeInTheDocument();
    expect(screen.getByText(/Step 2: click -> failed/i)).toBeInTheDocument();
    expect(screen.getByText("Finished")).toBeInTheDocument();
    expect(screen.getByText(/Failure Notifications \(1\)/i)).toBeInTheDocument();
    expect(screen.getByText("SHOP-TC-001: Button not visible")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();
  });

  it("shows Polling Fallback badge cleanly when SSE stream degrades", async () => {
    mockStream.mockImplementation(
      async (_token: string, _runId: string, opts: RunStreamOptions) => {
        opts.onStateChange?.("polling");
      },
    );

    render(<LiveRunMonitor token="tok" run={SAMPLE_RUN} />);
    await waitFor(() => {
      expect(screen.getByText("Polling Fallback")).toBeInTheDocument();
    });
  });
});
