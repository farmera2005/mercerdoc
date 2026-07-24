import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { CustomFieldsFormGroup } from "../components/CustomFieldInputs";
import { canEdit, isAdmin, useAuth } from "../context/AuthContext";
import type { Cabinet, CabinetFile, CabinetFileDetail, CustomField } from "../types";

export function FileDetail() {
  const { fileId } = useParams<{ fileId: string }>();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [file, setFile] = useState<CabinetFileDetail | null>(null);
  const [cabinet, setCabinet] = useState<Cabinet | null>(null);
  const [customFields, setCustomFields] = useState<CustomField[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [showEdit, setShowEdit] = useState(false);

  async function loadFile() {
    if (!fileId) return;
    try {
      const data = await api.get<CabinetFileDetail>(`/files/${fileId}`);
      setFile(data);
      const parentCabinet = await api.get<Cabinet>(`/cabinets/${data.cabinet_id}`);
      setCabinet(parentCabinet);
      const fields = await api.get<CustomField[]>(`/cabinets/${data.cabinet_id}/custom-fields`);
      setCustomFields(fields);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load file");
    }
  }

  useEffect(() => {
    loadFile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fileId]);

  async function handleDeleteFile() {
    if (!fileId || !window.confirm("Delete this file and everything in it? This cannot be undone.")) return;
    try {
      await api.delete(`/files/${fileId}`);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete file");
    }
  }

  if (error) return <div className="error-banner">{error}</div>;
  if (!file) return <p className="text-muted">Loading...</p>;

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
        {" / "}
        {file.title}
      </div>
      <div className="page-header">
        <div>
          <h1>{file.title}</h1>
          {file.description && <p className="text-muted">{file.description}</p>}
          <div>
            {file.tags.map((tag) => (
              <span key={tag} className="tag">
                {tag}
              </span>
            ))}
          </div>
          {customFields.length > 0 && (
            <dl className="custom-field-list">
              {customFields.map((field) => (
                <div key={field.id} className="custom-field-row">
                  <dt className="text-muted">{field.label}</dt>
                  <dd>{file.custom_field_values[field.id] || <span className="text-muted">&mdash;</span>}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          {canEdit(user) && (
            <button className="btn" onClick={() => setShowEdit((v) => !v)}>
              {showEdit ? "Cancel" : "Edit file"}
            </button>
          )}
          {canEdit(user) && (
            <button className="btn" onClick={() => setShowForm((v) => !v)}>
              {showForm ? "Cancel" : "New section"}
            </button>
          )}
          {isAdmin(user) && (
            <button className="btn btn-danger" onClick={handleDeleteFile}>
              Delete file
            </button>
          )}
        </div>
      </div>

      {showEdit && (
        <EditFileForm
          file={file}
          customFields={customFields}
          onCancel={() => setShowEdit(false)}
          onSaved={(updated) => {
            setFile({ ...updated, sections: file.sections });
            setShowEdit(false);
          }}
        />
      )}
      {showForm && fileId && (
        <NewSectionForm
          fileId={fileId}
          nextPosition={file.sections.length}
          onCreated={() => {
            setShowForm(false);
            loadFile();
          }}
        />
      )}

      {file.sections.length === 0 && (
        <div className="empty-state">No sections yet. Add a section to start uploading documents.</div>
      )}

      {file.sections.map((section) => (
        <Link key={section.id} to={`/sections/${section.id}`} className="card card-link section-block">
          <h2>{section.title}</h2>
        </Link>
      ))}
    </div>
  );
}

function EditFileForm({
  file,
  customFields,
  onCancel,
  onSaved,
}: {
  file: CabinetFileDetail;
  customFields: CustomField[];
  onCancel: () => void;
  onSaved: (updated: CabinetFile) => void;
}) {
  const [title, setTitle] = useState(file.title);
  const [description, setDescription] = useState(file.description ?? "");
  const [tags, setTags] = useState(file.tags.join(", "));
  const [customFieldValues, setCustomFieldValues] = useState<Record<string, string>>(file.custom_field_values);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const updated = await api.patch<CabinetFile>(`/files/${file.id}`, {
        title,
        description: description || null,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        custom_field_values: customFieldValues,
      });
      onSaved(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save file");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h2>Edit file</h2>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="file-title">Title</label>
          <input id="file-title" required value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="form-group">
          <label htmlFor="file-description">Description</label>
          <textarea
            id="file-description"
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label htmlFor="file-tags">Tags (comma separated)</label>
          <input id="file-tags" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="hr, contracts" />
        </div>
        <CustomFieldsFormGroup
          fields={customFields}
          values={customFieldValues}
          onChange={(fieldId, value) => setCustomFieldValues((prev) => ({ ...prev, [fieldId]: value }))}
        />
        <div className="doc-actions">
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Saving..." : "Save"}
          </button>
          <button type="button" className="btn" onClick={onCancel} disabled={submitting}>
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}

function NewSectionForm({
  fileId,
  nextPosition,
  onCreated,
}: {
  fileId: string;
  nextPosition: number;
  onCreated: () => void;
}) {
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/files/${fileId}/sections`, { title, position: nextPosition });
      onCreated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create section");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h2>New section</h2>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="section-title">Section title</label>
          <input
            id="section-title"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Correspondence, Deeds, Invoices"
          />
        </div>
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Creating..." : "Create section"}
        </button>
      </form>
    </div>
  );
}
