import { ApiError } from "./authApi";
import type { Paginated } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface DailyExecutionTrend {
  date: string;
  passed: number;
  failed: number;
  skipped: number;
  error: number;
  total: number;
  pass_rate: number | null;
  avg_duration_ms: number;
}

export interface ProjectQualityTrend {
  project_id: string;
  project_key: string;
  project_name: string;
  total_cases: number;
  total_runs: number;
  passed_tests: number;
  failed_tests: number;
  skipped_tests: number;
  pass_rate: number | null;
  open_defects: number;
  avg_duration_ms: number;
}

export interface DefectsBySeverity {
  severity: string;
  count: number;
}

export interface MetricDefinition {
  key: string;
  label: string;
  formula: string;
}

export interface RecentExecutionResult {
  id: string;
  test_run_id: string;
  run_name: string;
  test_case_code: string;
  test_case_title: string;
  category: string;
  suite_name: string;
  status: "passed" | "failed" | "skipped" | "error";
  duration_ms: number;
  executed_at: string;
  error_message: string | null;
}

export interface AnalyticsSummaryDTO {
  browser_comparison?: {
    browser: string;
    passed: number;
    failed: number;
    error: number;
    skipped: number;
    pass_pct: number | null;
    avg_duration_ms: number;
  }[];
  generated_at: string;
  total_projects: number;
  total_test_cases: number;
  total_test_runs: number;
  total_test_executions: number;
  passed_tests: number;
  failed_tests: number;
  error_tests: number;
  skipped_tests: number;
  test_pass_percentage: number | null;
  open_defects: number;
  defects_by_severity: DefectsBySeverity[];
  average_execution_duration_ms: number;
  execution_trends: DailyExecutionTrend[];
  project_quality_trends: ProjectQualityTrend[];
  requirements_coverage: {
    available: boolean;
    percentage: number | null;
    note: string;
    execution_coverage_pct: number | null;
    automation_coverage_pct: number | null;
    total_requirements?: number;
    deprecated_requirements?: number;
    with_linked_tests_count?: number;
    executed_requirements_count?: number;
    verified_requirements_count?: number;
    untested_requirements_count?: number;
    failing_requirements_count?: number;
    unresolved_defect_requirements_count?: number;
    req_test_design_coverage_pct?: number | null;
    req_execution_coverage_pct?: number | null;
    req_verification_coverage_pct?: number | null;
  };
  recent_results: RecentExecutionResult[];
  metric_definitions: MetricDefinition[];
}

export interface ReportDTO {
  id: string;
  project_id: string;
  project_name: string | null;
  test_run_id: string | null;
  code: string;
  title: string;
  format: string;
  total_cases: number;
  passed_count: number;
  flaky_count: number;
  failed_count: number;
  generated_by: string;
  generated_by_name: string | null;
  created_at: string;
}

export interface ActivityLogDTO {
  id: string;
  user_id: string | null;
  actor_name: string | null;
  actor_role: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface AnalyticsFilters {
  project_id?: string;
  suite_id?: string;
  category?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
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
      // Keep default message
    }
    throw new ApiError(res.status, "ANALYTICS_ERROR", msg);
  }
  return (await res.json()) as T;
}

export const analyticsApi = {
  getSummary: (token: string, filters: AnalyticsFilters = {}) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) {
      if (v && v !== "all") params.set(k, v);
    }
    return call<AnalyticsSummaryDTO>(`/analytics/summary?${params}`, token);
  },
  listReports: (token: string, projectId?: string) => {
    const qs = projectId && projectId !== "all" ? `?project_id=${projectId}` : "";
    return call<ReportDTO[]>(`/reports${qs}`, token);
  },
  generateReport: (
    token: string,
    payload: {
      title?: string;
      project_id: string;
      suite_id?: string | null;
      category?: string | null;
      status?: string | null;
      date_from?: string | null;
      date_to?: string | null;
      format: "pdf" | "csv";
    },
  ) =>
    call<ReportDTO>("/reports/generate", token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  downloadReport: async (
    token: string,
    reportId: string,
    format: "pdf" | "csv",
    filename: string,
  ) => {
    const res = await fetch(`${API_BASE_URL}/reports/${reportId}/download?format=${format}`, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: "include",
    });
    if (!res.ok) throw new ApiError(res.status, "DOWNLOAD_ERROR", "Report download failed.");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
  listActivityLogs: (
    token: string,
    query: { entity_type?: string; search?: string; page?: number; page_size?: number } = {},
  ) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== "" && v !== "all") params.set(k, String(v));
    }
    return call<Paginated<ActivityLogDTO>>(`/activity-logs?${params}`, token);
  },
};
