import { ApiError } from "./authApi";
import type { ApiTestRun } from "./executionApi";
import type { ApiTestStep } from "./workspaceApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface WebActionSpec {
  id: string;
  label: string;
  category: "navigation" | "interaction" | "assertion" | "utility" | string;
  description: string;
  requires_selector: boolean;
  requires_input: boolean;
  requires_expected: boolean;
  selector_placeholder: string;
  input_placeholder: string;
  expected_placeholder: string;
}

export interface BrowserProfile {
  browser: "chromium" | "firefox" | "webkit";
  width: number;
  height: number;
  headless: boolean;
}

export interface BrowserOption {
  id: BrowserProfile["browser"];
  label: string;
  available: boolean;
  note: string;
}

export interface WebActionCatalog {
  actions: WebActionSpec[];
  browsers: BrowserOption[];
}

export interface WebValidationIssue {
  step_order: number;
  field: string;
  message: string;
}

export interface WebValidateResponse {
  valid: boolean;
  authorized_origin: string;
  issues: WebValidationIssue[];
}

export interface StepExecutionResult {
  step: number;
  action: string;
  selector: string;
  input_value: string;
  expected: string;
  actual: string;
  status: "passed" | "failed" | "skipped" | "error";
  passed: boolean;
  duration_ms: number;
  timeout_ms: number;
  error_message: string | null;
  artifact_id: string | null;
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
    throw new ApiError(res.status, "WEB_AUTOMATION_ERROR", msg);
  }
  return (await res.json()) as T;
}

export const webAutomationApi = {
  getActionCatalog: (token: string | null) =>
    call<WebActionCatalog>("/web-automation/actions", token),
  validateSteps: (
    token: string,
    projectId: string,
    steps: ApiTestStep[],
    environmentUrl?: string,
  ) =>
    call<WebValidateResponse>(`/projects/${projectId}/web-automation/validate`, token, {
      method: "POST",
      body: JSON.stringify({
        steps: steps.map((s, idx) => ({
          step_order: idx + 1,
          action: s.action,
          selector: s.selector,
          input_value: s.input_value,
          expected_value: s.expected_value,
          timeout_ms: s.timeout_ms ?? null,
        })),
        environment_url: environmentUrl || undefined,
      }),
    }),
  executeCase: (
    token: string,
    projectId: string,
    payload: {
      test_case_id: string;
      run_name?: string;
      browsers: BrowserProfile[];
      step_timeout_seconds: number;
      run_timeout_seconds: number;
    },
  ) =>
    call<ApiTestRun>(`/projects/${projectId}/web-automation/execute`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export const defaultProfiles: BrowserProfile[] = [
  { browser: "chromium", width: 1280, height: 720, headless: true },
];

export function validProfiles(profiles: BrowserProfile[]) {
  return (
    profiles.length > 0 &&
    profiles.every((p) =>
      [p.width, p.height].every((v) => Number.isInteger(v) && v >= 240 && v <= 2560),
    )
  );
}
