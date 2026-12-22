import type {
  HealthLiveResponse,
  HealthReadyResponse,
  SystemHealthSnapshot,
} from "../types/health";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

function nowMs(): number {
  return typeof performance !== "undefined" ? performance.now() : Date.now();
}

export async function fetchSystemHealth(): Promise<SystemHealthSnapshot> {
  const checkedAt = new Date().toISOString();
  const liveStart = nowMs();
  const readyStart = nowMs();

  try {
    const [liveWrapped, readyWrapped] = await Promise.all([
      fetch(`${API_BASE_URL}/health/live`).then((res) => ({
        res,
        elapsed: Math.round(nowMs() - liveStart),
      })),
      fetch(`${API_BASE_URL}/health/ready`).then((res) => ({
        res,
        elapsed: Math.round(nowMs() - readyStart),
      })),
    ]);

    if (!liveWrapped.res.ok) {
      return {
        live: null,
        ready: null,
        error: `Backend liveness probe returned HTTP ${liveWrapped.res.status}.`,
        checkedAt,
        liveLatencyMs: liveWrapped.elapsed,
        readyLatencyMs: readyWrapped.elapsed,
      };
    }

    const live = (await liveWrapped.res.json()) as HealthLiveResponse;
    // /health/ready intentionally returns HTTP 503 JSON when PostgreSQL is unavailable.
    const ready = (await readyWrapped.res.json()) as HealthReadyResponse;

    return {
      live,
      ready,
      error: null,
      checkedAt,
      liveLatencyMs: liveWrapped.elapsed,
      readyLatencyMs: readyWrapped.elapsed,
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : "Unable to reach FastAPI backend.";
    return {
      live: null,
      ready: null,
      error: message,
      checkedAt,
      liveLatencyMs: null,
      readyLatencyMs: null,
    };
  }
}
