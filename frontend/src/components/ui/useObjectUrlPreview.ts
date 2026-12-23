import { useCallback, useEffect, useRef, useState } from "react";

export interface PreviewArtifactState {
  kind: "image" | "text";
  title: string;
  content: string;
}

/**
 * Manages modal preview state and guarantees URL.revokeObjectURL() cleanup
 * whenever a preview image is replaced, closed, or its host component unmounts.
 */
export function useObjectUrlPreview() {
  const [preview, setPreview] = useState<PreviewArtifactState | null>(null);
  const activeUrlRef = useRef<string | null>(null);

  const revokeCurrent = useCallback(() => {
    if (activeUrlRef.current) {
      URL.revokeObjectURL(activeUrlRef.current);
      activeUrlRef.current = null;
    }
  }, []);

  const showImage = useCallback(
    (title: string, blobUrl: string) => {
      if (activeUrlRef.current && activeUrlRef.current !== blobUrl) {
        URL.revokeObjectURL(activeUrlRef.current);
      }
      activeUrlRef.current = blobUrl;
      setPreview({ kind: "image", title, content: blobUrl });
    },
    [],
  );

  const showText = useCallback(
    (title: string, text: string) => {
      revokeCurrent();
      setPreview({ kind: "text", title, content: text });
    },
    [revokeCurrent],
  );

  const close = useCallback(() => {
    revokeCurrent();
    setPreview(null);
  }, [revokeCurrent]);

  useEffect(() => {
    return () => {
      revokeCurrent();
    };
  }, [revokeCurrent]);

  return { preview, showImage, showText, close };
}

