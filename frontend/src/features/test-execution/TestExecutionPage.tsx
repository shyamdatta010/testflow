import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bug, CheckCircle2, Eye, LogIn, Play, RotateCcw, Square, XCircle } from "lucide-react";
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

export function TestExecutionPage() {
  const { accessToken, isAuthenticated } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [runs, setRuns] = useState<ApiTestRun[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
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
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        executionApi.listRuns(accessToken, projectId, page, pageSize),
      ]);
      setSuites(suitesRes.items);
      setRuns(runsRes.items);
      setTotal(runsRes.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load execution history.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, projectId, page]);

  useEffect(() => {
    void loadRunsAndSuites();
  }, [loadRunsAndSuites]);

  // Poll automatically while any run is queued or running.
  const hasActiveRun = runs.some((r) => r.status === "queued" || r.status === "running");
  useEffect(() => {
    if (!hasActiveRun || !accessToken || !projectId) return;
    const timer = window.setInterval(() => {
      void loadRunsAndSuites();
    }, 1500);
    return () => window.clearInterval(timer);
  }, [hasActiveRun, accessToken, projectId, loadRunsAndSuites]);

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

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to execute automated tests"
        description="Trigger HTTPX API and Playwright Chromium runs against your authorized projects."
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

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-text">Test Execution</h1>
        <p className="text-xs text-text-secondary">
          Live background runner using HTTPX (API) and isolated Playwright Chromium contexts (Web).
        </p>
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

      <DataTable
        columns={columns}
        rows={runs}
        rowKey={(r) => r.id}
        loading={loading && runs.length === 0}
        emptyTitle="No test runs yet"
        emptyDescription="Trigger a suite or batch run above to record real execution results."
      />

      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />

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
                      </span>
                    </div>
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
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                {(res.artifacts.length > 0 ||
                  res.status === "failed" ||
                  res.status === "error") && (
                  <div className="flex flex-wrap gap-1.5">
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
          )}
        </div>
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
