import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckSquare,
  Edit3,
  LogIn,
  ShieldAlert,
  Sparkles,
  Square,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ForbiddenState,
  Input,
  Modal,
  Select,
  Textarea,
  useNotification,
} from "../../components/ui";
import {
  aiGeneratorApi,
  type AIDraftDTO,
  type AIInputType,
  type AIJobDTO,
  type AIScenarioType,
  type AIStatusDTO,
  type AITechnique,
} from "../../lib/aiGeneratorApi";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";
import type { SystemHealthSnapshot } from "../../types/health";

interface ReviewDraft extends AIDraftDTO {
  localId: string;
  selected: boolean;
}

const INPUT_TYPE_OPTIONS: Array<{ value: AIInputType; label: string }> = [
  { value: "software_requirement", label: "Software Requirements" },
  { value: "user_story", label: "User Story" },
  { value: "feature_description", label: "Feature Description" },
  { value: "acceptance_criteria", label: "Acceptance Criteria" },
  { value: "api_spec", label: "API Specification" },
];

const SCENARIO_OPTIONS: Array<{ id: AIScenarioType; label: string }> = [
  { id: "positive", label: "Positive" },
  { id: "negative", label: "Negative" },
  { id: "boundary", label: "Boundary Value" },
  { id: "edge_case", label: "Edge Cases" },
];

const TECHNIQUE_OPTIONS: Array<{ id: AITechnique; label: string }> = [
  { id: "equivalence_partitioning", label: "Equivalence Partitioning" },
  { id: "boundary_value_analysis", label: "Boundary Value Analysis" },
];

