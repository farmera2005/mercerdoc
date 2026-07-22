import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { canEdit, isAdmin, useAuth } from "../context/AuthContext";
import type { Cabinet, CabinetAccessEntry, CabinetFile, FileTemplate, User } from "../types";

export function CabinetDetail() {
  const { cabinetId } = useParams<{ cabinetId: string }>();
  const { user } = useAuth();
  const [cabinet, setCabinet] = useState<Cabinet | null>(null);
  const [files, setFiles] = useState<CabinetFile[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [showAccess, setShowAccess] = useState(false);

  async function loadCabinet() {
    if (!cabinetId) return;
    try {
      const data = await api.get<Cabinet>(`/cabinets/${cabinetId}`);
      setCabinet(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load cabinet");
    }
  }

  async function loadFiles() {
    if (!cabinetId) return;
    try {
      const data = await api.get<CabinetFile[]>(`/cabinets/${cabinetId}/files`);
      setFiles(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load files");
    }
  }

  useEffect(() => {
    loadCabinet();
    loadFiles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cabinetId]);

  if (error && !cabinet) return <div className="error-banner">{error}</div>;
  if (!cabinet) return <p className="text-muted">Loading...</p>;

  return (
    <div>
      <div className="breadcrumb">
        <Link to="/">Cabinets</Link> / {cabinet.name}
      </div>
      <div className="page-header">
        <div>
          <h1>{cabinet.name}</h1>
          {cabinet.description && <p className="text-muted">{cabinet.description}</p>}
          <span className="tag">{cabinet.storage_type === "smb" ? "network storage" : "local storage"}</span>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          {isAdmin(user) && (
            <button className="btn" onClick={() => setShowAccess((v) => !v)}>
              {showAccess ? "Hide access" : "Manage access"}
            </button>
          )}
          {canEdit(user) && (
            <button className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
              {showForm ? "Cancel" : "New file"}
            </button>
          )}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {showAccess && cabinetId && <AccessManagement cabinetId={cabinetId} />}
      {showForm && cabinetId && (
        <NewFileForm cabinetId={cabinetId} onCreated={() => { setShowForm(false); loadFiles(); }} />
      )}

      {files.length === 0 && !showForm && (
        <div className="empty-state">No files yet in this cabinet.</div>
      )}

      {files.map((file) => (
        <Link key={file.id} to={`/files/${file.id}`} className="card card-link">
          <h2>{file.title}</h2>
          {file.description && <p className="text-muted">{file.description}</p>}
          <div>
            {file.tags.map((tag) => (
              <span key={tag} className="tag">
                {tag}
              </span>
            ))}
          </div>
        </Link>
      ))}
    </div>
  );
}

function NewFileForm({ cabinetId, onCreated }: { cabinetId: string; onCreated: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [templates, setTemplates] = useState<FileTemplate[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .get<FileTemplate[]>("/file-templates")
      .then(setTemplates)
      .catch(() => setTemplates([]));
  }, []);

  const selectedTemplate = templates.find((t) => t.id === templateId);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/cabinets/${cabinetId}/files`, {
        title,
        description: description || null,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        template_id: templateId || undefined,
      });
      onCreated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create file");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h2>New file</h2>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="title">Title</label>
          <input id="title" required value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="form-group">
          <label htmlFor="description">Description</label>
          <textarea
            id="description"
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label htmlFor="tags">Tags (comma separated)</label>
          <input id="tags" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="hr, contracts" />
        </div>
        {templates.length > 0 && (
          <div className="form-group">
            <label htmlFor="template">Start from a template (optional)</label>
            <select id="template" value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
              <option value="">None &mdash; blank file</option>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
            {selectedTemplate && (
              <span className="field-hint">Adds sections: {selectedTemplate.section_titles.join(", ")}</span>
            )}
          </div>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Creating..." : "Create file"}
        </button>
      </form>
    </div>
  );
}

function AccessManagement({ cabinetId }: { cabinetId: string }) {
  const [entries, setEntries] = useState<CabinetAccessEntry[]>([]);
  const [allUsers, setAllUsers] = useState<User[]>([]);
  const [selectedUserId, setSelectedUserId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    try {
      const [access, users] = await Promise.all([
        api.get<CabinetAccessEntry[]>(`/cabinets/${cabinetId}/access`),
        api.get<User[]>("/users"),
      ]);
      setEntries(access);
      setAllUsers(users);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load access list");
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cabinetId]);

  const grantedIds = new Set(entries.map((e) => e.user_id));
  const grantableUsers = allUsers.filter((u) => !grantedIds.has(u.id));

  async function handleGrant(e: FormEvent) {
    e.preventDefault();
    if (!selectedUserId) return;
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/cabinets/${cabinetId}/access`, { user_id: selectedUserId });
      setSelectedUserId("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to grant access");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRevoke(userId: string) {
    setError(null);
    try {
      await api.delete(`/cabinets/${cabinetId}/access/${userId}`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to revoke access");
    }
  }

  return (
    <div className="card">
      <h2>Who can access this cabinet</h2>
      <p className="text-muted">Admins can always access every cabinet, so they aren't listed here.</p>
      {error && <div className="error-banner">{error}</div>}

      {entries.length === 0 && <div className="empty-state">No one else has been granted access yet.</div>}
      {entries.map((entry) => (
        <div className="doc-row" key={entry.user_id}>
          <div className="doc-meta">
            <div className="doc-filename">{entry.full_name}</div>
            <div className="text-muted">{entry.email}</div>
            <span className="tag">{entry.role}</span>
          </div>
          <div className="doc-actions">
            <button className="btn btn-danger" onClick={() => handleRevoke(entry.user_id)}>
              Revoke
            </button>
          </div>
        </div>
      ))}

      {grantableUsers.length > 0 && (
        <form onSubmit={handleGrant} style={{ marginTop: "1rem", display: "flex", gap: "0.5rem", alignItems: "flex-end" }}>
          <div className="form-group" style={{ flex: 1, marginBottom: 0 }}>
            <label htmlFor="grant-user">Grant access to</label>
            <select id="grant-user" value={selectedUserId} onChange={(e) => setSelectedUserId(e.target.value)}>
              <option value="">Choose a user...</option>
              {grantableUsers.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} ({u.email})
                </option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting || !selectedUserId}>
            {submitting ? "Granting..." : "Grant"}
          </button>
        </form>
      )}
    </div>
  );
}
