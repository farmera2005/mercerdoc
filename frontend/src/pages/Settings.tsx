import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api, ApiError, downloadBackup } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AiConfigStatus, Role, UpdateCheck, UpdateStatus, User } from "../types";

const IN_PROGRESS_UPDATE_STATUSES = new Set(["queued", "backing_up", "backed_up", "updating"]);

export function Settings() {
  const [status, setStatus] = useState<AiConfigStatus | null>(null);
  const [anthropicKey, setAnthropicKey] = useState("");
  const [voyageKey, setVoyageKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    try {
      const data = await api.get<AiConfigStatus>("/setup/ai-config");
      setStatus(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load settings");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    if (!anthropicKey.trim() && !voyageKey.trim()) return;
    setSubmitting(true);
    try {
      const data = await api.put<AiConfigStatus>("/setup/ai-config", {
        anthropic_api_key: anthropicKey.trim() || null,
        voyage_api_key: voyageKey.trim() || null,
      });
      setStatus(data);
      setAnthropicKey("");
      setVoyageKey("");
      setMessage("Saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save API keys");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleClear(which: "anthropic" | "voyage") {
    setError(null);
    setMessage(null);
    try {
      const data = await api.put<AiConfigStatus>("/setup/ai-config", {
        clear_anthropic_key: which === "anthropic",
        clear_voyage_key: which === "voyage",
      });
      setStatus(data);
      setMessage("Removed.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to remove key");
    }
  }

  return (
    <div>
      <h1>Settings</h1>
      {error && <div className="error-banner">{error}</div>}
      {message && <p className="text-muted">{message}</p>}

      {status && (
        <form onSubmit={handleSave}>
          <div className="card">
            <h2>AI document scanning</h2>
            <p className="text-muted">
              Status: <strong>{status.anthropic_configured ? "configured" : "not configured"}</strong>
              {" "}&mdash; extracted text is sent to Claude for classification, tags, and a summary.
            </p>
            <div className="form-group">
              <label htmlFor="anthropic-key">
                {status.anthropic_configured ? "Replace Anthropic API key" : "Anthropic API key"}
              </label>
              <input
                id="anthropic-key"
                type="password"
                value={anthropicKey}
                onChange={(e) => setAnthropicKey(e.target.value)}
                placeholder="sk-ant-..."
                autoComplete="off"
              />
            </div>
            {status.anthropic_configured && (
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => handleClear("anthropic")}
                disabled={submitting}
              >
                Remove key
              </button>
            )}
          </div>

          <div className="card">
            <h2>Semantic search</h2>
            <p className="text-muted">
              Status: <strong>{status.voyage_configured ? "configured" : "not configured"}</strong>
              {" "}&mdash; scanned text is embedded with Voyage AI so it can be found by meaning.
            </p>
            <div className="form-group">
              <label htmlFor="voyage-key">
                {status.voyage_configured ? "Replace Voyage AI key" : "Voyage AI key"}
              </label>
              <input
                id="voyage-key"
                type="password"
                value={voyageKey}
                onChange={(e) => setVoyageKey(e.target.value)}
                placeholder="pa-..."
                autoComplete="off"
              />
            </div>
            {status.voyage_configured && (
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => handleClear("voyage")}
                disabled={submitting}
              >
                Remove key
              </button>
            )}
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Saving..." : "Save AI settings"}
          </button>
        </form>
      )}

      <UserManagement />
      <BackupManagement />
      <SoftwareVersion />
    </div>
  );
}

function SoftwareVersion() {
  const [version, setVersion] = useState<string | null>(null);
  const [check, setCheck] = useState<UpdateCheck | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  const [updateStatus, setUpdateStatus] = useState<UpdateStatus | null>(null);
  const [showUpdateForm, setShowUpdateForm] = useState(false);
  const [updatePassword, setUpdatePassword] = useState("");
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [submittingUpdate, setSubmittingUpdate] = useState(false);

  useEffect(() => {
    api
      .get<{ version: string }>("/version")
      .then((data) => setVersion(data.version))
      .catch(() => setVersion(null));
    api
      .get<UpdateStatus>("/update/status")
      .then(setUpdateStatus)
      .catch(() => {
        /* the daemon/control files may not exist yet -- fine, nothing to show */
      });
  }, []);

  const inProgress = updateStatus ? IN_PROGRESS_UPDATE_STATUSES.has(updateStatus.status) : false;

  useEffect(() => {
    if (!inProgress) return;
    const interval = setInterval(() => {
      api
        .get<UpdateStatus>("/update/status")
        .then(setUpdateStatus)
        .catch(() => {
          /* expected during the container swap -- the backend is briefly
             unreachable while it restarts; just try again next tick */
        });
    }, 3000);
    return () => clearInterval(interval);
  }, [inProgress]);

  async function handleCheck() {
    setError(null);
    setChecking(true);
    try {
      const data = await api.get<UpdateCheck>("/version/check");
      setCheck(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to check for updates");
    } finally {
      setChecking(false);
    }
  }

  async function handleStartUpdate(e: FormEvent) {
    e.preventDefault();
    setUpdateError(null);
    setSubmittingUpdate(true);
    try {
      const data = await api.post<UpdateStatus>("/update/apply", { backup_password: updatePassword });
      setUpdateStatus(data);
      setShowUpdateForm(false);
      setUpdatePassword("");
    } catch (err) {
      setUpdateError(err instanceof ApiError ? err.message : "Failed to start the update");
    } finally {
      setSubmittingUpdate(false);
    }
  }

  return (
    <div className="card">
      <h2>Software version</h2>
      <p className="text-muted">
        Currently running: <strong>{version ?? "unknown"}</strong>
      </p>
      {error && <div className="error-banner">{error}</div>}

      {check && (
        <p>
          {check.checked ? (
            check.update_available ? (
              <>
                Version <strong>{check.latest}</strong> is available.
                {check.url && (
                  <>
                    {" "}
                    <a href={check.url} target="_blank" rel="noreferrer">
                      View release
                    </a>
                  </>
                )}
              </>
            ) : (
              "You're on the latest version."
            )
          ) : (
            <span className="text-muted">{check.reason ?? "Couldn't check for updates."}</span>
          )}
        </p>
      )}

      <div className="doc-actions">
        <button className="btn" onClick={handleCheck} disabled={checking}>
          {checking ? "Checking..." : "Check for updates"}
        </button>
        {!inProgress && (
          <button className="btn btn-primary" onClick={() => setShowUpdateForm((v) => !v)}>
            {showUpdateForm ? "Cancel" : "Update now"}
          </button>
        )}
      </div>

      {inProgress && (
        <div className="warning-banner" style={{ marginTop: "0.75rem" }}>
          Update in progress ({updateStatus?.status}) &mdash; the app may be briefly unreachable while it
          restarts. This page checks automatically every few seconds.
        </div>
      )}

      {updateStatus?.status === "success" && (
        <div className="ai-summary-block" style={{ marginTop: "0.75rem" }}>
          <p>
            Update complete{updateStatus.from_version && updateStatus.to_version ? (
              <>
                : <strong>{updateStatus.from_version}</strong> &rarr; <strong>{updateStatus.to_version}</strong>
              </>
            ) : (
              "."
            )}
            {updateStatus.note && <> {updateStatus.note}</>}
          </p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>
            Reload page
          </button>
        </div>
      )}

      {updateStatus?.status === "failed" && (
        <div className="error-banner" style={{ marginTop: "0.75rem" }}>
          Update failed: {updateStatus.error ?? "unknown error"}.
          {updateStatus.backup_path && <> A backup was taken first, at {updateStatus.backup_path}.</>} Check
          the update daemon's log on the server for details.
        </div>
      )}

      {showUpdateForm && (
        <form onSubmit={handleStartUpdate} style={{ marginTop: "0.75rem" }}>
          <div className="warning-banner">
            This takes a full backup, then pulls the latest code, rebuilds, and restarts. The app will be
            briefly unreachable during the restart.
          </div>
          {updateError && <div className="error-banner">{updateError}</div>}
          <div className="form-group">
            <label htmlFor="update-backup-password">Backup password (min 8 characters)</label>
            <input
              id="update-backup-password"
              type="password"
              required
              minLength={8}
              value={updatePassword}
              onChange={(e) => setUpdatePassword(e.target.value)}
              autoComplete="new-password"
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={submittingUpdate}>
            {submittingUpdate ? "Starting..." : "Start update"}
          </button>
        </form>
      )}

      <p className="field-hint" style={{ marginTop: "0.75rem" }}>
        Updating requires <code>update-daemon.sh</code> to be running on the server (see the README) &mdash;
        it's what actually pulls, rebuilds, and restarts, kept separate from this app's own container so an
        update can never be interrupted by the very restart it's performing. You can also run{" "}
        <code>./update.sh</code> directly on the server instead of using this button.
      </p>
    </div>
  );
}

const IMPORT_CONFIRM_PHRASE = "DELETE ALL EXISTING DATA";

function BackupManagement() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const [exportPassword, setExportPassword] = useState("");
  const [exportError, setExportError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPassword, setImportPassword] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [importError, setImportError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);

  async function handleExport(e: FormEvent) {
    e.preventDefault();
    setExportError(null);
    setExporting(true);
    try {
      await downloadBackup(exportPassword);
      setExportPassword("");
    } catch (err) {
      setExportError(err instanceof ApiError ? err.message : "Failed to export backup");
    } finally {
      setExporting(false);
    }
  }

  async function handleImport(e: FormEvent) {
    e.preventDefault();
    if (!importFile || confirmText !== IMPORT_CONFIRM_PHRASE) return;
    setImportError(null);
    setImporting(true);
    try {
      const formData = new FormData();
      formData.append("file", importFile);
      formData.append("password", importPassword);
      formData.append("confirm", confirmText);
      await api.upload("/backup/import", formData);
      logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setImportError(err instanceof ApiError ? err.message : "Failed to import backup");
      setImporting(false);
    }
  }

  return (
    <div className="card">
      <h2>Backup</h2>
      <p className="text-muted">
        Export every cabinet, file, section, document, template, and user account into a single
        password-protected ZIP file &mdash; useful for disaster recovery or moving to a new server.
      </p>

      <h3>Export</h3>
      {exportError && <div className="error-banner">{exportError}</div>}
      <form onSubmit={handleExport}>
        <div className="form-group">
          <label htmlFor="export-password">Backup password</label>
          <input
            id="export-password"
            type="password"
            required
            minLength={8}
            value={exportPassword}
            onChange={(e) => setExportPassword(e.target.value)}
            autoComplete="new-password"
          />
          <span className="field-hint">
            Documents are decrypted and the whole ZIP is re-encrypted with this password. Keep it safe
            &mdash; it's the only thing protecting the contents, and you'll need it again to restore.
          </span>
        </div>
        <button type="submit" className="btn btn-primary" disabled={exporting || !exportPassword}>
          {exporting ? "Exporting..." : "Export backup"}
        </button>
      </form>

      <h3 style={{ marginTop: "1.5rem" }}>Import (restore)</h3>
      <div className="warning-banner">
        Restoring a backup <strong>deletes every current user, cabinet, file, and document</strong> and
        replaces them with what's in the backup. This can't be undone. You'll be signed out afterward,
        since your account may no longer exist once the restore completes.
      </div>
      {importError && <div className="error-banner">{importError}</div>}
      <form onSubmit={handleImport}>
        <div className="form-group">
          <label htmlFor="import-file">Backup file</label>
          <input
            id="import-file"
            type="file"
            accept=".zip"
            required
            onChange={(e) => setImportFile(e.target.files?.[0] ?? null)}
          />
        </div>
        <div className="form-group">
          <label htmlFor="import-password">Backup password</label>
          <input
            id="import-password"
            type="password"
            required
            value={importPassword}
            onChange={(e) => setImportPassword(e.target.value)}
            autoComplete="off"
          />
        </div>
        <div className="form-group">
          <label htmlFor="import-confirm">
            Type <code>{IMPORT_CONFIRM_PHRASE}</code> to confirm
          </label>
          <input
            id="import-confirm"
            required
            value={confirmText}
            onChange={(e) => setConfirmText(e.target.value)}
            autoComplete="off"
          />
        </div>
        <button
          type="submit"
          className="btn btn-danger"
          disabled={importing || !importFile || confirmText !== IMPORT_CONFIRM_PHRASE}
        >
          {importing ? "Restoring..." : "Restore from backup"}
        </button>
      </form>
    </div>
  );
}

const ROLE_OPTIONS: Role[] = ["viewer", "editor", "admin"];

function UserManagement() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("viewer");
  const [submitting, setSubmitting] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  async function loadUsers() {
    try {
      const data = await api.get<User[]>("/users");
      setUsers(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load users");
    }
  }

  useEffect(() => {
    loadUsers();
  }, []);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post("/users", { full_name: fullName, email, password, role });
      setFullName("");
      setEmail("");
      setPassword("");
      setRole("viewer");
      setShowForm(false);
      await loadUsers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create user");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDeactivate(userId: string) {
    if (!window.confirm("Deactivate this user? They will no longer be able to log in.")) return;
    setError(null);
    try {
      await api.patch(`/users/${userId}/deactivate`);
      await loadUsers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to deactivate user");
    }
  }

  return (
    <div className="card">
      <div className="page-header">
        <h2>Users</h2>
        <button className="btn" onClick={() => setShowForm((v) => !v)}>
          {showForm ? "Cancel" : "Add user"}
        </button>
      </div>
      {error && <div className="error-banner">{error}</div>}

      {showForm && (
        <form onSubmit={handleCreate} style={{ marginBottom: "1.25rem" }}>
          <div className="form-group">
            <label htmlFor="new-user-name">Full name</label>
            <input id="new-user-name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="form-group">
            <label htmlFor="new-user-email">Email</label>
            <input
              id="new-user-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="off"
            />
          </div>
          <div className="form-group">
            <label htmlFor="new-user-password">Temporary password</label>
            <input
              id="new-user-password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
            />
          </div>
          <div className="form-group">
            <label htmlFor="new-user-role">Role</label>
            <select id="new-user-role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {ROLE_OPTIONS.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Creating..." : "Create user"}
          </button>
        </form>
      )}

      {users.map((u) =>
        editingId === u.id ? (
          <EditUserForm
            key={u.id}
            user={u}
            isSelf={u.id === currentUser?.id}
            onCancel={() => setEditingId(null)}
            onSaved={async () => {
              setEditingId(null);
              await loadUsers();
            }}
          />
        ) : (
          <div className="doc-row" key={u.id}>
            <div className="doc-meta">
              <div className="doc-filename">
                {u.full_name} {u.id === currentUser?.id && <span className="field-hint">(you)</span>}
              </div>
              <div className="text-muted">{u.email}</div>
              <div>
                <span className="tag">{u.role}</span>
                {!u.is_active && <span className="badge badge-failed">deactivated</span>}
              </div>
            </div>
            <div className="doc-actions">
              <button className="btn" onClick={() => setEditingId(u.id)}>
                Edit
              </button>
              {u.is_active && u.id !== currentUser?.id && (
                <button className="btn btn-danger" onClick={() => handleDeactivate(u.id)}>
                  Deactivate
                </button>
              )}
            </div>
          </div>
        ),
      )}
    </div>
  );
}

