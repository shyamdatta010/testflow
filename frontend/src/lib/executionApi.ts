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
      const body = (await res.json()) as { error?: { message?: string }; detail?: string };
      msg = body.error?.message ?? (typeof body.detail === "string" ? body.detail : msg);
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
      browsers: import("./webAutomationApi").BrowserProfile[];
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

export interface RunStreamEventDTO {
  seq?: number;
  type: string;
  timestamp?: string;
  run_id?: string;
  status?: string;
  total_count?: number;
  completed?: number;
  remaining?: number;
  passed_count?: number;
  failed_count?: number;
  skipped_count?: number;
  elapsed_ms?: number;
  duration_ms?: number;
  test_case_code?: string;
  test_case_title?: string;
  step?: number;
  action?: string;
  error_message?: string | null;
  message?: string;
}

export interface RunStreamOptions {
  signal: AbortSignal;
  lastEventId?: number;
  onEvent: (event: RunStreamEventDTO) => void;
  onStateChange?: (state: "connecting" | "live" | "reconnecting" | "polling" | "closed") => void;
}

/**
 * Subscribe to GET /api/v1/runs/{runId}/events using fetch ReadableStream
 * so Authorization Bearer token stays in HTTP headers (never in URL query params).
 * Reconnects with Last-Event-ID and exponential backoff, then signals polling fallback.
 */
export async function streamRunEvents(
  token: string,
  runId: string,
  options: RunStreamOptions,
): Promise<void> {
  const maxRetries = 3;
  let lastId = options.lastEventId ?? 0;
  let attempt = 0;

  while (!options.signal.aborted && attempt <= maxRetries) {
    options.onStateChange?.(attempt === 0 ? "connecting" : "reconnecting");
    try {
      const headers: Record<string, string> = {
        Authorization: `Bearer ${token}`,
        Accept: "text/event-stream",
      };
      if (lastId > 0) headers["Last-Event-ID"] = String(lastId);

      const res = await fetch(`${API_BASE_URL}/runs/${runId}/events`, {
        headers,
        credentials: "include",
        signal: options.signal,
      });

      if (!res.ok || !res.body) {
        if (res.status === 401 || res.status === 403 || res.status === 404) {
          options.onStateChange?.("polling");
          return;
        }
        throw new Error(`SSE HTTP ${res.status}`);
      }

      options.onStateChange?.("live");
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (!options.signal.aborted) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let boundary = buffer.indexOf("\n\n");
        while (boundary !== -1) {
          const rawBlock = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          boundary = buffer.indexOf("\n\n");

          let eventType = "message";
          let dataText = "";
          for (const line of rawBlock.split("\n")) {
            if (line.startsWith(":")) continue; // heartbeat comment
            if (line.startsWith("id:")) {
              const parsed = Number(line.slice(3).trim());
              if (Number.isFinite(parsed) && parsed > lastId) lastId = parsed;
            } else if (line.startsWith("event:")) {
              eventType = line.slice(6).trim();
            } else if (line.startsWith("data:")) {
              dataText += line.slice(5).trim();
            }
          }
          if (!dataText) continue;
          try {
            const parsed = JSON.parse(dataText) as RunStreamEventDTO;
            options.onEvent({ ...parsed, type: parsed.type || eventType });
            if (eventType === "run.completed" || eventType === "run.cancelled") {
              options.onStateChange?.("closed");
              return;
            }
          } catch {
            // ignore malformed frame cleanly
          }
        }
      }

      if (options.signal.aborted) return;
      attempt += 1;
    } catch {
      if (options.signal.aborted) return;
      attempt += 1;
    }

    if (attempt <= maxRetries && !options.signal.aborted) {
      const delayMs = Math.min(4000, 500 * 2 ** (attempt - 1));
      await new Promise((resolve) => window.setTimeout(resolve, delayMs));
    }
  }

  if (!options.signal.aborted) {
    options.onStateChange?.("polling");
  }
}
