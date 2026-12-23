import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  Download,
  FileSpreadsheet,
  FileText,
  GitBranch,
  Info,
  Link2,
  LogIn,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  KpiCard,
  Modal,
  Select,
  Textarea,
  useNotification,
  type BadgeTone,
  type TableColumn,
} from "../../components/ui";
import {
  requirementsApi,
  type CoverageStatus,
  type RequirementCategory,
  type RequirementDTO,
  type RequirementMoscow,
  type RequirementPriority,
  type RequirementStatus,
  type TraceabilityMatrixDTO,
  type TraceabilityRowDTO,
  type VerificationStatus,
} from "../../lib/requirementsApi";
import {
  workspaceApi,
  type ApiProject,
  type ApiProjectMember,
  type ApiTestCase,
} from "../../lib/workspaceApi";

interface ReqFormState {
  code: string;
  title: string;
  description: string;
  category: RequirementCategory;
  acceptance_criteria: string;
  priority: RequirementPriority;
  moscow: RequirementMoscow;
  status: RequirementStatus;
  version: string;
  owner_id: string;
}

const EMPTY_FORM: ReqFormState = {
  code: "",
  title: "",
  description: "",
  category: "functional",
  acceptance_criteria: "",
  priority: "medium",
  moscow: "must_have",
  status: "approved",
  version: "1.0",
  owner_id: "",
};

const MOSCOW_LABELS: Record<RequirementMoscow, string> = {
  must_have: "Must Have",
  should_have: "Should Have",
  could_have: "Could Have",
  wont_have: "Won't Have",
};

const COVERAGE_META: Record<CoverageStatus, { label: string; tone: BadgeTone }> = {
  untested: { label: "Untested", tone: "neutral" },
  linked_not_executed: { label: "Linked / Not Run", tone: "warn" },
  partially_executed: { label: "Partial Exec", tone: "info" },
  fully_executed: { label: "Fully Executed", tone: "pass" },
};

const VERIFICATION_META: Record<VerificationStatus, { label: string; tone: BadgeTone }> = {
  untested: { label: "Untested", tone: "neutral" },
  not_executed: { label: "Not Executed", tone: "warn" },
  failing: { label: "Failing", tone: "fail" },
  blocked_by_defect: { label: "Blocked (Defect)", tone: "fail" },
  partially_verified: { label: "Partially Verified", tone: "info" },
  skipped: { label: "Skipped", tone: "warn" },
  verified: { label: "Verified", tone: "pass" },
};

function fmtPct(v: number | null): string {
  return v !== null ? `${v}%` : "N/A";
}

