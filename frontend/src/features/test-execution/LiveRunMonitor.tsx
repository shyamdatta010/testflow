import { useEffect, useState } from "react";
import { AlertTriangle, Radio, RefreshCw } from "lucide-react";
import {
  executionApi,
  streamRunEvents,
  type ApiTestRun,
  type RunStreamEventDTO,
} from "../../lib/executionApi";
import { Badge } from "../../components/ui";

const MAX_LOG_LINES = 200;

export interface LiveRunMonitorProps {
  token: string;
  run: ApiTestRun;
  onRunUpdated?: (updated: ApiTestRun) => void;
}

function fmtElapsed(ms: number): string {
  const sec = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function LiveRunMonitor({ token, run, onRunUpdated }: LiveRunMonitorProps) {
  const [connState, setConnState] = useState<
    "connecting" | "live" | "reconnecting" | "polling" | "closed"
  >("connecting");
  const [status, setStatus] = useState<string>(run.status);
  const [total, setTotal] = useState(run.total_count);
  const [completed, setCompleted] = useState(
    run.passed_count + run.failed_count + run.skipped_count,
  );
  const [passed, setPassed] = useState(run.passed_count);
  const [failed, setFailed] = useState(run.failed_count);
  const [skipped, setSkipped] = useState(run.skipped_count);
  const [elapsedMs, setElapsedMs] = useState(run.duration_ms);
  const [currentCase, setCurrentCase] = useState<string>("—");
  const [currentStep, setCurrentStep] = useState<string>("—");
  const [failureAlerts, setFailureAlerts] = useState<string[]>([]);
  const [logs, setLogs] = useState<Array<{ id: string; text: string; tone: "info" | "fail" }>>([]);

  useEffect(() => {
    setStatus(run.status);
    setTotal(run.total_count);
    setCompleted(run.passed_count + run.failed_count + run.skipped_count);
    setPassed(run.passed_count);
    setFailed(run.failed_count);
    setSkipped(run.skipped_count);
    setElapsedMs(run.duration_ms);
    setCurrentCase("—");
    setCurrentStep("—");
    setFailureAlerts([]);
    setLogs([]);

    const controller = new AbortController();
    const handleEvent = (ev: RunStreamEventDTO) => {
      if (typeof ev.total_count === "number") setTotal(ev.total_count);
      if (typeof ev.completed === "number") setCompleted(ev.completed);
      if (typeof ev.passed_count === "number") setPassed(ev.passed_count);
      if (typeof ev.failed_count === "number") setFailed(ev.failed_count);
      if (typeof ev.skipped_count === "number") setSkipped(ev.skipped_count);
      if (typeof ev.elapsed_ms === "number") setElapsedMs(ev.elapsed_ms);
      if (
        ev.status &&
        (ev.type === "run.started" || ev.type === "run.completed" || ev.type === "run.cancelled")
      ) {
        setStatus(ev.status);
      }

      if (ev.type === "case.started") {
        setCurrentCase(`${ev.test_case_code ?? ""} ${ev.test_case_title ?? ""}`.trim() || "—");
        setCurrentStep("Starting…");
      } else if (ev.type === "step.progress") {
        setCurrentStep(`Step ${ev.step ?? "?"}: ${ev.action ?? "action"} (${ev.status ?? "done"})`);
      } else if (ev.type === "run.failure") {
        const msg = `${ev.test_case_code ?? "Test"}: ${ev.message ?? "Failed"}`;
        setFailureAlerts((prev) => [...prev.slice(-4), msg]);
      } else if (ev.type === "run.completed" || ev.type === "run.cancelled") {
        setCurrentStep("Finished");
        if (onRunUpdated) {
          void executionApi
            .getRun(token, run.id)
            .then(onRunUpdated)
            .catch(() => undefined);
        }
      }

      if (ev.message) {
        const line = `[${ev.type}] ${ev.message}`;
        setLogs((prev) => [
          ...prev.slice(-(MAX_LOG_LINES - 1)),
          {
            id: `${ev.seq ?? Date.now()}-${prev.length}`,
            text: line,
            tone: ev.type === "run.failure" || ev.type === "run.cancelled" ? "fail" : "info",
          },
        ]);
      }
    };

    void streamRunEvents(token, run.id, {
      signal: controller.signal,
      onEvent: handleEvent,
      onStateChange: setConnState,
    });

    return () => controller.abort();
  }, [
    token,
    run.id,
    run.status,
    run.total_count,
    run.passed_count,
    run.failed_count,
    run.skipped_count,
    run.duration_ms,
    onRunUpdated,
  ]);

  // Automatic polling fallback if SSE fails or is unavailable behind a restrictive proxy.
  useEffect(() => {
    if (connState !== "polling") return;
    const isActive = status === "queued" || status === "running";
    if (!isActive) return;
    const timer = window.setInterval(() => {
      void executionApi
        .getRun(token, run.id)
        .then((latest) => {
          setStatus(latest.status);
          setTotal(latest.total_count);
          setCompleted(latest.passed_count + latest.failed_count + latest.skipped_count);
          setPassed(latest.passed_count);
          setFailed(latest.failed_count);
          setSkipped(latest.skipped_count);
          setElapsedMs(latest.duration_ms);
          onRunUpdated?.(latest);
        })
        .catch(() => undefined);
    }, 2000);
    return () => window.clearInterval(timer);
  }, [connState, status, token, run.id, onRunUpdated]);

  const remaining = Math.max(0, total - completed);
  const pct = total > 0 ? Math.min(100, Math.round((completed / total) * 100)) : 0;

  return (
    <div className="space-y-2.5 rounded-md border border-border bg-bg p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          {connState === "live" ? (
            <Radio className="h-3.5 w-3.5 text-status-pass" />
          ) : connState === "polling" ? (
            <RefreshCw className="h-3.5 w-3.5 text-status-warn" />
          ) : (
            <Radio className="h-3.5 w-3.5 text-text-muted" />
          )}
          <span>Live Execution Monitor</span>
          <Badge
            tone={
              connState === "live"
                ? "pass"
                : connState === "polling" || connState === "reconnecting"
                  ? "warn"
                  : "neutral"
            }
          >
            {connState === "live"
              ? "SSE Live"
              : connState === "polling"
                ? "Polling Fallback"
                : connState === "reconnecting"
                  ? "Reconnecting…"
                  : connState === "closed"
                    ? "Stream Closed"
                    : "Connecting…"}
          </Badge>
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px] tabular-nums text-text-secondary">
          <span>Status: {status}</span>
          <span>Elapsed: {fmtElapsed(elapsedMs)}</span>
          <span>{pct}%</span>
        </div>
      </div>

      <div className="h-1.5 w-full overflow-hidden rounded bg-surface">
        <div
          className={`h-full transition-all duration-300 ${
            failed > 0 ? "bg-status-fail" : "bg-chart-hover"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>

      <div className="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-5">
        <div className="rounded border border-border bg-surface px-2 py-1">
          <span className="text-text-muted">Done:</span>{" "}
          <strong className="text-text">
            {completed}/{total}
          </strong>
        </div>
        <div className="rounded border border-border bg-surface px-2 py-1">
          <span className="text-text-muted">Remaining:</span>{" "}
          <strong className="text-text">{remaining}</strong>
        </div>
        <div className="rounded border border-border bg-surface px-2 py-1">
          <span className="text-text-muted">Passed:</span>{" "}
          <strong className="text-status-pass">{passed}</strong>
        </div>
        <div className="rounded border border-border bg-surface px-2 py-1">
          <span className="text-text-muted">Failed:</span>{" "}
          <strong className="text-status-fail">{failed}</strong>
        </div>
        <div className="rounded border border-border bg-surface px-2 py-1">
          <span className="text-text-muted">Skipped:</span>{" "}
          <strong className="text-status-warn">{skipped}</strong>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-2 text-[11px] sm:grid-cols-2">
        <p className="truncate text-text-muted">
          <strong className="text-text-secondary">Current Case:</strong> {currentCase}
        </p>
        <p className="truncate text-text-muted">
          <strong className="text-text-secondary">Current Step:</strong> {currentStep}
        </p>
      </div>

      {failureAlerts.length > 0 && (
        <div className="space-y-1 rounded border border-status-fail/40 bg-status-fail/5 p-2 text-[11px] text-status-fail">
          <div className="flex items-center gap-1.5 font-medium">
            <AlertTriangle className="h-3.5 w-3.5" />
            Failure Notifications ({failureAlerts.length})
          </div>
          {failureAlerts.map((alert, idx) => (
            <p key={idx} className="truncate">
              {alert}
            </p>
          ))}
        </div>
      )}

      <div className="max-h-36 overflow-y-auto rounded border border-border bg-surface p-2 font-mono text-[10.5px] leading-relaxed">
        {logs.length === 0 ? (
          <p className="text-text-muted">Waiting for live execution events…</p>
        ) : (
          logs.map((line) => (
            <div
              key={line.id}
              className={line.tone === "fail" ? "text-status-fail" : "text-text-secondary"}
            >
              {line.text}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
