import { ApiError } from "./authApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiProject {
  id: string;
  name: string;
  key: string;
  description: string;
  base_url: string;
  status: "active" | "paused" | "archived";
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ApiProjectMember {
  project_id: string;
  user_id: string;
  project_role: "admin" | "tester" | "developer";
  joined_at: string;
  full_name: string | null;
  email: string | null;
}

export interface ApiProjectStats {
  project_id: string;
  total_suites: number;
  total_cases: number;
  automated_cases: number;
  manual_cases: number;
  total_runs: number;
  pass_rate: number;
  open_defects: number;
  member_count: number;
  total_requirements?: number;
  verified_requirements?: number;
  requirement_verification_pct?: number | null;
}

export interface ApiProjectActivity {
  id: string;
  user_id: string | null;
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface ApiTestSuite {
  id: string;
  project_id: string;
  name: string;
  description: string;
  created_by: string;
  created_at: string;
  updated_at: string;
  case_count: number;
  last_run_status: string | null;
}

export interface ApiSuiteRun {
  id: string;
  project_id: string;
  suite_id: string | null;
  name: string;
  status: string;
  total_count: number;
  passed_count: number;
  flaky_count: number;
  failed_count: number;
  duration_ms: number;
  started_at: string | null;
  created_at: string;
}

export interface ApiTestStep {
  id?: string;
  step_order: number;
  action: string;
  selector: string;
  input_value: string;
  expected_value: string;
  timeout_ms?: number | null;
}

export interface ApiTestCase {
  id: string;
  project_id: string;
  suite_id: string | null;
  suite_name: string | null;
  code: string;
  title: string;
  description: string;
  type: "web" | "api" | "manual";
  category: "functional" | "regression" | "smoke" | "integration";
  execution_type: "manual" | "automated";
  priority: "critical" | "high" | "medium" | "low";
  status: "draft" | "active" | "deprecated";
  tags: string[];
  source: "manual" | "ai_generated";
  preconditions: string;
  expected_result: string;
  request_config: Record<string, unknown> | null;
  created_by: string;
  created_at: string;
  updated_at: string;
  steps: ApiTestStep[];
  linked_requirements?: Array<{ id: string; code: string; title: string }>;
}

export interface JsonImportIssue {
  index: number;
  title: string;
  field: string;
  message: string;
}

export interface JsonImportPreviewItem {
  index: number;
  code: string | null;
  title: string;
  suite: string;
  type: string;
  priority: string;
  status: "valid" | "duplicate" | "invalid";
  reason: string;
  warnings: string[];
}

export interface JsonImportPreviewResult {
  schema_version: string;
  total_in_file: number;
  valid_count: number;
  duplicate_count: number;
  invalid_count: number;
  warnings: string[];
  errors: JsonImportIssue[];
  items: JsonImportPreviewItem[];
}

export interface JsonImportResult {
  schema_version: string;
  atomic: boolean;
  duplicate_strategy: "skip" | "create_new";
  imported_count: number;
  skipped_count: number;
  failed_count: number;
  warnings: string[];
  errors: JsonImportIssue[];
  created_codes: string[];
  skipped_titles: string[];
}

export interface CsvImportResult {
  imported_count: number;
  failed_count: number;
  errors: Array<{ row: number; message: string }>;
  created_codes: string[];
}

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: "include",
    headers,
  });

  if (!res.ok) {
    let code = "HTTP_ERROR";
    let message = `Request failed (${res.status}).`;
    try {
      const body = (await res.json()) as {
        error?: { code?: string; message?: string; details?: { errors?: Array<{ msg?: string }> } };
      };
      code = body.error?.code ?? code;
      message = body.error?.details?.errors?.[0]?.msg ?? body.error?.message ?? message;
    } catch {
      // Keep default HTTP message
    }
    throw new ApiError(res.status, code, message);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const workspaceApi = {
  // Projects
  listProjects: (token: string, page = 1, pageSize = 20) =>
    request<Paginated<ApiProject>>(`/projects?page=${page}&page_size=${pageSize}`, token),
  getProject: (token: string, projectId: string) =>
    request<ApiProject>(`/projects/${projectId}`, token),
  createProject: (
    token: string,
    payload: { name: string; key: string; base_url: string; description: string },
  ) => request<ApiProject>("/projects", token, { method: "POST", body: JSON.stringify(payload) }),
  updateProject: (
    token: string,
    projectId: string,
    payload: Partial<Pick<ApiProject, "name" | "description" | "base_url" | "status">>,
  ) =>
    request<ApiProject>(`/projects/${projectId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  archiveProject: (token: string, projectId: string) =>
    request<ApiProject>(`/projects/${projectId}/archive`, token, { method: "POST" }),
  deleteProject: (token: string, projectId: string) =>
    request<void>(`/projects/${projectId}`, token, { method: "DELETE" }),
  getProjectStats: (token: string, projectId: string) =>
    request<ApiProjectStats>(`/projects/${projectId}/stats`, token),
  getProjectActivity: (token: string, projectId: string) =>
    request<ApiProjectActivity[]>(`/projects/${projectId}/activity`, token),
  listMembers: (token: string, projectId: string) =>
    request<ApiProjectMember[]>(`/projects/${projectId}/members`, token),
  addMember: (
    token: string,
    projectId: string,
    payload: { user_id: string; project_role: "admin" | "tester" | "developer" },
  ) =>
    request<ApiProjectMember>(`/projects/${projectId}/members`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Test Suites
  listSuites: (token: string, projectId: string, search = "", page = 1, pageSize = 20) => {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search.trim()) params.set("search", search.trim());
    return request<Paginated<ApiTestSuite>>(`/projects/${projectId}/suites?${params}`, token);
  },
  createSuite: (token: string, projectId: string, payload: { name: string; description: string }) =>
    request<ApiTestSuite>(`/projects/${projectId}/suites`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateSuite: (token: string, suiteId: string, payload: { name?: string; description?: string }) =>
    request<ApiTestSuite>(`/suites/${suiteId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteSuite: (token: string, suiteId: string) =>
    request<void>(`/suites/${suiteId}`, token, { method: "DELETE" }),
  listSuiteRuns: (token: string, suiteId: string) =>
    request<ApiSuiteRun[]>(`/suites/${suiteId}/runs`, token),

  // Test Cases
  listTestCases: (
    token: string,
    projectId: string,
    query: Record<string, string | number | undefined>,
  ) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== "" && v !== "all") params.set(k, String(v));
    }
    return request<Paginated<ApiTestCase>>(`/projects/${projectId}/test-cases?${params}`, token);
  },
  createTestCase: (
    token: string,
    projectId: string,
    payload: {
      suite_id: string | null;
      title: string;
      description: string;
      type: ApiTestCase["type"];
      category: ApiTestCase["category"];
      execution_type: ApiTestCase["execution_type"];
      priority: ApiTestCase["priority"];
      status: ApiTestCase["status"];
      tags: string[];
      preconditions: string;
      expected_result: string;
      steps: ApiTestStep[];
    },
  ) =>
    request<ApiTestCase>(`/projects/${projectId}/test-cases`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTestCase: (
    token: string,
    caseId: string,
    payload: Partial<{
      suite_id: string | null;
      title: string;
      description: string;
      type: ApiTestCase["type"];
      category: ApiTestCase["category"];
      execution_type: ApiTestCase["execution_type"];
      priority: ApiTestCase["priority"];
      status: ApiTestCase["status"];
      tags: string[];
      preconditions: string;
      expected_result: string;
      steps: ApiTestStep[];
    }>,
  ) =>
    request<ApiTestCase>(`/test-cases/${caseId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  duplicateTestCase: (token: string, caseId: string) =>
    request<ApiTestCase>(`/test-cases/${caseId}/duplicate`, token, { method: "POST" }),
  deleteTestCase: (token: string, caseId: string) =>
    request<void>(`/test-cases/${caseId}`, token, { method: "DELETE" }),
  exportTestCasesCsv: async (token: string, projectId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/projects/${projectId}/test-cases/export.csv`, {
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok)
      throw new ApiError(res.status, "EXPORT_ERROR", `CSV export failed (${res.status}).`);
    return res.text();
  },
  importTestCasesCsv: (token: string, projectId: string, csvText: string) =>
    request<CsvImportResult>(`/projects/${projectId}/test-cases/import-csv`, token, {
      method: "POST",
      headers: { "Content-Type": "text/plain" },
      body: csvText,
    }),
  exportTestCaseJson: async (token: string, caseId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/test-cases/${caseId}/export.json`, {
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok)
      throw new ApiError(res.status, "EXPORT_ERROR", `JSON export failed (${res.status}).`);
    return JSON.stringify(await res.json(), null, 2);
  },
  exportSuiteJson: async (token: string, suiteId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/suites/${suiteId}/export.json`, {
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok)
      throw new ApiError(res.status, "EXPORT_ERROR", `Suite JSON export failed (${res.status}).`);
    return JSON.stringify(await res.json(), null, 2);
  },
  exportProjectJson: async (token: string, projectId: string): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/projects/${projectId}/test-cases/export.json`, {
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok)
      throw new ApiError(res.status, "EXPORT_ERROR", `JSON export failed (${res.status}).`);
    return JSON.stringify(await res.json(), null, 2);
  },
  exportBulkJson: async (token: string, projectId: string, ids: string[]): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/projects/${projectId}/test-cases/export-bulk.json`, {
      method: "POST",
      credentials: "include",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ test_case_ids: ids }),
    });
    if (!res.ok)
      throw new ApiError(res.status, "EXPORT_ERROR", `Bulk JSON export failed (${res.status}).`);
    return JSON.stringify(await res.json(), null, 2);
  },
  previewJsonImport: (token: string, projectId: string, rawJson: string) =>
    request<JsonImportPreviewResult>(
      `/projects/${projectId}/test-cases/import-json/preview`,
      token,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: rawJson,
      },
    ),
  importJson: async (
    token: string,
    projectId: string,
    rawJson: string,
    options: { atomic: boolean; duplicate_strategy: "skip" | "create_new" },
  ): Promise<{ ok: boolean; result: JsonImportResult }> => {
    const params = new URLSearchParams({
      atomic: String(options.atomic),
      duplicate_strategy: options.duplicate_strategy,
    });
    const res = await fetch(
      `${API_BASE_URL}/projects/${projectId}/test-cases/import-json?${params}`,
      {
        method: "POST",
        credentials: "include",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: rawJson,
      },
    );
    if (res.status === 400) {
      const errBody = (await res.json()) as {
        error?: { message?: string; details?: JsonImportResult };
      };
      if (errBody.error?.details && typeof errBody.error.details.imported_count === "number") {
        return { ok: false, result: errBody.error.details };
      }
      throw new ApiError(400, "IMPORT_ERROR", errBody.error?.message ?? "Invalid JSON import.");
    }
    if (!res.ok) {
      throw new ApiError(res.status, "IMPORT_ERROR", `JSON import failed (${res.status}).`);
    }
    return { ok: true, result: (await res.json()) as JsonImportResult };
  },
  downloadJsonTemplate: async (): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/test-cases/templates/json`);
    if (!res.ok)
      throw new ApiError(res.status, "TEMPLATE_ERROR", "Unable to download JSON template.");
    return JSON.stringify(await res.json(), null, 2);
  },
  downloadCsvTemplate: async (): Promise<string> => {
    const res = await fetch(`${API_BASE_URL}/test-cases/templates/csv`);
    if (!res.ok)
      throw new ApiError(res.status, "TEMPLATE_ERROR", "Unable to download CSV template.");
    return res.text();
  },
};
