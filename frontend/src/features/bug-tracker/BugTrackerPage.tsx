import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  Bug,
  Columns3,
  History,
  ImagePlus,
  LayoutList,
  LogIn,
  MessageSquare,
  Paperclip,
  Plus,
  Search,
  Trash2,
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
  type TableColumn,
} from "../../components/ui";
import {
  DEFECT_STATUS_LABEL,
  KANBAN_STATUS_ORDER,
  defectApi,
  type DefectDTO,
  type DefectDetailDTO,
  type DefectPriority,
  type DefectSeverity,
  type DefectStatus,
} from "../../lib/defectApi";
import { executionApi, type ApiTestRun } from "../../lib/executionApi";
import {
  workspaceApi,
  type ApiProject,
  type ApiProjectMember,
  type ApiTestCase,
} from "../../lib/workspaceApi";

function statusTone(status: DefectStatus): "pass" | "warn" | "fail" | "info" | "neutral" {
  if (status === "closed") return "pass";
  if (status === "retest" || status === "resolved") return "info";
  if (status === "in_progress") return "warn";
  if (status === "reopened" || status === "open") return "fail";
  return "neutral";
}

function severityTone(severity: DefectSeverity): "fail" | "warn" | "neutral" {
  if (severity === "critical") return "fail";
  if (severity === "high") return "warn";
  return "neutral";
}

