import { defaultProfiles, validProfiles } from "../../lib/webAutomationApi";
import { BrowserSettings } from "./BrowserSettings";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Camera,
  CheckCircle2,
  Copy,
  FileCode2,
  LogIn,
  Play,
  Plus,
  Save,
  ShieldCheck,
  Square,
  Trash2,
  Workflow,
  XCircle,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ForbiddenState,
  ErrorState,
  Input,
  Modal,
  Select,
  useNotification,
} from "../../components/ui";
import { executionApi, type ApiTestResult, type ApiTestRun } from "../../lib/executionApi";
import {
  webAutomationApi,
  type BrowserOption,
  type StepExecutionResult,
  type WebActionSpec,
  type WebValidationIssue,
} from "../../lib/webAutomationApi";
import {
  workspaceApi,
  type ApiProject,
  type ApiTestCase,
  type ApiTestStep,
  type ApiTestSuite,
} from "../../lib/workspaceApi";

interface BuilderStep extends ApiTestStep {
  localId: string;
}

const DEFAULT_FALLBACK_ACTIONS: WebActionSpec[] = [
  {
    id: "goto",
    label: "Navigate to URL",
    category: "navigation",
    description: "Open a relative path or URL on the authorized project origin.",
    requires_selector: false,
    requires_input: true,
    requires_expected: false,
    selector_placeholder: "",
    input_placeholder: "/playground",
    expected_placeholder: "",
  },
];

