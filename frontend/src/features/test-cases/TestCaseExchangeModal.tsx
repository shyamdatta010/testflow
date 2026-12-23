import { useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileJson,
  FileSpreadsheet,
  Upload,
  XCircle,
} from "lucide-react";
import { Badge, Button, Card, Modal, Select, useNotification } from "../../components/ui";
import {
  workspaceApi,
  type JsonImportPreviewResult,
  type JsonImportResult,
} from "../../lib/workspaceApi";

interface TestCaseExchangeModalProps {
  open: boolean;
  onClose: () => void;
  accessToken: string | null;
  projectId: string;
  selectedCaseIds: string[];
  isViewer: boolean;
  onImported: () => Promise<void>;
}

function triggerDownload(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function TestCaseExchangeModal({
  open,
  onClose,
  accessToken,
  projectId,
  selectedCaseIds,
  isViewer,
  onImported,
}: TestCaseExchangeModalProps) {
  const { notify } = useNotification();
  const jsonFileRef = useRef<HTMLInputElement>(null);

  const [rawJson, setRawJson] = useState("");
  const [fileName, setFileName] = useState("");
  const [atomic, setAtomic] = useState(true);
  const [duplicateStrategy, setDuplicateStrategy] = useState<"skip" | "create_new">("skip");
  const [preview, setPreview] = useState<JsonImportPreviewResult | null>(null);
  const [importResult, setImportResult] = useState<JsonImportResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleFileSelected(file: File | undefined) {
    if (!file || !accessToken || !projectId) return;
    if (file.size > 2 * 1024 * 1024) {
      notify({
        tone: "fail",
        title: "File too large",
        description: "Import files must be 2 MiB or smaller.",
      });
      return;
    }
    const text = await file.text();
    setFileName(file.name);
    setRawJson(text);
    setImportResult(null);
    setPreview(null);
    setBusy(true);
    try {
      const res = await workspaceApi.previewJsonImport(accessToken, projectId, text);
      setPreview(res);
    } catch (err) {
      notify({
        tone: "fail",
        title: "Validation failed",
        description: err instanceof Error ? err.message : "Malformed JSON file.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handlePreviewText() {
    if (!accessToken || !projectId || !rawJson.trim()) return;
    setBusy(true);
    setImportResult(null);
    try {
      const res = await workspaceApi.previewJsonImport(accessToken, projectId, rawJson);
      setPreview(res);
    } catch (err) {
      notify({
        tone: "fail",
        title: "Validation failed",
        description: err instanceof Error ? err.message : "Malformed JSON payload.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleCommitImport() {
    if (!accessToken || !projectId || !rawJson.trim()) return;
    setBusy(true);
    try {
      const outcome = await workspaceApi.importJson(accessToken, projectId, rawJson, {
        atomic,
        duplicate_strategy: duplicateStrategy,
      });
      setImportResult(outcome.result);
      if (outcome.ok) {
        notify({
          tone: outcome.result.failed_count > 0 ? "warn" : "pass",
          title: `Imported ${outcome.result.imported_count} test case(s)`,
          description: `${outcome.result.skipped_count} duplicate(s) skipped · ${outcome.result.failed_count} error(s).`,
        });
        await onImported();
      } else {
        notify({
          tone: "fail",
          title: "Atomic import rolled back",
          description: `${outcome.result.failed_count} invalid case(s); zero records saved.`,
        });
      }
    } catch (err) {
      notify({
        tone: "fail",
        title: "JSON import failed",
        description: err instanceof Error ? err.message : "Unable to import JSON.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleExport(kind: "json_all" | "json_bulk" | "tpl_json" | "tpl_csv") {
    if (!accessToken || !projectId) return;
    try {
      if (kind === "json_all") {
        const body = await workspaceApi.exportProjectJson(accessToken, projectId);
        triggerDownload(body, "test-cases.json", "application/json");
        notify({ tone: "pass", title: "Exported test-cases.json (secrets scrubbed)" });
      } else if (kind === "json_bulk") {
        const body = await workspaceApi.exportBulkJson(accessToken, projectId, selectedCaseIds);
        triggerDownload(body, "selected-test-cases.json", "application/json");
        notify({
          tone: "pass",
          title: `Exported ${selectedCaseIds.length} selected test case(s)`,
        });
      } else if (kind === "tpl_json") {
        const body = await workspaceApi.downloadJsonTemplate();
        triggerDownload(body, "testflow-cases-template.json", "application/json");
        notify({ tone: "pass", title: "Downloaded JSON template (v1.0)" });
      } else {
        const body = await workspaceApi.downloadCsvTemplate();
        triggerDownload(body, "testflow-cases-template.csv", "text/csv");
        notify({ tone: "pass", title: "Downloaded CSV template" });
      }
    } catch (err) {
      notify({
        tone: "fail",
        title: "Download failed",
        description: err instanceof Error ? err.message : "Unable to download file.",
      });
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="JSON Import / Export & Templates (v1.0)"
      description="Versioned JSON schema preserving manual, API, and web automation steps, timeouts & assertions. Credentials and tokens are scrubbed automatically."
      className="max-w-3xl"
    >
      <div className="space-y-4">
        {/* Export & Template Bar */}
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-border bg-surface/50 p-3">
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<FileJson className="h-3.5 w-3.5" />}
            onClick={() => void handleExport("json_all")}
          >
            Export All JSON
          </Button>
          {selectedCaseIds.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<FileJson className="h-3.5 w-3.5" />}
              onClick={() => void handleExport("json_bulk")}
            >
              Export Selected ({selectedCaseIds.length})
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            leftIcon={<Upload className="h-3.5 w-3.5" />}
            onClick={() => void handleExport("tpl_json")}
          >
            JSON Template
          </Button>
          <Button
            variant="ghost"
            size="sm"
            leftIcon={<FileSpreadsheet className="h-3.5 w-3.5" />}
            onClick={() => void handleExport("tpl_csv")}
          >
            CSV Template
          </Button>
        </div>

        {/* JSON Import & Preview */}
        {!isViewer && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <input
                  ref={jsonFileRef}
                  type="file"
                  accept=".json,application/json"
                  className="hidden"
                  onChange={(e) => {
                    void handleFileSelected(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busy}
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() => jsonFileRef.current?.click()}
                >
                  Choose JSON File
                </Button>
                {fileName && (
                  <span className="font-mono text-[11px] text-text-muted">{fileName}</span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-1.5 text-xs text-text-secondary">
                  <input
                    type="checkbox"
                    checked={atomic}
                    onChange={(e) => setAtomic(e.target.checked)}
                    className="h-3.5 w-3.5 accent-white"
                  />
                  Atomic (all-or-nothing)
                </label>
                <Select
                  value={duplicateStrategy}
                  onChange={(e) => setDuplicateStrategy(e.target.value as "skip" | "create_new")}
                  containerClassName="w-40"
                  options={[
                    { value: "skip", label: "Duplicates: Skip" },
                    { value: "create_new", label: "Duplicates: Create New" },
                  ]}
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={busy || !rawJson.trim()}
                onClick={() => void handlePreviewText()}
              >
                Preview & Validate
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={busy || !preview || (atomic && preview.invalid_count > 0)}
                onClick={() => void handleCommitImport()}
              >
                {busy ? "Working…" : "Commit JSON Import"}
              </Button>
            </div>

            {preview && (
              <Card className="space-y-2.5 p-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Badge tone="neutral">Total: {preview.total_in_file}</Badge>
                  <Badge tone="pass">Valid: {preview.valid_count}</Badge>
                  <Badge tone="warn">Duplicates: {preview.duplicate_count}</Badge>
                  <Badge tone={preview.invalid_count > 0 ? "fail" : "neutral"}>
                    Invalid: {preview.invalid_count}
                  </Badge>
                  <span className="ml-auto font-mono text-[10px] text-text-muted">
                    schema v{preview.schema_version}
                  </span>
                </div>

                {preview.warnings.length > 0 && (
                  <div className="rounded border border-status-warn/30 bg-status-warn/10 p-2 text-[11px] text-status-warn">
                    <div className="flex items-center gap-1.5 font-medium">
                      <AlertTriangle className="h-3.5 w-3.5" /> Secret Scrubbing / Warnings
                    </div>
                    <ul className="mt-1 list-disc pl-4">
                      {preview.warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="max-h-56 overflow-y-auto rounded border border-border">
                  <table className="w-full text-left text-[11px]">
                    <thead className="sticky top-0 bg-surface text-text-muted">
                      <tr>
                        <th className="px-2 py-1.5">#</th>
                        <th className="px-2 py-1.5">Title</th>
                        <th className="px-2 py-1.5">Type</th>
                        <th className="px-2 py-1.5">Status</th>
                        <th className="px-2 py-1.5">Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {preview.items.map((item) => (
                        <tr key={item.index}>
                          <td className="px-2 py-1.5 font-mono text-text-muted">{item.index}</td>
                          <td className="px-2 py-1.5 text-text">{item.title || "—"}</td>
                          <td className="px-2 py-1.5 font-mono text-text-muted">
                            {item.type || "—"}
                          </td>
                          <td className="px-2 py-1.5">
                            <Badge
                              tone={
                                item.status === "valid"
                                  ? "pass"
                                  : item.status === "duplicate"
                                    ? "warn"
                                    : "fail"
                              }
                            >
                              {item.status}
                            </Badge>
                          </td>
                          <td className="px-2 py-1.5 text-text-secondary">
                            {item.reason || "Ready to import"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}

            {importResult && (
              <div
                className={`rounded-md border p-3 text-xs ${
                  importResult.failed_count > 0 && importResult.atomic
                    ? "border-status-fail/40 bg-status-fail/10 text-status-fail"
                    : "border-status-pass/40 bg-status-pass/10 text-text"
                }`}
              >
                <div className="flex items-center gap-1.5 font-medium">
                  {importResult.failed_count > 0 && importResult.atomic ? (
                    <XCircle className="h-4 w-4" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 text-status-pass" />
                  )}
                  Import Summary — Imported: {importResult.imported_count} · Skipped:{" "}
                  {importResult.skipped_count} · Errors: {importResult.failed_count}
                </div>
                {importResult.created_codes.length > 0 && (
                  <p className="mt-1 font-mono text-[11px] text-text-secondary">
                    Created: {importResult.created_codes.join(", ")}
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}
