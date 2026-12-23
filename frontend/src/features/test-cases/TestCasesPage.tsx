import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  Copy,
  Download,
  FileJson,
  LogIn,
  Pencil,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Pagination,
  Select,
  Textarea,
  useNotification,
  type SortDirection,
  type TableColumn,
} from "../../components/ui";
import { requirementsApi, type RequirementDTO } from "../../lib/requirementsApi";
import { TestCaseExchangeModal } from "./TestCaseExchangeModal";
import {
  workspaceApi,
  type ApiProject,
  type ApiTestCase,
  type ApiTestStep,
  type ApiTestSuite,
} from "../../lib/workspaceApi";

interface CaseFormState {
  title: string;
  suite_id: string;
  type: ApiTestCase["type"];
  category: ApiTestCase["category"];
  execution_type: ApiTestCase["execution_type"];
  priority: ApiTestCase["priority"];
  status: ApiTestCase["status"];
  preconditions: string;
  expected_result: string;
  tags: string;
  steps: ApiTestStep[];
}

const EMPTY_FORM: CaseFormState = {
  title: "",
  suite_id: "",
  type: "web",
  category: "functional",
  execution_type: "automated",
  priority: "medium",
  status: "active",
  preconditions: "",
  expected_result: "",
  tags: "",
  steps: [{ step_order: 1, action: "goto", selector: "", input_value: "/", expected_value: "" }],
};

