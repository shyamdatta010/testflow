import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, FileSpreadsheet, FileText, LogIn, Plus } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  Select,
  useNotification,
  type TableColumn,
} from "../../components/ui";
import { analyticsApi, type ReportDTO } from "../../lib/analyticsApi";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";

export function ReportsPage() {
  const { accessToken, isAuthenticated } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [reports, setReports] = useState<ReportDTO[]>([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [projectId, setProjectId] = useState("");
  const [suiteId, setSuiteId] = useState("all");
  const [category, setCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [title, setTitle] = useState("");

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  useEffect(() => {
    if (!accessToken || !projectId) return;
    void workspaceApi
      .listSuites(accessToken, projectId, "", 1, 100)
      .then((res) => setSuites(res.items))
      .catch(() => setSuites([]));
  }, [accessToken, projectId]);

  const loadReports = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError(null);
    try {
      setReports(await analyticsApi.listReports(accessToken));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  async function handleGenerate(format: "pdf" | "csv") {
    if (!accessToken || !projectId) return;
    setGenerating(true);
    try {
      const created = await analyticsApi.generateReport(accessToken, {
        project_id: projectId,
        title: title.trim() || undefined,
        suite_id: suiteId !== "all" ? suiteId : null,
        category: category !== "all" ? category : null,
        status: statusFilter !== "all" ? statusFilter : null,
        date_from: dateFrom || null,
        date_to: dateTo || null,
        format,
      });
      await analyticsApi.downloadReport(
        accessToken,
        created.id,
        format,
        `${created.code}.${format}`,
      );
      notify({
        tone: "pass",
        title: `Generated ${created.code}.${format}`,
        description: `Downloaded live ${format.toUpperCase()} snapshot from database records.`,
      });
      await loadReports();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Report generation failed",
        description: err instanceof Error ? err.message : "Check filters and try again.",
      });
    } finally {
      setGenerating(false);
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to generate QA reports"
        description="Export professional PDF and CSV execution reports backed by live PostgreSQL records."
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

  const columns: TableColumn<ReportDTO>[] = [
    {
      key: "name",
      header: "Report",
      render: (r) => (
        <div>
          <p className="text-[13px] font-medium text-text">
            <span className="mr-2 font-mono text-[11px] text-text-muted">{r.code}</span>
            {r.title}
          </p>
          <p className="text-[11.5px] text-text-muted">
            {r.project_name ?? "Project"} · By {r.generated_by_name ?? "User"} ·{" "}
            {new Date(r.created_at).toLocaleString()}
          </p>
        </div>
      ),
    },
    {
      key: "summary",
      header: "Snapshot (P / S / F)",
      className: "w-44",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Badge tone="pass">{r.passed_count}P</Badge>
          <Badge tone="warn">{r.flaky_count}S</Badge>
          <Badge tone={r.failed_count > 0 ? "fail" : "neutral"}>{r.failed_count}F</Badge>
        </div>
      ),
    },
    {
      key: "exports",
      header: "Download",
      className: "w-44 text-right",
      render: (r) => (
        <div className="flex items-center justify-end gap-1.5">
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Download className="h-3 w-3" />}
            onClick={() => {
              if (!accessToken) return;
              void analyticsApi.downloadReport(accessToken, r.id, "pdf", `${r.code}.pdf`);
            }}
          >
            PDF
          </Button>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Download className="h-3 w-3" />}
            onClick={() => {
              if (!accessToken) return;
              void analyticsApi.downloadReport(accessToken, r.id, "csv", `${r.code}.csv`);
            }}
          >
            CSV
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-text">Reports</h1>
        <p className="text-xs text-text-secondary">
          Generate PDF and CSV QA reports containing project info, execution summary, failed tests,
          defect summary, and UTC timestamp.
        </p>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-base font-semibold text-text">Reports</h1>
          <p className="text-xs text-text-secondary">
            Generate PDF and CSV QA reports containing project info, execution summary, requirements
            traceability coverage, failed tests, defect summary, and UTC timestamp.
          </p>
        </div>
        <Link to={projectId ? `/requirements?project_id=${projectId}` : "/requirements"}>
          <Button variant="secondary" size="sm">
            Traceability Matrix (RTM)
          </Button>
        </Link>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadReports()} />}

      <Card className="space-y-3 p-4">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          <Select
            label="Project"
            value={projectId}
            onChange={(e) => {
              setProjectId(e.target.value);
              setSuiteId("all");
            }}
            options={
              projects.length > 0
                ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
                : [{ value: "", label: "No projects yet" }]
            }
          />
          <Select
            label="Test Suite"
            value={suiteId}
            onChange={(e) => setSuiteId(e.target.value)}
            options={[
              { value: "all", label: "All Suites" },
              ...suites.map((s) => ({ value: s.id, label: s.name })),
            ]}
          />
          <Select
            label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            options={[
              { value: "all", label: "All Categories" },
              { value: "functional", label: "Functional" },
              { value: "regression", label: "Regression" },
              { value: "smoke", label: "Smoke" },
              { value: "integration", label: "Integration" },
            ]}
          />
          <Select
            label="Execution Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: "all", label: "All Statuses" },
              { value: "passed", label: "Passed" },
              { value: "failed", label: "Failed" },
              { value: "error", label: "Error" },
              { value: "skipped", label: "Skipped" },
            ]}
          />
        </div>
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-12">
          <Input
            label="Report Title (optional)"
            placeholder="Release 1.0 Regression Summary"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            containerClassName="sm:col-span-4"
          />
          <Input
            label="From Date"
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            containerClassName="sm:col-span-2"
          />
          <Input
            label="To Date"
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            containerClassName="sm:col-span-2"
          />
          <div className="flex items-end gap-2 sm:col-span-4">
            <Button
              variant="primary"
              className="flex-1"
              disabled={!projectId || generating}
              leftIcon={<FileText className="h-3.5 w-3.5" />}
              onClick={() => void handleGenerate("pdf")}
            >
              {generating ? "Generating…" : "Generate PDF"}
            </Button>
            <Button
              variant="secondary"
              className="flex-1"
              disabled={!projectId || generating}
              leftIcon={<FileSpreadsheet className="h-3.5 w-3.5" />}
              onClick={() => void handleGenerate("csv")}
            >
              Generate CSV
            </Button>
          </div>
        </div>
      </Card>

      <DataTable
        columns={columns}
        rows={reports}
        rowKey={(r) => r.id}
        loading={loading && reports.length === 0}
        emptyTitle="No reports generated yet"
        emptyDescription="Choose filters above and generate a live PDF or CSV report from database records."
      />
      <div className="flex items-center gap-1.5 text-[11px] text-text-muted">
        <Plus className="h-3 w-3" />
        Every generated report is stored as an immutable snapshot in the reports table.
      </div>
    </div>
  );
}
