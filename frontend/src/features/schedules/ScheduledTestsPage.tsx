import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, Edit3, History, LogIn, Pause, Play, Plus, Trash2 } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Input,
  Modal,
  Select,
  Textarea,
  useNotification,
} from "../../components/ui";
import {
  schedulesApi,
  type MissedRunPolicy,
  type ScheduleDTO,
  type ScheduleExecutionLogDTO,
  type SchedulePayload,
  type ScheduleTargetType,
  type ScheduleType,
} from "../../lib/schedulesApi";
import {
  workspaceApi,
  type ApiProject,
  type ApiTestCase,
  type ApiTestSuite,
} from "../../lib/workspaceApi";

const WEEKDAYS: Array<{ id: number; label: string }> = [
  { id: 0, label: "Mon" },
  { id: 1, label: "Tue" },
  { id: 2, label: "Wed" },
  { id: 3, label: "Thu" },
  { id: 4, label: "Fri" },
  { id: 5, label: "Sat" },
  { id: 6, label: "Sun" },
];

function formatDateTime(iso: string | null, tz: string): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-GB", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: tz,
    }).format(new Date(iso));
  } catch {
    return new Date(iso).toLocaleString();
  }
}

function summarizeRule(s: ScheduleDTO): string {
  if (s.schedule_type === "once") return `Once · ${formatDateTime(s.run_at, s.timezone_name)}`;
  if (s.schedule_type === "daily") return `Daily at ${s.time_of_day ?? "09:00"}`;
  if (s.schedule_type === "weekly") {
    const names = (s.days_of_week ?? [])
      .map((d) => WEEKDAYS.find((w) => w.id === d)?.label ?? "")
      .filter(Boolean)
      .join(", ");
    return `Weekly (${names || "—"}) at ${s.time_of_day ?? "09:00"}`;
  }
  if (s.schedule_type === "interval") return `Every ${s.interval_minutes ?? 60} min`;
  return `Cron: ${s.cron_expression ?? "—"}`;
}

