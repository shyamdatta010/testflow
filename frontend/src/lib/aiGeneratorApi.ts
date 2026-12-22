import { ApiError } from "./authApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type AIInputType =
  | "software_requirement"
  | "user_story"
  | "feature_description"
  | "acceptance_criteria"
  | "api_spec";

export type AIScenarioType = "positive" | "negative" | "boundary" | "edge_case";
export type AITechnique = "general" | "equivalence_partitioning" | "boundary_value_analysis";

export interface AIGeneratedStep {
  step_number: number;
  action: string;
  input_data: string;
  expected_outcome: string;
}

export interface AIDraftDTO {
  title: string;
  description: string;
  preconditions: string;
  steps: AIGeneratedStep[];
  input_data: string;
  expected_result: string;
  priority: "critical" | "high" | "medium" | "low";
  category: "functional" | "regression" | "smoke" | "integration";
  scenario_type: AIScenarioType;
  technique: AITechnique;
  analysis_note: string;
}

export interface AIJobDTO {
  id: string;
  project_id: string;
  user_id: string;
  input_type: AIInputType;
  source_summary: string;
  model_name: string;
  techniques_json: string[];
  scenario_types_json: string[];
  status: "completed" | "failed";
  generated_count: number;
  accepted_count: number;
  drafts_json: AIDraftDTO[];
  error_message: string | null;
  created_at: string;
}

export interface AIStatusDTO {
  configured: boolean;
  model: string;
  rate_limit_requests: number;
  rate_limit_window_seconds: number;
  notice: string;
}

export interface AIAcceptResultDTO {
  job_id: string;
  accepted_count: number;
  created_codes: string[];
  created_ids: string[];
}

async function call<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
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
      msg = body.error?.message ?? body.detail ?? msg;
    } catch {
      // Keep default message
    }
    throw new ApiError(res.status, "AI_ERROR", msg);
  }
  return (await res.json()) as T;
}

export const aiGeneratorApi = {
  getStatus: (token: string | null) => call<AIStatusDTO>("/ai/status", token),
  listJobs: (token: string, projectId: string) =>
    call<AIJobDTO[]>(`/projects/${projectId}/ai/jobs`, token),
  generate: (
    token: string,
    projectId: string,
    payload: {
      input_type: AIInputType;
      content: string;
      scenario_types: AIScenarioType[];
      techniques: AITechnique[];
      max_cases: number;
    },
  ) =>
    call<AIJobDTO>(`/projects/${projectId}/ai/generate-test-cases`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  accept: (
    token: string,
    jobId: string,
    payload: {
      suite_id: string | null;
      approved_cases: AIDraftDTO[];
    },
  ) =>
    call<AIAcceptResultDTO>(`/ai/jobs/${jobId}/accept`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

