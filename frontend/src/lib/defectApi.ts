import { ApiError } from "./authApi";
import type { Paginated } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type DefectStatus =
  | "new"
  | "open"
  | "in_progress"
  | "resolved"
  | "retest"
  | "closed"
  | "reopened";

export type DefectSeverity = "critical" | "high" | "medium" | "low";
export type DefectPriority = "p1" | "p2" | "p3" | "p4";

export interface DefectCommentDTO {
  id: string;
  defect_id: string;
  author_id: string;
  author_name: string | null;
  body: string;
  created_at: string;
}

export interface DefectAttachmentDTO {
  id: string;
  defect_id: string;
  uploaded_by: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
}

export interface DefectActivityDTO {
  id: string;
  user_id: string | null;
  actor_name: string | null;
  action: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface DefectDTO {
  id: string;
  project_id: string;
  project_name: string | null;
  code: string;
  title: string;
  description: string;
  steps_to_reproduce: string;
  expected_behavior: string;
  actual_behavior: string;
  severity: DefectSeverity;
  priority: DefectPriority;
  status: DefectStatus;
  test_case_id: string | null;
  test_case_code: string | null;
  test_case_title: string | null;
  test_run_id: string | null;
  test_run_name: string | null;
  test_result_id: string | null;
  reported_by: string;
  reporter_name: string | null;
  assigned_to: string | null;
  assignee_name: string | null;
  allowed_transitions: DefectStatus[];
  comment_count: number;
  attachment_count: number;
  created_at: string;
  updated_at: string;
}

export interface DefectDetailDTO extends DefectDTO {
  comments: DefectCommentDTO[];
  attachments: DefectAttachmentDTO[];
  activity: DefectActivityDTO[];
}

export interface DefectDraftFromResultDTO {
  project_id: string;
  project_name: string;
  test_case_id: string | null;
  test_case_code: string | null;
  test_case_title: string | null;
  test_run_id: string;
  test_run_name: string;
  test_result_id: string;
  title: string;
  description: string;
  steps_to_reproduce: string;
  expected_behavior: string;
  actual_behavior: string;
  severity: DefectSeverity;
  priority: DefectPriority;
  screenshot_artifact_ids: string[];
}

export const DEFECT_STATUS_LABEL: Record<DefectStatus, string> = {
  new: "New",
  open: "Open",
  in_progress: "In Progress",
  resolved: "Resolved",
  retest: "Retest",
  reopened: "Reopened",
  closed: "Closed",
};

export const KANBAN_STATUS_ORDER: DefectStatus[] = [
  "new",
  "open",
  "in_progress",
  "resolved",
  "retest",
  "reopened",
  "closed",
];

async function call<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(init.headers as Record<string, string> | undefined),
  };
  if (init.body && !(init.body instanceof ArrayBuffer) && !(init.body instanceof Blob) && !headers["Content-Type"]) {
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
    throw new ApiError(res.status, "DEFECT_ERROR", msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const defectApi = {
  listDefects: (
    token: string,
    projectId: string,
    query: {
      status?: string;
      severity?: string;
      priority?: string;
      assigned_to?: string;
      search?: string;
      page?: number;
      page_size?: number;
    } = {},
  ) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== "" && v !== "all") params.set(k, String(v));
    }
    return call<Paginated<DefectDTO>>(`/projects/${projectId}/defects?${params}`, token);
  },
  getDefect: (token: string, defectId: string) =>
    call<DefectDetailDTO>(`/defects/${defectId}`, token),
  createDefect: (
    token: string,
    projectId: string,
    payload: {
      title: string;
      description: string;
      steps_to_reproduce: string;
      expected_behavior: string;
      actual_behavior: string;
      severity: DefectSeverity;
      priority: DefectPriority;
      assigned_to?: string | null;
      test_case_id?: string | null;
      test_run_id?: string | null;
    },
  ) =>
    call<DefectDetailDTO>(`/projects/${projectId}/defects`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateDefect: (
    token: string,
    defectId: string,
    payload: Partial<{
      title: string;
      description: string;
      steps_to_reproduce: string;
      expected_behavior: string;
      actual_behavior: string;
      severity: DefectSeverity;
      priority: DefectPriority;
      assigned_to: string | null;
    }>,
  ) =>
    call<DefectDetailDTO>(`/defects/${defectId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  transitionDefect: (
    token: string,
    defectId: string,
    target_status: DefectStatus,
    comment = "",
  ) =>
    call<DefectDetailDTO>(`/defects/${defectId}/transition`, token, {
      method: "POST",
      body: JSON.stringify({ target_status, comment }),
    }),
  deleteDefect: (token: string, defectId: string) =>
    call<void>(`/defects/${defectId}`, token, { method: "DELETE" }),
  addComment: (token: string, defectId: string, body: string) =>
    call<DefectCommentDTO>(`/defects/${defectId}/comments`, token, {
      method: "POST",
      body: JSON.stringify({ body }),
    }),
  getDraftFromResult: (token: string, resultId: string) =>
    call<DefectDraftFromResultDTO>(`/results/${resultId}/defect-draft`, token),
  createFromResultConfirmed: (
    token: string,
    resultId: string,
    payload: {
      title: string;
      description: string;
      steps_to_reproduce: string;
      expected_behavior: string;
      actual_behavior: string;
      severity: DefectSeverity;
      priority: DefectPriority;
      assigned_to?: string | null;
      attach_failure_screenshots: boolean;
    },
  ) =>
    call<DefectDetailDTO>(`/results/${resultId}/create-defect`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  uploadAttachment: (token: string, defectId: string, file: File) =>
    call<DefectAttachmentDTO>(`/defects/${defectId}/attachments`, token, {
      method: "POST",
      headers: {
        "Content-Type": file.type || "image/png",
        "X-Filename": file.name,
      },
      body: file,
    }),
  fetchAttachmentBlobUrl: async (token: string, attachmentId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/defect-attachments/${attachmentId}`, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: "include",
    });
    if (!res.ok) throw new ApiError(res.status, "ATTACHMENT_ERROR", "Unable to load screenshot.");
    return URL.createObjectURL(await res.blob());
  },
  deleteAttachment: (token: string, attachmentId: string) =>
    call<void>(`/defect-attachments/${attachmentId}`, token, { method: "DELETE" }),
};

