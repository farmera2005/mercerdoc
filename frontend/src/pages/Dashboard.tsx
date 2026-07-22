import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { canEdit, useAuth } from "../context/AuthContext";
import type { CabinetFile, FileTemplate } from "../types";

export function Dashboard() {
  const { user } = useAuth();
  const [files, setFiles] = useState<CabinetFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  async function loadFiles() {
    setLoading(true);
    try {
      const data = await api.get<CabinetFile[]>("/files");
      setFiles(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load files");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadFiles();
  }, []);

  return (
    <div>
      <div className="page-header">
        <h1>Files</h1>
        {canEdit(user) && (
          <button className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Cancel" : "New file"}
          </button>
        )}
      </div>

      {error && <div className="error-banner">{error}</div>}
      {showForm && <NewFileForm onCreated={() => { setShowForm(false); loadFiles(); }} />}

      {loading && <p className="text-muted">Loading...</p>}
      {!loading && files.length === 0 && (
        <div className="empty-state">No files yet. Create one to get started.</div>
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

function NewFileForm({ onCreated }: { onCreated: () => void }) {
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
      await api.post("/files", {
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
