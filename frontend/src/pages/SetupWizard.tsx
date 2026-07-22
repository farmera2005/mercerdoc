import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { User } from "../types";

type Step = "account" | "ai";

export function SetupWizard({ onComplete }: { onComplete: () => void }) {
  const { applySession } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState<Step>("account");

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [anthropicKey, setAnthropicKey] = useState("");
  const [voyageKey, setVoyageKey] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleAccountSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords don't match.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await api.post<{ access_token: string; user: User }>("/auth/bootstrap-admin", {
        email,
        password,
        full_name: fullName,
      });
      applySession(result.access_token, result.user);
      setStep("ai");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create the admin account");
    } finally {
      setSubmitting(false);
    }
  }

  function finish() {
    onComplete();
    navigate("/", { replace: true });
  }

  async function handleAiSubmit(e: FormEvent) {
    e.preventDefault();
    if (!anthropicKey.trim() && !voyageKey.trim()) {
      finish();
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await api.put("/setup/ai-config", {
        anthropic_api_key: anthropicKey.trim() || null,
        voyage_api_key: voyageKey.trim() || null,
      });
      finish();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save API keys");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-shell">
      <div className="card wizard-card">
        <div className="wizard-steps">
          <span className={`wizard-step ${step === "account" ? "active" : "done"}`}>1. Admin account</span>
          <span className={`wizard-step ${step === "ai" ? "active" : ""}`}>2. AI features</span>
        </div>

        {step === "account" && (
          <>
            <h1>Welcome to Mercer Filing Cabinet</h1>
            <p className="text-muted">
              No account exists yet. Set up the first administrator to get started &mdash; you can
              add more users afterward.
            </p>
            {error && <div className="error-banner">{error}</div>}
            <form onSubmit={handleAccountSubmit}>
              <div className="form-group">
                <label htmlFor="full-name">Full name</label>
                <input
                  id="full-name"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  autoComplete="name"
                />
              </div>
              <div className="form-group">
                <label htmlFor="setup-email">Email</label>
                <input
                  id="setup-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="username"
                />
              </div>
              <div className="form-group">
                <label htmlFor="setup-password">Password</label>
                <input
                  id="setup-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="new-password"
                />
              </div>
              <div className="form-group">
                <label htmlFor="confirm-password">Confirm password</label>
                <input
                  id="confirm-password"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  autoComplete="new-password"
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={submitting} style={{ width: "100%" }}>
                {submitting ? "Creating account..." : "Continue"}
              </button>
            </form>
          </>
        )}

        {step === "ai" && (
          <>
            <h1>Connect AI features</h1>
            <p className="text-muted">
              Both are optional and can be added or changed later from Settings. Without them,
              documents still upload and store encrypted &mdash; they just won't be scanned or
              semantically searchable yet.
            </p>
            {error && <div className="error-banner">{error}</div>}
            <form onSubmit={handleAiSubmit}>
              <div className="form-group">
                <label htmlFor="anthropic-key">
                  Anthropic API key <span className="field-hint">(for document scanning)</span>
                </label>
                <input
                  id="anthropic-key"
                  type="password"
                  value={anthropicKey}
                  onChange={(e) => setAnthropicKey(e.target.value)}
                  placeholder="sk-ant-..."
                  autoComplete="off"
                />
                <span className="field-hint">Get one at console.anthropic.com</span>
              </div>
              <div className="form-group">
                <label htmlFor="voyage-key">
                  Voyage AI key <span className="field-hint">(for semantic search)</span>
                </label>
                <input
                  id="voyage-key"
                  type="password"
                  value={voyageKey}
                  onChange={(e) => setVoyageKey(e.target.value)}
                  placeholder="pa-..."
                  autoComplete="off"
                />
                <span className="field-hint">Get one at dash.voyageai.com</span>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting} style={{ flex: 1 }}>
                  {submitting ? "Saving..." : "Finish setup"}
                </button>
                <button type="button" className="btn" onClick={finish} disabled={submitting}>
                  Skip for now
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
