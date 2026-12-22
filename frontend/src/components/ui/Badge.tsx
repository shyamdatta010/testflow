import type { ReactNode } from "react";
import { cn } from "./cn";

export type BadgeTone = "neutral" | "pass" | "warn" | "fail" | "info";

export interface BadgeProps {
  tone?: BadgeTone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "text-text-secondary border-border bg-surface/50",
  pass: "text-status-pass border-status-pass/30 bg-status-pass/10",
  warn: "text-status-warn border-status-warn/30 bg-status-warn/10",
  fail: "text-status-fail border-status-fail/30 bg-status-fail/10",
  info: "text-chart-hover border-chart-primary/35 bg-chart-primary/10",
};

export function Badge({ tone = "neutral", icon, children, className }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[5px] border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}
