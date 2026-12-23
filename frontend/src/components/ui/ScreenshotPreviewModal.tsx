import { useEffect, useState } from "react";
import { Download, ZoomIn, ZoomOut } from "lucide-react";
import { Button } from "./Button";
import { Modal } from "./Modal";
import type { PreviewArtifactState } from "./useObjectUrlPreview";

export interface ScreenshotPreviewModalProps {
  preview: PreviewArtifactState | null;
  onClose: () => void;
  className?: string;
}

/**
 * Reusable artifact & screenshot preview modal with Fit/Zoom toggle, keyboard shortcuts
 * ('+' zoom in, '-' zoom out, '0' reset), and download action.
 */
export function ScreenshotPreviewModal({
  preview,
  onClose,
  className = "max-w-4xl",
}: ScreenshotPreviewModalProps) {
  const [zoom, setZoom] = useState(1);

  useEffect(() => {
    setZoom(1);
  }, [preview?.content]);

  useEffect(() => {
    if (!preview || preview.kind !== "image") return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "+" || e.key === "=") {
        setZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))));
      } else if (e.key === "-") {
        setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))));
      } else if (e.key === "0") {
        setZoom(1);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [preview]);

  function handleDownload() {
    if (!preview) return;
    const a = document.createElement("a");
    if (preview.kind === "image") {
      a.href = preview.content;
      a.download = `${preview.title.replace(/[^a-zA-Z0-9._-]/g, "_")}.png`;
      a.click();
    } else {
      const blob = new Blob([preview.content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      a.href = url;
      a.download = `${preview.title.replace(/[^a-zA-Z0-9._-]/g, "_")}.log`;
      a.click();
      URL.revokeObjectURL(url);
    }
  }

  return (
    <Modal
      open={Boolean(preview)}
      onClose={onClose}
      title={preview?.title ?? "Artifact Preview"}
      className={className}
      footer={
        preview ? (
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            {preview.kind === "image" ? (
              <div className="flex items-center gap-1.5">
                <Button
                  variant="secondary"
                  size="sm"
                  aria-label="Zoom out"
                  onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))}
                >
                  <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
                <button
                  type="button"
                  onClick={() => setZoom(1)}
                  className="rounded border border-border bg-bg px-2 py-1 font-mono text-[11px] text-text-secondary hover:text-text"
                  title="Reset zoom (0)"
                >
                  {Math.round(zoom * 100)}%
                </button>
                <Button
                  variant="secondary"
                  size="sm"
                  aria-label="Zoom in"
                  onClick={() => setZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))))}
                >
                  <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            ) : (
              <span className="text-[11px] text-text-secondary">
                {preview.content.split("\n").length} line(s)
              </span>
            )}
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                leftIcon={<Download className="h-3.5 w-3.5" aria-hidden="true" />}
                onClick={handleDownload}
              >
                Download
              </Button>
              <Button variant="primary" size="sm" onClick={onClose}>
                Close
              </Button>
            </div>
          </div>
        ) : undefined
      }
    >
      {preview?.kind === "image" ? (
        <div className="max-h-[65vh] overflow-auto rounded-md border border-border bg-bg p-2">
          <img
            src={preview.content}
            alt={preview.title}
            style={{ width: zoom === 1 ? "100%" : `${Math.round(zoom * 100)}%`, maxWidth: "none" }}
            className="mx-auto block rounded object-contain"
          />
        </div>
      ) : (
        <pre className="max-h-[60vh] overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-[11px] text-text tf-wrap">
          {preview?.content}
        </pre>
      )}
    </Modal>
  );
}

