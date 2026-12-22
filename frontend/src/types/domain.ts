export type UserRole = "admin" | "qa_lead" | "tester" | "viewer";

export type ProjectStatus = "active" | "paused" | "archived";
export type TestCaseType = "web" | "api" | "manual";
export type TestPriority = "critical" | "high" | "medium" | "low";
export type TestStatus = "draft" | "active" | "deprecated";
export type TestSource = "manual" | "ai_generated";

export type RunStatus = "queued" | "running" | "completed" | "failed" | "cancelled";
export type ResultStatus = "passed" | "flaky" | "failed" | "skipped" | "error";

export type DefectSeverity = "critical" | "high" | "medium" | "low";
export type DefectPriority = "p1" | "p2" | "p3" | "p4";
export type DefectStatus =
  | "open"
  | "in_progress"
  | "resolved"
  | "verified"
  | "closed"
  | "reopened";

export interface ProjectMember {
  id: string;
  fullName: string;
  email: string;
  role: UserRole;
  joinedAt: string;
}

export interface ProjectItem {
  id: string;
  key: string;
  name: string;
  description: string;
  baseUrl: string;
  status: ProjectStatus;
  totalCases: number;
  passRate: number;
  openDefects: number;
  lastRunAt: string;
  members: ProjectMember[];
}

export interface TestSuiteItem {
  id: string;
  projectId: string;
  projectName: string;
  name: string;
  description: string;
  caseCount: number;
  lastStatus: ResultStatus;
  updatedAt: string;
}

export interface WebTestStep {
  id: string;
  order: number;
  action:
    | "goto"
    | "click"
    | "fill"
    | "select"
    | "press"
    | "wait_for"
    | "assert_visible"
    | "assert_text"
    | "assert_url";
  selector: string;
  value: string;
  expected: string;
}

export interface ApiAssertion {
  id: string;
  field: "status_code" | "response_time_ms" | "json_key" | "body_contains";
  operator: "eq" | "lt" | "contains" | "exists";
  expected: string;
}

export interface TestCaseItem {
  id: string;
  code: string;
  projectId: string;
  projectName: string;
  suiteId: string;
  suiteName: string;
  title: string;
  type: TestCaseType;
  priority: TestPriority;
  status: TestStatus;
  source: TestSource;
  tags: string[];
  expectedResult: string;
  updatedAt: string;
}

export interface TestRunRow {
  id: string;
  code: string;
  projectId: string;
  projectName: string;
  suiteName: string;
  name: string;
  triggerType: "manual" | "scheduled";
  status: ResultStatus;
  runState: RunStatus;
  dateLabel: string;
  executedAt: string;
  durationSec: number;
  passedCount: number;
  flakyCount: number;
  failedCount: number;
  errorMessage?: string;
  consoleLog?: string;
}

export interface DefectComment {
  id: string;
  author: string;
  body: string;
  createdAt: string;
}

export interface DefectItem {
  id: string;
  code: string;
  projectId: string;
  projectName: string;
  title: string;
  description: string;
  severity: DefectSeverity;
  priority: DefectPriority;
  status: DefectStatus;
  linkedResultCode?: string;
  reporter: string;
  assignee: string;
  createdAt: string;
  comments: DefectComment[];
}

export interface AiDraftItem {
  id: string;
  title: string;
  type: TestCaseType;
  priority: TestPriority;
  preconditions: string;
  expectedResult: string;
  selected: boolean;
}

export interface AiJobHistoryItem {
  id: string;
  title: string;
  projectName: string;
  model: string;
  generatedCount: number;
  acceptedCount: number;
  status: "completed" | "failed";
  createdAt: string;
}

export interface ReportItem {
  id: string;
  code: string;
  projectName: string;
  runName: string;
  generatedAt: string;
  totalCases: number;
  passed: number;
  flaky: number;
  failed: number;
  durationSec: number;
  formats: Array<"JSON" | "CSV" | "HTML">;
}

export interface ActivityLogItem {
  id: string;
  actor: string;
  actorRole: UserRole;
  action: string;
  entityType: "auth" | "project" | "test_case" | "run" | "defect" | "ai" | "settings";
  entityCode: string;
  summary: string;
  timestamp: string;
  metadata: Record<string, string | number | boolean>;
}

export interface DailyRunPoint {
  label: string;
  runs: number;
  passed: number;
  failed: number;
  flaky: number;
  avgDuration: number;
}

