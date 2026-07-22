import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { isAdmin, useAuth } from "../context/AuthContext";
import type { Cabinet, StorageType } from "../types";

export function Cabinets() {
  const { user } = useAuth();
  const [cabinets, setCabinets] = useState<Cabinet[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  async function loadCabinets() {
    setLoading(true);
    try {
      const data = await api.get<Cabinet[]>("/cabinets");
      setCabinets(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load cabinets");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCabinets();
  }, []);

  return (
    <div>
      <div className="page-header">
        <h1>Cabinets</h1>
        {isAdmin(user) && (
          <button className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Cancel" : "New cabinet"}
          </button>
        )}
      </div>
      <p className="text-muted">
        A cabinet is the top-level container for a group of files. Only users an admin has granted
        access to can see a given cabinet.
      </p>

      {error && <div className="error-banner">{error}</div>}
      {showForm && <NewCabinetForm onCreated={() => { setShowForm(false); loadCabinets(); }} />}

      {loading && <p className="text-muted">Loading...</p>}
      {!loading && cabinets.length === 0 && !showForm && (
        <div className="empty-state">
          No cabinets yet. {isAdmin(user) ? "Create one to get started." : "Ask an admin to grant you access to one."}
        </div>
      )}

      {cabinets.map((cabinet) => (
        <Link key={cabinet.id} to={`/cabinets/${cabinet.id}`} className="card card-link">
          <h2>{cabinet.name}</h2>
          {cabinet.description && <p className="text-muted">{cabinet.description}</p>}
          <span className="tag">{cabinet.storage_type === "smb" ? "network storage" : "local storage"}</span>
        </Link>
      ))}
    </div>
  );
}

function NewCabinetForm({ onCreated }: { onCreated: () => void }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [storageType, setStorageType] = useState<StorageType>("local");
  const [smbServer, setSmbServer] = useState("");
  const [smbShare, setSmbShare] = useState("");
  const [smbPath, setSmbPath] = useState("");
  const [smbDomain, setSmbDomain] = useState("");
  const [smbUsername, setSmbUsername] = useState("");
  const [smbPassword, setSmbPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.post("/cabinets", {
        name,
        description: description || null,
        storage_type: storageType,
        ...(storageType === "smb"
          ? {
              smb_server: smbServer,
              smb_share: smbShare,
              smb_path: smbPath || null,
              smb_domain: smbDomain || null,
              smb_username: smbUsername,
              smb_password: smbPassword,
            }
          : {}),
      });
      onCreated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create cabinet");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card">
      <h2>New cabinet</h2>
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
        <div className="form-group">
          <label htmlFor="storage-type">Storage location</label>
          <select id="storage-type" value={storageType} onChange={(e) => setStorageType(e.target.value as StorageType)}>
            <option value="local">This server (local)</option>
            <option value="smb">Network location (SMB/CIFS share)</option>
          </select>
        </div>

        {storageType === "smb" && (
          <>
            <div className="form-group">
              <label htmlFor="smb-server">Server address</label>
              <input
                id="smb-server"
                required
                value={smbServer}
                onChange={(e) => setSmbServer(e.target.value)}
                placeholder="e.g. 192.168.1.50 or fileserver.local"
              />
            </div>
            <div className="form-group">
              <label htmlFor="smb-share">Share name</label>
              <input
                id="smb-share"
                required
                value={smbShare}
                onChange={(e) => setSmbShare(e.target.value)}
                placeholder="e.g. records"
              />
            </div>
            <div className="form-group">
              <label htmlFor="smb-path">Folder within the share (optional)</label>
              <input
                id="smb-path"
                value={smbPath}
                onChange={(e) => setSmbPath(e.target.value)}
                placeholder="e.g. mercer-cabinet"
              />
            </div>
            <div className="form-group">
              <label htmlFor="smb-domain">Domain (optional)</label>
              <input id="smb-domain" value={smbDomain} onChange={(e) => setSmbDomain(e.target.value)} />
            </div>
            <div className="form-group">
              <label htmlFor="smb-username">Username</label>
              <input
                id="smb-username"
                required
                value={smbUsername}
                onChange={(e) => setSmbUsername(e.target.value)}
                autoComplete="off"
              />
            </div>
            <div className="form-group">
              <label htmlFor="smb-password">Password</label>
              <input
                id="smb-password"
                type="password"
                required
                value={smbPassword}
                onChange={(e) => setSmbPassword(e.target.value)}
                autoComplete="new-password"
              />
              <span className="field-hint">
                Connection is tested before the cabinet is created. The password is encrypted at rest.
              </span>
            </div>
          </>
        )}

        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Creating..." : "Create cabinet"}
        </button>
      </form>
    </div>
  );
}
