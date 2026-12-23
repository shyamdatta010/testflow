import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Bug,
  CheckCircle2,
  ChevronDown,
  LogIn,
  Search,
  SlidersHorizontal,
  XCircle,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  DataTable,
  Dropdown,
  EmptyState,
  ErrorState,
  Input,
  KpiCard,
  Modal,
  Pagination,
  RunsBarChart,
  type SortDirection,
  type TableColumn,
} from "../../components/ui";
import {
  analyticsApi,
  type AnalyticsSummaryDTO,
  type RecentExecutionResult,
} from "../../lib/analyticsApi";
import type { DailyRunPoint } from "../../types/domain";
import type { SystemHealthSnapshot } from "../../types/health";

function StatusIcon({ status }: { status: RecentExecutionResult["status"] }) {
  if (status === "passed") {
    return <CheckCircle2 className="h-4 w-4 shrink-0 text-status-pass" aria-hidden="true" />;
  }
  if (status === "skipped") {
    return <AlertTriangle className="h-4 w-4 shrink-0 text-status-warn" aria-hidden="true" />;
  }
  return <XCircle className="h-4 w-4 shrink-0 text-status-fail" aria-hidden="true" />;
}

export interface DashboardPageProps {
  health: SystemHealthSnapshot;
}

export function DashboardPage({ health }: DashboardPageProps) {
  const { accessToken, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [summary, setSummary] = useState<AnalyticsSummaryDTO | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "passed" | "skipped" | "failed">("all");
  const [viewMode, setViewMode] = useState<"Case View" | "Suite View">("Case View");
  const [sortKey, setSortKey] = useState<"name" | "date" | "duration">("date");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<RecentExecutionResult | null>(null);
  const pageSize = 8;

  const loadSummary = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError(null);
    try {
      setSummary(await analyticsApi.getSummary(accessToken));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard metrics.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const dailyChartData: DailyRunPoint[] = useMemo(
    () =>
      (summary?.execution_trends ?? []).map((p) => ({
        label: p.date.slice(5),
        runs: p.total,
        passed: p.passed,
        failed: p.failed + p.error,
        flaky: p.skipped,
        avgDuration: Math.round(p.avg_duration_ms / 100) / 10,
      })),
    [summary],
  );

  const filteredRows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = (summary?.recent_results ?? []).filter((row) => {
      if (statusFilter !== "all") {
        if (statusFilter === "failed" && row.status !== "failed" && row.status !== "error") {
          return false;
        }
        if (statusFilter !== "failed" && row.status !== statusFilter) return false;
      }
      if (!q) return true;
      return (
        row.test_case_title.toLowerCase().includes(q) ||
        row.test_case_code.toLowerCase().includes(q) ||
        row.suite_name.toLowerCase().includes(q) ||
        row.run_name.toLowerCase().includes(q)
      );
    });
    return [...list].sort((a, b) => {
      let cmp = 0;
      if (sortKey === "name") cmp = a.test_case_title.localeCompare(b.test_case_title);
      else if (sortKey === "date") cmp = a.executed_at.localeCompare(b.executed_at);
      else cmp = a.duration_ms - b.duration_ms;
      return sortDirection === "asc" ? cmp : -cmp;
    });
  }, [summary, searchQuery, statusFilter, sortKey, sortDirection]);

  const paginatedRows = useMemo(
    () => filteredRows.slice((page - 1) * pageSize, page * pageSize),
    [filteredRows, page],
  );

  function handleSort(key: string) {
    if (key !== "name" && key !== "date" && key !== "duration") return;
    if (sortKey === key) setSortDirection((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortKey(key);
      setSortDirection("asc");
    }
  }

  function toggleStatus(target: "passed" | "skipped" | "failed") {
    setPage(1);
    setStatusFilter((prev) => (prev === target ? "all" : target));
  }

  const columns: TableColumn<RecentExecutionResult>[] = [
    {
      key: "name",
      header: "Name",
      sortable: true,
      render: (row) => (
        <button
          type="button"
          onClick={() => setSelected(row)}
          className="flex min-w-0 items-start gap-3 text-left"
        >
          <span className="mt-0.5">
            <StatusIcon status={row.status} />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-[13px] font-medium text-text">
              {viewMode === "Suite View" ? row.suite_name : row.test_case_title}
            </span>
            <span className="block truncate text-[11.5px] text-text-muted">
              {viewMode === "Suite View"
                ? `${row.test_case_code} · ${row.test_case_title}`
                : `${row.test_case_code} · ${row.suite_name}`}
            </span>
          </span>
        </button>
      ),
    },
    {
      key: "date",
      header: "Date",
      sortable: true,
      className: "w-40",
      render: (row) => (
        <span className="text-xs tabular-nums text-text-secondary">
          {new Date(row.executed_at).toLocaleString()}
        </span>
      ),
    },
    {
      key: "duration",
      header: "Duration",
      sortable: true,
      className: "w-28",
      render: (row) => (
        <span className="font-mono text-xs tabular-nums text-text-secondary">
          {(row.duration_ms / 1000).toFixed(2)} s
        </span>
      ),
    },
  ];

  const apiLive = Boolean(health.live?.status === "ok");
  const dbReady = health.ready?.database.status === "up";

  if (!isAuthenticated) {
    return (
      <div className="space-y-4">
        <EmptyState
          title="Sign in to view live QA metrics"
          description="Dashboard KPIs, execution trends, and recent results are computed strictly from persisted database records."
          action={
            <Link to="/login">
              <Button variant="primary" leftIcon={<LogIn className="h-3.5 w-3.5" />}>
                Sign In
              </Button>
            </Link>
          }
        />
        <div className="flex items-center justify-end gap-2">
          <Badge tone={apiLive ? "pass" : "fail"}>API: {apiLive ? "Online" : "Offline"}</Badge>
          <Badge tone={dbReady ? "pass" : "warn"}>
            DB: {dbReady ? "Connected" : "Pending Setup"}
          </Badge>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && <ErrorState message={error} onRetry={() => void loadSummary()} />}

      <section className="grid grid-cols-1 gap-3 md:grid-cols-3" aria-label="Test run summary">
        <KpiCard
          value={summary?.passed_tests ?? 0}
          label="Passed"
          tone="pass"
          active={statusFilter === "passed"}
          onFilterClick={() => toggleStatus("passed")}
        />
        <KpiCard
          value={summary?.skipped_tests ?? 0}
          label="Skipped"
          tone="warn"
          active={statusFilter === "skipped"}
          onFilterClick={() => toggleStatus("skipped")}
        />
        <KpiCard
          value={(summary?.failed_tests ?? 0) + (summary?.error_tests ?? 0)}
          label="Failed / Error"
          tone="fail"
          active={statusFilter === "failed"}
          onFilterClick={() => toggleStatus("failed")}
        />
      </section>

      <RunsBarChart data={dailyChartData} caption="Executions per day (database records)" />

      <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        <Input
          placeholder="Search recent executions…"
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            setPage(1);
          }}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
          containerClassName="flex-1"
          aria-label="Search test executions"
        />

        <div className="flex items-center justify-between gap-2 sm:justify-end">
          <span className="whitespace-nowrap text-xs tabular-nums text-text-muted">
            {filteredRows.length} of {summary?.recent_results.length ?? 0} row(s)
          </span>

          <Dropdown
            trigger={
              <Button variant="icon" aria-label="Filter status">
                <SlidersHorizontal className="h-3.5 w-3.5" />
              </Button>
            }
            items={[
              { id: "all", label: "All Statuses", onSelect: () => setStatusFilter("all") },
              { id: "passed", label: "Passed", onSelect: () => setStatusFilter("passed") },
              { id: "skipped", label: "Skipped", onSelect: () => setStatusFilter("skipped") },
              { id: "failed", label: "Failed / Error", onSelect: () => setStatusFilter("failed") },
            ]}
          />

          <Dropdown
            trigger={
              <Button
                variant="secondary"
                rightIcon={<ChevronDown className="h-3.5 w-3.5 text-text-muted" />}
              >
                {viewMode}
              </Button>
            }
            items={[
              { id: "case", label: "Case View", onSelect: () => setViewMode("Case View") },
              { id: "suite", label: "Suite View", onSelect: () => setViewMode("Suite View") },
            ]}
          />
        </div>
      </div>

      <DataTable
        columns={columns}
        rows={paginatedRows}
        rowKey={(row) => row.id}
        loading={loading && !summary}
        sortKey={sortKey}
        sortDirection={sortDirection}
        onSort={handleSort}
        emptyTitle="No test executions recorded yet"
        emptyDescription="Run an automated API or Playwright test to populate live dashboard metrics."
      />

      <Pagination
        page={page}
        pageSize={pageSize}
        totalItems={filteredRows.length}
        onPageChange={setPage}
      />

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-text-muted">
        <span>
          {summary
            ? `${summary.total_projects} project(s) · ${summary.total_test_cases} test case(s) · ${summary.open_defects} open defect(s) · Pass rate: ${summary.test_pass_percentage !== null ? `${summary.test_pass_percentage}%` : "N/A"}`
            ? `${summary.total_projects} project(s) · ${summary.total_test_cases} test case(s) · ${summary.open_defects} open defect(s) · Pass rate: ${summary.test_pass_percentage !== null ? `${summary.test_pass_percentage}%` : "N/A"} · Req verified: ${
                summary.requirements_coverage.available &&
                summary.requirements_coverage.req_verification_coverage_pct !== null &&
                summary.requirements_coverage.req_verification_coverage_pct !== undefined
                  ? `${summary.requirements_coverage.req_verification_coverage_pct}% (${summary.requirements_coverage.verified_requirements_count ?? 0}/${summary.requirements_coverage.total_requirements ?? 0})`
                  : "N/A"
              }`
            : "Live database aggregation"}
        </span>
        <div className="flex items-center gap-2">
          <Badge tone={apiLive ? "pass" : "fail"}>API: {apiLive ? "Online" : "Offline"}</Badge>
          <Badge tone={dbReady ? "pass" : "warn"}>
            DB: {dbReady ? "Connected" : "Pending Setup"}
          </Badge>
        </div>
      </div>

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.test_case_title ?? "Execution Result"}
        description={selected ? `${selected.test_case_code} · ${selected.run_name}` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setSelected(null)}>
              Close
            </Button>
            {(selected?.status === "failed" || selected?.status === "error") && (
              <Button
                variant="primary"
                leftIcon={<Bug className="h-3.5 w-3.5" />}
                onClick={() => {
                  setSelected(null);
                  navigate("/test-execution");
                }}
              >
                Open in Execution
              </Button>
            )}
          </>
        }
      >
        {selected && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-text-secondary">Status</span>
              <Badge
                tone={
                  selected.status === "passed"
                    ? "pass"
                    : selected.status === "skipped"
                      ? "warn"
                      : "fail"
                }
              >
                {selected.status.toUpperCase()}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-text-secondary">Duration</span>
              <span className="font-mono text-text">{selected.duration_ms} ms</span>
            </div>
            {selected.error_message && (
              <pre className="overflow-x-auto rounded-md border border-status-fail/40 bg-surface p-2.5 font-mono text-[11px] text-status-fail">
                {selected.error_message}
              </pre>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
