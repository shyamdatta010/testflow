import { ApiError } from "./authApi";
import type { MetricDefinition } from "./analyticsApi";
import type { Paginated } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type RequirementCategory = "functional" | "non_functional";
export type RequirementMoscow = "must_have" | "should_have" | "could_have" | "wont_have";
export type RequirementStatus = "draft" | "approved" | "in_progress" | "implemented" | "deprecated";
export type RequirementPriority = "critical" | "high" | "medium" | "low";
export type CoverageStatus =
  | "untested"
  | "linked_not_executed"
  | "partially_executed"
  | "fully_executed";
export type VerificationStatus =
  | "untested"
  | "not_executed"
  | "failing"
  | "blocked_by_defect"
  | "partially_verified"
  | "skipped"
  | "verified";

export interface LinkedTestCaseSummary {
  id: string;
  code: string;
  title: string;
  type: string;
  execution_type: string;
  priority: string;
  status: string;
}

export interface RequirementDTO {
  id: string;
  project_id: string;
  code: string;
  title: string;
  description: string;
  category: RequirementCategory;
  acceptance_criteria: string;
  priority: RequirementPriority;
  moscow: RequirementMoscow;
  status: RequirementStatus;
  version: string;
  owner_id: string | null;
  owner_name: string | null;
  created_by: string;
  linked_test_case_count: number;
  linked_test_cases: LinkedTestCaseSummary[];
  created_at: string;
  updated_at: string;
}

export interface TraceDefectDTO {
  id: string;
  code: string;
  title: string;
  severity: string;
  priority: string;
  status: string;
  is_unresolved: boolean;
  test_case_id: string | null;
  test_run_id: string | null;
  test_result_id: string | null;
}

export interface TraceExecutionResultDTO {
  id: string;
  test_run_id: string;
  run_name: string;
  run_status: string;
  status: string;
  duration_ms: number;
  executed_at: string;
  error_message: string | null;
}

export interface TraceTestCaseDTO {
  id: string;
  code: string;
  title: string;
  type: string;
  execution_type: string;
  priority: string;
  status: string;
  latest_result: TraceExecutionResultDTO | null;
  defects: TraceDefectDTO[];
}

export interface TraceabilityRowDTO {
  requirement_id: string;
  project_id: string;
  code: string;
  title: string;
  description: string;
  category: RequirementCategory;
  acceptance_criteria: string;
  priority: RequirementPriority;
  moscow: RequirementMoscow;
  status: RequirementStatus;
  version: string;
  owner_id: string | null;
  owner_name: string | null;
  linked_test_cases: TraceTestCaseDTO[];
  linked_defects: TraceDefectDTO[];
  latest_execution_summary: string;
  coverage_status: CoverageStatus;
  verification_status: VerificationStatus;
}

export interface TraceabilitySummaryDTO {
  total_requirements: number;
  deprecated_count: number;
  wont_have_count: number;
  with_linked_tests_count: number;
  executed_requirements_count: number;
  verified_requirements_count: number;
  untested_requirements_count: number;
  failing_requirements_count: number;
  unresolved_defect_requirements_count: number;
  test_design_coverage_pct: number | null;
  execution_coverage_pct: number | null;
  verification_coverage_pct: number | null;
  denominator_note: string;
}

export interface TraceabilityMatrixDTO {
  project_id: string;
  project_key: string;
  project_name: string;
  generated_at: string;
  summary: TraceabilitySummaryDTO;
  rows: TraceabilityRowDTO[];
  metric_definitions: MetricDefinition[];
}

export interface RequirementFilters {
  category?: string;
  moscow?: string;
  status?: string;
  priority?: string;
  coverage_status?: string;
  verification_status?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

export interface RequirementPayload {
  code?: string | null;
  title: string;
  description: string;
  category: RequirementCategory;
  acceptance_criteria: string;
  priority: RequirementPriority;
  moscow: RequirementMoscow;
  status: RequirementStatus;
  version: string;
  owner_id?: string | null;
  test_case_ids?: string[];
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
      msg = body.error?.message ?? body.detail ?? msg;
    } catch {
      // Keep default error message
    }
    throw new ApiError(res.status, "REQUIREMENT_ERROR", msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

function buildParams(filters: RequirementFilters = {}): string {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(filters)) {
    if (v !== undefined && v !== "" && v !== "all") params.set(k, String(v));
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export const requirementsApi = {
  list: (token: string, projectId: string, filters: RequirementFilters = {}) =>
    call<Paginated<RequirementDTO>>(
      `/projects/${projectId}/requirements${buildParams(filters)}`,
      token,
    ),
  create: (token: string, projectId: string, payload: RequirementPayload) =>
    call<RequirementDTO>(`/projects/${projectId}/requirements`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (token: string, requirementId: string, payload: Partial<RequirementPayload>) =>
    call<RequirementDTO>(`/requirements/${requirementId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  remove: (token: string, requirementId: string) =>
    call<void>(`/requirements/${requirementId}`, token, { method: "DELETE" }),
  linkTestCases: (token: string, requirementId: string, testCaseIds: string[]) =>
    call<RequirementDTO>(`/requirements/${requirementId}/test-cases`, token, {
      method: "POST",
      body: JSON.stringify({ test_case_ids: testCaseIds }),
    }),
  unlinkTestCase: (token: string, requirementId: string, testCaseId: string) =>
    call<void>(`/requirements/${requirementId}/test-cases/${testCaseId}`, token, {
      method: "DELETE",
    }),
  listForTestCase: (token: string, caseId: string) =>
    call<RequirementDTO[]>(`/test-cases/${caseId}/requirements`, token),
  syncForTestCase: (token: string, caseId: string, requirementIds: string[]) =>
    call<RequirementDTO[]>(`/test-cases/${caseId}/requirements`, token, {
      method: "PUT",
      body: JSON.stringify({ requirement_ids: requirementIds }),
    }),
  getMatrix: (token: string, projectId: string, filters: RequirementFilters = {}) =>
    call<TraceabilityMatrixDTO>(
      `/projects/${projectId}/requirements/matrix${buildParams(filters)}`,
      token,
    ),
  exportMatrix: async (
    token: string,
    projectId: string,
    projectKey: string,
    format: "csv" | "pdf",
    filters: RequirementFilters = {},
  ) => {
    const res = await fetch(
      `${API_BASE_URL}/projects/${projectId}/requirements/matrix/export.${format}${buildParams(filters)}`,
      {
        headers: { Authorization: `Bearer ${token}` },
        credentials: "include",
      },
    );
    if (!res.ok) throw new ApiError(res.status, "EXPORT_ERROR", `RTM ${format.toUpperCase()} export failed.`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${projectKey}-RTM.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  },
};

