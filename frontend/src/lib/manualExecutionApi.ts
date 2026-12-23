import { ApiError } from "./authApi";
import type { DefectPriority, DefectSeverity } from "./defectApi";
import type { Paginated } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type ManualSessionStatus = "in_progress" | "paused" | "completed" | "cancelled";
export type ManualStepStatus = "pending" | "passed" | "failed" | "blocked" | "skipped";

export interface ManualEvidenceDTO {
  id: string;
  session_id: string;
  step_result_id: string | null;
  uploaded_by: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
}

export interface ManualStepResultDTO {
  id: string;
  session_id: string;
  test_step_id: string | null;
  step_order: number;
  action: string;
  selector: string;
  input_value: string;
  expected_result: string;
  actual_result: string;
  status: ManualStepStatus;
  notes: string;
  executed_at: string | null;
}

export interface ManualSessionSummaryDTO {
  id: string;
  project_id: string;
  test_case_id: string;
  test_case_code: string | null;
  test_case_title: string | null;
  test_run_id: string | null;
  test_result_id: string | null;
  retest_of_session_id: string | null;
  tester_id: string;
  tester_name: string | null;
  status: ManualSessionStatus;
  final_result: string | null;
  computed_duration_ms: number;
  step_count: number;
  completed_step_count: number;
  started_at: string;
  paused_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ManualSessionDetailDTO extends ManualSessionSummaryDTO {
  preconditions_snapshot: string;
  expected_result_snapshot: string;
  notes: string;
  accumulated_duration_ms: number;
  resumed_at: string | null;
  computed_final_result: string;
  step_results: ManualStepResultDTO[];
  evidence_attachments: ManualEvidenceDTO[];
  final_result_rule: string;
}

async function call<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(init.headers as Record<string, string> | undefined),
  };
  if (init.body && !(init.body instanceof Blob) && !(init.body instanceof ArrayBuffer) && !headers["Content-Type"]) {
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
      msg = body.error?.message ?? body.detail ?? msg;
    } catch {
      // Keep default message
    }
    throw new ApiError(res.status, "MANUAL_EXEC_ERROR", msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const manualExecutionApi = {
  startSession: (
    token: string,
    projectId: string,
    payload: {
      test_case_id: string;
      test_run_id?: string | null;
      test_result_id?: string | null;
      retest_of_session_id?: string | null;
      notes?: string;
    },
  ) =>
    call<ManualSessionDetailDTO>(`/projects/${projectId}/manual-sessions`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listSessions: (
    token: string,
    projectId: string,
    params: {
      test_case_id?: string;
      status?: string;
      final_result?: string;
      page?: number;
      page_size?: number;
    } = {},
  ) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "" && v !== "all") qs.set(k, String(v));
    }
    return call<Paginated<ManualSessionSummaryDTO>>(
      `/projects/${projectId}/manual-sessions?${qs}`,
      token,
    );
  },
  getSession: (token: string, sessionId: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}`, token),
  updateStep: (
    token: string,
    sessionId: string,
    stepId: string,
    payload: { actual_result?: string; status?: ManualStepStatus; notes?: string },
  ) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/steps/${stepId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateNotes: (token: string, sessionId: string, notes: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/notes`, token, {
      method: "PATCH",
      body: JSON.stringify({ notes }),
    }),
  pause: (token: string, sessionId: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/pause`, token, { method: "POST" }),
  resume: (token: string, sessionId: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/resume`, token, {
      method: "POST",
    }),
  cancel: (token: string, sessionId: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/cancel`, token, {
      method: "POST",
    }),
  complete: (
    token: string,
    sessionId: string,
    payload: { notes?: string; skip_pending?: boolean },
  ) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/complete`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  retest: (token: string, sessionId: string) =>
    call<ManualSessionDetailDTO>(`/manual-sessions/${sessionId}/retest`, token, {
      method: "POST",
    }),
  uploadEvidence: (
    token: string,
    sessionId: string,
    file: File,
    stepResultId?: string | null,
  ) => {
    const qs = stepResultId ? `?step_result_id=${encodeURIComponent(stepResultId)}` : "";
    return call<ManualEvidenceDTO>(`/manual-sessions/${sessionId}/evidence${qs}`, token, {
      method: "POST",
      headers: {
        "Content-Type": file.type || "application/octet-stream",
        "X-Filename": file.name || "evidence.png",
      },
      body: file,
    });
  },
  fetchEvidenceBlobUrl: async (token: string, evidenceId: string) => {
    const res = await fetch(`${API_BASE_URL}/manual-evidence/${evidenceId}`, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: "include",
    });
    if (!res.ok) throw new ApiError(res.status, "EVIDENCE_ERROR", "Unable to load evidence.");
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
  deleteEvidence: (token: string, evidenceId: string) =>
    call<void>(`/manual-evidence/${evidenceId}`, token, { method: "DELETE" }),
  createDefectFromStep: (
    token: string,
    sessionId: string,
    stepId: string,
    payload: {
      title?: string;
      severity: DefectSeverity;
      priority: DefectPriority;
      attach_step_evidence: boolean;
    },
  ) =>
    call<{ id: string; code: string; copied_attachments: number }>(
      `/manual-sessions/${sessionId}/steps/${stepId}/create-defect`,
      token,
      { method: "POST", body: JSON.stringify(payload) },
    ),
};