function makeStep(order: number, action = "goto"): BuilderStep {
  return {
    localId: `step-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    step_order: order,
    action,
    selector: "",
    input_value: action === "goto" ? "/" : "",
    expected_value: "",
    timeout_ms: null,
  };
}

function toPayloadSteps(steps: BuilderStep[]): ApiTestStep[] {
  return steps.map((s, idx) => ({
    step_order: idx + 1,
    action: s.action,
    selector: s.selector.trim(),
    input_value: s.input_value,
    expected_value: s.expected_value,
    timeout_ms: s.timeout_ms && s.timeout_ms >= 500 ? Math.min(30000, s.timeout_ms) : null,
  }));
}

function parseStepResults(result: ApiTestResult | null): StepExecutionResult[] {
  const raw = result?.actual_output?.steps;
  if (!Array.isArray(raw)) return [];
  return raw.filter(
    (item): item is StepExecutionResult => typeof item === "object" && item !== null,
  );
}

export function WebAutomationPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [webCases, setWebCases] = useState<ApiTestCase[]>([]);
  const [actions, setActions] = useState<WebActionSpec[]>(DEFAULT_FALLBACK_ACTIONS);
  const [browsers, setBrowsers] = useState<BrowserOption[]>([]);
  const [profiles, setProfiles] = useState(defaultProfiles);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [caseCode, setCaseCode] = useState<string | null>(null);
  const [title, setTitle] = useState("New Web Automation Flow");
  const [suiteId, setSuiteId] = useState("");
  const [expectedResult, setExpectedResult] = useState("All browser assertions pass");
  const [steps, setSteps] = useState<BuilderStep[]>([makeStep(1, "goto")]);

  const [defaultTimeoutSec, setDefaultTimeoutSec] = useState("15");

  const [validationIssues, setValidationIssues] = useState<WebValidationIssue[]>([]);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [loadingList, setLoadingList] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [activeRun, setActiveRun] = useState<ApiTestRun | null>(null);
  const [runResults, setRunResults] = useState<ApiTestResult[]>([]);
  const [selectedResult, setSelectedResult] = useState("");
  const runResult = runResults.find((r) => r.id === selectedResult) ?? runResults[0] ?? null;
  const [artifactPreview, setArtifactPreview] = useState<{
    kind: "image" | "text";
    title: string;
    content: string;
  } | null>(null);

  const actionMap = useMemo(() => {
    const map = new Map<string, WebActionSpec>();
    for (const a of actions) map.set(a.id, a);
    return map;
  }, [actions]);

  const currentProject = useMemo(
    () => projects.find((p) => p.id === projectId) ?? null,
    [projects, projectId],
  );

  useEffect(() => {
    if (!accessToken) return;
    void webAutomationApi
      .getActionCatalog(accessToken)
      .then((catalog) => {
        if (catalog.actions.length > 0) setActions(catalog.actions);
        if (catalog.browsers.length > 0) setBrowsers(catalog.browsers);
      })
      .catch(() => undefined);
    void workspaceApi
      .listProjects(accessToken, 1, 50)
      .then((res) => {
        setProjects(res.items);
        if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."));
  }, [accessToken, projectId]);

  const loadProjectWebData = useCallback(async () => {
    if (!accessToken || !projectId || isViewer) return;
    setLoadingList(true);
    setError(null);
    try {
      const [suitesRes, casesRes] = await Promise.all([
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        workspaceApi.listTestCases(accessToken, projectId, {
          type: "web",
          page: 1,
          page_size: 50,
          sort_by: "updated_at",
          sort_dir: "desc",
        }),
      ]);
      setSuites(suitesRes.items);
      setWebCases(casesRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load web test cases.");
    } finally {
      setLoadingList(false);
    }
  }, [accessToken, projectId, isViewer]);

  useEffect(() => {
    void loadProjectWebData();
  }, [loadProjectWebData]);

  const isRunActive = activeRun?.status === "queued" || activeRun?.status === "running";
  useEffect(() => {
    if (!isRunActive || !accessToken || !activeRun) return;
    let disposed = false;
    let polling = false;
    const timer = window.setInterval(() => {
      if (polling) return;
      polling = true;
      void executionApi
        .getRun(accessToken, activeRun.id)
        .then(async (run) => {
          const results = await executionApi.getResults(accessToken, run.id);
          if (disposed) return;
          setActiveRun(run);
          setRunResults(results);
          if (run.status === "completed" || run.status === "failed" || run.status === "cancelled") {
            setRunning(false);
          }
        })
        .catch(() => {
          if (!disposed) setRunning(false);
        })
        .finally(() => {
          polling = false;
        });
    }, 1000);
    return () => {
      disposed = true;
      window.clearInterval(timer);
    };
  }, [isRunActive, accessToken, activeRun]);

  function loadCaseIntoBuilder(tc: ApiTestCase) {
    setSelectedCaseId(tc.id);
    setCaseCode(tc.code);
    setTitle(tc.title);
    setSuiteId(tc.suite_id ?? "");
    setExpectedResult(tc.expected_result || "All browser assertions pass");
    setValidationIssues([]);
    setActiveRun(null);
    setRunResults([]);
    setSelectedResult("");
    setSteps(
      tc.steps.length > 0
        ? tc.steps.map((s, idx) => ({
            ...s,
            step_order: idx + 1,
            timeout_ms: s.timeout_ms ?? null,
            localId: s.id ?? `step-${idx}-${Date.now()}`,
          }))
        : [makeStep(1, "goto")],
    );
  }

  function startNewDraft() {
    setSelectedCaseId(null);
    setCaseCode(null);
    setTitle("New Web Automation Flow");
    setSuiteId("");
    setExpectedResult("All browser assertions pass");
    setSteps([makeStep(1, "goto")]);
    setValidationIssues([]);
    setActiveRun(null);
    setRunResults([]);
    setSelectedResult("");
  }

  function addStep(action = "click") {
    setSteps((prev) => [...prev, makeStep(prev.length + 1, action)]);
    setValidationIssues([]);
  }

  function duplicateStep(index: number) {
    setSteps((prev) => {
      const target = prev[index];
      if (!target) return prev;
      const clone: BuilderStep = {
        ...target,
        id: undefined,
        localId: `step-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      };
      const copy = [...prev];
      copy.splice(index + 1, 0, clone);
      return copy.map((s, i) => ({ ...s, step_order: i + 1 }));
    });
  }

  function moveStep(index: number, delta: -1 | 1) {
    const next = index + delta;
    if (next < 0 || next >= steps.length) return;
    setSteps((prev) => {
      const copy = [...prev];
      const [item] = copy.splice(index, 1);
      copy.splice(next, 0, item);
      return copy.map((s, i) => ({ ...s, step_order: i + 1 }));
    });
  }

  function updateStep(localId: string, patch: Partial<BuilderStep>) {
    setSteps((prev) => prev.map((s) => (s.localId === localId ? { ...s, ...patch } : s)));
    setValidationIssues([]);
  }

  async function saveTestCase(): Promise<ApiTestCase | null> {
    if (!accessToken || !projectId) return null;
    if (title.trim().length < 2) {
      notify({ tone: "fail", title: "Enter a test case title (at least 2 characters)." });
      return null;
    }

    setSaving(true);
    try {
      const check = await webAutomationApi.validateSteps(
        accessToken,
        projectId,
        toPayloadSteps(steps),
      );
      setValidationIssues(check.issues);
      if (!check.valid) {
        notify({
          tone: "fail",
          title: "Step validation failed",
          description: check.issues[0]?.message ?? "Review highlighted step errors.",
        });
        return null;
      }

      const payloadSteps = toPayloadSteps(steps);
      let saved: ApiTestCase;
      if (selectedCaseId) {
        saved = await workspaceApi.updateTestCase(accessToken, selectedCaseId, {
          title: title.trim(),
          suite_id: suiteId || null,
          expected_result: expectedResult.trim(),
          type: "web",
          execution_type: "automated",
          steps: payloadSteps,
        });
      } else {
        saved = await workspaceApi.createTestCase(accessToken, projectId, {
          suite_id: suiteId || null,
          title: title.trim(),
          description: "Created with the low-code Playwright Web Automation builder.",
          type: "web",
          category: "functional",
          execution_type: "automated",
          priority: "medium",
          status: "active",
          tags: ["playwright", "web-builder"],
          preconditions: `Authorized target: ${currentProject?.base_url ?? ""}`,
          expected_result: expectedResult.trim(),
          steps: payloadSteps,
        });
      }
      setSelectedCaseId(saved.id);
      setCaseCode(saved.code);
      notify({ tone: "pass", title: `Saved ${saved.code}`, description: saved.title });
      await loadProjectWebData();
      return saved;
    } catch (err) {
      notify({
        tone: "fail",
        title: "Save failed",
        description: err instanceof Error ? err.message : "Could not save web test case.",
      });
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function handleRun() {
    if (!accessToken || !projectId) return;
    const saved = await saveTestCase();
    if (!saved) return;

    setRunning(true);
    setRunResults([]);
    setSelectedResult("");
    try {
      const stepTimeout = Math.min(30, Math.max(1, Number(defaultTimeoutSec) || 15));
      const run = await webAutomationApi.executeCase(accessToken, projectId, {
        test_case_id: saved.id,
        run_name: `Web Builder — ${saved.code}`,
        browsers: profiles,
        step_timeout_seconds: stepTimeout,
        run_timeout_seconds: Math.min(120, Math.max(15, stepTimeout * Math.max(3, steps.length))),
      });
      setActiveRun(run);
      notify({
        tone: "info",
        title: `Queued ${saved.code}`,
        description: profiles.map((p) => p.browser).join(", "),
      });
    } catch (err) {
      setRunning(false);
      notify({
        tone: "fail",
        title: "Execution failed to start",
        description: err instanceof Error ? err.message : "Check step validation and target URL.",
      });
    }
  }

  async function openArtifact(artifactId: string, kind: "image" | "text", label: string) {
    if (!accessToken) return;
    try {
      if (kind === "image") {
        const url = await executionApi.fetchArtifactBlobUrl(accessToken, artifactId);
        setArtifactPreview({ kind: "image", title: label, content: url });
      } else {
        const text = await executionApi.fetchArtifactText(accessToken, artifactId);
        setArtifactPreview({ kind: "text", title: label, content: text });
      }
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not load artifact",
        description: err instanceof Error ? err.message : "Artifact unavailable.",
      });
    }
  }

  if (isViewer) {
    return (
      <ForbiddenState
        title="Web Automation Builder Restricted (403)"
        description="Read-only Viewers cannot execute automated tests, access API request credentials, or generate AI drafts."
        action={
          <Link to="/">
            <Button variant="secondary">Return to Dashboard</Button>
          </Link>
        }
      />
    );
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to use Web Automation"
        description="Build and execute low-code Playwright browser tests against authorized projects."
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

  const stepResults = parseStepResults(runResult);
  const consoleLogArtifact = runResult?.artifacts.find((a) => a.type === "console_log");
  const failureScreenshotArtifact = runResult?.artifacts.find((a) => a.type === "screenshot");

  const issueByOrder = new Map<number, WebValidationIssue[]>();
  for (const issue of validationIssues) {
    const list = issueByOrder.get(issue.step_order) ?? [];
    list.push(issue);
    issueByOrder.set(issue.step_order, list);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Web Automation</h1>
          <p className="text-xs text-text-secondary">
            Low-code Playwright builder — isolated contexts, authorized origins, zero code required.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            leftIcon={<Save className="h-3.5 w-3.5" />}
            disabled={!projectId || saving}
            onClick={() => void saveTestCase()}
          >
            {saving
              ? "Saving..."
              : selectedCaseId
                ? `Save ${caseCode ?? "Case"}`
                : "Save as Test Case"}
          </Button>
          <Button
            variant="primary"
            leftIcon={<Play className="h-3.5 w-3.5" />}
            disabled={!projectId || saving || running || isRunActive || !validProfiles(profiles)}
            onClick={() => void handleRun()}
          >
            {isRunActive ? "Running..." : "Save & Run"}
          </Button>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadProjectWebData()} />}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <Card className="flex flex-col overflow-hidden xl:col-span-3">
          <div className="flex items-center justify-between border-b border-border bg-surface px-3 py-2.5">
            <span className="text-xs font-medium text-text">
              Saved Web Tests ({webCases.length})
            </span>
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<Plus className="h-3 w-3" />}
              onClick={startNewDraft}
            >
              New
            </Button>
          </div>
          <div className="border-b border-border p-2.5">
            <Select
              aria-label="Active project"
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                startNewDraft();
              }}
              options={
                projects.length > 0
                  ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                  : [{ value: "", label: "No projects available" }]
              }
            />
          </div>
          <div className="max-h-[540px] flex-1 divide-y divide-border overflow-y-auto">
            {loadingList ? (
              <p className="p-4 text-center text-xs text-text-muted">Loading web tests...</p>
            ) : webCases.length === 0 ? (
              <p className="p-4 text-center text-xs text-text-muted">
                No web test cases yet. Build steps on the right and click Save.
              </p>
            ) : (
              webCases.map((tc) => (
                <button
                  key={tc.id}
                  type="button"
                  onClick={() => loadCaseIntoBuilder(tc)}
                  className={`flex w-full flex-col gap-1 px-3 py-2.5 text-left transition hover:bg-surface-hover ${
                    selectedCaseId === tc.id ? "bg-surface-active" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-text-muted">{tc.code}</span>
                    <Badge tone="info">{tc.steps.length} steps</Badge>
                  </div>
                  <p className="truncate text-xs font-medium text-text">{tc.title}</p>
                </button>
              ))
            )}
          </div>
        </Card>

        <div className="space-y-4 xl:col-span-9">
          <Card className="space-y-3 p-4">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
              <Input
                label="Test Case Title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                containerClassName="md:col-span-5"
                placeholder="Order Form End-to-End Flow"
              />
              <Select
                label="Test Suite"
                value={suiteId}
                onChange={(e) => setSuiteId(e.target.value)}
                containerClassName="md:col-span-3"
                options={[
                  { value: "", label: "Unassigned" },
                  ...suites.map((s) => ({ value: s.id, label: s.name })),
                ]}
              />
              <Input
                label="Default (s)"
                type="number"
                min={1}
                max={30}
                value={defaultTimeoutSec}
                onChange={(e) => setDefaultTimeoutSec(e.target.value)}
                containerClassName="md:col-span-2"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
              <Input
                label="Expected Result Summary"
                value={expectedResult}
                onChange={(e) => setExpectedResult(e.target.value)}
                containerClassName="md:col-span-6"
              />
              <div className="flex flex-col justify-end gap-1.5 md:col-span-4">
                <span className="text-[11px] font-medium text-text-secondary">
                  Authorized Origin
                </span>
                <div className="flex items-center gap-1.5 rounded-md border border-border bg-bg px-2.5 py-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-status-pass" />
                  <span className="truncate font-mono text-xs text-text-secondary">
                    {currentProject?.base_url ?? "Select a project"}
                  </span>
                </div>
              </div>
            </div>
            <BrowserSettings profiles={profiles} options={browsers} onChange={setProfiles} />
          </Card>

          {validationIssues.length > 0 && (
            <Card className="border-status-fail/40 bg-status-fail/5 p-3">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-fail" />
                <div className="space-y-1">
                  <p className="text-xs font-medium text-status-fail">
                    Fix {validationIssues.length} validation issue(s) before running
                  </p>
                  <ul className="space-y-0.5 text-[11px] text-text-secondary">
                    {validationIssues.map((iss, i) => (
                      <li key={`${iss.step_order}-${iss.field}-${i}`}>
                        {iss.step_order > 0 ? `Step #${iss.step_order}: ` : ""}
                        {iss.message}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          )}

          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2.5">
              <div className="flex items-center gap-2 text-xs font-medium text-text">
                <Workflow className="h-3.5 w-3.5 text-text-muted" />
                Low-Code Step Builder ({steps.length})
              </div>
              <div className="flex items-center gap-1.5">
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={<Plus className="h-3.5 w-3.5" />}
                  onClick={() => addStep("click")}
                >
                  Add Step
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  leftIcon={<Camera className="h-3.5 w-3.5" />}
                  onClick={() => addStep("screenshot")}
                >
                  + Screenshot
                </Button>
              </div>
            </div>

            <div className="divide-y divide-border">
              {steps.map((step, idx) => {
                const spec = actionMap.get(step.action);
                const rowIssues = issueByOrder.get(idx + 1) ?? [];
                return (
                  <div
                    key={step.localId}
                    className={`space-y-2 p-3 ${rowIssues.length > 0 ? "bg-status-fail/5" : ""}`}
                  >
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex min-w-0 flex-1 items-start gap-2">
                          <span className="pt-1.5 font-mono text-xs text-text-muted">
                            #{idx + 1}
                          </span>
                          <div className="min-w-[180px] max-w-xs flex-1">
                            <Select
                              aria-label={`Action step ${idx + 1}`}
                              value={step.action}
                              onChange={(e) => updateStep(step.localId, { action: e.target.value })}
                              options={actions.map((a) => ({ value: a.id, label: a.label }))}
                            />
                            {spec && (
                              <p className="mt-1 text-[10px] leading-snug text-text-muted">
                                {spec.description}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="flex shrink-0 items-center gap-1">
                          <Input
                            aria-label={`Timeout ms step ${idx + 1}`}
                            type="number"
                            min={500}
                            max={30000}
                            step={500}
                            placeholder="ms"
                            value={step.timeout_ms ?? ""}
                            onChange={(e) =>
                              updateStep(step.localId, {
                                timeout_ms: e.target.value ? Number(e.target.value) : null,
                              })
                            }
                            containerClassName="w-20"
                            className="px-2 text-center font-mono text-[11px]"
                          />
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label="Move up"
                            onClick={() => moveStep(idx, -1)}
                          >
                            <ArrowUp className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label="Move down"
                            onClick={() => moveStep(idx, 1)}
                          >
                            <ArrowDown className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label="Duplicate step"
                            onClick={() => duplicateStep(idx)}
                          >
                            <Copy className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label="Remove step"
                            disabled={steps.length <= 1}
                            onClick={() =>
                              setSteps((prev) =>
                                prev
                                  .filter((s) => s.localId !== step.localId)
                                  .map((s, i) => ({ ...s, step_order: i + 1 })),
                              )
                            }
                          >
                            <Trash2 className="h-3.5 w-3.5 text-text-muted hover:text-status-fail" />
                          </Button>
                        </div>
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        <Input
                          aria-label={`Selector step ${idx + 1}`}
                          placeholder={spec?.selector_placeholder || "Selector (optional)"}
                          value={step.selector}
                          onChange={(e) => updateStep(step.localId, { selector: e.target.value })}
                          className="font-mono"
                          disabled={spec ? !spec.requires_selector : false}
                        />
                        <Input
                          aria-label={`Input step ${idx + 1}`}
                          placeholder={spec?.input_placeholder || "Input value (optional)"}
                          value={step.input_value}
                          onChange={(e) =>
                            updateStep(step.localId, { input_value: e.target.value })
                          }
                          className="font-mono"
                          disabled={
                            spec ? !spec.requires_input && step.action !== "screenshot" : false
                          }
                        />
                        <Input
                          aria-label={`Expected step ${idx + 1}`}
                          placeholder={spec?.expected_placeholder || "Expected (optional)"}
                          value={step.expected_value}
                          onChange={(e) =>
                            updateStep(step.localId, { expected_value: e.target.value })
                          }
                          className="font-mono"
                          disabled={spec ? !spec.requires_expected : false}
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {activeRun && (
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    tone={
                      activeRun.status === "completed"
                        ? "pass"
                        : activeRun.status === "failed"
                          ? "fail"
                          : activeRun.status === "cancelled"
                            ? "warn"
                            : "info"
                    }
                  >
                    {activeRun.status}
                  </Badge>
                  <span className="text-xs font-medium text-text">{activeRun.name}</span>
                  <span className="font-mono text-[11px] tabular-nums text-text-muted">
                    {(activeRun.duration_ms / 1000).toFixed(2)} s
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {isRunActive && (
                    <Button
                      variant="danger"
                      size="sm"
                      leftIcon={<Square className="h-3 w-3" />}
                      onClick={() => {
                        if (!accessToken) return;
                        void executionApi.cancelRun(accessToken, activeRun.id).then((updated) => {
                          setActiveRun(updated);
                          setRunning(false);
                        });
                      }}
                    >
                      Cancel
                    </Button>
                  )}
                  {consoleLogArtifact && (
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<FileCode2 className="h-3.5 w-3.5" />}
                      onClick={() =>
                        void openArtifact(
                          consoleLogArtifact.id,
                          "text",
                          `Console Log (${caseCode ?? "Web Run"})`,
                        )
                      }
                    >
                      Console Log
                    </Button>
                  )}
                  {failureScreenshotArtifact && stepResults.every((s) => !s.artifact_id) && (
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<Camera className="h-3.5 w-3.5" />}
                      onClick={() =>
                        void openArtifact(
                          failureScreenshotArtifact.id,
                          "image",
                          `Failure Screenshot (${caseCode ?? "Web Run"})`,
                        )
                      }
                    >
                      Screenshot
                    </Button>
                  )}
                  <Link to="/test-execution">
                    <Button variant="ghost" size="sm">
                      Execution History
                    </Button>
                  </Link>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 px-4 py-2">
                {runResults.map((r) => (
                  <Button
                    key={r.id}
                    size="sm"
                    variant={r.id === runResult?.id ? "primary" : "secondary"}
                    onClick={() => setSelectedResult(r.id)}
                  >
                    {String(r.actual_output?.browser)} / {r.status} / {r.duration_ms} ms
                  </Button>
                ))}
              </div>
              {runResult?.error_message && (
                <div className="border-b border-status-fail/30 bg-status-fail/5 px-4 py-2.5 font-mono text-[11px] text-status-fail">
                  {runResult.error_message}
                </div>
              )}

              <div className="divide-y divide-border">
                {stepResults.length === 0 ? (
                  <p className="p-4 text-center text-xs text-text-muted">
                    {isRunActive
                      ? "Executing steps in isolated browser context..."
                      : "No step telemetry returned."}
                  </p>
                ) : (
                  stepResults.map((sr) => (
                    <div key={sr.step} className="space-y-1.5 px-4 py-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          {sr.status === "passed" ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-status-pass" />
                          ) : sr.status === "skipped" ? (
                            <AlertTriangle className="h-3.5 w-3.5 text-status-warn" />
                          ) : (
                            <XCircle className="h-3.5 w-3.5 text-status-fail" />
                          )}
                          <span className="font-mono text-[11px] text-text-muted">#{sr.step}</span>
                          <span className="text-xs font-medium text-text">
                            {actionMap.get(sr.action)?.label ?? sr.action}
                          </span>
                          <Badge
                            tone={
                              sr.status === "passed"
                                ? "pass"
                                : sr.status === "skipped"
                                  ? "warn"
                                  : "fail"
                            }
                          >
                            {sr.status}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11px] tabular-nums text-text-muted">
                            {sr.duration_ms} ms
                          </span>
                          {sr.artifact_id && (
                            <Button
                              variant="secondary"
                              size="sm"
                              leftIcon={<Camera className="h-3 w-3" />}
                              onClick={() =>
                                void openArtifact(
                                  sr.artifact_id as string,
                                  "image",
                                  `Step #${sr.step} Screenshot (${sr.action})`,
                                )
                              }
                            >
                              Screenshot
                            </Button>
                          )}
                        </div>
                      </div>
                      <p className="pl-5 text-[11px] text-text-secondary">{sr.actual}</p>
                      {sr.error_message && (
                        <pre className="ml-5 overflow-x-auto rounded border border-status-fail/30 bg-bg p-2 font-mono text-[11px] text-status-fail">
                          {sr.error_message}
                        </pre>
                      )}
                    </div>
                  ))
                )}
              </div>
            </Card>
          )}

          <Card className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
            <div className="space-y-0.5">
              <p className="text-xs font-medium text-text">Isolation & Authorized Origin Guard</p>
              <p className="text-[11px] text-text-muted">
                Each run uses an ephemeral browser context with downloads disabled, service workers
                blocked, and route-level URLGuard filtering (blocks file://, chrome://, metadata
                hosts, and cross-origin pivots).
              </p>
            </div>
            <Badge tone="pass">Isolated context</Badge>
          </Card>
        </div>
      </div>

      <Modal
        open={Boolean(artifactPreview)}
        onClose={() => {
          if (artifactPreview?.kind === "image") URL.revokeObjectURL(artifactPreview.content);
          setArtifactPreview(null);
        }}
        title={artifactPreview?.title ?? "Artifact"}
        className="max-w-4xl"
      >
        {artifactPreview?.kind === "image" ? (
          <img
            src={artifactPreview.content}
            alt={artifactPreview.title}
            className="max-h-[70vh] w-full rounded-md border border-border object-contain"
          />
        ) : (
          <pre className="max-h-[60vh] overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text">
            {artifactPreview?.content}
          </pre>
        )}
      </Modal>
    </div>
  );
}
