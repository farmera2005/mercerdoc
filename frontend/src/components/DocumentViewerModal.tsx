import { useEffect, useState } from "react";

import { ApiError, downloadDocument, fetchDocumentBlobUrl } from "../api/client";

const PREVIEWABLE_PREFIXES = ["application/pdf", "image/", "text/"];

function isPreviewable(mimeType: string): boolean {
  return PREVIEWABLE_PREFIXES.some((prefix) => mimeType.startsWith(prefix));
}

export function DocumentViewerModal({
  sectionId,
  documentId,
  filename,
  onClose,
}: {
  sectionId: string;
  documentId: string;
  filename: string;
  onClose: () => void;
}) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [mimeType, setMimeType] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;

    fetchDocumentBlobUrl(sectionId, documentId)
      .then(({ url, mimeType: type }) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setBlobUrl(url);
        setMimeType(type);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load document"));

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [sectionId, documentId]);

  useEffect(() => {
    function handleEscape(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [onClose]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{filename}</h2>
          <button className="btn" onClick={onClose} aria-label="Close">
            Close
          </button>
        </div>
        <div className="modal-body">
          {error && <div className="error-banner">{error}</div>}
          {!error && !blobUrl && <p className="text-muted">Loading...</p>}
          {!error && blobUrl && isPreviewable(mimeType) && (
            <iframe src={blobUrl} title={filename} className="document-viewer-frame" />
          )}
          {!error && blobUrl && !isPreviewable(mimeType) && (
            <div className="empty-state">
              <p>Preview isn't available for this file type ({mimeType || "unknown"}).</p>
              <button className="btn btn-primary" onClick={() => downloadDocument(sectionId, documentId, filename)}>
                Download instead
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
