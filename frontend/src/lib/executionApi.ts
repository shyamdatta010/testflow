import { ApiError } from "./authApi";
import type { Paginated } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface ApiTestRun {
  id: string;
  project_id: string;
  suite_id: string | null;
  name: string;
  trigger_type: string;
  environment_url: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  status: "queued" | "running" | "completed" | "failed" | "cancelled" | "pending_manual";
  total_count: number;
  passed_count: number;
  flaky_count: number;
  failed_count: number;
  skipped_count: number;
  duration_ms: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface ApiArtifact {
  id: string;
  test_result_id: string;
  type: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
}

export interface ApiTestResult {
  id: string;
  test_run_id: string;
  test_case_id: string | null;
  test_case_code: string | null;
  test_case_title: string | null;
  status: "passed" | "flaky" | "failed" | "skipped" | "error";
  status: "passed" | "flaky" | "failed" | "skipped" | "error" | "blocked";
  duration_ms: number;
  error_message: string | null;
  actual_output: Record<string, unknown> | null;
  executed_at: string;
  artifacts: ApiArtifact[];
}

async function call<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(init.headers as Record<string, string> | undefined),
  };
  if (init.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    headers,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status}).`;
    try {
      const body = (await res.json()) as { error?: { message?: string } };
      msg = body.error?.message ?? msg;
    } catch {
      // Keep default message
    }
    throw new ApiError(res.status, "EXECUTION_ERROR", msg);
  }
  return (await res.json()) as T;
}

export const executionApi = {
  listRuns: (token: string, projectId: string, page = 1, pageSize = 15) =>
    call<Paginated<ApiTestRun>>(
      `/projects/${projectId}/runs?page=${page}&page_size=${pageSize}`,
      token,
    ),
  createRun: (
    token: string,
    projectId: string,
    payload: {
      name: string;
      suite_id?: string | null;
      test_case_ids?: string[];
      environment_url?: string;
      step_timeout_seconds: number;
      run_timeout_seconds: number;
      headless: boolean;
    },
  ) =>
    call<ApiTestRun>(`/projects/${projectId}/runs`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getRun: (token: string, runId: string) => call<ApiTestRun>(`/runs/${runId}`, token),
  getResults: (token: string, runId: string) =>
    call<ApiTestResult[]>(`/runs/${runId}/results`, token),
  cancelRun: (token: string, runId: string) =>
    call<ApiTestRun>(`/runs/${runId}/cancel`, token, { method: "POST" }),
  retryFailed: (token: string, runId: string) =>
    call<ApiTestRun>(`/runs/${runId}/retry-failed`, token, { method: "POST" }),
  fetchArtifactBlobUrl: async (token: string, artifactId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/artifacts/${artifactId}`, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: "include",
    });
    if (!res.ok) throw new ApiError(res.status, "ARTIFACT_ERROR", "Unable to load artifact.");
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
  fetchArtifactText: async (token: string, artifactId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/artifacts/${artifactId}`, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: "include",
    });
    if (!res.ok) throw new ApiError(res.status, "ARTIFACT_ERROR", "Unable to load log artifact.");
    return res.text();
  },
};
