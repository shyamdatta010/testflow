import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { FileJson, History, Layers, LogIn, Plus, Search, Trash2 } from "lucide-react";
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
  type TableColumn,
} from "../../components/ui";
import {
  workspaceApi,
  type ApiProject,
  type ApiSuiteRun,
  type ApiTestSuite,
} from "../../lib/workspaceApi";

export function TestSuitesPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ name: "", description: "" });
  const [deleteTarget, setDeleteTarget] = useState<ApiTestSuite | null>(null);
  const [historySuite, setHistorySuite] = useState<ApiTestSuite | null>(null);
  const [runs, setRuns] = useState<ApiSuiteRun[]>([]);
  const pageSize = 10;

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi
      .listProjects(accessToken, 1, 50)
      .then((res) => {
        setProjects(res.items);
        if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."));
  }, [accessToken, projectId]);

  const loadSuites = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await workspaceApi.listSuites(accessToken, projectId, search, page, pageSize);
      setSuites(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test suites.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, projectId, search, page]);

  useEffect(() => {
    void loadSuites();
  }, [loadSuites]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !projectId) return;
    try {
      await workspaceApi.createSuite(accessToken, projectId, form);
      setModalOpen(false);
      setForm({ name: "", description: "" });
      notify({ tone: "pass", title: "Test suite created" });
      await loadSuites();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Create suite failed",
        description: err instanceof Error ? err.message : "Check suite name.",
      });
    }
  }

  async function openHistory(suite: ApiTestSuite) {
    if (!accessToken) return;
    setHistorySuite(suite);
    try {
      setRuns(await workspaceApi.listSuiteRuns(accessToken, suite.id));
    } catch {
      setRuns([]);
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to manage test suites"
        description="Suites are persisted per project in PostgreSQL."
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

  const columns: TableColumn<ApiTestSuite>[] = [
    {
      key: "name",
      header: "Suite",
      render: (s) => (
        <div className="flex items-start gap-2.5">
          <Layers className="mt-0.5 h-4 w-4 shrink-0 text-text-muted" />
          <div>
            <p className="text-[13px] font-medium text-text">{s.name}</p>
            <p className="text-[11.5px] text-text-muted">{s.description || "No description"}</p>
          </div>
        </div>
      ),
    },
    {
      key: "cases",
      header: "Cases",
      className: "w-24",
      render: (s) => <span className="font-mono text-xs tabular-nums">{s.case_count}</span>,
    },
    {
      key: "status",
      header: "Last Run",
      className: "w-28",
      render: (s) =>
        s.last_run_status ? (
          <Badge
            tone={
              s.last_run_status === "completed"
                ? "pass"
                : s.last_run_status === "failed"
                  ? "fail"
                  : "warn"
            }
          >
            {s.last_run_status}
          </Badge>
        ) : (
          <Badge tone="neutral">No runs</Badge>
        ),
    },
    {
      key: "actions",
      header: "",
      className: "w-24 text-right",
      render: (s) => (
        <div className="flex items-center justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Export ${s.name} JSON`}
            onClick={() => {
              if (!accessToken) return;
              void workspaceApi
                .exportSuiteJson(accessToken, s.id)
                .then((body) => {
                  const blob = new Blob([body], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `${s.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                  notify({ tone: "pass", title: `Exported ${s.name}.json` });
                })
                .catch((err) =>
                  notify({
                    tone: "fail",
                    title: "Suite export failed",
                    description: err instanceof Error ? err.message : "Unable to export suite.",
                  }),
                );
            }}
          >
            <FileJson className="h-3.5 w-3.5 text-text-secondary" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`History for ${s.name}`}
            onClick={() => void openHistory(s)}
          >
            <History className="h-3.5 w-3.5 text-text-secondary" />
          </Button>
          {!isViewer && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Delete ${s.name}`}
              onClick={() => setDeleteTarget(s)}
            >
              <Trash2 className="h-3.5 w-3.5 text-text-muted hover:text-status-fail" />
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Test Suites</h1>
          <p className="text-xs text-text-secondary">
            Group related test cases and inspect suite execution history.
          </p>
        </div>
        {!isViewer && (
          <Button
            variant="primary"
            disabled={!projectId}
            leftIcon={<Plus className="h-3.5 w-3.5" />}
            onClick={() => setModalOpen(true)}
          >
            New Suite
          </Button>
        )}
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadSuites()} />}

      <div className="flex flex-col gap-2.5 sm:flex-row">
        <Select
          value={projectId}
          onChange={(e) => {
            setProjectId(e.target.value);
            setPage(1);
          }}
          containerClassName="w-full sm:w-60"
          options={
            projects.length > 0
              ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
              : [{ value: "", label: "No projects yet" }]
          }
        />
        <Input
          placeholder="Search suites…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
          containerClassName="flex-1"
        />
      </div>

      <DataTable columns={columns} rows={suites} rowKey={(s) => s.id} loading={loading} />
      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Create Test Suite"
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="suite-form" variant="primary">
              Create Suite
            </Button>
          </>
        }
      >
        <form id="suite-form" onSubmit={(e) => void handleCreate(e)} className="space-y-3">
          <Input
            label="Suite name"
            required
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
          />
          <Textarea
            label="Description"
            rows={3}
            value={form.description}
            onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
          />
        </form>
      </Modal>

      <Modal
        open={Boolean(historySuite)}
        onClose={() => setHistorySuite(null)}
        title={`Execution History — ${historySuite?.name ?? ""}`}
      >
        {runs.length === 0 ? (
          <p className="py-4 text-center text-xs text-text-muted">
            No executions recorded for this suite yet.
          </p>
        ) : (
          <div className="divide-y divide-border rounded-md border border-border">
            {runs.map((r) => (
              <div key={r.id} className="flex items-center justify-between px-3 py-2.5 text-xs">
                <div>
                  <p className="font-medium text-text">{r.name}</p>
                  <p className="font-mono text-[11px] text-text-muted">
                    {r.passed_count}P / {r.failed_count}F / {r.flaky_count}W ·{" "}
                    {(r.duration_ms / 1000).toFixed(1)}s
                  </p>
                </div>
                <Badge
                  tone={r.status === "completed" ? "pass" : r.status === "failed" ? "fail" : "warn"}
                >
                  {r.status}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={`Delete suite "${deleteTarget?.name ?? ""}"?`}
        description="Test cases in this suite will be kept ungrouped."
        confirmLabel="Delete Suite"
        onConfirm={() => {
          if (!deleteTarget || !accessToken) return;
          void workspaceApi.deleteSuite(accessToken, deleteTarget.id).then(() => {
            notify({ tone: "warn", title: "Suite deleted" });
            return loadSuites();
          });
        }}
      />
    </div>
  );
}
