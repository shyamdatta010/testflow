export interface HealthLiveResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface DependencyStatus {
  status: "up" | "down" | "not_configured";
  detail: string;
}

export interface HealthReadyResponse {
  status: "ready" | "degraded";
  service: string;
  version: string;
  timestamp: string;
  database: DependencyStatus;
  ai_provider: DependencyStatus;
}

export interface SystemHealthSnapshot {
  live: HealthLiveResponse | null;
  ready: HealthReadyResponse | null;
  error: string | null;
  checkedAt: string | null;
  liveLatencyMs: number | null;
  readyLatencyMs: number | null;
}
