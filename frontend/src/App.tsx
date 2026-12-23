import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { LoadingState, useNotification } from "./components/ui";
import { fetchSystemHealth } from "./lib/apiClient";
import type { SystemHealthSnapshot } from "./types/health";

const ActivityLogsPage = lazy(() =>
  import("./features/activity-logs/ActivityLogsPage").then((m) => ({
    default: m.ActivityLogsPage,
  })),
);
const AiTestGeneratorPage = lazy(() =>
  import("./features/ai-generator/AiTestGeneratorPage").then((m) => ({
    default: m.AiTestGeneratorPage,
  })),
);
const AnalyticsPage = lazy(() =>
  import("./features/analytics/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage })),
);
const ApiTestingPage = lazy(() =>
  import("./features/api-testing/ApiTestingPage").then((m) => ({ default: m.ApiTestingPage })),
);
const LoginPage = lazy(() =>
  import("./features/auth/LoginPage").then((m) => ({ default: m.LoginPage })),
);
const RegisterPage = lazy(() =>
  import("./features/auth/RegisterPage").then((m) => ({ default: m.RegisterPage })),
);
const BugTrackerPage = lazy(() =>
  import("./features/bug-tracker/BugTrackerPage").then((m) => ({ default: m.BugTrackerPage })),
);
const DashboardPage = lazy(() =>
  import("./features/dashboard/DashboardPage").then((m) => ({ default: m.DashboardPage })),
);
const ProjectDetailsPage = lazy(() =>
  import("./features/projects/ProjectDetailsPage").then((m) => ({ default: m.ProjectDetailsPage })),
);
const ProjectsPage = lazy(() =>
  import("./features/projects/ProjectsPage").then((m) => ({ default: m.ProjectsPage })),
);
const ReportsPage = lazy(() =>
  import("./features/reports/ReportsPage").then((m) => ({ default: m.ReportsPage })),
);
const ScheduledTestsPage = lazy(() =>
  import("./features/schedules/ScheduledTestsPage").then((m) => ({
    default: m.ScheduledTestsPage,
  })),
);
const RequirementsPage = lazy(() =>
  import("./features/requirements/RequirementsPage").then((m) => ({ default: m.RequirementsPage })),
);
const SettingsPage = lazy(() =>
  import("./features/settings/SettingsPage").then((m) => ({ default: m.SettingsPage })),
);
const TestCasesPage = lazy(() =>
  import("./features/test-cases/TestCasesPage").then((m) => ({ default: m.TestCasesPage })),
);
const TestExecutionPage = lazy(() =>
  import("./features/test-execution/TestExecutionPage").then((m) => ({
    default: m.TestExecutionPage,
  })),
);
const TestSuitesPage = lazy(() =>
  import("./features/test-suites/TestSuitesPage").then((m) => ({ default: m.TestSuitesPage })),
);
const WebAutomationPage = lazy(() =>
  import("./features/web-automation/WebAutomationPage").then((m) => ({
    default: m.WebAutomationPage,
  })),
);

function WorkspaceRoutes() {
  const { notify } = useNotification();
  const [health, setHealth] = useState<SystemHealthSnapshot>({
    live: null,
    ready: null,
    error: null,
    checkedAt: null,
    liveLatencyMs: null,
    readyLatencyMs: null,
  });

  const refreshHealth = useCallback(
    async (announce = false) => {
      const snapshot = await fetchSystemHealth();
      setHealth(snapshot);
      if (announce) {
        const dbUp = snapshot.ready?.database.status === "up";
        notify({
          tone: !snapshot.live ? "fail" : dbUp ? "pass" : "warn",
          title: !snapshot.live
            ? "Backend unreachable"
            : dbUp
              ? "Backend & PostgreSQL online"
              : "Backend online — database pending",
        });
      }
    },
    [notify],
  );

  useEffect(() => {
    void refreshHealth(false);
  }, [refreshHealth]);

  return (
    <Suspense fallback={<LoadingState label="Loading module…" />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        <Route
          path="/*"
          element={
            <AppShell onRefreshHealth={() => void refreshHealth(true)}>
              <Suspense fallback={<LoadingState label="Loading view…" />}>
                <Routes>
                  <Route path="/" element={<DashboardPage health={health} />} />
                  <Route path="/projects" element={<ProjectsPage />} />
                  <Route path="/projects/:projectId" element={<ProjectDetailsPage />} />
                  <Route path="/requirements" element={<RequirementsPage />} />
                  <Route path="/test-suites" element={<TestSuitesPage />} />
                  <Route path="/test-cases" element={<TestCasesPage />} />
                  <Route path="/test-execution" element={<TestExecutionPage />} />
                  <Route path="/schedules" element={<ScheduledTestsPage />} />
                  <Route path="/api-testing" element={<ApiTestingPage />} />
                  <Route path="/web-automation" element={<WebAutomationPage />} />
                  <Route path="/bug-tracker" element={<BugTrackerPage />} />
                  <Route path="/ai-generator" element={<AiTestGeneratorPage health={health} />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/analytics" element={<AnalyticsPage />} />
                  <Route path="/activity-logs" element={<ActivityLogsPage />} />
                  <Route
                    path="/settings"
                    element={
                      <SettingsPage
                        health={health}
                        onRefreshHealth={() => void refreshHealth(true)}
                      />
                    }
                  />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </AppShell>
          }
        />
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <WorkspaceRoutes />
    </BrowserRouter>
  );
}
