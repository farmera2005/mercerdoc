import { useEffect, useState, type FormEvent } from "react";

import { api, ApiError } from "../api/client";
import type { AiConfigStatus } from "../types";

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

  if (!status) return <p className="text-muted">Loading...</p>;

  return (
    <div>
      <h1>Settings</h1>
      {error && <div className="error-banner">{error}</div>}
      {message && <p className="text-muted">{message}</p>}

      <form onSubmit={handleSave}>
        <div className="card">
          <h2>AI document scanning</h2>
          <p className="text-muted">
            Status:{" "}
            <strong>{status.anthropic_configured ? "configured" : "not configured"}</strong>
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
          {submitting ? "Saving..." : "Save changes"}
        </button>
      </form>
    </div>
  );
}
