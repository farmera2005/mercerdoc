import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { CustomFieldsFormGroup } from "../components/CustomFieldInputs";
import { canEdit, isAdmin, useAuth } from "../context/AuthContext";
import type { Cabinet, CabinetAccessEntry, CabinetFile, CustomField, CustomFieldType, FileTemplate, User } from "../types";

const CUSTOM_FIELD_TYPES: CustomFieldType[] = ["text", "number", "date", "dropdown"];

export function CabinetDetail() {
  const { cabinetId } = useParams<{ cabinetId: string }>();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [cabinet, setCabinet] = useState<Cabinet | null>(null);
  const [files, setFiles] = useState<CabinetFile[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [showAccess, setShowAccess] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [showDelete, setShowDelete] = useState(false);
  const [showFields, setShowFields] = useState(false);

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
            <button className="btn" onClick={() => setShowEdit((v) => !v)}>
              {showEdit ? "Cancel" : "Edit cabinet"}
            </button>
          )}
          {isAdmin(user) && (
            <button className="btn" onClick={() => setShowAccess((v) => !v)}>
              {showAccess ? "Hide access" : "Manage access"}
            </button>
          )}
          {isAdmin(user) && (
            <button className="btn" onClick={() => setShowFields((v) => !v)}>
              {showFields ? "Hide custom fields" : "Custom fields"}
            </button>
          )}
          {canEdit(user) && (
            <button className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
              {showForm ? "Cancel" : "New file"}
            </button>
          )}
          {isAdmin(user) && (
            <button className="btn btn-danger" onClick={() => setShowDelete((v) => !v)}>
              {showDelete ? "Cancel" : "Delete cabinet"}
            </button>
          )}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {showEdit && (
        <EditCabinetForm
          cabinet={cabinet}
          onCancel={() => setShowEdit(false)}
          onSaved={(updated) => {
            setCabinet(updated);
            setShowEdit(false);
          }}
        />
      )}
      {showDelete && (
        <DeleteCabinetForm
          cabinet={cabinet}
          onCancel={() => setShowDelete(false)}
          onDeleted={() => navigate("/")}
        />
      )}
      {showFields && cabinetId && <CustomFieldsManagement cabinetId={cabinetId} />}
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