export function RequirementsPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();
  const [searchParams, setSearchParams] = useSearchParams();

  const [tab, setTab] = useState<"matrix" | "manage">("matrix");
  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState(searchParams.get("project_id") ?? "");
  const [members, setMembers] = useState<ApiProjectMember[]>([]);
  const [allCases, setAllCases] = useState<ApiTestCase[]>([]);

  const [matrix, setMatrix] = useState<TraceabilityMatrixDTO | null>(null);
  const [requirements, setRequirements] = useState<RequirementDTO[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [moscowFilter, setMoscowFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [coverageFilter, setCoverageFilter] = useState("all");
  const [verificationFilter, setVerificationFilter] = useState("all");

  // Modals
  const [reqModalOpen, setReqModalOpen] = useState(false);
  const [editing, setEditing] = useState<RequirementDTO | null>(null);
  const [form, setForm] = useState<ReqFormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<RequirementDTO | null>(null);

  const [linkTarget, setLinkTarget] = useState<RequirementDTO | null>(null);
  const [selectedCaseIds, setSelectedCaseIds] = useState<Set<string>>(new Set());
  const [traceRow, setTraceRow] = useState<TraceabilityRowDTO | null>(null);

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) {
        const paramId = searchParams.get("project_id");
        const matched = res.items.find((p) => p.id === paramId);
        setProjectId(matched ? matched.id : res.items[0].id);
      }
    });
  }, [accessToken, projectId, searchParams]);

  const loadData = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    const filters = {
      search: search || undefined,
      category: categoryFilter,
      moscow: moscowFilter,
      status: statusFilter,
      coverage_status: coverageFilter,
      verification_status: verificationFilter,
    };
    try {
      const [mat, reqList, memList, caseList] = await Promise.all([
        requirementsApi.getMatrix(accessToken, projectId, filters),
        requirementsApi.list(accessToken, projectId, { ...filters, page: 1, page_size: 200 }),
        workspaceApi.listMembers(accessToken, projectId).catch(() => []),
        workspaceApi.listTestCases(accessToken, projectId, { page: 1, page_size: 100 }),
      ]);
      setMatrix(mat);
      setRequirements(reqList.items);
      setMembers(memList);
      setAllCases(caseList.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load requirements traceability.");
    } finally {
      setLoading(false);
    }
  }, [
    accessToken,
    projectId,
    search,
    categoryFilter,
    moscowFilter,
    statusFilter,
    coverageFilter,
    verificationFilter,
  ]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setReqModalOpen(true);
  }

  function openEdit(req: RequirementDTO) {
    setEditing(req);
    setForm({
      code: req.code,
      title: req.title,
      description: req.description,
      category: req.category,
      acceptance_criteria: req.acceptance_criteria,
      priority: req.priority,
      moscow: req.moscow,
      status: req.status,
      version: req.version,
      owner_id: req.owner_id ?? "",
    });
    setReqModalOpen(true);
  }

  function openLinkModal(req: RequirementDTO) {
    setLinkTarget(req);
    setSelectedCaseIds(new Set(req.linked_test_cases.map((tc) => tc.id)));
  }

  async function handleSaveRequirement(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !projectId) return;
    setSaving(true);
    try {
      const payload = {
        code: form.code.trim() || null,
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category,
        acceptance_criteria: form.acceptance_criteria.trim(),
        priority: form.priority,
        moscow: form.moscow,
        status: form.status,
        version: form.version.trim() || "1.0",
        owner_id: form.owner_id || null,
      };
      if (editing) {
        const updated = await requirementsApi.update(accessToken, editing.id, payload);
        notify({ tone: "pass", title: `Updated ${updated.code}` });
      } else {
        const created = await requirementsApi.create(accessToken, projectId, payload);
        notify({ tone: "pass", title: `Created ${created.code}` });
      }
      setReqModalOpen(false);
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not save requirement",
        description: err instanceof Error ? err.message : "Check required fields.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveLinks() {
    if (!accessToken || !linkTarget) return;
    const existingIds = new Set(linkTarget.linked_test_cases.map((c) => c.id));
    const toAdd = [...selectedCaseIds].filter((id) => !existingIds.has(id));
    const toRemove = [...existingIds].filter((id) => !selectedCaseIds.has(id));
    try {
      if (toAdd.length > 0) {
        await requirementsApi.linkTestCases(accessToken, linkTarget.id, toAdd);
      }
      for (const cid of toRemove) {
        await requirementsApi.unlinkTestCase(accessToken, linkTarget.id, cid);
      }
      notify({ tone: "pass", title: `Updated links for ${linkTarget.code}` });
      setLinkTarget(null);
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Link update failed",
        description: err instanceof Error ? err.message : "Unable to update traceability links.",
      });
    }
  }

  async function handleExport(format: "csv" | "pdf") {
    if (!accessToken || !projectId || !matrix) return;
    try {
      await requirementsApi.exportMatrix(accessToken, projectId, matrix.project_key, format, {
        search: search || undefined,
        category: categoryFilter,
        moscow: moscowFilter,
        status: statusFilter,
        coverage_status: coverageFilter,
        verification_status: verificationFilter,
      });
      notify({ tone: "pass", title: `Exported ${matrix.project_key}-RTM.${format}` });
    } catch (err) {
      notify({
        tone: "fail",
        title: `RTM ${format.toUpperCase()} export failed`,
        description: err instanceof Error ? err.message : "Try again.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to view Requirements & RTM"
        description="Manage FR/NFR requirements, trace links to test cases, runs, and defects, and export CSV/PDF matrices."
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

  const s = matrix?.summary;

  const matrixColumns: TableColumn<TraceabilityRowDTO>[] = [
    {
      key: "code",
      header: "Req ID",
      className: "w-36",
      render: (r) => (
        <div>
          <span className="font-mono text-xs font-medium text-text">{r.code}</span>
          <p className="mt-0.5 text-[10.5px] text-text-muted">
            v{r.version} · {r.category === "non_functional" ? "NFR" : "FR"}
          </p>
        </div>
      ),
    },
    {
      key: "desc",
      header: "Requirement",
      render: (r) => (
        <div className="min-w-44">
          <p className="text-[13px] font-medium text-text">{r.title}</p>
          <p className="mt-0.5 line-clamp-2 text-[11.5px] text-text-muted">
            {r.description || r.acceptance_criteria || "—"}
          </p>
          <div className="mt-1 flex flex-wrap gap-1">
            <Badge tone="neutral">{MOSCOW_LABELS[r.moscow]}</Badge>
            <Badge tone={r.status === "deprecated" ? "neutral" : "info"}>{r.status}</Badge>
          </div>
        </div>
      ),
    },
    {
      key: "cases",
      header: "Linked Test Cases",
      render: (r) =>
        r.linked_test_cases.length === 0 ? (
          <span className="text-xs text-text-muted">None</span>
        ) : (
          <div className="flex flex-wrap gap-1">
            {r.linked_test_cases.map((tc) => (
              <Badge key={tc.id} tone="neutral">
                {tc.code}
              </Badge>
            ))}
          </div>
        ),
    },
    {
      key: "exec",
      header: "Latest Execution",
      className: "w-44",
      render: (r) => (
        <div className="space-y-0.5">
          <p className="text-xs text-text-secondary">{r.latest_execution_summary}</p>
          {r.linked_test_cases
            .filter((tc) => tc.latest_result)
            .slice(0, 2)
            .map((tc) => (
              <p key={tc.id} className="truncate font-mono text-[10.5px] text-text-muted">
                {tc.code}: {tc.latest_result?.status}
              </p>
            ))}
        </div>
      ),
    },
    {
      key: "defects",
      header: "Linked Defects",
      className: "w-36",
      render: (r) =>
        r.linked_defects.length === 0 ? (
          <span className="text-xs text-text-muted">None</span>
        ) : (
          <div className="flex flex-wrap gap-1">
            {r.linked_defects.map((d) => (
              <Badge key={d.id} tone={d.is_unresolved ? "fail" : "neutral"}>
                {d.code}
              </Badge>
            ))}
          </div>
        ),
    },
    {
      key: "coverage",
      header: "Coverage",
      className: "w-32",
      render: (r) => {
        const meta = COVERAGE_META[r.coverage_status];
        return <Badge tone={meta.tone}>{meta.label}</Badge>;
      },
    },
    {
      key: "verification",
      header: "Verification",
      className: "w-36",
      render: (r) => {
        const meta = VERIFICATION_META[r.verification_status];
        return <Badge tone={meta.tone}>{meta.label}</Badge>;
      },
    },
    {
      key: "trace",
      header: "",
      className: "w-24 text-right",
      render: (r) => (
        <Button variant="ghost" size="sm" onClick={() => setTraceRow(r)}>
          Trace
        </Button>
      ),
    },
  ];

  const manageColumns: TableColumn<RequirementDTO>[] = [
    {
      key: "code",
      header: "Req ID",
      className: "w-36",
      render: (r) => <span className="font-mono text-xs text-text">{r.code}</span>,
    },
    {
      key: "title",
      header: "Title & Acceptance Criteria",
      render: (r) => (
        <div>
          <p className="text-[13px] font-medium text-text">{r.title}</p>
          <p className="mt-0.5 line-clamp-1 text-[11.5px] text-text-muted">
            {r.acceptance_criteria || r.description || "—"}
          </p>
        </div>
      ),
    },
    {
      key: "meta",
      header: "Type / MoSCoW / Status",
      className: "w-56",
      render: (r) => (
        <div className="flex flex-wrap gap-1">
          <Badge tone="neutral">{r.category === "non_functional" ? "NFR" : "FR"}</Badge>
          <Badge tone="neutral">{MOSCOW_LABELS[r.moscow]}</Badge>
          <Badge tone={r.status === "deprecated" ? "neutral" : "info"}>{r.status}</Badge>
        </div>
      ),
    },
    {
      key: "owner",
      header: "Owner / Ver.",
      className: "w-36",
      render: (r) => (
        <div className="text-xs text-text-secondary">
          <p className="truncate">{r.owner_name ?? "Unassigned"}</p>
          <p className="font-mono text-[10.5px] text-text-muted">v{r.version}</p>
        </div>
      ),
    },
    {
      key: "links",
      header: "Tests",
      className: "w-20",
      render: (r) => (
        <Badge tone={r.linked_test_case_count > 0 ? "info" : "neutral"}>
          {r.linked_test_case_count}
        </Badge>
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
            aria-label={`Link test cases for ${r.code}`}
            onClick={() => openLinkModal(r)}
          >
            <Link2 className="h-3.5 w-3.5 text-text-secondary" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Edit ${r.code}`}
            onClick={() => openEdit(r)}
          >
            <Pencil className="h-3.5 w-3.5 text-text-secondary" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Delete ${r.code}`}
            disabled={isViewer}
            onClick={() => setDeleteTarget(r)}
          >
            <Trash2 className="h-3.5 w-3.5 text-text-muted hover:text-status-fail" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Requirements & Traceability Matrix</h1>
          <p className="text-xs text-text-secondary">
            End-to-end traceability: Requirement → Test Case → Execution → Result → Defect.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            disabled={!projectId}
            leftIcon={<FileSpreadsheet className="h-3.5 w-3.5" />}
            onClick={() => void handleExport("csv")}
          >
            Export CSV
          </Button>
          <Button
            variant="secondary"
            disabled={!projectId}
            leftIcon={<FileText className="h-3.5 w-3.5" />}
            onClick={() => void handleExport("pdf")}
          >
            Export PDF
          </Button>
          {!isViewer && (
            <Button
              variant="primary"
              disabled={!projectId}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={openCreate}
            >
              New Requirement
            </Button>
          )}
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-6" aria-label="RTM coverage metrics">
        <KpiCard
          value={fmtPct(s?.test_design_coverage_pct ?? null)}
          label={`Test-Design (${s?.with_linked_tests_count ?? 0}/${s?.total_requirements ?? 0})`}
          tone="warn"
        />
        <KpiCard
          value={fmtPct(s?.execution_coverage_pct ?? null)}
          label={`Execution (${s?.executed_requirements_count ?? 0}/${s?.total_requirements ?? 0})`}
          tone="warn"
        />
        <KpiCard
          value={fmtPct(s?.verification_coverage_pct ?? null)}
          label={`Verified (${s?.verified_requirements_count ?? 0}/${s?.total_requirements ?? 0})`}
          tone="pass"
        />
        <KpiCard value={s?.untested_requirements_count ?? 0} label="Untested" tone="warn" />
        <KpiCard value={s?.failing_requirements_count ?? 0} label="Failing Tests" tone="fail" />
        <KpiCard
          value={s?.unresolved_defect_requirements_count ?? 0}
          label="Open Defects"
          tone="fail"
        />
      </section>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-md border border-border bg-surface p-0.5">
          <button
            type="button"
            onClick={() => setTab("matrix")}
            className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
              tab === "matrix"
                ? "bg-surface-active text-text"
                : "text-text-secondary hover:text-text"
            }`}
          >
            Traceability Matrix
          </button>
          <button
            type="button"
            onClick={() => setTab("manage")}
            className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
              tab === "manage"
                ? "bg-surface-active text-text"
                : "text-text-secondary hover:text-text"
            }`}
          >
            Requirements Manager ({requirements.length})
          </button>
        </div>

        <span className="text-[11px] text-text-muted">
          Active denominator: {s?.total_requirements ?? 0} req(s) · excl. {s?.deprecated_count ?? 0}{" "}
          deprecated
        </span>
      </div>

      <Card className="grid grid-cols-1 gap-2.5 p-3 sm:grid-cols-2 lg:grid-cols-7">
        <Select
          label="Project"
          value={projectId}
          onChange={(e) => {
            setProjectId(e.target.value);
            setSearchParams({ project_id: e.target.value });
          }}
          options={
            projects.length > 0
              ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
              : [{ value: "", label: "No projects" }]
          }
        />
        <Input
          label="Search"
          placeholder="ID, title, TC, bug…"
          leadingIcon={<Search className="h-3.5 w-3.5" />}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select
          label="Category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          options={[
            { value: "all", label: "All Categories" },
            { value: "functional", label: "Functional (FR)" },
            { value: "non_functional", label: "Non-Functional (NFR)" },
          ]}
        />
        <Select
          label="MoSCoW"
          value={moscowFilter}
          onChange={(e) => setMoscowFilter(e.target.value)}
          options={[
            { value: "all", label: "All MoSCoW" },
            { value: "must_have", label: "Must Have" },
            { value: "should_have", label: "Should Have" },
            { value: "could_have", label: "Could Have" },
            { value: "wont_have", label: "Won't Have" },
          ]}
        />
        <Select
          label="Status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          options={[
            { value: "all", label: "All Statuses" },
            { value: "draft", label: "Draft" },
            { value: "approved", label: "Approved" },
            { value: "in_progress", label: "In Progress" },
            { value: "implemented", label: "Implemented" },
            { value: "deprecated", label: "Deprecated" },
          ]}
        />
        <Select
          label="Coverage"
          value={coverageFilter}
          onChange={(e) => setCoverageFilter(e.target.value)}
          options={[
            { value: "all", label: "All Coverage" },
            { value: "untested", label: "Untested" },
            { value: "linked_not_executed", label: "Linked / Not Run" },
            { value: "partially_executed", label: "Partial Exec" },
            { value: "fully_executed", label: "Fully Executed" },
          ]}
        />
        <Select
          label="Verification"
          value={verificationFilter}
          onChange={(e) => setVerificationFilter(e.target.value)}
          options={[
            { value: "all", label: "All Verification" },
            { value: "verified", label: "Verified" },
            { value: "partially_verified", label: "Partially Verified" },
            { value: "failing", label: "Failing" },
            { value: "blocked_by_defect", label: "Blocked by Defect" },
            { value: "not_executed", label: "Not Executed" },
            { value: "skipped", label: "Skipped" },
            { value: "untested", label: "Untested" },
          ]}
        />
      </Card>

      {tab === "matrix" ? (
        <DataTable
          columns={matrixColumns}
          rows={matrix?.rows ?? []}
          rowKey={(r) => r.requirement_id}
          loading={loading && !matrix}
          emptyTitle="No requirements found for this project"
          emptyDescription="Create FR/NFR requirements and link test cases to generate a live Traceability Matrix."
        />
      ) : (
        <DataTable
          columns={manageColumns}
          rows={requirements}
          rowKey={(r) => r.id}
          loading={loading && requirements.length === 0}
          emptyTitle="No requirements created yet"
          emptyDescription="Click 'New Requirement' to add functional or non-functional requirements."
        />
      )}

      <Card className="space-y-2 p-4">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          <Info className="h-3.5 w-3.5 text-text-muted" />
          RTM Metric Formulas & Strict Verification Policy
        </div>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
          {(matrix?.metric_definitions ?? []).map((m) => (
            <div key={m.key} className="rounded border border-border bg-bg p-2.5">
              <p className="text-[11.5px] font-medium text-text">{m.label}</p>
              <p className="mt-0.5 font-mono text-[10.5px] text-text-muted">{m.formula}</p>
            </div>
          ))}
        </div>
      </Card>

      {/* Create / Edit Requirement Modal */}
      <Modal
        open={reqModalOpen}
        onClose={() => setReqModalOpen(false)}
        title={editing ? `Edit ${editing.code}` : "New Requirement"}
        description="Define functional (FR) or non-functional (NFR) requirement metadata."
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReqModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="req-form" variant="primary" disabled={saving}>
              {saving ? "Saving…" : editing ? "Save Changes" : "Create Requirement"}
            </Button>
          </>
        }
      >
        <form id="req-form" onSubmit={(e) => void handleSaveRequirement(e)} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Input
              label="Code (optional auto)"
              placeholder="e.g. SHOP-FR-001"
              value={form.code}
              onChange={(e) => setForm((f) => ({ ...f, code: e.target.value }))}
              className="font-mono uppercase"
            />
            <Input
              label="Version"
              required
              value={form.version}
              onChange={(e) => setForm((f) => ({ ...f, version: e.target.value }))}
              className="font-mono"
            />
            <Select
              label="Category"
              value={form.category}
              onChange={(e) =>
                setForm((f) => ({ ...f, category: e.target.value as RequirementCategory }))
              }
              options={[
                { value: "functional", label: "Functional (FR)" },
                { value: "non_functional", label: "Non-Functional (NFR)" },
              ]}
            />
          </div>
          <Input
            label="Title"
            required
            placeholder="User authentication with session persistence"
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
            label="Acceptance Criteria"
            rows={2}
            placeholder="Given…, When…, Then…"
            value={form.acceptance_criteria}
            onChange={(e) => setForm((f) => ({ ...f, acceptance_criteria: e.target.value }))}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <Select
              label="Priority"
              value={form.priority}
              onChange={(e) =>
                setForm((f) => ({ ...f, priority: e.target.value as RequirementPriority }))
              }
              options={[
                { value: "critical", label: "Critical" },
                { value: "high", label: "High" },
                { value: "medium", label: "Medium" },
                { value: "low", label: "Low" },
              ]}
            />
            <Select
              label="MoSCoW"
              value={form.moscow}
              onChange={(e) =>
                setForm((f) => ({ ...f, moscow: e.target.value as RequirementMoscow }))
              }
              options={[
                { value: "must_have", label: "Must Have" },
                { value: "should_have", label: "Should Have" },
                { value: "could_have", label: "Could Have" },
                { value: "wont_have", label: "Won't Have" },
              ]}
            />
            <Select
              label="Status"
              value={form.status}
              onChange={(e) =>
                setForm((f) => ({ ...f, status: e.target.value as RequirementStatus }))
              }
              options={[
                { value: "draft", label: "Draft" },
                { value: "approved", label: "Approved" },
                { value: "in_progress", label: "In Progress" },
                { value: "implemented", label: "Implemented" },
                { value: "deprecated", label: "Deprecated" },
              ]}
            />
            <Select
              label="Owner"
              value={form.owner_id}
              onChange={(e) => setForm((f) => ({ ...f, owner_id: e.target.value }))}
              options={[
                { value: "", label: "Assign to me / none" },
                ...members.map((m) => ({
                  value: m.user_id,
                  label: m.full_name ?? m.email ?? m.user_id,
                })),
              ]}
            />
          </div>
        </form>
      </Modal>

      {/* Link Test Cases Modal */}
      <Modal
        open={Boolean(linkTarget)}
        onClose={() => setLinkTarget(null)}
        title={`Link Test Cases — ${linkTarget?.code ?? ""}`}
        description="Many-to-many links scoped strictly to this project."
        className="max-w-xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setLinkTarget(null)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void handleSaveLinks()}>
              Save Links ({selectedCaseIds.size})
            </Button>
          </>
        }
      >
        <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
          {allCases.length === 0 ? (
            <p className="py-4 text-center text-xs text-text-muted">
              No test cases in this project yet.
            </p>
          ) : (
            allCases.map((tc) => {
              const checked = selectedCaseIds.has(tc.id);
              return (
                <label
                  key={tc.id}
                  className="flex cursor-pointer items-center justify-between gap-2 rounded-md border border-border bg-bg px-3 py-2 text-xs hover:bg-surface-active/50"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedCaseIds((prev) => {
                          const next = new Set(prev);
                          if (next.has(tc.id)) next.delete(tc.id);
                          else next.add(tc.id);
                          return next;
                        })
                      }
                      className="rounded border-border bg-surface"
                    />
                    <div className="min-w-0">
                      <p className="truncate font-medium text-text">
                        <span className="mr-2 font-mono text-[11px] text-text-muted">
                          {tc.code}
                        </span>
                        {tc.title}
                      </p>
                      <p className="text-[10.5px] text-text-muted">
                        {tc.type} · {tc.category} · {tc.priority}
                      </p>
                    </div>
                  </div>
                </label>
              );
            })
          )}
        </div>
      </Modal>

      {/* End-to-End Trace Chain Modal */}
      <Modal
        open={Boolean(traceRow)}
        onClose={() => setTraceRow(null)}
        title={`Traceability Chain — ${traceRow?.code ?? ""}`}
        description={traceRow?.title}
        className="max-w-2xl"
        footer={
          <div className="flex w-full items-center justify-between">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Download className="h-3.5 w-3.5" />}
              onClick={() => void handleExport("pdf")}
            >
              Export PDF
            </Button>
            <Button variant="primary" onClick={() => setTraceRow(null)}>
              Close
            </Button>
          </div>
        }
      >
        {traceRow && (
          <div className="space-y-3 text-xs">
            <div className="rounded-md border border-border bg-bg p-3">
              <div className="flex flex-wrap items-center gap-2">
                <GitBranch className="h-3.5 w-3.5 text-text-muted" />
                <span className="font-mono font-medium text-text">{traceRow.code}</span>
                <Badge tone={COVERAGE_META[traceRow.coverage_status].tone}>
                  {COVERAGE_META[traceRow.coverage_status].label}
                </Badge>
                <Badge tone={VERIFICATION_META[traceRow.verification_status].tone}>
                  {VERIFICATION_META[traceRow.verification_status].label}
                </Badge>
              </div>
              {traceRow.acceptance_criteria && (
                <p className="mt-1.5 text-text-secondary">
                  <strong className="text-text">Acceptance Criteria:</strong>{" "}
                  {traceRow.acceptance_criteria}
                </p>
              )}
            </div>

            {traceRow.linked_test_cases.length === 0 ? (
              <p className="rounded-md border border-border p-4 text-center text-text-muted">
                No test cases linked yet — this requirement is currently Untested.
              </p>
            ) : (
              <div className="space-y-2">
                {traceRow.linked_test_cases.map((tc) => (
                  <div key={tc.id} className="rounded-md border border-border bg-surface/40 p-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone="neutral">{tc.code}</Badge>
                      <ArrowRight className="h-3 w-3 text-text-muted" />
                      {tc.latest_result ? (
                        <>
                          <span className="text-text-secondary">{tc.latest_result.run_name}</span>
                          <ArrowRight className="h-3 w-3 text-text-muted" />
                          <Badge
                            tone={
                              tc.latest_result.status === "passed"
                                ? "pass"
                                : tc.latest_result.status === "skipped"
                                  ? "warn"
                                  : "fail"
                            }
                          >
                            {tc.latest_result.status} ({tc.latest_result.duration_ms} ms)
                          </Badge>
                        </>
                      ) : (
                        <Badge tone="warn">Not Executed</Badge>
                      )}
                    </div>
                    <p className="mt-1 text-text-secondary">{tc.title}</p>
                    {tc.defects.length > 0 && (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-border pt-2">
                        <span className="text-[10.5px] text-text-muted">Defects:</span>
                        {tc.defects.map((d) => (
                          <Badge key={d.id} tone={d.is_unresolved ? "fail" : "neutral"}>
                            {d.code} · {d.status}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={`Delete ${deleteTarget?.code ?? "requirement"}?`}
        description="Removes this requirement and its traceability links. Linked test cases are preserved."
        confirmLabel="Delete Requirement"
        onConfirm={() => {
          if (!deleteTarget || !accessToken) return;
          void requirementsApi.remove(accessToken, deleteTarget.id).then(() => {
            notify({ tone: "warn", title: `Deleted ${deleteTarget.code}` });
            return loadData();
          });
        }}
      />
    </div>
  );
}
