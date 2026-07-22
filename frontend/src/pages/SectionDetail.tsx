import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, downloadDocument } from "../api/client";
import { DocumentViewerModal } from "../components/DocumentViewerModal";
import { ScanStatusBadge } from "../components/ScanStatusBadge";
import { canEdit, isAdmin, useAuth } from "../context/AuthContext";
import type { Cabinet, CabinetFileDetail, DocumentDetail, DocumentSummary, Section } from "../types";

const ACTIVE_STATUSES = new Set(["pending", "processing"]);

export function SectionDetail() {
  const { sectionId } = useParams<{ sectionId: string }>();
  const { user } = useAuth();
  const [section, setSection] = useState<Section | null>(null);
  const [file, setFile] = useState<CabinetFileDetail | null>(null);
  const [cabinet, setCabinet] = useState<Cabinet | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [viewingDoc, setViewingDoc] = useState<DocumentSummary | null>(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [savingTitle, setSavingTitle] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function loadSection() {
    if (!sectionId) return;
    try {
      const sec = await api.get<Section>(`/sections/${sectionId}`);
      setSection(sec);
      const parentFile = await api.get<CabinetFileDetail>(`/files/${sec.file_id}`);
      setFile(parentFile);
      const parentCabinet = await api.get<Cabinet>(`/cabinets/${parentFile.cabinet_id}`);
      setCabinet(parentCabinet);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load section");
    }
  }

  async function loadDocuments() {
    if (!sectionId) return;
    try {
      const docs = await api.get<DocumentSummary[]>(`/sections/${sectionId}/documents`);
      setDocuments(docs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load documents");
    }
  }

  useEffect(() => {
    loadSection();
    loadDocuments();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sectionId]);

  useEffect(() => {
    const hasActiveScan = documents.some((d) => ACTIVE_STATUSES.has(d.scan_status));
    if (!hasActiveScan) return;
    const interval = setInterval(loadDocuments, 3000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documents]);

  async function handleUpload(e: ChangeEvent<HTMLInputElement>) {
    const selected = e.target.files?.[0];
    if (!selected || !sectionId) return;
    setError(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", selected);
      await api.upload(`/sections/${sectionId}/documents`, formData);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function toggleExpand(doc: DocumentSummary) {
    if (expandedId === doc.id) {
      setExpandedId(null);
      setDetail(null);
      return;
    }
    setExpandedId(doc.id);
    setDetail(null);
    try {
      const full = await api.get<DocumentDetail>(`/sections/${sectionId}/documents/${doc.id}`);
      setDetail(full);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load document detail");
    }
  }

  async function handleRescan(docId: string) {
    if (!sectionId) return;
    try {
      await api.post(`/sections/${sectionId}/documents/${docId}/rescan`);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to trigger rescan");
    }
  }

  async function handleDelete(docId: string) {
    if (!sectionId || !window.confirm("Delete this document? This cannot be undone.")) return;
    try {
      await api.delete(`/sections/${sectionId}/documents/${docId}`);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete document");
    }
  }

  async function handleSaveTitle() {
    if (!sectionId || !titleDraft.trim()) return;
    setSavingTitle(true);
    setError(null);
    try {
      const updated = await api.patch<Section>(`/sections/${sectionId}`, { title: titleDraft.trim() });
      setSection(updated);
      setEditingTitle(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to rename section");
    } finally {
      setSavingTitle(false);
    }
  }

  if (error && !section) return <div className="error-banner">{error}</div>;
  if (!section) return <p className="text-muted">Loading...</p>;

  return (
    <div>
      <div className="breadcrumb">
        <Link to="/">Cabinets</Link>
        {cabinet && (
          <>
            {" / "}
            <Link to={`/cabinets/${cabinet.id}`}>{cabinet.name}</Link>
          </>
        )}
        {file && (
          <>
            {" / "}
            <Link to={`/files/${file.id}`}>{file.title}</Link>
          </>
        )}
        {" / "}
        {section.title}
      </div>

      <div className="page-header">
        {editingTitle ? (
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <input value={titleDraft} onChange={(e) => setTitleDraft(e.target.value)} autoFocus />
            <button className="btn btn-primary" onClick={handleSaveTitle} disabled={savingTitle}>
              {savingTitle ? "Saving..." : "Save"}
            </button>
            <button className="btn" onClick={() => setEditingTitle(false)} disabled={savingTitle}>
              Cancel
            </button>
          </div>
        ) : (
          <h1>
            {section.title}{" "}
            {canEdit(user) && (
              <button
                className="btn"
                onClick={() => {
                  setTitleDraft(section.title);
                  setEditingTitle(true);
                }}
              >
                Edit
              </button>
            )}
          </h1>
        )}
        {canEdit(user) && (
          <div>
            <input
              ref={fileInputRef}
              type="file"
              onChange={handleUpload}
              disabled={uploading}
              style={{ display: "none" }}
              id="file-upload"
            />
            <label htmlFor="file-upload" className="btn btn-primary" style={{ cursor: "pointer" }}>
              {uploading ? "Uploading..." : "Upload document"}
            </label>
          </div>
        )}
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        {documents.length === 0 && <div className="empty-state">No documents in this section yet.</div>}
        {documents.map((doc) => (
          <div key={doc.id}>
            <div className="doc-row">
              <div className="doc-meta">
                <div className="doc-filename" style={{ cursor: "pointer" }} onClick={() => toggleExpand(doc)}>
                  {doc.original_filename}
                </div>
                <div className="text-muted">
                  {(doc.size_bytes / 1024).toFixed(1)} KB &middot;{" "}
                  {new Date(doc.uploaded_at).toLocaleString()}
                </div>
                <div>
                  <ScanStatusBadge status={doc.scan_status} />{" "}
                  {doc.ai_tags.map((tag) => (
                    <span key={tag} className="tag">
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <div className="doc-actions">
                <button className="btn" onClick={() => setViewingDoc(doc)}>
                  View
                </button>
                <button className="btn" onClick={() => downloadDocument(sectionId!, doc.id, doc.original_filename)}>
                  Download
                </button>
                {canEdit(user) && doc.scan_status === "failed" && (
                  <button className="btn" onClick={() => handleRescan(doc.id)}>
                    Retry scan
                  </button>
                )}
                {isAdmin(user) && (
                  <button className="btn btn-danger" onClick={() => handleDelete(doc.id)}>
                    Delete
                  </button>
                )}
              </div>
            </div>
            {expandedId === doc.id && (
              <div style={{ paddingBottom: "0.75rem" }}>
                {doc.scan_status === "failed" && doc.scan_error && (
                  <div className="error-banner">Scan error: {doc.scan_error}</div>
                )}
                {!detail && doc.scan_status === "complete" && <p className="text-muted">Loading details...</p>}
                {detail && (detail.ai_summary || detail.document_type || detail.key_entities.length > 0) && (
                  <div className="ai-summary-block">
                    {detail.document_type && <span className="doc-type-badge">{detail.document_type}</span>}
                    {detail.ai_summary && <p className="ai-summary-text">{detail.ai_summary}</p>}
                    {detail.key_entities.length > 0 && (
                      <div className="key-entities-row">
                        <span className="field-hint">Mentions:</span>{" "}
                        {detail.key_entities.map((entity) => (
                          <span key={entity} className="tag">
                            {entity}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}
                {detail && detail.extracted_text && (
                  <details>
                    <summary className="text-muted" style={{ cursor: "pointer" }}>
                      View extracted text
                    </summary>
                    <pre style={{ whiteSpace: "pre-wrap", fontSize: "0.85rem" }}>{detail.extracted_text}</pre>
                  </details>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      {viewingDoc && sectionId && (
        <DocumentViewerModal
          sectionId={sectionId}
          documentId={viewingDoc.id}
          filename={viewingDoc.original_filename}
          onClose={() => setViewingDoc(null)}
        />
      )}
    </div>
  );
}