export function ScheduledTestsPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [automatedCases, setAutomatedCases] = useState<ApiTestCase[]>([]);
  const [timezones, setTimezones] = useState<string[]>(["UTC", "Asia/Kolkata"]);
  const [schedules, setSchedules] = useState<ScheduleDTO[]>([]);
  const [loading, setLoading] = useState(false);

  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState<ScheduleDTO | null>(null);
  const [saving, setSaving] = useState(false);

  // Form fields
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [targetType, setTargetType] = useState<ScheduleTargetType>("suite");
  const [suiteId, setSuiteId] = useState("");
  const [testCaseId, setTestCaseId] = useState("");
  const [scheduleType, setScheduleType] = useState<ScheduleType>("daily");
  const [runAt, setRunAt] = useState("");
  const [timeOfDay, setTimeOfDay] = useState("09:00");
  const [daysOfWeek, setDaysOfWeek] = useState<number[]>([0, 2, 4]);
  const [intervalMinutes, setIntervalMinutes] = useState("60");
  const [cronExpression, setCronExpression] = useState("0 9 * * 1-5");
  const [timezoneName, setTimezoneName] = useState("UTC");
  const [missedPolicy, setMissedPolicy] = useState<MissedRunPolicy>("skip");
  const [graceMinutes, setGraceMinutes] = useState("15");
  const [allowOverlap, setAllowOverlap] = useState(false);
  const [stepTimeout, setStepTimeout] = useState("15");
  const [runTimeout, setRunTimeout] = useState("90");

  const [historySchedule, setHistorySchedule] = useState<ScheduleDTO | null>(null);
  const [historyRows, setHistoryRows] = useState<ScheduleExecutionLogDTO[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<ScheduleDTO | null>(null);

  useEffect(() => {
    void schedulesApi
      .listTimezones()
      .then(setTimezones)
      .catch(() => undefined);
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  const loadData = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    try {
      const [schedRes, suiteRes, caseRes] = await Promise.all([
        schedulesApi.list(accessToken, projectId),
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        workspaceApi.listTestCases(accessToken, projectId, {
          execution_type: "automated",
          page: 1,
          page_size: 100,
        }),
      ]);
      setSchedules(schedRes);
      setSuites(suiteRes.items);
      setAutomatedCases(caseRes.items);
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not load schedules",
        description: err instanceof Error ? err.message : "Try again.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, projectId, notify]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function openCreate() {
    setEditing(null);
    setName("");
    setDescription("");
    setTargetType(suites.length > 0 ? "suite" : "test_case");
    setSuiteId(suites[0]?.id ?? "");
    setTestCaseId(automatedCases[0]?.id ?? "");
    setScheduleType("daily");
    setRunAt("");
    setTimeOfDay("09:00");
    setDaysOfWeek([0, 2, 4]);
    setIntervalMinutes("60");
    setCronExpression("0 9 * * 1-5");
    setTimezoneName("UTC");
    setMissedPolicy("skip");
    setGraceMinutes("15");
    setAllowOverlap(false);
    setStepTimeout("15");
    setRunTimeout("90");
    setEditorOpen(true);
  }

  function openEdit(s: ScheduleDTO) {
    setEditing(s);
    setName(s.name);
    setDescription(s.description);
    setTargetType(s.target_type);
    setSuiteId(s.suite_id ?? "");
    setTestCaseId(s.test_case_id ?? "");
    setScheduleType(s.schedule_type);
    setRunAt(s.run_at ? s.run_at.slice(0, 16) : "");
    setTimeOfDay(s.time_of_day ?? "09:00");
    setDaysOfWeek(s.days_of_week ?? []);
    setIntervalMinutes(String(s.interval_minutes ?? 60));
    setCronExpression(s.cron_expression ?? "0 9 * * 1-5");
    setTimezoneName(s.timezone_name);
    setMissedPolicy(s.missed_run_policy);
    setGraceMinutes(String(s.grace_period_minutes));
    setAllowOverlap(s.allow_overlap);
    setStepTimeout(String(s.step_timeout_seconds));
    setRunTimeout(String(s.run_timeout_seconds));
    setEditorOpen(true);
  }

  async function handleSave() {
    if (!accessToken || !projectId || name.trim().length < 2) return;
    const payload: SchedulePayload = {
      name: name.trim(),
      description: description.trim(),
      target_type: targetType,
      test_case_id: targetType === "test_case" ? testCaseId || null : null,
      suite_id: targetType === "suite" ? suiteId || null : null,
      schedule_type: scheduleType,
      run_at: scheduleType === "once" && runAt ? new Date(runAt).toISOString() : null,
      time_of_day: scheduleType === "daily" || scheduleType === "weekly" ? timeOfDay : null,
      days_of_week: scheduleType === "weekly" ? daysOfWeek : [],
      interval_minutes: scheduleType === "interval" ? Number(intervalMinutes) || 60 : null,
      cron_expression: scheduleType === "cron" ? cronExpression.trim() : null,
      timezone_name: timezoneName,
      missed_run_policy: missedPolicy,
      grace_period_minutes: Number(graceMinutes) || 15,
      allow_overlap: allowOverlap,
      step_timeout_seconds: Math.min(30, Math.max(1, Number(stepTimeout) || 15)),
      run_timeout_seconds: Math.min(120, Math.max(5, Number(runTimeout) || 90)),
    };
    setSaving(true);
    try {
      if (editing) {
        await schedulesApi.update(accessToken, editing.id, payload);
        notify({ tone: "pass", title: "Schedule updated" });
      } else {
        await schedulesApi.create(accessToken, projectId, payload);
        notify({ tone: "pass", title: "Schedule created" });
      }
      setEditorOpen(false);
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not save schedule",
        description: err instanceof Error ? err.message : "Check inputs.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleToggle(s: ScheduleDTO) {
    if (!accessToken) return;
    try {
      await schedulesApi.toggle(accessToken, s.id, !s.enabled);
      notify({ tone: "pass", title: s.enabled ? "Schedule paused" : "Schedule enabled" });
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not update schedule state",
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  async function handleRunNow(s: ScheduleDTO) {
    if (!accessToken) return;
    try {
      const res = await schedulesApi.runNow(accessToken, s.id);
      notify({
        tone: res.outcome === "triggered" ? "pass" : "warn",
        title: res.outcome === "triggered" ? "Scheduled run queued" : "Run skipped",
        description: res.detail,
      });
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not trigger schedule",
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  async function openHistory(s: ScheduleDTO) {
    if (!accessToken) return;
    setHistorySchedule(s);
    try {
      const rows = await schedulesApi.history(accessToken, s.id);
      setHistoryRows(rows);
    } catch {
      setHistoryRows([]);
    }
  }

  async function handleDelete() {
    if (!accessToken || !deleteTarget) return;
    try {
      await schedulesApi.remove(accessToken, deleteTarget.id);
      notify({ tone: "pass", title: "Schedule deleted" });
      setDeleteTarget(null);
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to view Scheduled Tests"
        description="Automate one-time, daily, weekly, interval, or cron executions of automated test cases and suites."
        action={
          <Link to="/login">
            <Button variant="primary" leftIcon={<LogIn className="h-3.5 w-3.5" />}>
              Sign In
            </Button>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Scheduled Tests</h1>
          <p className="text-xs text-text-secondary">
            Single-worker scheduler for one-time, daily, weekly, interval, and cron automated runs
            (FR-026).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Project"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            containerClassName="w-56"
            options={
              projects.length > 0
                ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                : [{ value: "", label: "No projects yet" }]
            }
          />
          {!isViewer && (
            <Button
              variant="primary"
              disabled={!projectId}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={openCreate}
            >
              New Schedule
            </Button>
          )}
        </div>
      </div>

      <Card className="overflow-hidden">
        {loading ? (
          <p className="p-6 text-center text-xs text-text-muted">Loading schedules…</p>
        ) : schedules.length === 0 ? (
          <div className="p-8 text-center">
            <CalendarClock className="mx-auto mb-2 h-6 w-6 text-text-muted" />
            <p className="text-xs font-medium text-text">No schedules configured yet</p>
            <p className="mt-1 text-[11.5px] text-text-muted">
              Schedule automated API/Web test cases or suites with overlap protection and missed-run
              recovery.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-surface text-[11px] text-text-secondary">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Schedule</th>
                  <th className="px-4 py-2.5 font-medium">Target</th>
                  <th className="px-4 py-2.5 font-medium">Frequency</th>
                  <th className="px-4 py-2.5 font-medium">Next Run</th>
                  <th className="px-4 py-2.5 font-medium">Last Run</th>
                  <th className="px-4 py-2.5 font-medium">Policy / Status</th>
                  <th className="px-4 py-2.5 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {schedules.map((s) => (
                  <tr key={s.id} className="hover:bg-surface-hover/50">
                    <td className="px-4 py-3">
                      <p className="font-medium text-text">{s.name}</p>
                      <p className="text-[11px] text-text-muted">{s.timezone_name}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone="neutral">{s.target_type === "suite" ? "Suite" : "Case"}</Badge>
                      <p className="mt-1 text-[11px] text-text-secondary">
                        {s.target_type === "suite"
                          ? (s.suite_name ?? "—")
                          : `${s.test_case_code ?? ""} ${s.test_case_title ?? ""}`}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-text-secondary">{summarizeRule(s)}</td>
                    <td className="px-4 py-3 text-text-secondary">
                      {s.enabled ? formatDateTime(s.next_run_at, s.timezone_name) : "Paused"}
                    </td>
                    <td className="px-4 py-3 text-text-secondary">
                      <div>{formatDateTime(s.last_run_at, s.timezone_name)}</div>
                      {s.last_status && (
                        <span className="text-[10.5px] text-text-muted">
                          {s.last_status.replace(/_/g, " ")} · {s.total_triggers} run(s)
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        <Badge tone={s.enabled ? "pass" : "warn"}>
                          {s.enabled ? "Enabled" : "Disabled"}
                        </Badge>
                        {s.missed_run_count > 0 && (
                          <Badge tone="warn">{s.missed_run_count} missed</Badge>
                        )}
                      </div>
                      <p className="mt-1 text-[10.5px] text-text-muted">
                        Missed: {s.missed_run_policy} · Overlap:{" "}
                        {s.allow_overlap ? "allow" : "skip"}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`History for ${s.name}`}
                          onClick={() => void openHistory(s)}
                        >
                          <History className="h-3.5 w-3.5" />
                        </Button>
                        {!isViewer && (
                          <>
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Run ${s.name} now`}
                              onClick={() => void handleRunNow(s)}
                            >
                              <Play className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`${s.enabled ? "Disable" : "Enable"} ${s.name}`}
                              onClick={() => void handleToggle(s)}
                            >
                              <Pause className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Edit ${s.name}`}
                              onClick={() => openEdit(s)}
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Delete ${s.name}`}
                              onClick={() => setDeleteTarget(s)}
                            >
                              <Trash2 className="h-3.5 w-3.5 text-status-fail" />
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        title={editing ? "Edit Schedule" : "Create Scheduled Test Run"}
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditorOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={saving || !name.trim()}
              onClick={() => void handleSave()}
            >
              {saving ? "Saving…" : editing ? "Save Changes" : "Create Schedule"}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Input
              label="Schedule Name"
              placeholder="Nightly Smoke Regression"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <Select
              label="Timezone"
              value={timezoneName}
              onChange={(e) => setTimezoneName(e.target.value)}
              options={timezones.map((tz) => ({ value: tz, label: tz }))}
            />
          </div>
          <Textarea
            label="Description (optional)"
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select
              label="Target Type"
              value={targetType}
              onChange={(e) => setTargetType(e.target.value as ScheduleTargetType)}
              options={[
                { value: "suite", label: "Test Suite" },
                { value: "test_case", label: "Automated Test Case" },
              ]}
            />
            {targetType === "suite" ? (
              <Select
                label="Test Suite"
                value={suiteId}
                onChange={(e) => setSuiteId(e.target.value)}
                options={
                  suites.length > 0
                    ? suites.map((st) => ({ value: st.id, label: st.name }))
                    : [{ value: "", label: "No suites" }]
                }
              />
            ) : (
              <Select
                label="Automated Test Case"
                value={testCaseId}
                onChange={(e) => setTestCaseId(e.target.value)}
                options={
                  automatedCases.length > 0
                    ? automatedCases.map((tc) => ({
                        value: tc.id,
                        label: `${tc.code} — ${tc.title}`,
                      }))
                    : [{ value: "", label: "No automated cases" }]
                }
              />
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select
              label="Schedule Frequency"
              value={scheduleType}
              onChange={(e) => setScheduleType(e.target.value as ScheduleType)}
              options={[
                { value: "once", label: "One-time" },
                { value: "daily", label: "Daily" },
                { value: "weekly", label: "Weekly" },
                { value: "interval", label: "Custom Interval" },
                { value: "cron", label: "Cron Expression (5-field)" },
              ]}
            />
            {scheduleType === "once" && (
              <Input
                label="Run At (Local)"
                type="datetime-local"
                value={runAt}
                onChange={(e) => setRunAt(e.target.value)}
              />
            )}
            {(scheduleType === "daily" || scheduleType === "weekly") && (
              <Input
                label="Time of Day (24h HH:MM)"
                type="time"
                value={timeOfDay}
                onChange={(e) => setTimeOfDay(e.target.value)}
              />
            )}
            {scheduleType === "interval" && (
              <Input
                label="Interval (minutes, min 5)"
                type="number"
                min={5}
                max={43200}
                value={intervalMinutes}
                onChange={(e) => setIntervalMinutes(e.target.value)}
              />
            )}
            {scheduleType === "cron" && (
              <Input
                label="Cron (min hr dom mon dow)"
                placeholder="0 9 * * 1-5"
                value={cronExpression}
                onChange={(e) => setCronExpression(e.target.value)}
              />
            )}
          </div>

          {scheduleType === "weekly" && (
            <div className="space-y-1">
              <p className="text-[11px] font-medium text-text-secondary">Days of Week</p>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAYS.map((w) => {
                  const active = daysOfWeek.includes(w.id);
                  return (
                    <button
                      key={w.id}
                      type="button"
                      onClick={() =>
                        setDaysOfWeek((prev) =>
                          prev.includes(w.id)
                            ? prev.filter((x) => x !== w.id)
                            : [...prev, w.id].sort((a, b) => a - b),
                        )
                      }
                      className={`rounded border px-2.5 py-1 text-[11px] transition ${
                        active
                          ? "border-border-strong bg-surface-active text-text"
                          : "border-border bg-bg text-text-muted hover:text-text"
                      }`}
                    >
                      {w.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Select
              label="Missed Run Policy"
              value={missedPolicy}
              onChange={(e) => setMissedPolicy(e.target.value as MissedRunPolicy)}
              options={[
                { value: "skip", label: "Skip Missed" },
                { value: "run_once", label: "Run Once (Catch-up)" },
              ]}
            />
            <Input
              label="Grace (min)"
              type="number"
              min={1}
              max={1440}
              value={graceMinutes}
              onChange={(e) => setGraceMinutes(e.target.value)}
            />
            <Input
              label="Step Timeout (s)"
              type="number"
              min={1}
              max={30}
              value={stepTimeout}
              onChange={(e) => setStepTimeout(e.target.value)}
            />
            <Input
              label="Run Timeout (s)"
              type="number"
              min={5}
              max={120}
              value={runTimeout}
              onChange={(e) => setRunTimeout(e.target.value)}
            />
          </div>

          <label className="flex items-center gap-2 text-xs text-text-secondary">
            <input
              type="checkbox"
              checked={allowOverlap}
              onChange={(e) => setAllowOverlap(e.target.checked)}
              className="rounded border-border"
            />
            Allow overlapping runs (unchecked prevents duplicate runs while previous run is active)
          </label>
        </div>
      </Modal>

      <Modal
        open={Boolean(historySchedule)}
        onClose={() => setHistorySchedule(null)}
        title={`Execution History — ${historySchedule?.name ?? ""}`}
        className="max-w-2xl"
        footer={
          <Button variant="secondary" onClick={() => setHistorySchedule(null)}>
            Close
          </Button>
        }
      >
        {historyRows.length === 0 ? (
          <p className="py-6 text-center text-xs text-text-muted">
            No trigger attempts recorded yet.
          </p>
        ) : (
          <div className="divide-y divide-border">
            {historyRows.map((row) => (
              <div key={row.id} className="flex items-start justify-between gap-3 py-2.5 text-xs">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <Badge
                      tone={
                        row.outcome === "triggered"
                          ? "pass"
                          : row.outcome === "failed_to_trigger"
                            ? "fail"
                            : "warn"
                      }
                    >
                      {row.outcome.replace(/_/g, " ")}
                    </Badge>
                    <span className="text-[11px] text-text-muted">{row.trigger_source}</span>
                  </div>
                  <p className="text-[11.5px] text-text-secondary">{row.detail}</p>
                </div>
                <div className="shrink-0 text-right text-[11px] text-text-muted">
                  <p>{new Date(row.executed_at).toLocaleString()}</p>
                  {row.test_run_id && (
                    <Link to="/test-execution" className="text-chart-hover hover:underline">
                      View Runs →
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete schedule?"
        description={`Delete '${deleteTarget?.name ?? ""}' and its execution history? Existing test runs are preserved.`}
        confirmLabel="Delete"
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
      />
    </div>
  );
}
