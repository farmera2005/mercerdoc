import { useEffect, useState, type FormEvent } from "react";

import { api, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AiConfigStatus, Role, User } from "../types";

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

      {users.map((u) => (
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
          {u.is_active && u.id !== currentUser?.id && (
            <div className="doc-actions">
              <button className="btn btn-danger" onClick={() => handleDeactivate(u.id)}>
                Deactivate
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
