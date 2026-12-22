import { RefreshCw, ShieldCheck } from "lucide-react";
import { Badge, Button, Card, Input } from "../../components/ui";
import type { SystemHealthSnapshot } from "../../types/health";

export function SettingsPage({
  health,
  onRefreshHealth,
}: {
  health: SystemHealthSnapshot;
  onRefreshHealth: () => void;
}) {
  const apiUp = health.live?.status === "ok";
  const dbUp = health.ready?.database.status === "up";
  const aiUp = health.ready?.ai_provider.status === "up";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Settings</h1>
          <p className="text-xs text-text-secondary">
            Live backend environment readiness and execution safety configuration.
          </p>
        </div>
        <Button
          variant="secondary"
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          onClick={onRefreshHealth}
        >
          Refresh Probes
        </Button>
      </div>

      {/* Live Environment Readiness (Real Backend Calls) */}
      <Card className="overflow-hidden">
        <div className="border-b border-border bg-surface px-4 py-2.5">
          <h2 className="text-xs font-medium text-text">Live Environment Status (Real API)</h2>
        </div>
        <div className="divide-y divide-border text-xs">
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">FastAPI Backend (/api/v1/health/live)</p>
              <p className="text-[11px] text-text-muted">
                {apiUp
                  ? `${health.live?.service} v${health.live?.version}`
                  : (health.error ?? "Offline")}
              </p>
            </div>
            <Badge tone={apiUp ? "pass" : "fail"}>{apiUp ? "Online" : "Offline"}</Badge>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">PostgreSQL Database (/api/v1/health/ready)</p>
              <p className="font-mono text-[11px] text-text-muted">
                {health.ready?.database.detail ?? "Pending probe"}
              </p>
            </div>
            <Badge tone={dbUp ? "pass" : "fail"}>{dbUp ? "Connected" : "Unavailable"}</Badge>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">Gemini API Key (Backend .env)</p>
              <p className="font-mono text-[11px] text-text-muted">
                {health.ready?.ai_provider.detail ?? "Pending probe"}
              </p>
            </div>
            <Badge tone={aiUp ? "pass" : "warn"}>{aiUp ? "Configured" : "Not Set"}</Badge>
          </div>
        </div>
      </Card>

      <Card className="space-y-4 p-4">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          <ShieldCheck className="h-4 w-4 text-status-pass" />
          Execution &amp; Security Policy (Read-Only View)
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input label="API Base URL" value="/api/v1" readOnly className="font-mono" />
          <Input label="Default Step Timeout (s)" value="30" readOnly className="font-mono" />
          <Input label="Max Run Timeout (s)" value="120" readOnly className="font-mono" />
          <Input label="Secrets Storage" value="Backend .env only (never bundled)" readOnly />
        </div>
      </Card>
    </div>
  );
}