export function AiTestGeneratorPage({ health }: { health: SystemHealthSnapshot }) {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [suiteId, setSuiteId] = useState("");

  const [aiStatus, setAiStatus] = useState<AIStatusDTO | null>(null);
  const [inputType, setInputType] = useState<AIInputType>("software_requirement");
  const [content, setContent] = useState("");
  const [scenarios, setScenarios] = useState<AIScenarioType[]>([
    "positive",
    "negative",
    "boundary",
    "edge_case",
  ]);
  const [techniques, setTechniques] = useState<AITechnique[]>([
    "equivalence_partitioning",
    "boundary_value_analysis",
  ]);
  const [maxCases, setMaxCases] = useState("6");

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<ReviewDraft[]>([]);
  const [editingDraft, setEditingDraft] = useState<ReviewDraft | null>(null);
  const [jobs, setJobs] = useState<AIJobDTO[]>([]);
  const [generating, setGenerating] = useState(false);
  const [accepting, setAccepting] = useState(false);
  const [fallbackError, setFallbackError] = useState<string | null>(null);

  const geminiConfigured = aiStatus?.configured ?? health.ready?.ai_provider.status === "up";
  const selectedCount = drafts.filter((d) => d.selected).length;

  useEffect(() => {
    void aiGeneratorApi
      .getStatus(accessToken)
      .then(setAiStatus)
      .catch(() => undefined);
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  const loadJobsAndSuites = useCallback(async () => {
    if (!accessToken || !projectId || isViewer) return;
    try {
      const [sRes, jRes] = await Promise.all([
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        aiGeneratorApi.listJobs(accessToken, projectId),
      ]);
      setSuites(sRes.items);
      setJobs(jRes);
    } catch {
      // Keep UI functional even if optional refresh fails
    }
  }, [accessToken, projectId, isViewer]);

  useEffect(() => {
    void loadJobsAndSuites();
  }, [loadJobsAndSuites]);

  function toggleScenario(id: AIScenarioType) {
    setScenarios((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function toggleTechnique(id: AITechnique) {
    setTechniques((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function loadJobDrafts(job: AIJobDTO) {
    setActiveJobId(job.id);
    setFallbackError(job.status === "failed" ? job.error_message : null);
    setDrafts(
      (job.drafts_json ?? []).map((d, idx) => ({
        ...d,
        localId: `${job.id}-${idx}`,
        selected: true,
      })),
    );
  }

  async function handleGenerate() {
    if (!accessToken || !projectId || content.trim().length < 10) return;
    setGenerating(true);
    setFallbackError(null);
    try {
      const job = await aiGeneratorApi.generate(accessToken, projectId, {
        input_type: inputType,
        content: content.trim(),
        scenario_types: scenarios.length > 0 ? scenarios : ["positive", "negative"],
        techniques: techniques.length > 0 ? techniques : ["general"],
        max_cases: Math.min(12, Math.max(1, Number(maxCases) || 6)),
      });
      loadJobDrafts(job);
      notify({
        tone: "pass",
        title: `Generated ${job.generated_count} structured draft(s)`,
        description: "Review, edit, and approve before saving to Test Cases.",
      });
      await loadJobsAndSuites();
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "AI service is currently unavailable. Core TestFlow remains fully usable.";
      setFallbackError(msg);
      notify({ tone: "warn", title: "AI generation unavailable", description: msg });
      await loadJobsAndSuites();
    } finally {
      setGenerating(false);
    }
  }

  async function handleAcceptSelected() {
    if (!accessToken || !activeJobId) return;
    const approved = drafts.filter((d) => d.selected);
    if (approved.length === 0) return;
    setAccepting(true);
    try {
      const res = await aiGeneratorApi.accept(accessToken, activeJobId, {
        suite_id: suiteId || null,
        approved_cases: approved.map((d) => ({
          title: d.title,
          description: d.description,
          preconditions: d.preconditions,
          steps: d.steps,
          input_data: d.input_data,
          expected_result: d.expected_result,
          priority: d.priority,
          category: d.category,
          scenario_type: d.scenario_type,
          technique: d.technique,
          analysis_note: d.analysis_note,
        })),
      });
      notify({
        tone: "pass",
        title: `Saved ${res.accepted_count} AI-reviewed draft(s)`,
        description: `Created as manual DRAFT cases: ${res.created_codes.join(", ")}`,
      });
      setDrafts((prev) => prev.filter((d) => !d.selected));
      await loadJobsAndSuites();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not save approved drafts",
        description: err instanceof Error ? err.message : "Try again.",
      });
    } finally {
      setAccepting(false);
    }
  }

  if (isViewer) {
    return (
      <ForbiddenState
        title="AI Test Case Generator Restricted (403)"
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
        title="Sign in to use AI Test Generator"
        description="Generate structured test case drafts via Gemini API with mandatory human review before saving."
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
          <h1 className="text-base font-semibold text-text">AI Test Generator</h1>
          <p className="text-xs text-text-secondary">
            Gemini-assisted structured drafts with equivalence partitioning, boundary analysis, and
            human review.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="neutral">Human Review Required</Badge>
          <Badge tone={geminiConfigured ? "pass" : "warn"}>
            Gemini Key: {geminiConfigured ? (aiStatus?.model ?? "Configured") : "Not Set in .env"}
          </Badge>
        </div>
      </div>

      {(!geminiConfigured || fallbackError) && (
        <Card className="border-status-warn/40 bg-status-warn/5 p-3.5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warn" />
              <div className="space-y-0.5">
                <p className="text-xs font-medium text-text">
                  {geminiConfigured
                    ? "AI generation fallback notice"
                    : "Gemini API key is not configured"}
                </p>
                <p className="text-[11.5px] text-text-secondary">
                  {fallbackError ??
                    aiStatus?.notice ??
                    "Core TestFlow works normally without an AI API key."}
                </p>
              </div>
            </div>
            <Link to="/test-cases">
              <Button variant="secondary" size="sm">
                Create Cases Manually
              </Button>
            </Link>
          </div>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card className="space-y-3 p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Select
                label="Target Project"
                value={projectId}
                onChange={(e) => {
                  setProjectId(e.target.value);
                  setSuiteId("");
                }}
                options={
                  projects.length > 0
                    ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                    : [{ value: "", label: "No projects yet" }]
                }
              />
              <Select
                label="Input Type"
                value={inputType}
                onChange={(e) => setInputType(e.target.value as AIInputType)}
                options={INPUT_TYPE_OPTIONS}
              />
              <Input
                label="Max Cases (1–12)"
                type="number"
                min={1}
                max={12}
                value={maxCases}
                onChange={(e) => setMaxCases(e.target.value)}
              />
            </div>

            <Textarea
              label="Specification / User Story / Acceptance Criteria / API Spec"
              rows={5}
              placeholder="Paste requirements, constraints (e.g. age 18–65, password 8–32 chars), user stories, acceptance criteria, or API endpoints…"
              value={content}
              onChange={(e) => setContent(e.target.value)}
            />

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <p className="text-[11px] font-medium text-text-secondary">Scenario Coverage</p>
                <div className="flex flex-wrap gap-1.5">
                  {SCENARIO_OPTIONS.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => toggleScenario(opt.id)}
                      className={`rounded border px-2 py-1 text-[11px] transition ${
                        scenarios.includes(opt.id)
                          ? "border-border-strong bg-surface-active text-text"
                          : "border-border bg-bg text-text-muted hover:text-text"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-1.5">
                <p className="text-[11px] font-medium text-text-secondary">
                  Test Design Techniques
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {TECHNIQUE_OPTIONS.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => toggleTechnique(opt.id)}
                      className={`rounded border px-2 py-1 text-[11px] transition ${
                        techniques.includes(opt.id)
                          ? "border-border-strong bg-surface-active text-text"
                          : "border-border bg-bg text-text-muted hover:text-text"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="flex items-center gap-1.5 text-[11px] text-text-muted">
                <ShieldAlert className="h-3.5 w-3.5" />
                Never auto-executed · Backend-only key · {aiStatus?.rate_limit_requests ?? 10} req /{" "}
                {aiStatus?.rate_limit_window_seconds ?? 60}s
              </span>
              <Button
                variant="primary"
                disabled={generating || !projectId || content.trim().length < 10}
                leftIcon={<Sparkles className="h-3.5 w-3.5" />}
                onClick={() => void handleGenerate()}
              >
                {generating ? "Generating…" : "Generate Drafts"}
              </Button>
            </div>
          </Card>

          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2.5">
              <h2 className="text-xs font-medium text-text">
                Human Review Drafts ({selectedCount}/{drafts.length} selected)
              </h2>
              <div className="flex items-center gap-2">
                <Select
                  aria-label="Target suite"
                  value={suiteId}
                  onChange={(e) => setSuiteId(e.target.value)}
                  containerClassName="w-40"
                  options={[
                    { value: "", label: "No Suite" },
                    ...suites.map((s) => ({ value: s.id, label: s.name })),
                  ]}
                />
                <Button
                  variant="primary"
                  size="sm"
                  disabled={selectedCount === 0 || !activeJobId || accepting}
                  onClick={() => void handleAcceptSelected()}
                >
                  {accepting ? "Saving…" : "Approve & Save"}
                </Button>
              </div>
            </div>

            {drafts.length === 0 ? (
              <p className="p-6 text-center text-xs text-text-muted">
                No drafts loaded. Generate new test cases above or select a completed session on the
                right.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {drafts.map((d) => (
                  <div key={d.localId} className="flex items-start gap-3 px-4 py-3">
                    <button
                      type="button"
                      aria-label={`Select ${d.title}`}
                      onClick={() =>
                        setDrafts((prev) =>
                          prev.map((x) =>
                            x.localId === d.localId ? { ...x, selected: !x.selected } : x,
                          ),
                        )
                      }
                      className="mt-0.5 shrink-0"
                    >
                      {d.selected ? (
                        <CheckSquare className="h-4 w-4 text-chart-hover" />
                      ) : (
                        <Square className="h-4 w-4 text-text-muted" />
                      )}
                    </button>
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[13px] font-medium text-text">{d.title}</span>
                        <Badge tone="info">{d.scenario_type.replace("_", " ")}</Badge>
                        <Badge
                          tone={
                            d.priority === "critical"
                              ? "fail"
                              : d.priority === "high"
                                ? "warn"
                                : "neutral"
                          }
                        >
                          {d.priority}
                        </Badge>
                        <Badge tone="neutral">{d.category}</Badge>
                        {d.technique !== "general" && (
                          <Badge tone="pass">{d.technique.replace(/_/g, " ")}</Badge>
                        )}
                      </div>
                      <p className="text-[11.5px] text-text-secondary">{d.description}</p>
                      <div className="grid grid-cols-1 gap-1.5 text-[11px] sm:grid-cols-2">
                        <p className="text-text-muted">
                          <strong className="text-text-secondary">Preconditions:</strong>{" "}
                          {d.preconditions || "—"}
                        </p>
                        <p className="text-text-muted">
                          <strong className="text-text-secondary">Input Data:</strong>{" "}
                          {d.input_data || "—"}
                        </p>
                      </div>
                      <p className="text-[11px] text-text-muted">
                        <strong className="text-text-secondary">Expected:</strong>{" "}
                        {d.expected_result}
                      </p>
                      {d.analysis_note && (
                        <p className="text-[11px] text-text-muted">
                          <strong className="text-text-secondary">Analysis Note:</strong>{" "}
                          {d.analysis_note}
                        </p>
                      )}
                      {d.steps.length > 0 && (
                        <ol className="list-inside list-decimal space-y-0.5 rounded border border-border bg-bg p-2 text-[11px] text-text-secondary">
                          {d.steps.map((s) => (
                            <li key={s.step_number}>
                              {s.action}
                              {s.input_data ? ` (${s.input_data})` : ""} → {s.expected_outcome}
                            </li>
                          ))}
                        </ol>
                      )}
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Edit ${d.title}`}
                      onClick={() => setEditingDraft(d)}
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <Card className="h-fit overflow-hidden">
          <div className="border-b border-border bg-surface px-4 py-2.5">
            <h2 className="text-xs font-medium text-text">Recent AI Sessions ({jobs.length})</h2>
          </div>
          {jobs.length === 0 ? (
            <p className="p-4 text-center text-xs text-text-muted">No generation attempts yet.</p>
          ) : (
            <div className="divide-y divide-border">
              {jobs.map((job) => (
                <button
                  key={job.id}
                  type="button"
                  onClick={() => loadJobDrafts(job)}
                  className="w-full space-y-1 px-4 py-3 text-left transition hover:bg-surface-hover"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-xs font-medium text-text">
                      {job.source_summary || job.input_type}
                    </p>
                    <Badge tone={job.status === "completed" ? "pass" : "fail"}>{job.status}</Badge>
                  </div>
                  <p className="text-[11px] text-text-muted">
                    {job.accepted_count}/{job.generated_count} accepted · {job.model_name}
                  </p>
                </button>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Modal
        open={Boolean(editingDraft)}
        onClose={() => setEditingDraft(null)}
        title="Edit AI Draft Before Approval"
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditingDraft(null)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                if (!editingDraft) return;
                setDrafts((prev) =>
                  prev.map((x) => (x.localId === editingDraft.localId ? editingDraft : x)),
                );
                setEditingDraft(null);
              }}
            >
              Apply Edits
            </Button>
          </>
        }
      >
        {editingDraft && (
          <div className="space-y-3">
            <Input
              label="Title"
              value={editingDraft.title}
              onChange={(e) => setEditingDraft({ ...editingDraft, title: e.target.value })}
            />
            <Textarea
              label="Description"
              rows={2}
              value={editingDraft.description}
              onChange={(e) => setEditingDraft({ ...editingDraft, description: e.target.value })}
            />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Input
                label="Preconditions"
                value={editingDraft.preconditions}
                onChange={(e) =>
                  setEditingDraft({ ...editingDraft, preconditions: e.target.value })
                }
              />
              <Input
                label="Input Data"
                value={editingDraft.input_data}
                onChange={(e) => setEditingDraft({ ...editingDraft, input_data: e.target.value })}
              />
            </div>
            <Textarea
              label="Expected Result"
              rows={2}
              value={editingDraft.expected_result}
              onChange={(e) =>
                setEditingDraft({ ...editingDraft, expected_result: e.target.value })
              }
            />
            <div className="grid grid-cols-2 gap-3">
              <Select
                label="Priority"
                value={editingDraft.priority}
                onChange={(e) =>
                  setEditingDraft({
                    ...editingDraft,
                    priority: e.target.value as AIDraftDTO["priority"],
                  })
                }
                options={[
                  { value: "critical", label: "Critical" },
                  { value: "high", label: "High" },
                  { value: "medium", label: "Medium" },
                  { value: "low", label: "Low" },
                ]}
              />
              <Select
                label="Category"
                value={editingDraft.category}
                onChange={(e) =>
                  setEditingDraft({
                    ...editingDraft,
                    category: e.target.value as AIDraftDTO["category"],
                  })
                }
                options={[
                  { value: "functional", label: "Functional" },
                  { value: "regression", label: "Regression" },
                  { value: "smoke", label: "Smoke" },
                  { value: "integration", label: "Integration" },
                ]}
              />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