function EditUserForm({
  user,
  isSelf,
  onCancel,
  onSaved,
}: {
  user: User;
  isSelf: boolean;
  onCancel: () => void;
  onSaved: () => void;
}) {
  const [fullName, setFullName] = useState(user.full_name);
  const [email, setEmail] = useState(user.email);
  const [role, setRole] = useState<Role>(user.role);
  const [isActive, setIsActive] = useState(user.is_active);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        full_name: fullName,
        email,
        role,
        is_active: isActive,
      };
      if (password.trim()) payload.password = password.trim();
      await api.patch(`/users/${user.id}`, payload);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save user");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="doc-row" style={{ flexDirection: "column", alignItems: "stretch" }} onSubmit={handleSubmit}>
      {error && <div className="error-banner">{error}</div>}
      <div className="form-group">
        <label htmlFor={`edit-name-${user.id}`}>Full name</label>
        <input
          id={`edit-name-${user.id}`}
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
      </div>
      <div className="form-group">
        <label htmlFor={`edit-email-${user.id}`}>Email</label>
        <input
          id={`edit-email-${user.id}`}
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="off"
        />
      </div>
      <div className="form-group">
        <label htmlFor={`edit-role-${user.id}`}>Role</label>
        <select
          id={`edit-role-${user.id}`}
          value={role}
          onChange={(e) => setRole(e.target.value as Role)}
          disabled={isSelf}
        >
          {ROLE_OPTIONS.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
        {isSelf && <span className="field-hint">You cannot change your own role.</span>}
      </div>
      <div className="form-group">
        <label htmlFor={`edit-active-${user.id}`}>
          <input
            id={`edit-active-${user.id}`}
            type="checkbox"
            checked={isActive}
            disabled={isSelf}
            onChange={(e) => setIsActive(e.target.checked)}
            style={{ width: "auto", marginRight: "0.5rem" }}
          />
          Active
        </label>
        {isSelf && <span className="field-hint">You cannot deactivate your own account.</span>}
      </div>
      <div className="form-group">
        <label htmlFor={`edit-password-${user.id}`}>New password (optional)</label>
        <input
          id={`edit-password-${user.id}`}
          type="password"
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Leave blank to keep current password"
          autoComplete="new-password"
        />
      </div>
      <div className="doc-actions">
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Saving..." : "Save"}
        </button>
        <button type="button" className="btn" onClick={onCancel} disabled={submitting}>
          Cancel
        </button>
      </div>
    </form>
  );
}
