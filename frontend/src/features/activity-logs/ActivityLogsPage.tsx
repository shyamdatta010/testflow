import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LogIn, Search } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Pagination,
  Select,
  type TableColumn,
} from "../../components/ui";
import { analyticsApi, type ActivityLogDTO } from "../../lib/analyticsApi";

export function ActivityLogsPage() {
  const { accessToken, isAuthenticated } = useAuth();
  const [logs, setLogs] = useState<ActivityLogDTO[]>([]);
  const [total, setTotal] = useState(0);
  const [query, setQuery] = useState("");
  const [entityFilter, setEntityFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<ActivityLogDTO | null>(null);
  const pageSize = 12;

  const loadLogs = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsApi.listActivityLogs(accessToken, {
        entity_type: entityFilter,
        search: query,
        page,
        page_size: pageSize,
      });
      setLogs(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load activity logs.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, entityFilter, query, page]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to view Activity Logs"
        description="Inspect chronological audit events across projects, runs, defects, reports, and AI jobs."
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

  const columns: TableColumn<ActivityLogDTO>[] = [
    {
      key: "summary",
      header: "Event",
      render: (l) => (
        <button type="button" onClick={() => setSelected(l)} className="text-left">
          <div className="flex items-center gap-2">
            <Badge tone="neutral">{l.action}</Badge>
            <span className="font-mono text-[11px] text-text-muted">{l.entity_type}</span>
          </div>
          <p className="mt-1 font-mono text-[11px] text-text-muted">{l.entity_id ?? "—"}</p>
        </button>
      ),
    },
    {
      key: "actor",
      header: "Actor",
      className: "w-40",
      render: (l) => (
        <div>
          <p className="text-xs font-medium text-text">{l.actor_name ?? "System"}</p>
          <p className="text-[11px] text-text-muted">{l.actor_role ?? ""}</p>
        </div>
      ),
    },
    {
      key: "timestamp",
      header: "Timestamp",
      className: "w-44",
      render: (l) => (
        <span className="font-mono text-[11px] tabular-nums text-text-muted">
          {new Date(l.created_at).toLocaleString()}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-text">Activity Logs</h1>
        <p className="text-xs text-text-secondary">
          Live audit trail from the PostgreSQL activity_logs table.
        </p>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadLogs()} />}

      <div className="flex flex-col gap-2.5 sm:flex-row">
        <Input
          placeholder="Search action or entity type…"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(1);
          }}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
          containerClassName="flex-1"
        />
        <Select
          value={entityFilter}
          onChange={(e) => {
            setEntityFilter(e.target.value);
            setPage(1);
          }}
          containerClassName="w-full sm:w-44"
          options={[
            { value: "all", label: "All Entities" },
            { value: "project", label: "Project" },
            { value: "suite", label: "Test Suite" },
            { value: "test_case", label: "Test Case" },
            { value: "run", label: "Test Run" },
            { value: "defect", label: "Defect" },
            { value: "report", label: "Report" },
            { value: "ai_job", label: "AI Job" },
          ]}
        />
      </div>

      <DataTable
        columns={columns}
        rows={logs}
        rowKey={(l) => l.id}
        loading={loading && logs.length === 0}
        emptyTitle="No activity events found"
        emptyDescription="Actions such as creating projects, running tests, filing defects, and exporting reports appear here."
      />
      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.action ?? "Audit Event"}
        description={
          selected
            ? `${selected.entity_type} · ${new Date(selected.created_at).toLocaleString()}`
            : undefined
        }
      >
        {selected && (
          <pre className="overflow-x-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text">
            {JSON.stringify(selected.metadata_json, null, 2)}
          </pre>
        )}
      </Modal>
    </div>
  );
}
