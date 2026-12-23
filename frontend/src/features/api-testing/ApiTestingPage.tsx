import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  FolderPlus,
  History,
  LogIn,
  Plus,
  Save,
  Send,
  ShieldCheck,
  Trash2,
  XCircle,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ForbiddenState,
  Input,
  Modal,
  Select,
  Textarea,
  cn,
  useNotification,
} from "../../components/ui";
import {
  apiTestingClient,
  type ApiAssertionRule,
  type ApiAuthConfig,
  type ApiCollection,
  type ApiExecuteResult,
  type ApiHistoryItem,
  type ApiSavedRequest,
  type HttpMethod,
} from "../../lib/apiTestingClient";
import { workspaceApi, type ApiProject, type ApiTestSuite } from "../../lib/workspaceApi";

type ReqTab = "Params" | "Headers" | "Auth" | "Body" | "Assertions";
type ResTab = "Body" | "Headers" | "Assertions";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export function ApiTestingPage() {
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [suites, setSuites] = useState<ApiTestSuite[]>([]);
  const [collections, setCollections] = useState<ApiCollection[]>([]);
  const [savedRequests, setSavedRequests] = useState<ApiSavedRequest[]>([]);
  const [history, setHistory] = useState<ApiHistoryItem[]>([]);
  const [sideTab, setSideTab] = useState<"Saved" | "History">("Saved");

  const [method, setMethod] = useState<HttpMethod>("GET");
  const [url, setUrl] = useState("/health");
  const [paramsText, setParamsText] = useState("{}");
  const [headersText, setHeadersText] = useState('{\n  "Accept": "application/json"\n}');
  const [bodyText, setBodyText] = useState("");
  const [auth, setAuth] = useState<ApiAuthConfig>({ type: "none", header_name: "X-API-Key" });
  const [timeoutSec, setTimeoutSec] = useState("15");
  const [assertions, setAssertions] = useState<ApiAssertionRule[]>([
    { field: "status_code", operator: "eq", expected: "200" },
    { field: "content_type", operator: "contains", expected: "application/json" },
  ]);

  const [reqTab, setReqTab] = useState<ReqTab>("Assertions");
  const [resTab, setResTab] = useState<ResTab>("Body");
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<ApiExecuteResult | null>(null);

  const [saveModal, setSaveModal] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveCollectionId, setSaveCollectionId] = useState("");
  const [collectionModal, setCollectionModal] = useState(false);
  const [collectionName, setCollectionName] = useState("");
  const [caseModal, setCaseModal] = useState(false);
  const [caseTitle, setCaseTitle] = useState("");
  const [caseSuiteId, setCaseSuiteId] = useState("");

  useEffect(() => {
    if (!accessToken) return;
    void workspaceApi.listProjects(accessToken, 1, 50).then((res) => {
      setProjects(res.items);
      if (res.items.length > 0 && !projectId) setProjectId(res.items[0].id);
    });
  }, [accessToken, projectId]);

  const loadWorkspace = useCallback(async () => {
    if (!accessToken || !projectId || isViewer) return;
    const [cols, reqs, hist, st] = await Promise.all([
      apiTestingClient.listCollections(accessToken, projectId),
      apiTestingClient.listSavedRequests(accessToken, projectId),
      apiTestingClient.listHistory(accessToken, projectId),
      workspaceApi.listSuites(accessToken, projectId, "", 1, 100),
    ]);
    setCollections(cols);
    setSavedRequests(reqs);
    setHistory(hist);
    setSuites(st.items);
  }, [accessToken, projectId, isViewer]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  function parseJsonObject<T>(raw: string, fallback: T): T {
    if (!raw.trim()) return fallback;
    return JSON.parse(raw) as T;
  }

  async function handleSend() {
    if (!accessToken || !projectId) return;
    setSending(true);
    try {
      const params = parseJsonObject<Record<string, string>>(paramsText, {});
      const headers = parseJsonObject<Record<string, string>>(headersText, {});
      const body = bodyText.trim() ? JSON.parse(bodyText) : null;
      const res = await apiTestingClient.execute(accessToken, projectId, {
        method,
        url,
        params,
        headers,
        auth,
        body,
        assertions,
        timeout_seconds: Math.min(30, Math.max(1, Number(timeoutSec) || 15)),
      });
      setResult(res);
      notify({
        tone: res.ok ? "pass" : res.status_code ? "warn" : "fail",
        title: res.status_code
          ? `HTTP ${res.status_code} (${res.response_time_ms} ms)`
          : "Request failed",
        description:
          res.error_message ??
          `${res.assertions_passed}/${res.assertions_total} assertions passed.`,
      });
      await loadWorkspace();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Invalid request or JSON",
        description: err instanceof Error ? err.message : "Check JSON fields.",
      });
    } finally {
      setSending(false);
    }
  }

  async function handleSaveRequest() {
    if (!accessToken || !projectId || !saveName.trim()) return;
    try {
      await apiTestingClient.saveRequest(accessToken, projectId, {
        collection_id: saveCollectionId || null,
        name: saveName.trim(),
        method,
        url,
        params: parseJsonObject<Record<string, string>>(paramsText, {}),
        headers: parseJsonObject<Record<string, string>>(headersText, {}),
        auth,
        body: bodyText.trim() ? JSON.parse(bodyText) : null,
        assertions,
        timeout_seconds: Math.min(30, Math.max(1, Number(timeoutSec) || 15)),
      });
      setSaveModal(false);
      setSaveName("");
      notify({ tone: "pass", title: "Saved request to collection" });
      await loadWorkspace();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Save failed",
        description: err instanceof Error ? err.message : "",
      });
    }
  }

  async function handleConvertToCase() {
    if (!accessToken || !projectId || !caseTitle.trim()) return;
    try {
      const created = await apiTestingClient.saveAsTestCase(accessToken, projectId, {
        suite_id: caseSuiteId || null,
        title: caseTitle.trim(),
        category: "integration",
        priority: "high",
        method,
        url,
        params: parseJsonObject<Record<string, string>>(paramsText, {}),
        headers: parseJsonObject<Record<string, string>>(headersText, {}),
        body: bodyText.trim() ? JSON.parse(bodyText) : null,
        assertions,
        expected_result: `${method} ${url} passes ${assertions.length} assertion(s).`,
      });
      setCaseModal(false);
      setCaseTitle("");
      notify({ tone: "pass", title: `Saved as test case ${created.code}` });
    } catch (err) {
      notify({
        tone: "fail",
        title: "Conversion failed",
        description: err instanceof Error ? err.message : "",
      });
    }
  }

  function loadSaved(req: ApiSavedRequest) {
    setMethod(req.method);
    setUrl(req.url);
    setParamsText(JSON.stringify(req.params_json ?? {}, null, 2));
    setHeadersText(JSON.stringify(req.headers_json ?? {}, null, 2));
    setBodyText(
      req.body_json !== null && req.body_json !== undefined
        ? JSON.stringify(req.body_json, null, 2)
        : "",
    );
    setAssertions(req.assertions_json ?? []);
    setTimeoutSec(String(req.timeout_seconds));
    notify({ tone: "info", title: `Loaded ${req.name}` });
  }

  if (isViewer) {
    return (
      <ForbiddenState
        title="API Testing Studio Restricted (403)"
        description="Read-only Viewers cannot execute automated tests, access API request credentials, or generate AI drafts."
        action={
          <Link to="/">
            <Button variant="secondary">Return to Dashboard</Button>
          </Link>
        }
      />
    );
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to use API Testing"
        description="Execute SSRF-guarded HTTP requests, manage collections, inspect history, and save reusable automated API test cases."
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

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">API Testing</h1>
          <p className="text-xs text-text-secondary">
            Postman-inspired REST client with URLGuard SSRF defense, 1 MiB response cap, and
            reusable test case export.
          </p>
        </div>
        <Select
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          containerClassName="w-60"
          options={
            projects.length > 0
              ? projects.map((p) => ({ value: p.id, label: `${p.key} — ${p.name}` }))
              : [{ value: "", label: "No projects yet" }]
          }
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Collections & History Drawer */}
        <Card className="flex flex-col overflow-hidden lg:col-span-3">
          <div className="flex items-center justify-between border-b border-border bg-surface px-3 py-2">
            <div className="flex gap-1">
              {(["Saved", "History"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setSideTab(tab)}
                  className={cn(
                    "rounded px-2 py-1 text-xs font-medium",
                    sideTab === tab
                      ? "bg-surface-active text-text"
                      : "text-text-muted hover:text-text",
                  )}
                >
                  {tab === "History" ? (
                    <span className="inline-flex items-center gap-1">
                      <History className="h-3 w-3" /> History
                    </span>
                  ) : (
                    "Saved"
                  )}
                </button>
              ))}
            </div>
            <Button
              variant="ghost"
              size="sm"
              aria-label="New collection"
              onClick={() => setCollectionModal(true)}
            >
              <FolderPlus className="h-3.5 w-3.5" />
            </Button>
          </div>

          <div className="max-h-[520px] divide-y divide-border overflow-y-auto">
            {sideTab === "Saved" ? (
              savedRequests.length === 0 ? (
                <p className="p-4 text-xs text-text-muted">No saved requests yet.</p>
              ) : (
                savedRequests.map((req) => (
                  <div
                    key={req.id}
                    className="flex items-center justify-between gap-2 px-3 py-2.5 hover:bg-surface-hover"
                  >
                    <button
                      type="button"
                      onClick={() => loadSaved(req)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="flex items-center gap-1.5">
                        <Badge
                          tone={
                            req.method === "DELETE"
                              ? "fail"
                              : req.method === "POST"
                                ? "pass"
                                : "info"
                          }
                        >
                          {req.method}
                        </Badge>
                        <span className="truncate text-xs font-medium text-text">{req.name}</span>
                      </div>
                      <p className="mt-0.5 truncate font-mono text-[10.5px] text-text-muted">
                        {req.url}
                      </p>
                    </button>
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Delete ${req.name}`}
                      onClick={() => {
                        if (!accessToken) return;
                        void apiTestingClient
                          .deleteSavedRequest(accessToken, req.id)
                          .then(loadWorkspace);
                      }}
                    >
                      <Trash2 className="h-3 w-3 text-text-muted" />
                    </Button>
                  </div>
                ))
              )
            ) : history.length === 0 ? (
              <p className="p-4 text-xs text-text-muted">No request history yet.</p>
            ) : (
              history.map((h) => (
                <div key={h.id} className="space-y-0.5 px-3 py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-[10px] text-text-muted">{h.method}</span>
                      <Badge tone={h.status_code && h.status_code < 400 ? "pass" : "fail"}>
                        {h.status_code ?? "ERR"}
                      </Badge>
                    </div>
                    <span className="font-mono text-[10px] text-text-muted">
                      {h.response_time_ms}ms
                    </span>
                  </div>
                  <p className="truncate font-mono text-[10.5px] text-text-secondary">{h.url}</p>
                </div>
              ))
            )}
          </div>
        </Card>

        {/* Main Request Builder & Response Viewer */}
        <div className="space-y-4 lg:col-span-9">
          <Card className="space-y-3 p-4">
            <div className="flex flex-col gap-2 sm:flex-row">
              <Select
                aria-label="HTTP method"
                value={method}
                onChange={(e) => setMethod(e.target.value as HttpMethod)}
                containerClassName="w-full sm:w-28"
                options={[
                  { value: "GET", label: "GET" },
                  { value: "POST", label: "POST" },
                  { value: "PUT", label: "PUT" },
                  { value: "PATCH", label: "PATCH" },
                  { value: "DELETE", label: "DELETE" },
                ]}
              />
              <Input
                aria-label="Request URL"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="/api/items or https://api.example.org/health"
                containerClassName="flex-1"
                className="font-mono"
              />
              <Button
                variant="primary"
                disabled={sending || !projectId}
                leftIcon={<Send className="h-3.5 w-3.5" />}
                onClick={() => void handleSend()}
              >
                {sending ? "Sending…" : "Send"}
              </Button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
              <div className="flex flex-wrap gap-1">
                {(["Params", "Headers", "Auth", "Body", "Assertions"] as ReqTab[]).map((tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setReqTab(tab)}
                    className={cn(
                      "rounded-md px-2.5 py-1 text-xs font-medium",
                      reqTab === tab
                        ? "bg-surface-active text-text"
                        : "text-text-secondary hover:text-text",
                    )}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-1.5">
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={<Save className="h-3 w-3" />}
                  onClick={() => setSaveModal(true)}
                >
                  Save
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={<ShieldCheck className="h-3 w-3" />}
                  onClick={() => setCaseModal(true)}
                >
                  Save as Test Case
                </Button>
              </div>
            </div>

            {reqTab === "Params" && (
              <Textarea
                label="Query Parameters (JSON)"
                rows={4}
                className="font-mono text-[11px]"
                value={paramsText}
                onChange={(e) => setParamsText(e.target.value)}
              />
            )}
            {reqTab === "Headers" && (
              <Textarea
                label="Request Headers (JSON)"
                rows={4}
                className="font-mono text-[11px]"
                value={headersText}
                onChange={(e) => setHeadersText(e.target.value)}
              />
            )}
            {reqTab === "Auth" && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Select
                  label="Auth Type"
                  value={auth.type}
                  onChange={(e) =>
                    setAuth((a) => ({ ...a, type: e.target.value as ApiAuthConfig["type"] }))
                  }
                  options={[
                    { value: "none", label: "No Auth" },
                    { value: "bearer", label: "Bearer Token" },
                    { value: "api_key", label: "API Key Header" },
                  ]}
                />
                {auth.type === "bearer" && (
                  <Input
                    label="Bearer Token (never saved in DB history)"
                    type="password"
                    value={auth.token ?? ""}
                    onChange={(e) => setAuth((a) => ({ ...a, token: e.target.value }))}
                    containerClassName="sm:col-span-2"
                  />
                )}
                {auth.type === "api_key" && (
                  <>
                    <Input
                      label="Header Name"
                      value={auth.header_name ?? "X-API-Key"}
                      onChange={(e) => setAuth((a) => ({ ...a, header_name: e.target.value }))}
                    />
                    <Input
                      label="API Key Value"
                      type="password"
                      value={auth.value ?? ""}
                      onChange={(e) => setAuth((a) => ({ ...a, value: e.target.value }))}
                    />
                  </>
                )}
              </div>
            )}
            {reqTab === "Body" && (
              <Textarea
                label="JSON Request Body"
                rows={5}
                className="font-mono text-[11px]"
                placeholder='{ "name": "Widget" }'
                value={bodyText}
                onChange={(e) => setBodyText(e.target.value)}
              />
            )}
            {reqTab === "Assertions" && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-text-muted">Assertions ({assertions.length})</span>
                  <div className="flex items-center gap-2">
                    <Input
                      aria-label="Timeout seconds"
                      type="number"
                      min={1}
                      max={30}
                      value={timeoutSec}
                      onChange={(e) => setTimeoutSec(e.target.value)}
                      containerClassName="w-20"
                    />
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<Plus className="h-3 w-3" />}
                      onClick={() =>
                        setAssertions((prev) => [
                          ...prev,
                          { field: "json_key", operator: "exists", expected: "id" },
                        ])
                      }
                    >
                      Add
                    </Button>
                  </div>
                </div>
                {assertions.map((rule, idx) => (
                  <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                    <Select
                      value={rule.field}
                      onChange={(e) =>
                        setAssertions((prev) =>
                          prev.map((r, i) =>
                            i === idx
                              ? { ...r, field: e.target.value as ApiAssertionRule["field"] }
                              : r,
                          ),
                        )
                      }
                      containerClassName="sm:col-span-4"
                      options={[
                        { value: "status_code", label: "HTTP Status Code" },
                        { value: "response_time_ms", label: "Response Time (ms)" },
                        { value: "json_key", label: "JSON Field" },
                        { value: "content_type", label: "Content Type" },
                        { value: "body_contains", label: "Body Contains" },
                      ]}
                    />
                    <Select
                      value={rule.operator}
                      onChange={(e) =>
                        setAssertions((prev) =>
                          prev.map((r, i) =>
                            i === idx
                              ? { ...r, operator: e.target.value as ApiAssertionRule["operator"] }
                              : r,
                          ),
                        )
                      }
                      containerClassName="sm:col-span-2"
                      options={[
                        { value: "eq", label: "equals" },
                        { value: "lt", label: "<" },
                        { value: "exists", label: "exists" },
                        { value: "contains", label: "contains" },
                      ]}
                    />
                    <Input
                      placeholder="expected / json.path"
                      value={String(rule.expected ?? "")}
                      onChange={(e) =>
                        setAssertions((prev) =>
                          prev.map((r, i) => (i === idx ? { ...r, expected: e.target.value } : r)),
                        )
                      }
                      containerClassName="sm:col-span-3"
                      className="font-mono"
                    />
                    <Input
                      placeholder="value (for json_key eq)"
                      value={rule.value ?? ""}
                      onChange={(e) =>
                        setAssertions((prev) =>
                          prev.map((r, i) => (i === idx ? { ...r, value: e.target.value } : r)),
                        )
                      }
                      containerClassName="sm:col-span-2"
                      className="font-mono"
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label="Remove assertion"
                      onClick={() => setAssertions((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-text-muted" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Response Viewer */}
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2">
              <div className="flex gap-1">
                {(["Body", "Headers", "Assertions"] as ResTab[]).map((tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setResTab(tab)}
                    className={cn(
                      "rounded px-2.5 py-1 text-xs font-medium",
                      resTab === tab
                        ? "bg-surface-active text-text"
                        : "text-text-secondary hover:text-text",
                    )}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              {result && (
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <Badge tone={result.status_code && result.status_code < 400 ? "pass" : "fail"}>
                    {result.status_code ? `HTTP ${result.status_code}` : "BLOCKED / ERR"}
                  </Badge>
                  <span className="font-mono tabular-nums text-text-secondary">
                    {result.response_time_ms} ms
                  </span>
                  <span className="font-mono tabular-nums text-text-secondary">
                    {formatBytes(result.response_size_bytes)}
                  </span>
                  {result.truncated && <Badge tone="warn">Truncated 1 MiB</Badge>}
                </div>
              )}
            </div>

            <div className="p-4">
              {!result ? (
                <p className="py-6 text-center text-xs text-text-muted">
                  Send a request to inspect formatted JSON, response headers, timing, size, and
                  assertion results.
                </p>
              ) : resTab === "Body" ? (
                <pre className="max-h-72 overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text">
                  {result.formatted_json !== null
                    ? JSON.stringify(result.formatted_json, null, 2)
                    : result.body_text || result.error_message || "(empty body)"}
                </pre>
              ) : resTab === "Headers" ? (
                <pre className="max-h-72 overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text">
                  {JSON.stringify(result.response_headers, null, 2)}
                </pre>
              ) : (
                <div className="space-y-2">
                  {result.assertions.map((a, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between gap-3 rounded-md border border-border bg-surface/40 px-3 py-2 text-xs"
                    >
                      <div className="flex items-center gap-2">
                        {a.passed ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-status-pass" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5 text-status-fail" />
                        )}
                        <span className="font-mono text-text">{a.field}</span>
                        <span className="text-text-muted">{a.operator}</span>
                        <span className="font-mono text-text-secondary">
                          {String(a.expected ?? "")}
                        </span>
                      </div>
                      <span className="truncate font-mono text-[11px] text-text-muted">
                        actual: {String(a.actual ?? "")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      <Modal
        open={collectionModal}
        onClose={() => setCollectionModal(false)}
        title="New API Collection"
        footer={
          <>
            <Button variant="secondary" onClick={() => setCollectionModal(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                if (!accessToken || !projectId || !collectionName.trim()) return;
                void apiTestingClient
                  .createCollection(accessToken, projectId, collectionName.trim())
                  .then(() => {
                    setCollectionModal(false);
                    setCollectionName("");
                    notify({ tone: "pass", title: "Collection created" });
                    return loadWorkspace();
                  });
              }}
            >
              Create
            </Button>
          </>
        }
      >
        <Input
          label="Collection Name"
          value={collectionName}
          onChange={(e) => setCollectionName(e.target.value)}
          placeholder="Auth Endpoints"
        />
      </Modal>

      <Modal
        open={saveModal}
        onClose={() => setSaveModal(false)}
        title="Save API Request"
        footer={
          <>
            <Button variant="secondary" onClick={() => setSaveModal(false)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void handleSaveRequest()}>
              Save Request
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <Input
            label="Request Name"
            value={saveName}
            onChange={(e) => setSaveName(e.target.value)}
            placeholder="Health Check"
          />
          <Select
            label="Collection"
            value={saveCollectionId}
            onChange={(e) => setSaveCollectionId(e.target.value)}
            options={[
              { value: "", label: "No Collection" },
              ...collections.map((c) => ({ value: c.id, label: c.name })),
            ]}
          />
        </div>
      </Modal>

      <Modal
        open={caseModal}
        onClose={() => setCaseModal(false)}
        title="Save as Reusable Automated Test Case"
        footer={
          <>
            <Button variant="secondary" onClick={() => setCaseModal(false)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void handleConvertToCase()}>
              Create Test Case
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <Input
            label="Test Case Title"
            value={caseTitle}
            onChange={(e) => setCaseTitle(e.target.value)}
            placeholder="GET /health returns healthy JSON"
          />
          <Select
            label="Target Suite"
            value={caseSuiteId}
            onChange={(e) => setCaseSuiteId(e.target.value)}
            options={[
              { value: "", label: "Ungrouped" },
              ...suites.map((s) => ({ value: s.id, label: s.name })),
            ]}
          />
        </div>
      </Modal>
    </div>
  );
}
