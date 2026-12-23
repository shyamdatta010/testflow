import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Info, LogIn } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  KpiCard,
  Select,
} from "../../components/ui";
import { analyticsApi, type AnalyticsSummaryDTO } from "../../lib/analyticsApi";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";

export function AnalyticsPage() {
  const { accessToken, isAuthenticated } = useAuth();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [projectId, setProjectId] = useState("all");
  const [suiteId, setSuiteId] = useState("all");
  const [category, setCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [summary, setSummary] = useState<AnalyticsSummaryDTO | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((r) => setProjects(r.items));
  }, [accessToken]);

  useEffect(() => {
    if (!accessToken || projectId === "all") {
      setSuites([]);
      setSuiteId("all");
      return;
    }
    void workspaceApi
      .listSuites(accessToken, projectId, "", 1, 100)
      .then((r) => setSuites(r.items))
      .catch(() => setSuites([]));
  }, [accessToken, projectId]);

  const loadAnalytics = useCallback(async () => {
    if (!accessToken) return;
    setError(null);
    try {
      const data = await analyticsApi.getSummary(accessToken, {
        project_id: projectId,
        suite_id: suiteId,
        category,
        status: statusFilter,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics.");
    }
  }, [accessToken, projectId, suiteId, category, statusFilter, dateFrom, dateTo]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to view Analytics"
        description="Explore real-time pass rates, execution trends, defect severity distributions, and project quality metrics."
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

  const passDisplay =
    summary && summary.test_pass_percentage !== null ? `${summary.test_pass_percentage}%` : "N/A";

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-base font-semibold text-text">Analytics</h1>
        <p className="text-xs text-text-secondary">
          Live database aggregations — no fabricated code coverage or synthetic quality scores.
        </p>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadAnalytics()} />}

      <Card className="grid grid-cols-1 gap-2.5 p-3 sm:grid-cols-2 lg:grid-cols-6">
        <Select
          aria-label="Filter project"
          label="Project"
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          options={[
            { value: "all", label: "All Projects" },
            ...projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` })),
          ]}
        />
        <Select
          aria-label="Filter suite"
          label="Test Suite"
          value={suiteId}
          onChange={(e) => setSuiteId(e.target.value)}
          disabled={projectId === "all"}
          options={[
            { value: "all", label: "All Suites" },
            ...suites.map((s) => ({ value: s.id, label: s.name })),
          ]}
        />
        <Select
          aria-label="Filter category"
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
          aria-label="Filter status"
          label="Status"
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
        <Input
          label="From Date"
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
        />
        <Input
          label="To Date"
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
        />
      </Card>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card className="px-4 py-3">
          <p className="font-mono text-2xl font-semibold tabular-nums text-text">
            {summary?.total_projects ?? 0}
          </p>
          <p className="mt-0.5 text-xs text-text-muted">Total Projects</p>
        </Card>
        <Card className="px-4 py-3">
          <p className="font-mono text-2xl font-semibold tabular-nums text-text">
            {summary?.total_test_cases ?? 0}
          </p>
          <p className="mt-0.5 text-xs text-text-muted">Total Test Cases</p>
        </Card>
        <Card className="px-4 py-3">
          <p className="font-mono text-2xl font-semibold tabular-nums text-text">
            {summary?.total_test_executions ?? 0}
          </p>
          <p className="mt-0.5 text-xs text-text-muted">Total Executions</p>
        </Card>
        <KpiCard value={passDisplay} label="Pass Percentage" tone="pass" />
        <KpiCard value={summary?.passed_tests ?? 0} label="Passed Tests" tone="pass" />
        <KpiCard
          value={(summary?.failed_tests ?? 0) + (summary?.error_tests ?? 0)}
          label="Failed / Error Tests"
          tone="fail"
        />
        <KpiCard value={summary?.skipped_tests ?? 0} label="Skipped Tests" tone="warn" />
        <KpiCard value={summary?.open_defects ?? 0} label="Open Defects" tone="fail" />
      </section>

      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Card className="p-4">
          <p className="text-[11px] text-text-muted">Average Execution Duration</p>
          <p className="mt-1 font-mono text-xl font-semibold text-text">
            {summary ? `${summary.average_execution_duration_ms.toFixed(0)} ms` : "0 ms"}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-[11px] text-text-muted">Test Case Execution / Automation Coverage</p>
          <p className="mt-1 font-mono text-sm font-medium text-text">
            {summary?.requirements_coverage.execution_coverage_pct !== null &&
            summary?.requirements_coverage.execution_coverage_pct !== undefined
              ? `${summary.requirements_coverage.execution_coverage_pct}% executed`
              : "N/A"}{" "}
            ·{" "}
            {summary?.requirements_coverage.automation_coverage_pct !== null &&
            summary?.requirements_coverage.automation_coverage_pct !== undefined
              ? `${summary.requirements_coverage.automation_coverage_pct}% automated`
              : "N/A"}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11px] text-text-muted">Requirements Coverage (RTM)</p>
            <Badge tone={summary?.requirements_coverage.available ? "pass" : "neutral"}>
              {summary?.requirements_coverage.available ? "Live DB" : "No Requirements"}
            </Badge>
          </div>
          {summary?.requirements_coverage.available ? (
            <div className="mt-1 space-y-1">
              <p className="font-mono text-sm font-semibold text-text">
                {summary.requirements_coverage.req_verification_coverage_pct ?? "N/A"}% verified (
                {summary.requirements_coverage.verified_requirements_count ?? 0}/
                {summary.requirements_coverage.total_requirements ?? 0})
              </p>
              <p className="font-mono text-[10.5px] text-text-secondary">
                Design: {summary.requirements_coverage.req_test_design_coverage_pct ?? "N/A"}% ·
                Exec: {summary.requirements_coverage.req_execution_coverage_pct ?? "N/A"}% ·
                Untested: {summary.requirements_coverage.untested_requirements_count ?? 0} ·
                Failing: {summary.requirements_coverage.failing_requirements_count ?? 0}
              </p>
            </div>
          ) : (
            <p className="mt-1 text-[11px] text-text-secondary">
              {summary?.requirements_coverage.note ??
                "Create requirements in Requirements & RTM to calculate live coverage."}
            </p>
          )}
          <Link
            to="/requirements"
            className="mt-1.5 inline-block text-[11px] font-medium text-accent hover:underline"
          >
            Open Traceability Matrix →
          </Link>
        </Card>
      </section>

      {!!summary?.browser_comparison?.length && (
        <Card className="space-y-3 overflow-x-auto p-4">
          <h2 className="text-sm font-medium text-text">Browser compatibility</h2>
          <table className="w-full whitespace-nowrap text-left text-xs tabular-nums text-text-secondary">
            <thead>
              <tr>
                {[
                  "Engine",
                  "Passed",
                  "Failed",
                  "Errors",
                  "Skipped",
                  "Pass rate",
                  "Mean duration",
                ].map((k) => (
                  <th key={k} className="pb-2 pr-4 font-medium">
                    {k}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.browser_comparison.map((b) => (
                <tr key={b.browser} className="border-t border-border">
                  {[
                    b.browser,
                    b.passed,
                    b.failed,
                    b.error,
                    b.skipped,
                    b.pass_pct === null ? "N/A" : b.pass_pct + "%",
                    b.avg_duration_ms + " ms",
                  ].map((value, i) => (
                    <td className="py-2 pr-4" key={i}>
                      {value}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="px-4 pt-4 pb-3">
          <p className="mb-2 text-xs font-medium text-text">
            Test Execution Trends (Pass / Fail / Skip)
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={summary?.execution_trends ?? []}
                margin={{ top: 8, right: 8, left: -18, bottom: 0 }}
              >
                <CartesianGrid stroke="#1f1f22" vertical={false} />
                <XAxis
                  dataKey="date"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#71717a", fontSize: 11 }}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#71717a", fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#18181a",
                    border: "1px solid #27272a",
                    borderRadius: 6,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="passed" stackId="a" fill="#22a04f" />
                <Bar dataKey="skipped" stackId="a" fill="#e9a119" />
                <Bar dataKey="failed" stackId="a" fill="#d02c2b" />
                <Bar dataKey="error" stackId="a" fill="#991b1b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="px-4 pt-4 pb-3">
          <p className="mb-2 text-xs font-medium text-text">Defects by Severity</p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={summary?.defects_by_severity ?? []}
                margin={{ top: 8, right: 8, left: -18, bottom: 0 }}
              >
                <CartesianGrid stroke="#1f1f22" vertical={false} />
                <XAxis
                  dataKey="severity"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#71717a", fontSize: 11 }}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#71717a", fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#18181a",
                    border: "1px solid #27272a",
                    borderRadius: 6,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="#2063ef" radius={[4, 4, 0, 0]} maxBarSize={42} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="px-4 pt-4 pb-3 lg:col-span-2">
          <p className="mb-2 text-xs font-medium text-text">
            Project Quality Comparison (Pass Rate % & Open Defects)
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={summary?.project_quality_trends ?? []}
                margin={{ top: 8, right: 16, left: -12, bottom: 0 }}
              >
                <CartesianGrid stroke="#1f1f22" vertical={false} />
                <XAxis
                  dataKey="project_key"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#71717a", fontSize: 11 }}
                />
                <YAxis axisLine={false} tickLine={false} tick={{ fill: "#71717a", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#18181a",
                    border: "1px solid #27272a",
                    borderRadius: 6,
                    fontSize: 12,
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="pass_rate"
                  name="Pass Rate %"
                  stroke="#22a04f"
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="open_defects"
                  name="Open Defects"
                  stroke="#d02c2b"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card className="space-y-2 p-4">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          <Info className="h-3.5 w-3.5 text-text-muted" />
          Metric Definitions & Calculation Formulas
        </div>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
          {(summary?.metric_definitions ?? []).map((m) => (
            <div key={m.key} className="rounded border border-border bg-bg p-2.5">
              <p className="text-[11.5px] font-medium text-text">{m.label}</p>
              <p className="mt-0.5 font-mono text-[10.5px] text-text-muted">{m.formula}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