export function TestCasesPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();
  const fileRef = useRef<HTMLInputElement>(null);

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [requirements, setRequirements] = useState<RequirementDTO[]>([]);
  const [linkedReqIds, setLinkedReqIds] = useState<Set<string>>(new Set());
  const [cases, setCases] = useState<ApiTestCase[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exchangeOpen, setExchangeOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [execFilter, setExecFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [sortKey, setSortKey] = useState("created_at");
  const [sortDir, setSortDir] = useState<SortDirection>("desc");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ApiTestCase | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ApiTestCase | null>(null);
  const [form, setForm] = useState<CaseFormState>(EMPTY_FORM);
  const pageSize = 10;

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  const loadData = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    try {
      const [suitesRes, casesRes, reqsRes] = await Promise.all([
        workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
        workspaceApi.listTestCases(accessToken, projectId, {
          search,
          category: categoryFilter,
          execution_type: execFilter,
          priority: priorityFilter,
          sort_by: sortKey,
          sort_dir: sortDir,
          page,
          page_size: pageSize,
        }),
        requirementsApi
          .list(accessToken, projectId, { page: 1, page_size: 200 })
          .catch(() => ({ items: [] as RequirementDTO[], total: 0, page: 1, page_size: 200 })),
      ]);
      setSuites(suitesRes.items);
      setCases(casesRes.items);
      setTotal(casesRes.total);
      setRequirements(Array.isArray(reqsRes.items) ? reqsRes.items : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test cases.");
    } finally {
      setLoading(false);
    }
  }, [
    accessToken,
    projectId,
    search,
    categoryFilter,
    execFilter,
    priorityFilter,
    sortKey,
    sortDir,
    page,
  ]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setLinkedReqIds(new Set());
    setModalOpen(true);
  }

  function openEdit(item: ApiTestCase) {
    setEditing(item);
    setLinkedReqIds(new Set((item.linked_requirements ?? []).map((r) => r.id)));
    setForm({
      title: item.title,
      suite_id: item.suite_id ?? "",
      type: item.type,
      category: item.category,
      execution_type: item.execution_type,
      priority: item.priority,
      status: item.status,
      preconditions: item.preconditions,
      expected_result: item.expected_result,
      tags: item.tags.join(", "),
      steps:
        item.steps.length > 0
          ? item.steps
          : [
              {
                step_order: 1,
                action: "assert_visible",
                selector: "",
                input_value: "",
                expected_value: "",
              },
            ],
    });
    setModalOpen(true);
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !projectId) return;
    const payload = {
      suite_id: form.suite_id || null,
      title: form.title,
      description: "",
      type: form.type,
      category: form.category,
      execution_type: form.execution_type,
      priority: form.priority,
      status: form.status,
      tags: form.tags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      preconditions: form.preconditions,
      expected_result: form.expected_result,
      steps: form.steps.map((s, idx) => ({ ...s, step_order: idx + 1 })),
    };
    try {
      if (editing) {
        await workspaceApi.updateTestCase(accessToken, editing.id, payload);
        if (requirements.length > 0) {
          await requirementsApi
            .syncForTestCase(accessToken, editing.id, [...linkedReqIds])
            .catch(() => undefined);
        }
        notify({ tone: "pass", title: `Updated ${editing.code}` });
      } else {
        const created = await workspaceApi.createTestCase(accessToken, projectId, payload);
        if (linkedReqIds.size > 0) {
          await requirementsApi
            .syncForTestCase(accessToken, created.id, [...linkedReqIds])
            .catch(() => undefined);
        }
        notify({ tone: "pass", title: `Created ${created.code}` });
      }
      setModalOpen(false);
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Save failed",
        description: err instanceof Error ? err.message : "Invalid test case fields.",
      });
    }
  }

  async function handleExportCsv() {
    if (!accessToken || !projectId) return;
    try {
      const csv = await workspaceApi.exportTestCasesCsv(accessToken, projectId);
      const blob = new Blob([csv], { type: "text/csv" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "test-cases.csv";
      a.click();
      URL.revokeObjectURL(url);
      notify({ tone: "pass", title: "Exported test-cases.csv" });
    } catch (err) {
      notify({
        tone: "fail",
        title: "Export failed",
        description: err instanceof Error ? err.message : "Unable to export CSV.",
      });
    }
  }

  async function handleImportCsv(file: File | undefined) {
    if (!file || !accessToken || !projectId) return;
    try {
      const text = await file.text();
      const res = await workspaceApi.importTestCasesCsv(accessToken, projectId, text);
      notify({
        tone: res.failed_count > 0 ? "warn" : "pass",
        title: `Imported ${res.imported_count} test case(s)`,
        description: res.failed_count > 0 ? `${res.failed_count} row(s) had errors.` : undefined,
      });
      await loadData();
    } catch (err) {
      notify({
        tone: "fail",
        title: "CSV import failed",
        description: err instanceof Error ? err.message : "Invalid CSV format.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to manage test cases"
        description="Create, duplicate, sort, filter, and CSV import/export persistent test cases."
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

  function handleSort(key: string) {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortKey(key);
      setSortDir("asc");
    }
  }

  const columns: TableColumn<ApiTestCase>[] = [
    {
      key: "select",
      header: "",
      className: "w-9",
      render: (c) => (
        <input
          type="checkbox"
          aria-label={`Select ${c.code}`}
          checked={selectedIds.has(c.id)}
          onChange={(e) => {
            setSelectedIds((prev) => {
              const next = new Set(prev);
              if (e.target.checked) next.add(c.id);
              else next.delete(c.id);
              return next;
            });
          }}
          className="h-3.5 w-3.5 accent-white"
        />
      ),
    },
    {
      key: "code",
      header: "Code",
      sortable: true,
      className: "w-32",
      render: (c) => <span className="font-mono text-xs text-text-muted">{c.code}</span>,
    },
    {
      key: "title",
      header: "Test Case",
      sortable: true,
      render: (c) => (
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-medium text-text">{c.title}</span>
            {c.source === "ai_generated" && (
              <Badge tone="info" icon={<Sparkles className="h-3 w-3" />}>
                AI
              </Badge>
            )}
          </div>
          <p className="mt-0.5 text-[11.5px] text-text-muted">
            {c.suite_name ?? "Ungrouped"} · {c.category} · {c.steps.length} step(s)
          </p>
          {c.linked_requirements && c.linked_requirements.length > 0 && (
            <div className="mt-1 flex flex-wrap gap-1">
              {c.linked_requirements.map((req) => (
                <Badge key={req.id} tone="neutral">
                  {req.code}
                </Badge>
              ))}
            </div>
          )}
        </div>
      ),
    },
    {
      key: "execution_type",
      header: "Mode",
      className: "w-28",
      render: (c) => (
        <Badge tone={c.execution_type === "automated" ? "info" : "neutral"}>
          {c.execution_type}
        </Badge>
      ),
    },
    {
      key: "priority",
      header: "Priority",
      sortable: true,
      className: "w-24",
      render: (c) => (
        <Badge
          tone={c.priority === "critical" ? "fail" : c.priority === "high" ? "warn" : "neutral"}
        >
          {c.priority}
        </Badge>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "w-28 text-right",
      render: (c) => (
        <div className="flex items-center justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Export ${c.code} JSON`}
            onClick={() => {
              if (!accessToken) return;
              void workspaceApi.exportTestCaseJson(accessToken, c.id).then((body) => {
                const blob = new Blob([body], { type: "application/json" });
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = `${c.code.toLowerCase()}.json`;
                a.click();
                URL.revokeObjectURL(url);
                notify({ tone: "pass", title: `Exported ${c.code}.json` });
              });
            }}
          >
            <FileJson className="h-3.5 w-3.5 text-text-secondary" />
          </Button>
          {!isViewer && (
            <>
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Edit ${c.code}`}
                onClick={() => openEdit(c)}
              >
                <Pencil className="h-3.5 w-3.5 text-text-secondary" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Duplicate ${c.code}`}
                onClick={() => {
                  if (!accessToken) return;
                  void workspaceApi.duplicateTestCase(accessToken, c.id).then((copy) => {
                    notify({ tone: "pass", title: `Duplicated as ${copy.code}` });
                    return loadData();
                  });
                }}
              >
                <Copy className="h-3.5 w-3.5 text-text-secondary" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Delete ${c.code}`}
                onClick={() => setDeleteTarget(c)}
              >
                <Trash2 className="h-3.5 w-3.5 text-text-muted hover:text-status-fail" />
              </Button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Test Cases</h1>
          <p className="text-xs text-text-secondary">
            Manage functional, regression, smoke, and integration test cases with CSV import/export.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(e) => {
              void handleImportCsv(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          {!isViewer && (
            <Button
              variant="secondary"
              disabled={!projectId}
              leftIcon={<Download className="h-3.5 w-3.5" />}
              onClick={() => fileRef.current?.click()}
            >
              Import CSV
            </Button>
          )}
          <Button
            variant="secondary"
            disabled={!projectId}
            leftIcon={<FileJson className="h-3.5 w-3.5" />}
            onClick={() => setExchangeOpen(true)}
          >
            {selectedIds.size > 0 ? `JSON (${selectedIds.size})` : "JSON I/O"}
          </Button>
          <Button
            variant="secondary"
            disabled={!projectId}
            leftIcon={<Upload className="h-3.5 w-3.5" />}
            onClick={() => void handleExportCsv()}
          >
            Export CSV
          </Button>
          {!isViewer && (
            <Button
              variant="primary"
              disabled={!projectId}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={openCreate}
            >
              New Case
            </Button>
          )}
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
        <Select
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
          placeholder="Search code or title…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
        />
        <Select
          value={categoryFilter}
          onChange={(e) => {
            setCategoryFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Categories" },
            { value: "functional", label: "Functional" },
            { value: "regression", label: "Regression" },
            { value: "smoke", label: "Smoke" },
            { value: "integration", label: "Integration" },
          ]}
        />
        <Select
          value={execFilter}
          onChange={(e) => {
            setExecFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "Manual & Auto" },
            { value: "automated", label: "Automated" },
            { value: "manual", label: "Manual" },
          ]}
        />
        <Select
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All Priorities" },
            { value: "critical", label: "Critical" },
            { value: "high", label: "High" },
            { value: "medium", label: "Medium" },
            { value: "low", label: "Low" },
          ]}
        />
      </div>

      <DataTable
        columns={columns}
        rows={cases}
        rowKey={(c) => c.id}
        sortKey={sortKey}
        sortDirection={sortDir}
        onSort={handleSort}
        loading={loading}
      />
      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.code}` : "New Test Case"}
        className="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="case-form" variant="primary">
              {editing ? "Save Changes" : "Create Case"}
            </Button>
          </>
        }
      >
        <form id="case-form" onSubmit={(e) => void handleSave(e)} className="space-y-3">
          <Input
            label="Title"
            required
            value={form.title}
            onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Select
              label="Suite"
              value={form.suite_id}
              onChange={(e) => setForm((f) => ({ ...f, suite_id: e.target.value }))}
              options={[
                { value: "", label: "Ungrouped" },
                ...suites.map((s) => ({ value: s.id, label: s.name })),
              ]}
            />
            <Select
              label="Category"
              value={form.category}
              onChange={(e) =>
                setForm((f) => ({ ...f, category: e.target.value as ApiTestCase["category"] }))
              }
              options={[
                { value: "functional", label: "Functional" },
                { value: "regression", label: "Regression" },
                { value: "smoke", label: "Smoke" },
                { value: "integration", label: "Integration" },
              ]}
            />
            <Select
              label="Execution Mode"
              value={form.execution_type}
              onChange={(e) =>
                setForm((f) => ({
                  ...f,
                  execution_type: e.target.value as ApiTestCase["execution_type"],
                }))
              }
              options={[
                { value: "automated", label: "Automated" },
                { value: "manual", label: "Manual" },
              ]}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Select
              label="Type"
              value={form.type}
              onChange={(e) =>
                setForm((f) => ({ ...f, type: e.target.value as ApiTestCase["type"] }))
              }
              options={[
                { value: "web", label: "Web" },
                { value: "api", label: "API" },
                { value: "manual", label: "Manual" },
              ]}
            />
            <Select
              label="Priority"
              value={form.priority}
              onChange={(e) =>
                setForm((f) => ({ ...f, priority: e.target.value as ApiTestCase["priority"] }))
              }
              options={[
                { value: "critical", label: "Critical" },
                { value: "high", label: "High" },
                { value: "medium", label: "Medium" },
                { value: "low", label: "Low" },
              ]}
            />
            <Input
              label="Tags (comma-separated)"
              value={form.tags}
              onChange={(e) => setForm((f) => ({ ...f, tags: e.target.value }))}
            />
          </div>
          <Textarea
            label="Preconditions"
            rows={2}
            value={form.preconditions}
            onChange={(e) => setForm((f) => ({ ...f, preconditions: e.target.value }))}
          />
          <Textarea
            label="Expected Result"
            rows={2}
            value={form.expected_result}
            onChange={(e) => setForm((f) => ({ ...f, expected_result: e.target.value }))}
          />
          {requirements.length > 0 && (
            <div className="space-y-2 rounded-md border border-border bg-surface/40 p-3">
              <span className="text-xs font-medium text-text">
                Linked Requirements ({linkedReqIds.size})
              </span>
              <div className="flex max-h-28 flex-wrap gap-1.5 overflow-y-auto">
                {requirements.map((req) => {
                  const checked = linkedReqIds.has(req.id);
                  return (
                    <label
                      key={req.id}
                      className={`inline-flex cursor-pointer items-center gap-1.5 rounded border px-2 py-1 text-[11px] transition-colors ${
                        checked
                          ? "border-accent/60 bg-accent/10 text-text"
                          : "border-border bg-bg text-text-secondary hover:text-text"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setLinkedReqIds((prev) => {
                            const next = new Set(prev);
                            if (next.has(req.id)) next.delete(req.id);
                            else next.add(req.id);
                            return next;
                          })
                        }
                        className="rounded border-border bg-surface"
                      />
                      <span className="font-mono">{req.code}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          )}
          <div className="space-y-2 rounded-md border border-border bg-surface/40 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-text">
                Test Steps ({form.steps.length})
              </span>
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  setForm((f) => ({
                    ...f,
                    steps: [
                      ...f.steps,
                      {
                        step_order: f.steps.length + 1,
                        action: "assert_visible",
                        selector: "",
                        input_value: "",
                        expected_value: "",
                      },
                    ],
                  }))
                }
              >
                + Step
              </Button>
            </div>
            {form.steps.map((step, idx) => (
              <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-4">
                <Input
                  placeholder="action"
                  value={step.action}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      steps: f.steps.map((s, i) =>
                        i === idx ? { ...s, action: e.target.value } : s,
                      ),
                    }))
                  }
                />
                <Input
                  placeholder="selector"
                  value={step.selector}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      steps: f.steps.map((s, i) =>
                        i === idx ? { ...s, selector: e.target.value } : s,
                      ),
                    }))
                  }
                />
                <Input
                  placeholder="input data"
                  value={step.input_value}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      steps: f.steps.map((s, i) =>
                        i === idx ? { ...s, input_value: e.target.value } : s,
                      ),
                    }))
                  }
                />
                <Input
                  placeholder="expected"
                  value={step.expected_value}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      steps: f.steps.map((s, i) =>
                        i === idx ? { ...s, expected_value: e.target.value } : s,
                      ),
                    }))
                  }
                />
              </div>
            ))}
          </div>
        </form>
      </Modal>

      <TestCaseExchangeModal
        open={exchangeOpen}
        onClose={() => setExchangeOpen(false)}
        accessToken={accessToken}
        projectId={projectId}
        selectedCaseIds={[...selectedIds]}
        isViewer={isViewer}
        onImported={async () => {
          setSelectedIds(new Set());
          await loadData();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={`Delete ${deleteTarget?.code ?? "test case"}?`}
        description="Removes the test case and its steps permanently from the database."
        confirmLabel="Delete Case"
        onConfirm={() => {
          if (!deleteTarget || !accessToken) return;
          void workspaceApi.deleteTestCase(accessToken, deleteTarget.id).then(() => {
            notify({ tone: "warn", title: `Deleted ${deleteTarget.code}` });
            return loadData();
          });
        }}
      />
    </div>
  );
}
