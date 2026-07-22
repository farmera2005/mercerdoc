import { useEffect, useState, type FormEvent } from "react";

import { api, ApiError } from "../api/client";
import { isAdmin, useAuth } from "../context/AuthContext";
import type { FileTemplate } from "../types";

export function FileTemplates() {
  const { user } = useAuth();
  const [templates, setTemplates] = useState<FileTemplate[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [sectionTitlesText, setSectionTitlesText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function loadTemplates() {
    try {
      const data = await api.get<FileTemplate[]>("/file-templates");
      setTemplates(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load templates");
    }
  }

  useEffect(() => {
    loadTemplates();
  }, []);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const section_titles = sectionTitlesText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    if (section_titles.length === 0) {
      setError("Add at least one section title, one per line.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/file-templates", { name, description: description || null, section_titles });
      setName("");
      setDescription("");
      setSectionTitlesText("");
      setShowForm(false);
      await loadTemplates();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create template");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(templateId: string) {
    if (!window.confirm("Delete this template? Files already created from it are unaffected.")) return;
    setError(null);
    try {
      await api.delete(`/file-templates/${templateId}`);
      await loadTemplates();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete template");
    }
  }

  return (
    <div>
      <div className="page-header">
        <h1>File templates</h1>
        <button className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
          {showForm ? "Cancel" : "New template"}
        </button>
      </div>
      <p className="text-muted">
        A template pre-fills a new file's sections. Pick one when creating a file to skip adding each
        section by hand.
      </p>

      {error && <div className="error-banner">{error}</div>}

      {showForm && (
        <div className="card">
          <h2>New template</h2>
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label htmlFor="template-name">Name</label>
              <input
                id="template-name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Real Estate Property"
              />
            </div>
            <div className="form-group">
              <label htmlFor="template-description">Description</label>
              <input
                id="template-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label htmlFor="template-sections">Sections (one per line, in order)</label>
              <textarea
                id="template-sections"
                required
                rows={5}
                value={sectionTitlesText}
                onChange={(e) => setSectionTitlesText(e.target.value)}
                placeholder={"Deeds\nCorrespondence\nSurveys\nTitle Insurance"}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Creating..." : "Create template"}
            </button>
          </form>
        </div>
      )}

      {templates.length === 0 && !showForm && (
        <div className="empty-state">No templates yet. Create one to speed up setting up new files.</div>
      )}

      {templates.map((template) => (
        <div className="card" key={template.id}>
          <div className="page-header" style={{ marginBottom: template.description ? "0.25rem" : "0.6rem" }}>
            <h2 style={{ margin: 0 }}>{template.name}</h2>
            {isAdmin(user) && (
              <button className="btn btn-danger" onClick={() => handleDelete(template.id)}>
                Delete
              </button>
            )}
          </div>
          {template.description && <p className="text-muted">{template.description}</p>}
          <div>
            {template.section_titles.map((title) => (
              <span key={title} className="tag">
                {title}
              </span>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
