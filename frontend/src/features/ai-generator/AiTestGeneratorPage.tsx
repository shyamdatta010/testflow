import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckSquare,
  Edit3,
  Link2,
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
  type AIDuplicateMatchDTO,
  type AIInputType,
  type AIJobDTO,
  type AIScenarioType,
  type AIStatusDTO,
  type AITechnique,
  type DuplicateStrategy,
} from "../../lib/aiGeneratorApi";
import { requirementsApi, type RequirementDTO } from "../../lib/requirementsApi";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";
import type { SystemHealthSnapshot } from "../../types/health";

interface ReviewDraft extends AIDraftDTO {
  localId: string;
  draftIndex: number;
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
  { id: "decision_table", label: "Decision Table Testing" },
  { id: "state_transition", label: "State Transition Testing" },
];

export function AiTestGeneratorPage({ health }: { health: SystemHealthSnapshot }) {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [suiteId, setSuiteId] = useState("");
  const [requirements, setRequirements] = useState<RequirementDTO[]>([]);
  const [selectedReqIds, setSelectedReqIds] = useState<string[]>([]);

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
    "decision_table",
    "state_transition",
  ]);
  const [maxCases, setMaxCases] = useState("6");
  const [duplicateStrategy, setDuplicateStrategy] = useState<DuplicateStrategy>("skip");

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [duplicateMatches, setDuplicateMatches] = useState<AIDuplicateMatchDTO[]>([]);
  const [drafts, setDrafts] = useState<ReviewDraft[]>([]);
  const [editingDraft, setEditingDraft] = useState<ReviewDraft | null>(null);
  const [jobs, setJobs] = useState<AIJobDTO[]>([]);
  const [generating, setGenerating] = useState(false);
  const [accepting, setAccepting] = useState(false);
  const [fallbackError, setFallbackError] = useState<string | null>(null);

  const geminiConfigured = aiStatus?.configured ?? health.ready?.ai_provider.status === "up";
  const selectedCount = drafts.filter((d) => d.selected).length;

  const duplicateByIndex = useMemo(() => {
    const map = new Map<number, AIDuplicateMatchDTO>();
    for (const m of duplicateMatches) {
      map.set(m.draft_index, m);
    }
    return map;
  }, [duplicateMatches]);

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

  const loadProjectContext = useCallback(async () => {
    if (!accessToken || !projectId || isViewer) return;
    try {
      const [sRes, jRes, rRes] = await Promise.all([
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        aiGeneratorApi.listJobs(accessToken, projectId),
        requirementsApi
          .list(accessToken, projectId, { page: 1, page_size: 100 })
          .catch(() => ({ items: [] as RequirementDTO[] })),
      ]);
      setSuites(sRes.items);
      setJobs(jRes);
      setRequirements(rRes.items);
    } catch {
      // Keep UI functional even if optional refresh fails
    }
  }, [accessToken, projectId, isViewer]);

  useEffect(() => {
    void loadProjectContext();
  }, [loadProjectContext]);

  function toggleScenario(id: AIScenarioType) {
    setScenarios((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function toggleTechnique(id: AITechnique) {
    setTechniques((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function toggleRequirement(id: string) {
    setSelectedReqIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function loadJobDrafts(job: AIJobDTO) {
    setActiveJobId(job.id);
    setFallbackError(job.status === "failed" ? job.error_message : null);
    const matches = job.duplicate_matches ?? [];
    setDuplicateMatches(matches);
    const dupIdx = new Set(matches.map((m) => m.draft_index));
    setDrafts(
      (job.drafts_json ?? []).map((d, idx) => ({
        ...d,
        localId: `${job.id}-${idx}`,
        draftIndex: idx,
        selected: !dupIdx.has(idx),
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
        requirement_ids: selectedReqIds,
      });
      loadJobDrafts(job);
      const dupCount = job.duplicate_count ?? 0;
      notify({
        tone: dupCount > 0 ? "warn" : "pass",
        title: `Generated ${job.generated_count} structured draft(s)`,
        description:
          dupCount > 0
            ? `${dupCount} potential duplicate(s) flagged and unselected by default.`
            : "Review, edit, and approve before saving to Test Cases.",
      });
      await loadProjectContext();
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "AI service is currently unavailable. Core TestFlow remains fully usable.";
      setFallbackError(msg);
      notify({ tone: "warn", title: "AI generation unavailable", description: msg });
      await loadProjectContext();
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
        requirement_ids: selectedReqIds,
        duplicate_strategy: duplicateStrategy,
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
          requirement_codes: d.requirement_codes ?? [],
        })),
      });
      const extras: string[] = [];
      if (res.skipped_count) extras.push(`skipped ${res.skipped_count} duplicate(s)`);
      if (res.linked_requirement_count) {
        extras.push(`added ${res.linked_requirement_count} RTM link(s)`);
      }
      notify({
        tone: res.accepted_count > 0 ? "pass" : "warn",
        title:
          res.accepted_count > 0
            ? `Saved ${res.accepted_count} AI-reviewed draft(s)`
            : "No new test cases saved",
        description: [
          res.created_codes.length > 0
            ? `Created as manual DRAFT cases: ${res.created_codes.join(", ")}`
            : "",
          extras.join(" · "),
        ]
          .filter(Boolean)
          .join(" — "),
      });
      setDrafts((prev) => prev.filter((d) => !d.selected));
      await loadProjectContext();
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
            Gemini-assisted drafts with EP, BVA, Decision Table, State Transition, RTM linking, and
            duplicate detection.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="neutral">Human Review Required</Badge>
          {aiStatus?.sdk_version && (
            <Badge tone="neutral">
              google-genai {aiStatus.sdk_version} · {aiStatus.api_surface ?? "v1"}
            </Badge>
          )}
          <Badge tone={geminiConfigured ? "pass" : "warn"}>
            {geminiConfigured
              ? `Model: ${aiStatus?.model ?? "gemini-helium"}`
              : `Offline · ${aiStatus?.model ?? "gemini-helium"}`}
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
                    : "Gemini API key is not configured locally"}
                </p>
                <p className="text-[11.5px] text-text-secondary">
                  {fallbackError ??
                    aiStatus?.notice ??
                    "Set GEMINI_API_KEY in your local backend .env file. Never paste keys into chat or commit .env."}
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
                  setSelectedReqIds([]);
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
              placeholder="Paste requirements, constraints (e.g. age 18–65, password 8–32 chars), state transitions, decision rules, or API endpoints…"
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
                  Test Design Strategies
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

            {requirements.length > 0 && (
              <div className="space-y-1.5 rounded border border-border bg-bg p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="flex items-center gap-1.5 text-[11px] font-medium text-text-secondary">
                    <Link2 className="h-3.5 w-3.5" />
                    Link Project Requirements ({selectedReqIds.length} selected)
                  </p>
                  {selectedReqIds.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setSelectedReqIds([])}
                      className="text-[10.5px] text-text-muted hover:text-text"
                    >
                      Clear
                    </button>
                  )}
                </div>
                <div className="flex max-h-24 flex-wrap gap-1.5 overflow-y-auto">
                  {requirements.map((req) => {
                    const active = selectedReqIds.includes(req.id);
                    return (
                      <button
                        key={req.id}
                        type="button"
                        onClick={() => toggleRequirement(req.id)}
                        className={`rounded border px-2 py-0.5 text-[11px] transition ${
                          active
                            ? "border-chart-hover/60 bg-surface-active text-text"
                            : "border-border bg-surface text-text-muted hover:text-text"
                        }`}
                        title={req.title}
                      >
                        {req.code}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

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
              <div className="flex items-center gap-2">
                <h2 className="text-xs font-medium text-text">
                  Human Review Drafts ({selectedCount}/{drafts.length} selected)
                </h2>
                {duplicateMatches.length > 0 && (
                  <Badge tone="warn">{duplicateMatches.length} duplicate(s) flagged</Badge>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Select
                  aria-label="Duplicate handling"
                  value={duplicateStrategy}
                  onChange={(e) => setDuplicateStrategy(e.target.value as DuplicateStrategy)}
                  containerClassName="w-36"
                  options={[
                    { value: "skip", label: "Skip Duplicates" },
                    { value: "create_new", label: "Create Anyway" },
                  ]}
                />
                <Select
                  aria-label="Target suite"
                  value={suiteId}
                  onChange={(e) => setSuiteId(e.target.value)}
                  containerClassName="w-36"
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
                {drafts.map((d) => {
                  const dup = duplicateByIndex.get(d.draftIndex);
                  return (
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
                          {dup && (
                            <Badge tone="warn">
                              {dup.reason === "existing_project_case"
                                ? `Duplicate of ${dup.existing_code ?? "existing case"}`
                                : "Duplicate in batch"}
                            </Badge>
                          )}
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
                          {(d.requirement_codes ?? []).map((code) => (
                            <Badge key={code} tone="info">
                              {code}
                            </Badge>
                          ))}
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
                  );
                })}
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
                    {(job.duplicate_count ?? 0) > 0 ? ` · ${job.duplicate_count} dup` : ""}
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
            <div className="grid grid-cols-2 gap-3">
              <Select
                label="Scenario Type"
                value={editingDraft.scenario_type}
                onChange={(e) =>
                  setEditingDraft({
                    ...editingDraft,
                    scenario_type: e.target.value as AIScenarioType,
                  })
                }
                options={SCENARIO_OPTIONS.map((o) => ({ value: o.id, label: o.label }))}
              />
              <Select
                label="Test Design Strategy"
                value={editingDraft.technique}
                onChange={(e) =>
                  setEditingDraft({
                    ...editingDraft,
                    technique: e.target.value as AITechnique,
                  })
                }
                options={[
                  ...TECHNIQUE_OPTIONS.map((o) => ({ value: o.id, label: o.label })),
                  { value: "general", label: "General" },
                ]}
              />
            </div>
            <Input
              label="Analysis Note"
              value={editingDraft.analysis_note}
              onChange={(e) => setEditingDraft({ ...editingDraft, analysis_note: e.target.value })}
            />
          </div>
        )}
      </Modal>
    </div>
  );
}
