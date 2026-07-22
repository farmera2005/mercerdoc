import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { ScanStatusBadge } from "../components/ScanStatusBadge";
import type { SearchResult } from "../types";

export function SearchPage() {
  const [query, setQuery] = useState("");
  const [tags, setTags] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSearching(true);
    try {
      const data = await api.post<SearchResult[]>("/search", {
        query,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        limit: 20,
      });
      setResults(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Search failed");
      setResults(null);
    } finally {
      setSearching(false);
    }
  }

  return (
    <div>
      <h1>Search</h1>
      <p className="text-muted">
        Semantic search across every scanned document's extracted text and AI summary &mdash; search by
        meaning, not just exact keywords.
      </p>

      <form onSubmit={handleSubmit} className="card">
        <div className="form-group">
          <label htmlFor="query">What are you looking for?</label>
          <input
            id="query"
            required
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. contracts mentioning a drainage easement"
          />
        </div>
        <div className="form-group">
          <label htmlFor="tags">Filter by tags (comma separated, optional)</label>
          <input id="tags" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="contract, hr" />
        </div>
        <button type="submit" className="btn btn-primary" disabled={searching}>
          {searching ? "Searching..." : "Search"}
        </button>
      </form>

      {error && <div className="error-banner">{error}</div>}

      {results && results.length === 0 && <div className="empty-state">No matching documents found.</div>}

      {results?.map((result) => (
        <div key={result.document_id} className="card">
          <div className="page-header" style={{ marginBottom: "0.4rem" }}>
            <h2 style={{ margin: 0 }}>{result.original_filename}</h2>
            <span className="text-muted">{(result.similarity * 100).toFixed(0)}% match</span>
          </div>
          <div className="breadcrumb" style={{ margin: 0 }}>
            <Link to={`/files/${result.file_id}`}>{result.file_title}</Link> /{" "}
            <Link to={`/sections/${result.section_id}`}>{result.section_title}</Link>
          </div>
          <div style={{ marginTop: "0.5rem" }}>
            <ScanStatusBadge status={result.scan_status} />{" "}
            {result.ai_tags.map((tag) => (
              <span key={tag} className="tag">
                {tag}
              </span>
            ))}
          </div>
          {(result.summary || result.document_type || result.key_entities.length > 0) && (
            <div className="ai-summary-block">
              {result.document_type && <span className="doc-type-badge">{result.document_type}</span>}
              {result.summary && <p className="ai-summary-text">{result.summary}</p>}
              {result.key_entities.length > 0 && (
                <div className="key-entities-row">
                  <span className="field-hint">Mentions:</span>{" "}
                  {result.key_entities.map((entity) => (
                    <span key={entity} className="tag">
                      {entity}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
          {result.snippet && (
            <p className="search-result-snippet">
              <strong>Excerpt:</strong> {result.snippet}...
            </p>
          )}
        </div>
      ))}
    </div>
  );
}
