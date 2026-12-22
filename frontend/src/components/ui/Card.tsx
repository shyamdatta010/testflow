import type { HTMLAttributes, ReactNode } from "react";
import { AlertTriangle, CheckCircle2, ListFilter, XCircle } from "lucide-react";
import { cn } from "./cn";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
}

export function Card({ className, children, ...props }: CardProps) {
  return (
    <div className={cn("rounded-lg border border-border bg-bg", className)} {...props}>
      {children}
    </div>
  );
}

export type KpiTone = "pass" | "warn" | "fail";

export interface KpiCardProps {
  value: string | number;
  label: string;
  tone: KpiTone;
  onFilterClick?: () => void;
  active?: boolean;
  filterLabel?: string;
}

const ACCENT_BAR: Record<KpiTone, string> = {
  pass: "bg-status-pass",
  warn: "bg-status-warn",
  fail: "bg-status-fail",
};

function KpiIcon({ tone }: { tone: KpiTone }) {
  if (tone === "pass") {
    return <CheckCircle2 className="h-4 w-4 text-status-pass shrink-0" aria-hidden="true" />;
  }
  if (tone === "warn") {
    return <AlertTriangle className="h-4 w-4 text-status-warn shrink-0" aria-hidden="true" />;
  }
  return <XCircle className="h-4 w-4 text-status-fail shrink-0" aria-hidden="true" />;
}

export function KpiCard({
  value,
  label,
  tone,
  onFilterClick,
  active = false,
  filterLabel,
}: KpiCardProps) {
  return (
    <div
      className={cn(
        "relative flex items-center justify-between overflow-hidden rounded-lg border bg-bg px-4 py-3.5 transition-colors",
        active
          ? "border-border-strong bg-surface/40"
          : "border-border hover:border-border-strong/70",
      )}
    >
      <span
        className={cn("absolute inset-y-2.5 left-0 w-[3px] rounded-r-sm", ACCENT_BAR[tone])}
        aria-hidden="true"
      />
      <div className="pl-2">
        <div className="flex items-center gap-2">
          <span className="text-[26px] font-semibold leading-none tracking-tight tabular-nums text-text">
            {value}
          </span>
          <KpiIcon tone={tone} />
        </div>
        <p className="mt-1.5 text-xs text-text-secondary">{label}</p>
      </div>
      {onFilterClick && (
        <button
          type="button"
          onClick={onFilterClick}
          aria-label={filterLabel ?? `Filter by ${label}`}
          title={filterLabel ?? `Filter by ${label}`}
          className={cn(
            "rounded-md p-1.5 transition-colors",
            active
              ? "bg-surface-active text-text"
              : "text-text-muted hover:bg-surface hover:text-text",
          )}
        >
          <ListFilter className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