function EditCabinetForm({
  cabinet,
  onCancel,
  onSaved,
}: {
  cabinet: Cabinet;
  onCancel: () => void;
  onSaved: (updated: Cabinet) => void;
}) {
  const [name, setName] = useState(cabinet.name);
  const [description, setDescription] = useState(cabinet.description ?? "");
  const [smbServer, setSmbServer] = useState(cabinet.smb_server ?? "");
  const [smbShare, setSmbShare] = useState(cabinet.smb_share ?? "");
  const [smbPath, setSmbPath] = useState(cabinet.smb_path ?? "");
  const [smbDomain, setSmbDomain] = useState(cabinet.smb_domain ?? "");
  const [smbUsername, setSmbUsername] = useState(cabinet.smb_username ?? "");
  const [smbPassword, setSmbPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isSmb = cabinet.storage_type === "smb";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = { name, description: description || null };
      if (isSmb) {
        payload.smb_server = smbServer;
        payload.smb_share = smbShare;
        payload.smb_path = smbPath || null;
        payload.smb_domain = smbDomain || null;
        payload.smb_username = smbUsername;
        if (smbPassword) payload.smb_password = smbPassword;
      }
      const updated = await api.patch<Cabinet>(`/cabinets/${cabinet.id}`, payload);
      onSaved(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save cabinet");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h2>Edit cabinet</h2>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="cabinet-name">Name</label>
          <input id="cabinet-name" required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="form-group">
          <label htmlFor="cabinet-description">Description</label>
          <textarea
            id="cabinet-description"
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
        {isSmb ? (
          <>
            <div className="warning-banner">
              Changing the server, share, or folder points this cabinet at a different physical location.
              Documents already uploaded stay where they are &mdash; they won't move automatically, so they
              may become unreadable until you either change these settings back or move the files yourself
              on the file server.
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-server">Server address</label>
              <input
                id="edit-smb-server"
                required
                value={smbServer}
                onChange={(e) => setSmbServer(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-share">Share name</label>
              <input id="edit-smb-share" required value={smbShare} onChange={(e) => setSmbShare(e.target.value)} />
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-path">Folder within the share (optional)</label>
              <input id="edit-smb-path" value={smbPath} onChange={(e) => setSmbPath(e.target.value)} />
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-domain">Domain (optional)</label>
              <input id="edit-smb-domain" value={smbDomain} onChange={(e) => setSmbDomain(e.target.value)} />
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-username">Username</label>
              <input
                id="edit-smb-username"
                required
                value={smbUsername}
                onChange={(e) => setSmbUsername(e.target.value)}
                autoComplete="off"
              />
            </div>
            <div className="form-group">
              <label htmlFor="edit-smb-password">New password (optional)</label>
              <input
                id="edit-smb-password"
                type="password"
                value={smbPassword}
                onChange={(e) => setSmbPassword(e.target.value)}
                placeholder="Leave blank to keep the current password"
                autoComplete="new-password"
              />
              <span className="field-hint">
                The connection is re-tested with these settings before they're saved.
              </span>
            </div>
          </>
        ) : (
          <span className="field-hint">Storage location can't be changed after a cabinet is created.</span>
        )}
        <div className="doc-actions" style={{ marginTop: "0.75rem" }}>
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

function DeleteCabinetForm({
  cabinet,
  onCancel,
  onDeleted,
}: {
  cabinet: Cabinet;
  onCancel: () => void;
  onDeleted: () => void;
}) {
  const [confirmText, setConfirmText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  async function handleDelete() {
    setError(null);
    setDeleting(true);
    try {
      await api.delete(`/cabinets/${cabinet.id}`);
      onDeleted();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete cabinet");
      setDeleting(false);
    }
  }

  return (
    <div className="card">
      <h2>Delete cabinet</h2>
      <div className="warning-banner">
        This permanently deletes <strong>{cabinet.name}</strong> and every file, section, and document
        inside it. This can't be undone.
      </div>
      {error && <div className="error-banner">{error}</div>}
      <div className="form-group">
        <label htmlFor="delete-cabinet-confirm">
          Type <code>{cabinet.name}</code> to confirm
        </label>
        <input
          id="delete-cabinet-confirm"
          value={confirmText}
          onChange={(e) => setConfirmText(e.target.value)}
          autoComplete="off"
        />
      </div>
      <div className="doc-actions">
        <button
          type="button"
          className="btn btn-danger"
          disabled={deleting || confirmText !== cabinet.name}
          onClick={handleDelete}
        >
          {deleting ? "Deleting..." : "Delete permanently"}
        </button>
        <button type="button" className="btn" onClick={onCancel} disabled={deleting}>
          Cancel
        </button>
      </div>
    </div>
  );
}

function NewFileForm({ cabinetId, onCreated }: { cabinetId: string; onCreated: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [templates, setTemplates] = useState<FileTemplate[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [customFields, setCustomFields] = useState<CustomField[]>([]);
  const [customFieldValues, setCustomFieldValues] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .get<FileTemplate[]>("/file-templates")
      .then(setTemplates)
      .catch(() => setTemplates([]));
    api
      .get<CustomField[]>(`/cabinets/${cabinetId}/custom-fields`)
      .then(setCustomFields)
      .catch(() => setCustomFields([]));
  }, [cabinetId]);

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
        custom_field_values: customFieldValues,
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
        <div className="form-group">
          <label htmlFor="template">Start from a template (optional)</label>
          {templates.length > 0 ? (
            <>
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
            </>
          ) : (
            <span className="field-hint">
              No templates yet &mdash; <Link to="/templates">create one</Link> to pre-fill sections.
            </span>
          )}
        </div>
        <CustomFieldsFormGroup
          fields={customFields}
          values={customFieldValues}
          onChange={(fieldId, value) => setCustomFieldValues((prev) => ({ ...prev, [fieldId]: value }))}
        />
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Creating..." : "Create file"}
        </button>
      </form>
    </div>
  );
}

function CustomFieldsManagement({ cabinetId }: { cabinetId: string }) {
  const [fields, setFields] = useState<CustomField[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  async function load() {
    try {
      const data = await api.get<CustomField[]>(`/cabinets/${cabinetId}/custom-fields`);
      setFields(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load custom fields");
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cabinetId]);

  async function handleDelete(fieldId: string) {
    if (
      !window.confirm(
        "Delete this custom field? Values already entered for it on existing files will no longer be shown.",
      )
    )
      return;
    setError(null);
    try {
      await api.delete(`/cabinets/${cabinetId}/custom-fields/${fieldId}`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete field");
    }
  }

  return (
    <div className="card">
      <div className="page-header">
        <h2>Custom fields</h2>
        <button className="btn" onClick={() => setShowForm((v) => !v)}>
          {showForm ? "Cancel" : "Add field"}
        </button>
      </div>
      <p className="text-muted">Every file in this cabinet shares this set of fields to fill in.</p>
      {error && <div className="error-banner">{error}</div>}

      {showForm && (
        <NewCustomFieldForm
          cabinetId={cabinetId}
          nextPosition={fields.length}
          onCreated={() => {
            setShowForm(false);
            load();
          }}
        />
      )}

      {fields.length === 0 && !showForm && <div className="empty-state">No custom fields yet.</div>}

      {fields.map((field) =>
        editingId === field.id ? (
          <EditCustomFieldForm
            key={field.id}
            cabinetId={cabinetId}
            field={field}
            onCancel={() => setEditingId(null)}
            onSaved={() => {
              setEditingId(null);
              load();
            }}
          />
        ) : (
          <div className="doc-row" key={field.id}>
            <div className="doc-meta">
              <div className="doc-filename">{field.label}</div>
              <div>
                <span className="tag">{field.field_type}</span>
                {field.field_type === "dropdown" && (
                  <span className="text-muted"> {field.options.join(", ")}</span>
                )}
              </div>
            </div>
            <div className="doc-actions">
              <button className="btn" onClick={() => setEditingId(field.id)}>
                Edit
              </button>
              <button className="btn btn-danger" onClick={() => handleDelete(field.id)}>
                Delete
              </button>
            </div>
          </div>
        ),
      )}
    </div>
  );
}

function NewCustomFieldForm({
  cabinetId,
  nextPosition,
  onCreated,
}: {
  cabinetId: string;
  nextPosition: number;
  onCreated: () => void;
}) {
  const [label, setLabel] = useState("");
  const [fieldType, setFieldType] = useState<CustomFieldType>("text");
  const [optionsText, setOptionsText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/cabinets/${cabinetId}/custom-fields`, {
        label,
        field_type: fieldType,
        options:
          fieldType === "dropdown"
            ? optionsText
                .split("\n")
                .map((o) => o.trim())
                .filter(Boolean)
            : [],
        position: nextPosition,
      });
      onCreated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create field");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h3>New field</h3>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="new-field-label">Label</label>
          <input
            id="new-field-label"
            required
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="e.g. Case Number"
          />
        </div>
        <div className="form-group">
          <label htmlFor="new-field-type">Type</label>
          <select id="new-field-type" value={fieldType} onChange={(e) => setFieldType(e.target.value as CustomFieldType)}>
            {CUSTOM_FIELD_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        {fieldType === "dropdown" && (
          <div className="form-group">
            <label htmlFor="new-field-options">Options (one per line)</label>
            <textarea
              id="new-field-options"
              required
              rows={3}
              value={optionsText}
              onChange={(e) => setOptionsText(e.target.value)}
              placeholder={"Open\nClosed\nPending"}
            />
          </div>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Creating..." : "Add field"}
        </button>
      </form>
    </div>
  );
}

function EditCustomFieldForm({
  cabinetId,
  field,
  onCancel,
  onSaved,
}: {
  cabinetId: string;
  field: CustomField;
  onCancel: () => void;
  onSaved: () => void;
}) {
  const [label, setLabel] = useState(field.label);
  const [fieldType, setFieldType] = useState<CustomFieldType>(field.field_type);
  const [optionsText, setOptionsText] = useState(field.options.join("\n"));
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.patch(`/cabinets/${cabinetId}/custom-fields/${field.id}`, {
        label,
        field_type: fieldType,
        options:
          fieldType === "dropdown"
            ? optionsText
                .split("\n")
                .map((o) => o.trim())
                .filter(Boolean)
            : [],
      });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save field");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h3>Edit field</h3>
      {error && <div className="error-banner">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor={`edit-field-label-${field.id}`}>Label</label>
          <input
            id={`edit-field-label-${field.id}`}
            required
            value={label}
            onChange={(e) => setLabel(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label htmlFor={`edit-field-type-${field.id}`}>Type</label>
          <select
            id={`edit-field-type-${field.id}`}
            value={fieldType}
            onChange={(e) => setFieldType(e.target.value as CustomFieldType)}
          >
            {CUSTOM_FIELD_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        {fieldType === "dropdown" && (
          <div className="form-group">
            <label htmlFor={`edit-field-options-${field.id}`}>Options (one per line)</label>
            <textarea
              id={`edit-field-options-${field.id}`}
              required
              rows={3}
              value={optionsText}
              onChange={(e) => setOptionsText(e.target.value)}
            />
          </div>
        )}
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