export function BugTrackerPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [members, setMembers] = useState<ApiProjectMember[]>([]);
  const [cases, setCases] = useState<ApiTestCase[]>([]);
  const [runs, setRuns] = useState<ApiTestRun[]>([]);

  const [defects, setDefects] = useState<DefectDTO[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [viewMode, setViewMode] = useState<"table" | "kanban">("table");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [assigneeFilter, setAssigneeFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const [createOpen, setCreateOpen] = useState(false);
  const [activeDefect, setActiveDefect] = useState<DefectDetailDTO | null>(null);
  const [commentBody, setCommentBody] = useState("");
  const [transitionNote, setTransitionNote] = useState("");
  const [uploading, setUploading] = useState(false);
  const [imagePreview, setImagePreview] = useState<{ title: string; url: string } | null>(null);

  const [form, setForm] = useState({
    title: "",
    description: "",
    steps_to_reproduce: "",
    expected_behavior: "",
    actual_behavior: "",
    severity: "high" as DefectSeverity,
    priority: "p2" as DefectPriority,
    assigned_to: "",
    test_case_id: "",
    test_run_id: "",
  });

  const pageSize = viewMode === "kanban" ? 100 : 10;

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  useEffect(() => {
    if (!accessToken || !projectId) return;
    void Promise.all([
      workspaceApi.listMembers(accessToken, projectId),
      workspaceApi.listTestCases(accessToken, projectId, { page: 1, page_size: 100 }),
      executionApi.listRuns(accessToken, projectId, 1, 50),
    ])
      .then(([m, c, r]) => {
        setMembers(m);
        setCases(c.items);
        setRuns(r.items);
      })
      .catch(() => undefined);
  }, [accessToken, projectId]);

  const loadDefects = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await defectApi.listDefects(accessToken, projectId, {
        status: statusFilter,
        severity: severityFilter,
        priority: priorityFilter,
        assigned_to: assigneeFilter,
        search: query,
        page: viewMode === "kanban" ? 1 : page,
        page_size: pageSize,
      });
      setDefects(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load defects.");
    } finally {
      setLoading(false);
    }
  }, [
    accessToken,
    projectId,
    statusFilter,
    severityFilter,
    priorityFilter,
    assigneeFilter,
    query,
    viewMode,
    page,
    pageSize,
  ]);

  useEffect(() => {
    void loadDefects();
  }, [loadDefects]);

  async function openDetail(defectId: string) {
    if (!accessToken) return;
    try {
      setActiveDefect(await defectApi.getDefect(accessToken, defectId));
      setTransitionNote("");
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not load defect",
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !projectId || !form.title.trim()) return;
    try {
      const created = await defectApi.createDefect(accessToken, projectId, {
        title: form.title.trim(),
        description: form.description.trim(),
        steps_to_reproduce: form.steps_to_reproduce.trim(),
        expected_behavior: form.expected_behavior.trim(),
        actual_behavior: form.actual_behavior.trim(),
        severity: form.severity,
        priority: form.priority,
        assigned_to: form.assigned_to || null,
        test_case_id: form.test_case_id || null,
        test_run_id: form.test_run_id || null,
      });
      notify({ tone: "pass", title: `Created ${created.code}`, description: created.title });
      setCreateOpen(false);
      setForm({
        title: "",
        description: "",
        steps_to_reproduce: "",
        expected_behavior: "",
        actual_behavior: "",
        severity: "high",
        priority: "p2",
        assigned_to: "",
        test_case_id: "",
        test_run_id: "",
      });
      await loadDefects();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Failed to create defect",
        description: err instanceof Error ? err.message : "Check fields.",
      });
    }
  }

  async function handleTransition(defectId: string, code: string, next: DefectStatus) {
    if (!accessToken) return;
    try {
      const updated = await defectApi.transitionDefect(accessToken, defectId, next, transitionNote);
      setActiveDefect((prev) => (prev && prev.id === defectId ? updated : prev));
      setTransitionNote("");
      notify({ tone: "pass", title: `${code} → ${DEFECT_STATUS_LABEL[next]}` });
      await loadDefects();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Invalid transition",
        description: err instanceof Error ? err.message : "Transition rejected.",
      });
    }
  }

  async function handleUpload(file: File) {
    if (!accessToken || !activeDefect) return;
    setUploading(true);
    try {
      await defectApi.uploadAttachment(accessToken, activeDefect.id, file);
      setActiveDefect(await defectApi.getDefect(accessToken, activeDefect.id));
      notify({ tone: "pass", title: "Screenshot attached", description: file.name });
      await loadDefects();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Upload failed",
        description: err instanceof Error ? err.message : "Use PNG, JPEG, or WebP up to 5 MiB.",
      });
    } finally {
      setUploading(false);
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to track defects"
        description="Manage bugs across the New → Open → In Progress → Resolved → Retest → Closed lifecycle."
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

  const columns: TableColumn<DefectDTO>[] = [
    {
      key: "title",
      header: "Defect",
      render: (d) => (
        <button type="button" onClick={() => void openDetail(d.id)} className="text-left">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[11px] text-text-muted">{d.code}</span>
            <span className="text-[13px] font-medium text-text">{d.title}</span>
          </div>
          <p className="mt-0.5 text-[11.5px] text-text-muted">
            {d.reporter_name ? `By ${d.reporter_name}` : ""}
            {d.test_case_code ? ` · Case ${d.test_case_code}` : ""}
            {d.test_run_name ? ` · Run ${d.test_run_name}` : ""}
          </p>
        </button>
      ),
    },
    {
      key: "severity",
      header: "Severity / Priority",
      className: "w-36",
      render: (d) => (
        <div className="flex items-center gap-1.5">
          <Badge tone={severityTone(d.severity)}>{d.severity}</Badge>
          <span className="font-mono text-[11px] uppercase text-text-muted">{d.priority}</span>
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "w-28",
      render: (d) => <Badge tone={statusTone(d.status)}>{DEFECT_STATUS_LABEL[d.status]}</Badge>,
    },
    {
      key: "assignee",
      header: "Assignee",
      className: "w-32",
      render: (d) => (
        <span className="text-xs text-text-secondary">{d.assignee_name ?? "Unassigned"}</span>
      ),
    },
    {
      key: "meta",
      header: "Activity",
      className: "w-24",
      render: (d) => (
        <div className="flex items-center gap-2 font-mono text-[11px] text-text-muted">
          <span className="flex items-center gap-0.5">
            <MessageSquare className="h-3 w-3" /> {d.comment_count}
          </span>
          <span className="flex items-center gap-0.5">
            <Paperclip className="h-3 w-3" /> {d.attachment_count}
          </span>
        </div>
      ),
    },
  ];

  const openCount = defects.filter((d) =>
    ["new", "open", "in_progress", "reopened"].includes(d.status),
  ).length;
  const retestCount = defects.filter(
    (d) => d.status === "resolved" || d.status === "retest",
  ).length;
  const closedCount = defects.filter((d) => d.status === "closed").length;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Bug Tracker</h1>
          <p className="text-xs text-text-secondary">
            Lifecycle: New → Open → In Progress → Resolved → Retest → Closed (Reopen on failed
            retest).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-md border border-border bg-surface p-0.5">
            <button
              type="button"
              onClick={() => setViewMode("table")}
              className={`flex items-center gap-1 rounded px-2.5 py-1 text-xs transition ${
                viewMode === "table"
                  ? "bg-surface-active text-text"
                  : "text-text-muted hover:text-text"
              }`}
            >
              <LayoutList className="h-3.5 w-3.5" /> Table
            </button>
            <button
              type="button"
              onClick={() => setViewMode("kanban")}
              className={`flex items-center gap-1 rounded px-2.5 py-1 text-xs transition ${
                viewMode === "kanban"
                  ? "bg-surface-active text-text"
                  : "text-text-muted hover:text-text"
              }`}
            >
              <Columns3 className="h-3.5 w-3.5" /> Kanban
            </button>
          </div>
          {!isViewer && (
            <Button
              variant="primary"
              disabled={!projectId}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={() => setCreateOpen(true)}
            >
              Report Bug
            </Button>
          )}
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadDefects()} />}

      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <KpiCard value={closedCount} label="Closed" tone="pass" />
        <KpiCard value={retestCount} label="Resolved / Retest" tone="warn" />
        <KpiCard value={openCount} label="New / Open / In Progress / Reopened" tone="fail" />
      </section>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
        <Select
          aria-label="Project"
          value={projectId}
          onChange={(e) => {
            setProjectId(e.target.value);
            setPage(1);
          }}
          options={
            projects.length > 0
              ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
              : [{ value: "", label: "No projects yet" }]
          }
        />
        <Input
          placeholder="Search bug code or title…"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(1);
          }}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
        />
        <Select
          aria-label="Filter severity"
          value={severityFilter}
          onChange={(e) => {
            setSeverityFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Severities" },
            { value: "critical", label: "Critical" },
            { value: "high", label: "High" },
            { value: "medium", label: "Medium" },
            { value: "low", label: "Low" },
          ]}
        />
        <Select
          aria-label="Filter priority"
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Priorities" },
            { value: "p1", label: "P1 — Urgent" },
            { value: "p2", label: "P2 — High" },
            { value: "p3", label: "P3 — Medium" },
            { value: "p4", label: "P4 — Low" },
          ]}
        />
        <Select
          aria-label="Filter assignee"
          value={assigneeFilter}
          onChange={(e) => {
            setAssigneeFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Assignees" },
            { value: "unassigned", label: "Unassigned" },
            ...members.map((m) => ({
              value: m.user_id,
              label: m.full_name || m.email || m.user_id,
            })),
          ]}
        />
        <Select
          aria-label="Filter status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Statuses" },
            ...KANBAN_STATUS_ORDER.map((s) => ({ value: s, label: DEFECT_STATUS_LABEL[s] })),
          ]}
        />
      </div>

      {viewMode === "table" ? (
        <>
          <DataTable
            columns={columns}
            rows={defects}
            rowKey={(d) => d.id}
            loading={loading && defects.length === 0}
            emptyTitle="No defects match filters"
            emptyDescription="Report a bug manually or generate one from a failed run in Test Execution."
          />
          <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />
        </>
      ) : (
        <div className="overflow-x-auto pb-2">
          <div className="grid min-w-[1120px] grid-cols-7 gap-2.5">
            {KANBAN_STATUS_ORDER.map((colStatus) => {
              const colItems = defects.filter((d) => d.status === colStatus);
              return (
                <Card key={colStatus} className="flex flex-col overflow-hidden">
                  <div className="flex items-center justify-between border-b border-border bg-surface px-2.5 py-2">
                    <span className="text-[11px] font-medium text-text">
                      {DEFECT_STATUS_LABEL[colStatus]}
                    </span>
                    <Badge tone={statusTone(colStatus)}>{colItems.length}</Badge>
                  </div>
                  <div className="min-h-[220px] space-y-2 p-2">
                    {colItems.length === 0 ? (
                      <p className="py-6 text-center text-[11px] text-text-muted">Empty</p>
                    ) : (
                      colItems.map((d) => (
                        <div
                          key={d.id}
                          className="space-y-1.5 rounded-md border border-border bg-bg p-2.5"
                        >
                          <button
                            type="button"
                            onClick={() => void openDetail(d.id)}
                            className="w-full text-left"
                          >
                            <div className="flex items-center justify-between gap-1">
                              <span className="font-mono text-[10px] text-text-muted">
                                {d.code}
                              </span>
                              <Badge tone={severityTone(d.severity)}>{d.severity}</Badge>
                            </div>
                            <p className="mt-1 line-clamp-2 text-[11.5px] font-medium text-text">
                              {d.title}
                            </p>
                          </button>
                          <p className="truncate text-[10px] text-text-muted">
                            {d.assignee_name ?? "Unassigned"} · {d.priority.toUpperCase()}
                          </p>
                          {!isViewer && (
                            <div className="flex flex-wrap gap-1 pt-0.5">
                              {d.allowed_transitions.map((next) => (
                                <button
                                  key={next}
                                  type="button"
                                  onClick={() => void handleTransition(d.id, d.code, next)}
                                  className="rounded border border-border bg-surface px-1.5 py-0.5 text-[10px] text-text-secondary transition hover:border-border-strong hover:text-text"
                                >
                                  → {DEFECT_STATUS_LABEL[next]}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </Card>
              );
            })}
          </div>
        </div>
      )}

      {/* Create Defect Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Report New Defect"
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="bug-form" variant="primary">
              Create Bug
            </Button>
          </>
        }
      >
        <form id="bug-form" onSubmit={handleCreate} className="space-y-3">
          <Input
            label="Bug Title"
            required
            placeholder="Describe the observed defect"
            value={form.title}
            onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
          />
          <Textarea
            label="Description"
            rows={2}
            value={form.description}
            onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
          />
          <Textarea
            label="Steps to Reproduce"
            rows={3}
            placeholder="1. Open /playground&#10;2. Leave checkbox unchecked..."
            value={form.steps_to_reproduce}
            onChange={(e) => setForm((f) => ({ ...f, steps_to_reproduce: e.target.value }))}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Textarea
              label="Expected Behaviour"
              rows={2}
              value={form.expected_behavior}
              onChange={(e) => setForm((f) => ({ ...f, expected_behavior: e.target.value }))}
            />
            <Textarea
              label="Actual Behaviour"
              rows={2}
              value={form.actual_behavior}
              onChange={(e) => setForm((f) => ({ ...f, actual_behavior: e.target.value }))}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Select
              label="Severity"
              value={form.severity}
              onChange={(e) =>
                setForm((f) => ({ ...f, severity: e.target.value as DefectSeverity }))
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
              value={form.priority}
              onChange={(e) =>
                setForm((f) => ({ ...f, priority: e.target.value as DefectPriority }))
              }
              options={[
                { value: "p1", label: "P1 — Urgent" },
                { value: "p2", label: "P2 — High" },
                { value: "p3", label: "P3 — Medium" },
                { value: "p4", label: "P4 — Low" },
              ]}
            />
            <Select
              label="Assigned Developer"
              value={form.assigned_to}
              onChange={(e) => setForm((f) => ({ ...f, assigned_to: e.target.value }))}
              options={[
                { value: "", label: "Unassigned" },
                ...members.map((m) => ({
                  value: m.user_id,
                  label: m.full_name || m.email || m.user_id,
                })),
              ]}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select
              label="Related Test Case (optional)"
              value={form.test_case_id}
              onChange={(e) => setForm((f) => ({ ...f, test_case_id: e.target.value }))}
              options={[
                { value: "", label: "None" },
                ...cases.map((c) => ({ value: c.id, label: `${c.code} — ${c.title}` })),
              ]}
            />
            <Select
              label="Related Test Run (optional)"
              value={form.test_run_id}
              onChange={(e) => setForm((f) => ({ ...f, test_run_id: e.target.value }))}
              options={[
                { value: "", label: "None" },
                ...runs.map((r) => ({ value: r.id, label: r.name })),
              ]}
            />
          </div>
        </form>
      </Modal>

      {/* Defect Detail Modal */}
      <Modal
        open={Boolean(activeDefect)}
        onClose={() => setActiveDefect(null)}
        title={activeDefect ? `${activeDefect.code}: ${activeDefect.title}` : ""}
        description={
          activeDefect
            ? `${activeDefect.project_name ?? ""} · Reported by ${activeDefect.reporter_name ?? "—"}`
            : undefined
        }
        className="max-w-3xl"
      >
        {activeDefect && (
          <div className="max-h-[72vh] space-y-4 overflow-y-auto pr-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={statusTone(activeDefect.status)}>
                  {DEFECT_STATUS_LABEL[activeDefect.status]}
                </Badge>
                <Badge tone={severityTone(activeDefect.severity)}>{activeDefect.severity}</Badge>
                <Badge tone="neutral">{activeDefect.priority.toUpperCase()}</Badge>
                {activeDefect.test_case_code && (
                  <Badge tone="info">Case: {activeDefect.test_case_code}</Badge>
                )}
                {activeDefect.test_run_name && (
                  <Badge tone="info">Run: {activeDefect.test_run_name}</Badge>
                )}
              </div>
              <Button
                variant="danger"
                size="sm"
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                onClick={() => {
                  if (!accessToken) return;
                  void defectApi.deleteDefect(accessToken, activeDefect.id).then(() => {
                    notify({ tone: "warn", title: `Deleted ${activeDefect.code}` });
                    setActiveDefect(null);
                    return loadDefects();
                  });
                }}
              >
                Delete
              </Button>
            </div>

            {activeDefect.description && (
              <p className="text-xs leading-relaxed text-text-secondary">
                {activeDefect.description}
              </p>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-border bg-bg p-3">
                <p className="text-[11px] font-medium text-text-muted">Expected Behaviour</p>
                <p className="mt-1 whitespace-pre-wrap text-xs text-text-secondary">
                  {activeDefect.expected_behavior || "—"}
                </p>
              </div>
              <div className="rounded-md border border-border bg-bg p-3">
                <p className="text-[11px] font-medium text-text-muted">Actual Behaviour</p>
                <p className="mt-1 whitespace-pre-wrap text-xs text-status-fail">
                  {activeDefect.actual_behavior || "—"}
                </p>
              </div>
            </div>

            {activeDefect.steps_to_reproduce && (
              <div className="rounded-md border border-border bg-bg p-3">
                <p className="text-[11px] font-medium text-text-muted">Steps to Reproduce</p>
                <pre className="mt-1 whitespace-pre-wrap font-mono text-[11px] text-text-secondary">
                  {activeDefect.steps_to_reproduce}
                </pre>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 rounded-md border border-border bg-surface/50 p-3">
              <span className="text-xs text-text-secondary">Assigned Developer:</span>
              <Select
                aria-label="Reassign developer"
                value={activeDefect.assigned_to ?? ""}
                onChange={(e) => {
                  if (!accessToken) return;
                  void defectApi
                    .updateDefect(accessToken, activeDefect.id, {
                      assigned_to: e.target.value || null,
                    })
                    .then((updated) => {
                      setActiveDefect(updated);
                      notify({ tone: "pass", title: "Assignee updated" });
                      return loadDefects();
                    });
                }}
                containerClassName="w-48"
                options={[
                  { value: "", label: "Unassigned" },
                  ...members.map((m) => ({
                    value: m.user_id,
                    label: m.full_name || m.email || m.user_id,
                  })),
                ]}
              />
            </div>

            {!isViewer && (
              <div className="space-y-2 rounded-md border border-border bg-surface/50 p-3">
                <div className="flex items-center gap-2">
                  <Bug className="h-3.5 w-3.5 text-text-muted" />
                  <span className="text-xs font-medium text-text">Lifecycle Transitions</span>
                </div>
                <Input
                  placeholder="Optional transition note (e.g. retest failed on Chrome 131)"
                  value={transitionNote}
                  onChange={(e) => setTransitionNote(e.target.value)}
                />
                <div className="flex flex-wrap gap-2">
                  {activeDefect.allowed_transitions.map((next) => (
                    <Button
                      key={next}
                      size="sm"
                      variant={next === "reopened" ? "danger" : "secondary"}
                      onClick={() =>
                        void handleTransition(activeDefect.id, activeDefect.code, next)
                      }
                    >
                      → {DEFECT_STATUS_LABEL[next]}
                    </Button>
                  ))}
                </div>
              </div>
            )}

            {/* Attachments */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-xs font-medium text-text">
                  Screenshot Attachments ({activeDefect.attachments.length})
                </p>
                {!isViewer && (
                  <label className="cursor-pointer">
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="hidden"
                      disabled={uploading}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) void handleUpload(file);
                        e.target.value = "";
                      }}
                    />
                    <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 text-[11px] font-medium text-text hover:bg-surface-hover">
                      <ImagePlus className="h-3.5 w-3.5" />
                      {uploading ? "Uploading..." : "Attach Screenshot"}
                    </span>
                  </label>
                )}
              </div>
              {activeDefect.attachments.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {activeDefect.attachments.map((att) => (
                    <div
                      key={att.id}
                      className="flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1.5 text-[11px]"
                    >
                      <button
                        type="button"
                        className="text-text hover:underline"
                        onClick={() => {
                          if (!accessToken) return;
                          void defectApi
                            .fetchAttachmentBlobUrl(accessToken, att.id)
                            .then((url) => setImagePreview({ title: att.original_filename, url }));
                        }}
                      >
                        {att.original_filename}
                      </button>
                      {!isViewer && (
                        <button
                          type="button"
                          aria-label={`Delete ${att.original_filename}`}
                          className="text-text-muted hover:text-status-fail"
                          onClick={() => {
                            if (!accessToken) return;
                            void defectApi.deleteAttachment(accessToken, att.id).then(async () => {
                              setActiveDefect(
                                await defectApi.getDefect(accessToken, activeDefect.id),
                              );
                              await loadDefects();
                            });
                          }}
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Comments */}
            <div className="space-y-2">
              <p className="text-xs font-medium text-text">
                Comments ({activeDefect.comments.length})
              </p>
              {activeDefect.comments.map((c) => (
                <div
                  key={c.id}
                  className="rounded-md border border-border bg-surface p-2.5 text-xs"
                >
                  <div className="flex justify-between text-[11px] text-text-muted">
                    <span className="font-medium text-text-secondary">
                      {c.author_name ?? "User"}
                    </span>
                    <span>{new Date(c.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 text-text-secondary">{c.body}</p>
                </div>
              ))}
              {!isViewer && (
                <div className="flex gap-2">
                  <Input
                    placeholder="Add comment…"
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    containerClassName="flex-1"
                  />
                  <Button
                    variant="secondary"
                    onClick={() => {
                      if (!accessToken || !commentBody.trim()) return;
                      void defectApi
                        .addComment(accessToken, activeDefect.id, commentBody)
                        .then(async () => {
                          setCommentBody("");
                          setActiveDefect(await defectApi.getDefect(accessToken, activeDefect.id));
                          await loadDefects();
                        });
                    }}
                  >
                    Post
                  </Button>
                </div>
              )}
            </div>

            {/* Activity History */}
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-medium text-text">
                <History className="h-3.5 w-3.5 text-text-muted" />
                Activity History ({activeDefect.activity.length})
              </div>
              <div className="space-y-1.5 rounded-md border border-border bg-bg p-2.5">
                {activeDefect.activity.length === 0 ? (
                  <p className="text-[11px] text-text-muted">No activity recorded yet.</p>
                ) : (
                  activeDefect.activity.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                    >
                      <span className="text-text-secondary">
                        <strong className="text-text">{ev.actor_name ?? "System"}</strong> ·{" "}
                        <span className="font-mono">{ev.action}</span>
                        {ev.metadata_json.from && ev.metadata_json.to
                          ? ` (${String(ev.metadata_json.from)} → ${String(ev.metadata_json.to)})`
                          : ""}
                      </span>
                      <span className="text-text-muted">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(imagePreview)}
        onClose={() => {
          if (imagePreview) URL.revokeObjectURL(imagePreview.url);
          setImagePreview(null);
        }}
        title={imagePreview?.title ?? "Screenshot"}
        className="max-w-4xl"
      >
        {imagePreview && (
          <img
            src={imagePreview.url}
            alt={imagePreview.title}
            className="max-h-[70vh] w-full rounded-md border border-border object-contain"
          />
        )}
      </Modal>
    </div>
  );
}
