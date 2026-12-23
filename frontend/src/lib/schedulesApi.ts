import { ApiError } from "./authApi";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type ScheduleTargetType = "test_case" | "suite";
export type ScheduleType = "once" | "daily" | "weekly" | "interval" | "cron";
export type MissedRunPolicy = "skip" | "run_once";

export interface ScheduleDTO {
  id: string;
  project_id: string;
  created_by: string;
  name: string;
  description: string;
  target_type: ScheduleTargetType;
  test_case_id: string | null;
  test_case_code: string | null;
  test_case_title: string | null;
  suite_id: string | null;
  suite_name: string | null;
  schedule_type: ScheduleType;
  run_at: string | null;
  time_of_day: string | null;
  days_of_week: number[];
  interval_minutes: number | null;
  cron_expression: string | null;
  timezone_name: string;
  environment_url: string;
  step_timeout_seconds: number;
  run_timeout_seconds: number;
  headless: boolean;
  enabled: boolean;
  allow_overlap: boolean;
  missed_run_policy: MissedRunPolicy;
  grace_period_minutes: number;
  last_run_at: string | null;
  next_run_at: string | null;
  last_run_id: string | null;
  last_status: string | null;
  missed_run_count: number;
  total_triggers: number;
  created_at: string;
  updated_at: string;
}

export interface ScheduleExecutionLogDTO {
  id: string;
  schedule_id: string;
  project_id: string;
  test_run_id: string | null;
  trigger_source: "scheduled" | "manual" | "catchup";
  outcome:
    | "triggered"
    | "skipped_overlap"
    | "missed_skipped"
    | "disabled_after_once"
    | "failed_to_trigger";
  scheduled_for: string | null;
  executed_at: string;
  detail: string;
}

export interface ScheduleTriggerResponseDTO {
  schedule_id: string;
  outcome: string;
  test_run_id: string | null;
  detail: string;
  next_run_at: string | null;
}

export interface SchedulePayload {
  name: string;
  description?: string;
  target_type: ScheduleTargetType;
  test_case_id?: string | null;
  suite_id?: string | null;
  schedule_type: ScheduleType;
  run_at?: string | null;
  time_of_day?: string | null;
  days_of_week?: number[];
  interval_minutes?: number | null;
  cron_expression?: string | null;
  timezone_name: string;
  environment_url?: string;
  step_timeout_seconds?: number;
  run_timeout_seconds?: number;
  headless?: boolean;
  enabled?: boolean;
  allow_overlap?: boolean;
  missed_run_policy?: MissedRunPolicy;
  grace_period_minutes?: number;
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
      // keep default
    }
    throw new ApiError(res.status, "SCHEDULE_ERROR", msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const schedulesApi = {
  listTimezones: () => call<string[]>("/schedules/timezones", null),
  list: (token: string, projectId: string) =>
    call<ScheduleDTO[]>(`/projects/${projectId}/schedules`, token),
  create: (token: string, projectId: string, payload: SchedulePayload) =>
    call<ScheduleDTO>(`/projects/${projectId}/schedules`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (token: string, scheduleId: string, payload: Partial<SchedulePayload>) =>
    call<ScheduleDTO>(`/schedules/${scheduleId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  toggle: (token: string, scheduleId: string, enabled: boolean) =>
    call<ScheduleDTO>(`/schedules/${scheduleId}/toggle`, token, {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  runNow: (token: string, scheduleId: string) =>
    call<ScheduleTriggerResponseDTO>(`/schedules/${scheduleId}/run-now`, token, {
      method: "POST",
    }),
  history: (token: string, scheduleId: string) =>
    call<ScheduleExecutionLogDTO[]>(`/schedules/${scheduleId}/history`, token),
  remove: (token: string, scheduleId: string) =>
    call<void>(`/schedules/${scheduleId}`, token, { method: "DELETE" }),
};
