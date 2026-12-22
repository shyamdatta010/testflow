import { ApiError } from "./authApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ApiAuthConfig {
  type: "none" | "bearer" | "api_key";
  token?: string;
  header_name?: string;
  value?: string;
}

export interface ApiAssertionRule {
  field: "status_code" | "response_time_ms" | "json_key" | "body_contains" | "content_type";
  operator: "eq" | "lt" | "exists" | "contains";
  expected?: string | number;
  key?: string;
  value?: string;
}

export interface ApiCollection {
  id: string;
  project_id: string;
  name: string;
  description: string;
  created_at: string;
}

export interface ApiSavedRequest {
  id: string;
  project_id: string;
  collection_id: string | null;
  name: string;
  method: HttpMethod;
  url: string;
  params_json: Record<string, unknown>;
  headers_json: Record<string, string>;
  auth_config_json: Record<string, unknown>;
  body_json: unknown;
  assertions_json: ApiAssertionRule[];
  timeout_seconds: number;
}

export interface ApiExecuteResult {
  history_id: string;
  ok: boolean;
  target_url: string;
  status_code: number | null;
  response_time_ms: number;
  response_size_bytes: number;
  truncated: boolean;
  content_type: string;
  response_headers: Record<string, string>;
  body_text: string;
  formatted_json: unknown;
  assertions: Array<{
    field: string;
    operator: string;
    expected: unknown;
    actual: unknown;
    passed: boolean;
  }>;
  assertions_passed: number;
  assertions_total: number;
  error_message: string | null;
}

export interface ApiHistoryItem {
  id: string;
  method: HttpMethod;
  url: string;
  status_code: number | null;
  response_time_ms: number;
  response_size_bytes: number;
  response_content_type: string;
  assertions_passed: number;
  assertions_total: number;
  error_message: string | null;
  executed_at: string;
}

async function call<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...(init.headers as Record<string, string> | undefined),
  };
  if (init.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_BASE_URL}${path}`, { ...init, credentials: "include", headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status}).`;
    try {
      const body = (await res.json()) as { error?: { message?: string } };
      msg = body.error?.message ?? msg;
    } catch {
      // keep default
    }
    throw new ApiError(res.status, "API_TESTING_ERROR", msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const apiTestingClient = {
  listCollections: (token: string, projectId: string) =>
    call<ApiCollection[]>(`/projects/${projectId}/api-collections`, token),
  createCollection: (token: string, projectId: string, name: string, description = "") =>
    call<ApiCollection>(`/projects/${projectId}/api-collections`, token, {
      method: "POST",
      body: JSON.stringify({ name, description }),
    }),
  listSavedRequests: (token: string, projectId: string) =>
    call<ApiSavedRequest[]>(`/projects/${projectId}/api-requests`, token),
  saveRequest: (
    token: string,
    projectId: string,
    payload: {
      collection_id: string | null;
      name: string;
      method: HttpMethod;
      url: string;
      params: Record<string, string>;
      headers: Record<string, string>;
      auth: ApiAuthConfig;
      body: unknown;
      assertions: ApiAssertionRule[];
      timeout_seconds: number;
    },
  ) =>
    call<ApiSavedRequest>(`/projects/${projectId}/api-requests`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSavedRequest: (token: string, requestId: string) =>
    call<void>(`/api-requests/${requestId}`, token, { method: "DELETE" }),
  execute: (
    token: string,
    projectId: string,
    payload: {
      saved_request_id?: string | null;
      method: HttpMethod;
      url: string;
      params: Record<string, string>;
      headers: Record<string, string>;
      auth: ApiAuthConfig;
      body: unknown;
      assertions: ApiAssertionRule[];
      timeout_seconds: number;
    },
  ) =>
    call<ApiExecuteResult>(`/projects/${projectId}/api-testing/execute`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listHistory: (token: string, projectId: string) =>
    call<ApiHistoryItem[]>(`/projects/${projectId}/api-history`, token),
  saveAsTestCase: (
    token: string,
    projectId: string,
    payload: {
      suite_id: string | null;
      title: string;
      category: "functional" | "regression" | "smoke" | "integration";
      priority: "critical" | "high" | "medium" | "low";
      method: HttpMethod;
      url: string;
      params: Record<string, string>;
      headers: Record<string, string>;
      body: unknown;
      assertions: ApiAssertionRule[];
      expected_result: string;
    },
  ) =>
    call<{ id: string; code: string }>(
      `/projects/${projectId}/api-testing/save-as-test-case`,
      token,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
};
