import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bug, CheckCircle2, Eye, LogIn, Play, RotateCcw, Square, XCircle } from "lucide-react";
import {
  Bug,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Eye,
  LogIn,
  Paperclip,
  Pause,
  Play,
  RotateCcw,
  Square,
  Trash2,
  XCircle,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  KpiCard,
  Modal,
  Pagination,
  Select,
  Textarea,
  useNotification,
  type BadgeTone,
  type TableColumn,
} from "../../components/ui";
import {
  defectApi,
  type DefectDraftFromResultDTO,
  type DefectPriority,
  type DefectSeverity,
} from "../../lib/defectApi";
import { executionApi, type ApiTestResult, type ApiTestRun } from "../../lib/executionApi";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";
import {
  manualExecutionApi,
  type ManualSessionDetailDTO,
  type ManualSessionSummaryDTO,
  type ManualStepResultDTO,
  type ManualStepStatus,
} from "../../lib/manualExecutionApi";
import {
  workspaceApi,
  type ApiProject,
  type ApiTestCase,
  type ApiTestSuite,
} from "../../lib/workspaceApi";

function fmtTimer(ms: number): string {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function outcomeTone(val: string | null | undefined): BadgeTone {
  if (val === "passed" || val === "completed") return "pass";
  if (val === "failed" || val === "blocked" || val === "error") return "fail";
  if (val === "skipped" || val === "pending_manual" || val === "paused") return "warn";
  return "info";
}

export function TestExecutionPage() {
  const { accessToken, isAuthenticated } = useAuth();
  const { notify } = useNotification();

  const [tab, setTab] = useState<"runs" | "manual">("runs");
  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [manualCases, setManualCases] = useState<ApiTestCase[]>([]);
  const [selectedManualCaseId, setSelectedManualCaseId] = useState("");

  const [runs, setRuns] = useState<ApiTestRun[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);

  const [sessions, setSessions] = useState<ManualSessionSummaryDTO[]>([]);
  const [sessionsTotal, setSessionsTotal] = useState(0);
  const [sessionsPage, setSessionsPage] = useState(1);
  const [activeSession, setActiveSession] = useState<ManualSessionDetailDTO | null>(null);
  const [skipPending, setSkipPending] = useState(false);
  const [sessionNotesDraft, setSessionNotesDraft] = useState("");
  const [liveTickMs, setLiveTickMs] = useState(0);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [runName, setRunName] = useState("Automated Regression Run");
  const [suiteId, setSuiteId] = useState("");
  const [stepTimeout, setStepTimeout] = useState("15");
  const [runTimeout, setRunTimeout] = useState("90");

  const [selectedRun, setSelectedRun] = useState<ApiTestRun | null>(null);
  const [results, setResults] = useState<ApiTestResult[]>([]);
  const [artifactPreview, setArtifactPreview] = useState<{
    kind: "image" | "text";
    title: string;
    content: string;
  } | null>(null);
  const [defectDraft, setDefectDraft] = useState<DefectDraftFromResultDTO | null>(null);
  const [attachShots, setAttachShots] = useState(true);
  const [filingDefect, setFilingDefect] = useState(false);

  const pageSize = 10;

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  const loadRunsAndSuites = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    try {
      const [suitesRes, runsRes] = await Promise.all([
      const [suitesRes, runsRes, casesRes, manualRes] = await Promise.all([
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        executionApi.listRuns(accessToken, projectId, page, pageSize),
        workspaceApi.listTestCases(accessToken, projectId, { page: 1, page_size: 100 }),
        manualExecutionApi
          .listSessions(accessToken, projectId, { page: sessionsPage, page_size: pageSize })
          .catch(() => ({
            items: [] as ManualSessionSummaryDTO[],
            total: 0,
            page: 1,
            page_size: 10,
          })),
      ]);
      setSuites(suitesRes.items);
      setRuns(runsRes.items);
      setTotal(runsRes.total);
      const mCases = casesRes.items.filter(
        (c) => c.type === "manual" || c.execution_type === "manual",
      );
      setManualCases(mCases);
      if (mCases.length > 0 && !selectedManualCaseId) {
        setSelectedManualCaseId(mCases[0].id);
      }
      setSessions(Array.isArray(manualRes.items) ? manualRes.items : []);
      setSessionsTotal(manualRes.total ?? 0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load execution history.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, projectId, page]);
  }, [accessToken, projectId, page, sessionsPage, selectedManualCaseId]);

  useEffect(() => {
    void loadRunsAndSuites();
  }, [loadRunsAndSuites]);

  // Poll automatically while any run is queued or running.
  // Poll automatically while any automated run is queued or running.
  const hasActiveRun = runs.some((r) => r.status === "queued" || r.status === "running");
  useEffect(() => {
    if (!hasActiveRun || !accessToken || !projectId) return;
    const timer = window.setInterval(() => {
      void loadRunsAndSuites();
    }, 1500);
    return () => window.clearInterval(timer);
  }, [hasActiveRun, accessToken, projectId, loadRunsAndSuites]);

  // Live timer tick for active in-progress manual session
  useEffect(() => {
    if (!activeSession) {
      setLiveTickMs(0);
      return;
    }
    setLiveTickMs(activeSession.computed_duration_ms);
    if (activeSession.status !== "in_progress") return;
    const base = activeSession.computed_duration_ms;
    const openedAt = Date.now();
    const timer = window.setInterval(() => {
      setLiveTickMs(base + (Date.now() - openedAt));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [activeSession]);

  async function handleTrigger() {
    if (!accessToken || !projectId) return;
    try {
      const created = await executionApi.createRun(accessToken, projectId, {
        name: runName.trim() || "Automated Run",
        suite_id: suiteId || null,
        step_timeout_seconds: Math.min(30, Math.max(1, Number(stepTimeout) || 15)),
        run_timeout_seconds: Math.min(120, Math.max(5, Number(runTimeout) || 90)),
        headless: true,
      });
      notify({
        tone: "info",
        title: `Queued ${created.name}`,
        description: `Running ${created.total_count} test case(s) in background.`,
      });
      await loadRunsAndSuites();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not start run",
        description: err instanceof Error ? err.message : "Verify project has test cases.",
      });
    }
  }

  async function openRunDetails(run: ApiTestRun) {
    if (!accessToken) return;
    setSelectedRun(run);
    try {
      setResults(await executionApi.getResults(accessToken, run.id));
    } catch {
      setResults([]);
    }
  }

  async function startManual(
    testCaseId: string,
    linkedRunId?: string | null,
    linkedResultId?: string | null,
  ) {
    if (!accessToken || !projectId || !testCaseId) return;
    try {
      const created = await manualExecutionApi.startSession(accessToken, projectId, {
        test_case_id: testCaseId,
        test_run_id: linkedRunId ?? null,
        test_result_id: linkedResultId ?? null,
      });
      setActiveSession(created);
      setSessionNotesDraft(created.notes);
      setSkipPending(false);
      setSelectedRun(null);
      setTab("manual");
      await loadRunsAndSuites();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not start manual session",
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  async function openSession(sessionId: string) {
    if (!accessToken) return;
    try {
      const detail = await manualExecutionApi.getSession(accessToken, sessionId);
      setActiveSession(detail);
      setSessionNotesDraft(detail.notes);
      setSkipPending(false);
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not open session",
        description: err instanceof Error ? err.message : "Session unavailable.",
      });
    }
  }

  async function handleStepUpdate(
    step: ManualStepResultDTO,
    patch: { status?: ManualStepStatus; actual_result?: string; notes?: string },
  ) {
    if (!accessToken || !activeSession) return;
    try {
      const updated = await manualExecutionApi.updateStep(
        accessToken,
        activeSession.id,
        step.id,
        patch,
      );
      setActiveSession(updated);
    } catch (err) {
      notify({
        tone: "fail",
        title: "Step update failed",
        description: err instanceof Error ? err.message : "Could not save step.",
      });
    }
  }

  async function handleCompleteSession() {
    if (!accessToken || !activeSession) return;
    try {
      const done = await manualExecutionApi.complete(accessToken, activeSession.id, {
        notes: sessionNotesDraft,
        skip_pending: skipPending,
      });
      setActiveSession(done);
      const notifyTone =
        done.final_result === "passed" ? "pass" : done.final_result === "skipped" ? "warn" : "fail";
      notify({
        tone: notifyTone,
        title: `Manual session completed: ${done.final_result?.toUpperCase()}`,
        description: "Synced with execution history, RTM, analytics, and reports.",
      });
      await loadRunsAndSuites();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Cannot complete session",
        description: err instanceof Error ? err.message : "Complete all pending steps first.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to execute automated tests"
        description="Trigger HTTPX API and Playwright Chromium runs against your authorized projects."
        title="Sign in to execute tests"
        description="Trigger automated API/Web runs or execute interactive step-by-step manual test sessions."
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

  const columns: TableColumn<ApiTestRun>[] = [
  const runColumns: TableColumn<ApiTestRun>[] = [
    {
      key: "name",
      header: "Execution",
      render: (r) => (
        <button
          type="button"
          onClick={() => void openRunDetails(r)}
          className="flex items-start gap-2.5 text-left"
        >
          {r.status === "failed" ? (
            <XCircle className="mt-0.5 h-4 w-4 text-status-fail" />
          ) : r.status === "pending_manual" ? (
            <Clock className="mt-0.5 h-4 w-4 text-status-warn" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 text-status-pass" />
          )}
          <div>
            <p className="text-[13px] font-medium text-text">{r.name}</p>
            <p className="font-mono text-[11px] text-text-muted">
              {r.trigger_type} · {r.environment_url}
            </p>
          </div>
        </button>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "w-28",
      className: "w-32",
      render: (r) => (
        <Badge
          tone={
            r.status === "completed"
              ? "pass"
              : r.status === "failed"
                ? "fail"
                : r.status === "cancelled"
                  ? "warn"
                  : "info"
          }
        >
          {r.status}
        <Badge tone={outcomeTone(r.status)}>
          {r.status === "pending_manual" ? "Pending Manual" : r.status}
        </Badge>
      ),
    },
    {
      key: "summary",
      header: "P / F / S",
      className: "w-28",
      render: (r) => (
        <span className="font-mono text-xs tabular-nums text-text-secondary">
          {r.passed_count} / {r.failed_count} / {r.skipped_count}
        </span>
      ),
    },
    {
      key: "duration",
      header: "Duration",
      className: "w-24",
      render: (r) => (
        <span className="font-mono text-xs tabular-nums text-text-secondary">
          {(r.duration_ms / 1000).toFixed(1)} s
        </span>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "w-32 text-right",
      render: (r) => (
        <div className="flex items-center justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Inspect ${r.name}`}
            onClick={() => void openRunDetails(r)}
          >
            <Eye className="h-3.5 w-3.5" />
          </Button>
          {(r.status === "queued" || r.status === "running") && (
            <Button
              variant="danger"
              size="sm"
              aria-label={`Cancel ${r.name}`}
              onClick={() => {
                if (!accessToken) return;
                void executionApi.cancelRun(accessToken, r.id).then(() => {
                  notify({ tone: "warn", title: "Cancellation requested" });
                  return loadRunsAndSuites();
                });
              }}
            >
              <Square className="h-3 w-3" />
            </Button>
          )}
          {r.failed_count > 0 && (
            <Button
              variant="secondary"
              size="sm"
              aria-label={`Retry failed in ${r.name}`}
              onClick={() => {
                if (!accessToken) return;
                void executionApi.retryFailed(accessToken, r.id).then(() => {
                  notify({ tone: "info", title: "Queued retry for failed tests" });
                  return loadRunsAndSuites();
                });
              }}
            >
              <RotateCcw className="h-3 w-3" />
            </Button>
          )}
        </div>
      ),
    },
  ];

  const manualColumns: TableColumn<ManualSessionSummaryDTO>[] = [
    {
      key: "case",
      header: "Test Case",
      render: (s) => (
        <button type="button" onClick={() => void openSession(s.id)} className="text-left">
          <p className="text-[13px] font-medium text-text">
            <span className="mr-2 font-mono text-[11px] text-text-muted">{s.test_case_code}</span>
            {s.test_case_title}
          </p>
          <p className="text-[11px] text-text-muted">
            Tester: {s.tester_name ?? "—"} · {s.completed_step_count}/{s.step_count} steps recorded
            {s.retest_of_session_id ? " · Retest" : ""}
          </p>
        </button>
      ),
    },
    {
      key: "status",
      header: "Session",
      className: "w-28",
      render: (s) => <Badge tone={outcomeTone(s.status)}>{s.status}</Badge>,
    },
    {
      key: "result",
      header: "Final Result",
      className: "w-28",
      render: (s) =>
        s.final_result ? (
          <Badge tone={outcomeTone(s.final_result)}>{s.final_result}</Badge>
        ) : (
          <span className="text-xs text-text-muted">—</span>
        ),
    },
    {
      key: "duration",
      header: "Duration",
      className: "w-24",
      render: (s) => (
        <span className="font-mono text-xs tabular-nums text-text-secondary">
          {fmtTimer(s.computed_duration_ms)}
        </span>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "w-36 text-right",
      render: (s) => (
        <div className="flex items-center justify-end gap-1">
          <Button variant="secondary" size="sm" onClick={() => void openSession(s.id)}>
            {s.status === "paused" || s.status === "in_progress" ? "Resume" : "Inspect"}
          </Button>
          {(s.status === "completed" || s.status === "cancelled") && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Retest ${s.test_case_code}`}
              onClick={() => {
                if (!accessToken) return;
                void manualExecutionApi.retest(accessToken, s.id).then((fresh) => {
                  setActiveSession(fresh);
                  setSessionNotesDraft(fresh.notes);
                  return loadRunsAndSuites();
                });
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </Button>
          )}
        </div>
      ),
    },
  ];

  const isSessionEditable =
    activeSession?.status === "in_progress" || activeSession?.status === "paused";

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-text">Test Execution</h1>
        <p className="text-xs text-text-secondary">
          Live background runner using HTTPX (API) and isolated Playwright Chromium contexts (Web).
        </p>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-base font-semibold text-text">Test Execution</h1>
          <p className="text-xs text-text-secondary">
            Automated HTTPX/Playwright runs plus interactive step-by-step manual test sessions.
          </p>
        </div>

        <div className="inline-flex rounded-md border border-border bg-surface p-0.5">
          <button
            type="button"
            onClick={() => setTab("runs")}
            className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
              tab === "runs" ? "bg-surface-active text-text" : "text-text-secondary hover:text-text"
            }`}
          >
            Automated & Mixed Runs
          </button>
          <button
            type="button"
            onClick={() => setTab("manual")}
            className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
              tab === "manual"
                ? "bg-surface-active text-text"
                : "text-text-secondary hover:text-text"
            }`}
          >
            Manual Execution ({sessionsTotal})
          </button>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadRunsAndSuites()} />}

      <Card className="grid grid-cols-1 gap-3 p-4 lg:grid-cols-12">
        <Select
          label="Project"
          value={projectId}
          onChange={(e) => {
            setProjectId(e.target.value);
            setSuiteId("");
            setPage(1);
          }}
          containerClassName="lg:col-span-3"
          options={
            projects.length > 0
              ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
              : [{ value: "", label: "No projects yet" }]
          }
        />
        <Select
          label="Suite / Target"
          value={suiteId}
          onChange={(e) => setSuiteId(e.target.value)}
          containerClassName="lg:col-span-3"
          options={[
            { value: "", label: "All Project Cases (Batch)" },
            ...suites.map((s) => ({ value: s.id, label: `${s.name} (${s.case_count})` })),
          ]}
        />
        <Input
          label="Run Name"
          value={runName}
          onChange={(e) => setRunName(e.target.value)}
          containerClassName="lg:col-span-2"
        />
        <Input
          label="Step (s)"
          type="number"
          min={1}
          max={30}
          value={stepTimeout}
          onChange={(e) => setStepTimeout(e.target.value)}
          containerClassName="lg:col-span-1"
        />
        <Input
          label="Run (s)"
          type="number"
          min={5}
          max={120}
          value={runTimeout}
          onChange={(e) => setRunTimeout(e.target.value)}
          containerClassName="lg:col-span-1"
        />
        <div className="flex items-end lg:col-span-2">
          <Button
            variant="primary"
            disabled={!projectId}
            className="w-full"
            leftIcon={<Play className="h-3.5 w-3.5" />}
            onClick={() => void handleTrigger()}
          >
            Run Now
          </Button>
        </div>
      </Card>
      {tab === "runs" ? (
        <>
          <Card className="grid grid-cols-1 gap-3 p-4 lg:grid-cols-12">
            <Select
              label="Project"
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                setSuiteId("");
                setSelectedManualCaseId("");
                setPage(1);
                setSessionsPage(1);
              }}
              containerClassName="lg:col-span-3"
              options={
                projects.length > 0
                  ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                  : [{ value: "", label: "No projects yet" }]
              }
            />
            <Select
              label="Suite / Target"
              value={suiteId}
              onChange={(e) => setSuiteId(e.target.value)}
              containerClassName="lg:col-span-3"
              options={[
                { value: "", label: "All Project Cases (Batch)" },
                ...suites.map((s) => ({ value: s.id, label: `${s.name} (${s.case_count})` })),
              ]}
            />
            <Input
              label="Run Name"
              value={runName}
              onChange={(e) => setRunName(e.target.value)}
              containerClassName="lg:col-span-2"
            />
            <Input
              label="Step (s)"
              type="number"
              min={1}
              max={30}
              value={stepTimeout}
              onChange={(e) => setStepTimeout(e.target.value)}
              containerClassName="lg:col-span-1"
            />
            <Input
              label="Run (s)"
              type="number"
              min={5}
              max={120}
              value={runTimeout}
              onChange={(e) => setRunTimeout(e.target.value)}
              containerClassName="lg:col-span-1"
            />
            <div className="flex items-end lg:col-span-2">
              <Button
                variant="primary"
                disabled={!projectId}
                className="w-full"
                leftIcon={<Play className="h-3.5 w-3.5" />}
                onClick={() => void handleTrigger()}
              >
                Run Now
              </Button>
            </div>
          </Card>

      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <KpiCard
          value={runs.filter((r) => r.status === "completed").length}
          label="Completed"
          tone="pass"
        />
        <KpiCard
          value={runs.filter((r) => r.status === "queued" || r.status === "running").length}
          label="Active (Queued / Running)"
          tone="warn"
        />
        <KpiCard
          value={runs.filter((r) => r.status === "failed").length}
          label="Failed"
          tone="fail"
        />
      </section>
          <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <KpiCard
              value={runs.filter((r) => r.status === "completed").length}
              label="Completed"
              tone="pass"
            />
            <KpiCard
              value={
                runs.filter(
                  (r) =>
                    r.status === "queued" ||
                    r.status === "running" ||
                    r.status === "pending_manual",
                ).length
              }
              label="Active / Pending Manual"
              tone="warn"
            />
            <KpiCard
              value={runs.filter((r) => r.status === "failed").length}
              label="Failed"
              tone="fail"
            />
          </section>

      <DataTable
        columns={columns}
        rows={runs}
        rowKey={(r) => r.id}
        loading={loading && runs.length === 0}
        emptyTitle="No test runs yet"
        emptyDescription="Trigger a suite or batch run above to record real execution results."
      />
          <DataTable
            columns={runColumns}
            rows={runs}
            rowKey={(r) => r.id}
            loading={loading && runs.length === 0}
            emptyTitle="No test runs yet"
            emptyDescription="Trigger a suite or batch run above to record real execution results."
          />

      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />
          <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />
        </>
      ) : (
        <>
          <Card className="grid grid-cols-1 gap-3 p-4 lg:grid-cols-12">
            <Select
              label="Project"
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                setSelectedManualCaseId("");
                setSessionsPage(1);
              }}
              containerClassName="lg:col-span-4"
              options={
                projects.length > 0
                  ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                  : [{ value: "", label: "No projects yet" }]
              }
            />
            <Select
              label="Manual Test Case"
              value={selectedManualCaseId}
              onChange={(e) => setSelectedManualCaseId(e.target.value)}
              containerClassName="lg:col-span-5"
              options={
                manualCases.length > 0
                  ? manualCases.map((c) => ({ value: c.id, label: `${c.code} — ${c.title}` }))
                  : [{ value: "", label: "No manual test cases in project" }]
              }
            />
            <div className="flex items-end lg:col-span-3">
              <Button
                variant="primary"
                disabled={!projectId || !selectedManualCaseId}
                className="w-full"
                leftIcon={<ClipboardCheck className="h-3.5 w-3.5" />}
                onClick={() => void startManual(selectedManualCaseId)}
              >
                Start Manual Session
              </Button>
            </div>
          </Card>

          <DataTable
            columns={manualColumns}
            rows={sessions}
            rowKey={(s) => s.id}
            loading={loading && sessions.length === 0}
            emptyTitle="No manual execution sessions yet"
            emptyDescription="Select a manual test case above to run step-by-step checks and record evidence."
          />

          <Pagination
            page={sessionsPage}
            pageSize={pageSize}
            totalItems={sessionsTotal}
            onPageChange={setSessionsPage}
          />
        </>
      )}

      {/* Automated / Mixed Run Results Modal */}
      <Modal
        open={Boolean(selectedRun)}
        onClose={() => setSelectedRun(null)}
        title={selectedRun?.name ?? "Run Results"}
        description={
          selectedRun
            ? `${selectedRun.status} · ${selectedRun.passed_count} passed / ${selectedRun.failed_count} failed / ${selectedRun.skipped_count} skipped`
            : undefined
        }
        className="max-w-3xl"
      >
        <div className="max-h-96 space-y-2 overflow-y-auto">
          {results.length === 0 ? (
            <p className="py-4 text-center text-xs text-text-muted">No result records yet.</p>
          ) : (
            results.map((res) => (
              <div
                key={res.id}
                className="space-y-2 rounded-md border border-border bg-surface/40 p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge
                      tone={
                        res.status === "passed"
                          ? "pass"
                          : res.status === "skipped"
                            ? "warn"
                            : "fail"
                      }
                    >
                      {res.status}
                    </Badge>
                    <span className="font-mono text-[11px] text-text-muted">
                      {res.test_case_code}
                    </span>
                    <span className="text-xs font-medium text-text">{res.test_case_title}</span>
                  </div>
                  <span className="font-mono text-[11px] tabular-nums text-text-muted">
                    {res.duration_ms} ms
                  </span>
                </div>
                {res.actual_output && (
                  <div className="grid grid-cols-1 gap-2 text-[11px] sm:grid-cols-2">
                    <div>
                      <span className="text-text-muted">Expected: </span>
                      <span className="text-text-secondary">
                        {String(res.actual_output.expected ?? "—")}
            results.map((res) => {
              const isManualPending = res.actual_output?.manual_pending === true;
              return (
                <div
                  key={res.id}
                  className="space-y-2 rounded-md border border-border bg-surface/40 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone={outcomeTone(res.status)}>{res.status}</Badge>
                      {isManualPending && <Badge tone="warn">Awaiting Manual</Badge>}
                      <span className="font-mono text-[11px] text-text-muted">
                        {res.test_case_code}
                      </span>
                      <span className="text-xs font-medium text-text">{res.test_case_title}</span>
                    </div>
                    <div>
                      <span className="text-text-muted">Actual: </span>
                      <span className="text-text-secondary">
                        {String(res.actual_output.actual ?? "—")}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] tabular-nums text-text-muted">
                      {res.duration_ms} ms
                    </span>
                  </div>
                )}
                {res.error_message && (
                  <pre className="overflow-x-auto rounded border border-status-fail/30 bg-bg p-2 font-mono text-[11px] text-status-fail">
                    {res.error_message}
                  </pre>
                )}
                {Array.isArray(res.actual_output?.steps) && res.actual_output.steps.length > 0 && (
                  <div className="space-y-1 rounded border border-border bg-bg/60 p-2">
                    {(res.actual_output.steps as Array<Record<string, unknown>>).map((st, idx) => (
                      <div
                        key={`${res.id}-st-${idx}`}
                        className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-text-muted">
                            #{String(st.step ?? idx + 1)}
                          </span>
                          <span className="font-mono text-text">{String(st.action ?? "")}</span>
                          <span className="text-text-secondary">{String(st.actual ?? "")}</span>
                        </div>
                        <span className="font-mono tabular-nums text-text-muted">
                          {st.duration_ms !== undefined ? `${String(st.duration_ms)} ms` : ""}
                  {res.actual_output && (
                    <div className="grid grid-cols-1 gap-2 text-[11px] sm:grid-cols-2">
                      <div>
                        <span className="text-text-muted">Expected: </span>
                        <span className="text-text-secondary">
                          {String(res.actual_output.expected ?? "—")}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                {(res.artifacts.length > 0 ||
                  res.status === "failed" ||
                  res.status === "error") && (
                      <div>
                        <span className="text-text-muted">Actual: </span>
                        <span className="text-text-secondary">
                          {String(res.actual_output.actual ?? "—")}
                        </span>
                      </div>
                    </div>
                  )}
                  {res.error_message && (
                    <pre className="overflow-x-auto rounded border border-status-fail/30 bg-bg p-2 font-mono text-[11px] text-status-fail">
                      {res.error_message}
                    </pre>
                  )}
                  <div className="flex flex-wrap gap-1.5">
                    {isManualPending && res.test_case_id && selectedRun && (
                      <Button
                        variant="primary"
                        size="sm"
                        leftIcon={<ClipboardCheck className="h-3 w-3" />}
                        onClick={() => void startManual(res.test_case_id!, selectedRun.id, res.id)}
                      >
                        Execute Manually
                      </Button>
                    )}
                    {res.artifacts.map((art) => (
                      <Button
                        key={art.id}
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          if (!accessToken) return;
                          if (art.type === "screenshot") {
                            void executionApi
                              .fetchArtifactBlobUrl(accessToken, art.id)
                              .then((url) =>
                                setArtifactPreview({
                                  kind: "image",
                                  title: `Failure Screenshot (${res.test_case_code})`,
                                  content: url,
                                }),
                              );
                          } else {
                            void executionApi.fetchArtifactText(accessToken, art.id).then((text) =>
                              setArtifactPreview({
                                kind: "text",
                                title: `${art.type} (${res.test_case_code})`,
                                content: text,
                              }),
                            );
                          }
                        }}
                      >
                        View {art.type}
                      </Button>
                    ))}
                    {(res.status === "failed" || res.status === "error") && (
                    {(res.status === "failed" ||
                      res.status === "error" ||
                      res.status === "blocked") && (
                      <Button
                        variant="danger"
                        size="sm"
                        leftIcon={<Bug className="h-3 w-3" />}
                        onClick={() => {
                          if (!accessToken) return;
                          void defectApi
                            .getDraftFromResult(accessToken, res.id)
                            .then((draft) => {
                              setDefectDraft(draft);
                              setAttachShots(draft.screenshot_artifact_ids.length > 0);
                            })
                            .catch((err: unknown) =>
                              notify({
                                tone: "fail",
                                title: "Could not draft defect",
                                description:
                                  err instanceof Error ? err.message : "Failed to load result.",
                              }),
                            );
                        }}
                      >
                        Create Defect
                      </Button>
                    )}
                  </div>
                )}
              </div>
            ))
                </div>
              );
            })
          )}
        </div>
      </Modal>

      {/* Interactive Manual Execution Session Modal */}
      <Modal
        open={Boolean(activeSession)}
        onClose={() => setActiveSession(null)}
        title={`Manual Session — ${activeSession?.test_case_code ?? ""}`}
        description={activeSession?.test_case_title ?? undefined}
        className="max-w-4xl"
        footer={
          activeSession ? (
            <div className="flex w-full flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs text-text-muted">
                <span>
                  Computed:{" "}
                  <strong className="uppercase text-text">
                    {activeSession.final_result ?? activeSession.computed_final_result}
                  </strong>
                </span>
                {isSessionEditable && (
                  <label className="flex items-center gap-1.5">
                    <input
                      type="checkbox"
                      checked={skipPending}
                      onChange={(e) => setSkipPending(e.target.checked)}
                    />
                    Skip remaining pending
                  </label>
                )}
              </div>
              <div className="flex items-center gap-2">
                {activeSession.status === "in_progress" && (
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<Pause className="h-3.5 w-3.5" />}
                    onClick={() => {
                      if (!accessToken) return;
                      void manualExecutionApi
                        .pause(accessToken, activeSession.id)
                        .then((u) => setActiveSession(u));
                    }}
                  >
                    Pause
                  </Button>
                )}
                {activeSession.status === "paused" && (
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<Play className="h-3.5 w-3.5" />}
                    onClick={() => {
                      if (!accessToken) return;
                      void manualExecutionApi
                        .resume(accessToken, activeSession.id)
                        .then((u) => setActiveSession(u));
                    }}
                  >
                    Resume
                  </Button>
                )}
                {isSessionEditable ? (
                  <>
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => {
                        if (!accessToken) return;
                        void manualExecutionApi.cancel(accessToken, activeSession.id).then((u) => {
                          setActiveSession(u);
                          return loadRunsAndSuites();
                        });
                      }}
                    >
                      Cancel
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => void handleCompleteSession()}
                    >
                      Complete Session
                    </Button>
                  </>
                ) : (
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
                    onClick={() => {
                      if (!accessToken) return;
                      void manualExecutionApi.retest(accessToken, activeSession.id).then((u) => {
                        setActiveSession(u);
                        setSessionNotesDraft(u.notes);
                        return loadRunsAndSuites();
                      });
                    }}
                  >
                    Retest
                  </Button>
                )}
              </div>
            </div>
          ) : undefined
        }
      >
        {activeSession && (
          <div className="max-h-[68vh] space-y-3 overflow-y-auto pr-1 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-bg p-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={outcomeTone(activeSession.status)}>{activeSession.status}</Badge>
                {activeSession.final_result && (
                  <Badge tone={outcomeTone(activeSession.final_result)}>
                    Final: {activeSession.final_result}
                  </Badge>
                )}
                <span className="text-text-secondary">
                  Tester: <strong className="text-text">{activeSession.tester_name ?? "—"}</strong>
                </span>
              </div>
              <span className="inline-flex items-center gap-1 font-mono text-xs tabular-nums text-text">
                <Clock className="h-3.5 w-3.5 text-text-muted" />
                {fmtTimer(liveTickMs)}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div className="rounded-md border border-border bg-surface/40 p-2.5">
                <p className="text-[11px] font-medium text-text-muted">Preconditions</p>
                <p className="mt-1 text-text-secondary">
                  {activeSession.preconditions_snapshot || "None specified."}
                </p>
              </div>
              <div className="rounded-md border border-border bg-surface/40 p-2.5">
                <p className="text-[11px] font-medium text-text-muted">Expected Summary</p>
                <p className="mt-1 text-text-secondary">
                  {activeSession.expected_result_snapshot || "Verify each step below."}
                </p>
              </div>
            </div>

            <div className="space-y-2.5">
              {activeSession.step_results.map((step) => {
                const stepEv = activeSession.evidence_attachments.filter(
                  (e) => e.step_result_id === step.id,
                );
                return (
                  <div
                    key={step.id}
                    className="space-y-2 rounded-md border border-border bg-surface/30 p-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="mr-2 font-mono text-text-muted">#{step.step_order}</span>
                        <span className="font-medium text-text">{step.action}</span>
                        {step.selector && (
                          <code className="ml-2 rounded bg-bg px-1.5 py-0.5 font-mono text-[10.5px] text-text-muted">
                            {step.selector}
                          </code>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-1">
                        {(["passed", "failed", "blocked", "skipped"] as const).map((st) => (
                          <button
                            key={st}
                            type="button"
                            disabled={!isSessionEditable}
                            onClick={() => void handleStepUpdate(step, { status: st })}
                            className={`rounded border px-2 py-0.5 text-[11px] font-medium capitalize transition-colors disabled:opacity-50 ${
                              step.status === st
                                ? st === "passed"
                                  ? "border-status-pass bg-status-pass/20 text-status-pass"
                                  : st === "skipped"
                                    ? "border-status-warn bg-status-warn/20 text-status-warn"
                                    : "border-status-fail bg-status-fail/20 text-status-fail"
                                : "border-border bg-bg text-text-secondary hover:text-text"
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    </div>

                    <p className="text-[11px] text-text-secondary">
                      <strong className="text-text-muted">Expected:</strong> {step.expected_result}
                    </p>

                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <Textarea
                        label="Actual Result"
                        rows={2}
                        disabled={!isSessionEditable}
                        defaultValue={step.actual_result}
                        placeholder="Describe what actually happened…"
                        onBlur={(e) => {
                          if (e.target.value !== step.actual_result) {
                            void handleStepUpdate(step, { actual_result: e.target.value });
                          }
                        }}
                      />
                      <Textarea
                        label="Step Notes"
                        rows={2}
                        disabled={!isSessionEditable}
                        defaultValue={step.notes}
                        placeholder="Optional tester notes…"
                        onBlur={(e) => {
                          if (e.target.value !== step.notes) {
                            void handleStepUpdate(step, { notes: e.target.value });
                          }
                        }}
                      />
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isSessionEditable && (
                          <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-border bg-bg px-2 py-1 text-[11px] text-text-secondary hover:text-text">
                            <Paperclip className="h-3 w-3" />
                            <span>Attach Evidence</span>
                            <input
                              type="file"
                              accept="image/png,image/jpeg,image/webp"
                              className="hidden"
                              onChange={(e) => {
                                const file = e.target.files?.[0];
                                if (!file || !accessToken) return;
                                void manualExecutionApi
                                  .uploadEvidence(accessToken, activeSession.id, file, step.id)
                                  .then(() => {
                                    notify({ tone: "pass", title: "Evidence uploaded" });
                                    return openSession(activeSession.id);
                                  })
                                  .catch((err: unknown) =>
                                    notify({
                                      tone: "fail",
                                      title: "Upload failed",
                                      description:
                                        err instanceof Error ? err.message : "Use PNG/JPEG/WebP.",
                                    }),
                                  );
                                e.target.value = "";
                              }}
                            />
                          </label>
                        )}
                        {stepEv.map((ev) => (
                          <div
                            key={ev.id}
                            className="inline-flex items-center gap-1 rounded border border-border bg-bg px-2 py-0.5 text-[11px]"
                          >
                            <button
                              type="button"
                              className="text-text-secondary hover:text-text"
                              onClick={() => {
                                if (!accessToken) return;
                                void manualExecutionApi
                                  .fetchEvidenceBlobUrl(accessToken, ev.id)
                                  .then((url) =>
                                    setArtifactPreview({
                                      kind: "image",
                                      title: ev.original_filename,
                                      content: url,
                                    }),
                                  );
                              }}
                            >
                              {ev.original_filename}
                            </button>
                            {isSessionEditable && (
                              <button
                                type="button"
                                aria-label={`Delete ${ev.original_filename}`}
                                onClick={() => {
                                  if (!accessToken) return;
                                  void manualExecutionApi
                                    .deleteEvidence(accessToken, ev.id)
                                    .then(() => openSession(activeSession.id));
                                }}
                              >
                                <Trash2 className="h-3 w-3 text-text-muted hover:text-status-fail" />
                              </button>
                            )}
                          </div>
                        ))}
                      </div>

                      {(step.status === "failed" || step.status === "blocked") && (
                        <Button
                          variant="danger"
                          size="sm"
                          leftIcon={<Bug className="h-3 w-3" />}
                          onClick={() => {
                            if (!accessToken) return;
                            void manualExecutionApi
                              .createDefectFromStep(accessToken, activeSession.id, step.id, {
                                severity: step.status === "failed" ? "high" : "medium",
                                priority: "p2",
                                attach_step_evidence: true,
                              })
                              .then((res) =>
                                notify({
                                  tone: "pass",
                                  title: `Filed ${res.code}`,
                                  description: `Copied ${res.copied_attachments} evidence attachment(s).`,
                                }),
                              )
                              .catch((err: unknown) =>
                                notify({
                                  tone: "fail",
                                  title: "Could not file defect",
                                  description: err instanceof Error ? err.message : "Try again.",
                                }),
                              );
                          }}
                        >
                          Create Defect
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <Textarea
              label="Overall Execution Notes"
              rows={2}
              disabled={!isSessionEditable}
              value={sessionNotesDraft}
              onChange={(e) => setSessionNotesDraft(e.target.value)}
              onBlur={() => {
                if (!accessToken || !isSessionEditable) return;
                void manualExecutionApi.updateNotes(
                  accessToken,
                  activeSession.id,
                  sessionNotesDraft,
                );
              }}
            />

            <p className="rounded border border-border bg-bg p-2 font-mono text-[10.5px] text-text-muted">
              Final Result Rule: {activeSession.final_result_rule}
            </p>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(artifactPreview)}
        onClose={() => {
          if (artifactPreview?.kind === "image") URL.revokeObjectURL(artifactPreview.content);
          setArtifactPreview(null);
        }}
        title={artifactPreview?.title ?? "Artifact"}
        className="max-w-3xl"
      >
        {artifactPreview?.kind === "image" ? (
          <img
            src={artifactPreview.content}
            alt={artifactPreview.title}
            className="max-h-[65vh] w-full rounded-md border border-border object-contain"
          />
        ) : (
          <pre className="max-h-[60vh] overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text">
            {artifactPreview?.content}
          </pre>
        )}
      </Modal>

      <Modal
        open={Boolean(defectDraft)}
        onClose={() => setDefectDraft(null)}
        title="Confirm Auto-Generated Defect Report"
        description="Review and edit the draft generated from this failed test execution before filing."
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDefectDraft(null)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={filingDefect || !defectDraft?.title.trim()}
              onClick={() => {
                if (!accessToken || !defectDraft) return;
                setFilingDefect(true);
                void defectApi
                  .createFromResultConfirmed(accessToken, defectDraft.test_result_id, {
                    title: defectDraft.title.trim(),
                    description: defectDraft.description,
                    steps_to_reproduce: defectDraft.steps_to_reproduce,
                    expected_behavior: defectDraft.expected_behavior,
                    actual_behavior: defectDraft.actual_behavior,
                    severity: defectDraft.severity,
                    priority: defectDraft.priority,
                    attach_failure_screenshots: attachShots,
                  })
                  .then((created) => {
                    notify({
                      tone: "pass",
                      title: `Filed ${created.code}`,
                      description: `Linked to ${defectDraft.test_run_name}. View in Bug Tracker.`,
                    });
                    setDefectDraft(null);
                  })
                  .catch((err: unknown) =>
                    notify({
                      tone: "fail",
                      title: "Could not file defect",
                      description: err instanceof Error ? err.message : "Try again.",
                    }),
                  )
                  .finally(() => setFilingDefect(false));
              }}
            >
              {filingDefect ? "Filing..." : "Confirm & Create Defect"}
            </Button>
          </>
        }
      >
        {defectDraft && (
          <div className="space-y-3">
            <Input
              label="Defect Title"
              value={defectDraft.title}
              onChange={(e) => setDefectDraft((d) => (d ? { ...d, title: e.target.value } : d))}
            />
            <div className="grid grid-cols-2 gap-3">
              <Select
                label="Severity"
                value={defectDraft.severity}
                onChange={(e) =>
                  setDefectDraft((d) =>
                    d ? { ...d, severity: e.target.value as DefectSeverity } : d,
                  )
                }
                options={[
                  { value: "critical", label: "Critical" },
                  { value: "high", label: "High" },
                  { value: "medium", label: "Medium" },
                  { value: "low", label: "Low" },
                ]}
              />
              <Select
                label="Priority"
                value={defectDraft.priority}
                onChange={(e) =>
                  setDefectDraft((d) =>
                    d ? { ...d, priority: e.target.value as DefectPriority } : d,
                  )
                }
                options={[
                  { value: "p1", label: "P1 — Urgent" },
                  { value: "p2", label: "P2 — High" },
                  { value: "p3", label: "P3 — Medium" },
                  { value: "p4", label: "P4 — Low" },
                ]}
              />
            </div>
            <Textarea
              label="Steps to Reproduce"
              rows={3}
              value={defectDraft.steps_to_reproduce}
              onChange={(e) =>
                setDefectDraft((d) => (d ? { ...d, steps_to_reproduce: e.target.value } : d))
              }
            />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Textarea
                label="Expected Behaviour"
                rows={2}
                value={defectDraft.expected_behavior}
                onChange={(e) =>
                  setDefectDraft((d) => (d ? { ...d, expected_behavior: e.target.value } : d))
                }
              />
              <Textarea
                label="Actual Behaviour"
                rows={2}
                value={defectDraft.actual_behavior}
                onChange={(e) =>
                  setDefectDraft((d) => (d ? { ...d, actual_behavior: e.target.value } : d))
                }
              />
            </div>
            {defectDraft.screenshot_artifact_ids.length > 0 && (
              <label className="flex items-center gap-2 text-xs text-text-secondary">
                <input
                  type="checkbox"
                  checked={attachShots}
                  onChange={(e) => setAttachShots(e.target.checked)}
                />
                Attach {defectDraft.screenshot_artifact_ids.length} failure screenshot(s) from this
                execution
              </label>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
