import type { ReactNode } from "react";
import { AlertCircle, Database, Inbox, RefreshCw, ShieldOff } from "lucide-react";
import { Button } from "./Button";
import { cn } from "./cn";

export function LoadingState({
  label = "Loading data…",
  rows = 4,
  className,
}: {
  label?: string;
  rows?: number;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("rounded-lg border border-border bg-bg p-5", className)}
    >
      <p className="mb-3 text-xs text-text-muted">{label}</p>
      <div className="space-y-2.5">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-8 w-full animate-pulse rounded-md bg-surface" />
        ))}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
  className,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-border bg-bg px-6 py-12 text-center",
        className,
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-md border border-border bg-surface text-text-muted">
        {icon ?? <Inbox className="h-5 w-5" aria-hidden="true" />}
      </div>
      <p className="text-sm font-medium text-text">{title}</p>
      <p className="mt-1 max-w-md text-xs text-text-muted">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ForbiddenState({
  title = "Access restricted (403)",
  description = "Your read-only Viewer role cannot perform this action or access restricted execution credentials.",
  action,
  className,
}: {
  title?: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-border bg-bg px-6 py-12 text-center",
        className,
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-md border border-status-warn/40 bg-status-warn/10 text-status-warn">
        <ShieldOff className="h-5 w-5" aria-hidden="true" />
      </div>
      <p className="text-sm font-medium text-text">{title}</p>
      <p className="mt-1 max-w-md text-xs text-text-secondary">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Unable to load data",
  message,
  onRetry,
  className,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-status-fail/40 bg-bg px-6 py-10 text-center",
        className,
      )}
    >
      <AlertCircle className="mb-2.5 h-6 w-6 text-status-fail" aria-hidden="true" />
      <p className="text-sm font-medium text-text">{title}</p>
      <p className="mt-1 max-w-md font-mono text-xs text-text-secondary">{message}</p>
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          className="mt-4"
          leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
          onClick={onRetry}
        >
          Retry
        </Button>
      )}
    </div>
  );
}

export function PreviewDataBanner({
  moduleName,
  phase = "Phase 3+",
}: {
  moduleName: string;
  phase?: string;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-surface/60 px-3 py-2 text-[11px] text-text-secondary">
      <div className="flex items-center gap-2">
        <Database className="h-3.5 w-3.5 shrink-0 text-status-warn" aria-hidden="true" />
        <span>
          <strong className="font-medium text-text">Temporary Preview Data:</strong> {moduleName}{" "}
          uses isolated mock data from{" "}
          <code className="font-mono text-text">src/mocks/mockData.ts</code> until backend APIs ship
          in {phase}.
        </span>
      </div>
    </div>
  );
}
