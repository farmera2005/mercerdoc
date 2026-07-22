# Mercer Filing Cabinet

A self-hosted, encrypted document filing cabinet for company records: upload documents, have them
automatically OCR'd and classified by Claude, organize them into multi-section "files," and find anything
again with semantic search.

## Feature summary

1. **Encrypted storage** &mdash; every document is encrypted at rest with AES-256-GCM using envelope
   encryption (a random per-document key, wrapped by a single master key). See "Security model" below.
2. **AI scanning** &mdash; on upload, a background job OCRs the document (Tesseract, with native text
   extraction for text-based PDFs), then sends the extracted text to Claude for classification, tagging,
   and summarization.
3. **Files with multiple sections** &mdash; a "File" (e.g. *123 Main St Property*) is a container for one or
   more ordered "Sections" (e.g. *Deeds*, *Correspondence*, *Invoices*), each holding any number of uploaded
   documents.
4. **Robust search** &mdash; semantic search (Voyage AI embeddings + pgvector cosine similarity) lets you
   search by meaning, not just exact keywords, with optional filters by tag, file, section, and date range.

## Architecture

- **Backend**: Python 3.11 + FastAPI, SQLAlchemy, Alembic migrations
- **Database**: PostgreSQL 16 + the `pgvector` extension
- **Frontend**: React + TypeScript (Vite), served in production via nginx
- **Auth**: JWT bearer tokens, role-based access control (`admin` / `editor` / `viewer`)
- **AI**: Anthropic Claude API for document classification/summarization; Voyage AI for embeddings
- **Deployment**: Docker Compose (db + backend + frontend), designed to run on a local/on-prem server

```
company records
  └─ CabinetFile ("File")            e.g. "123 Main St Property"
       └─ Section                    e.g. "Deeds", "Correspondence", "Invoices"
            └─ Document              the actual uploaded, encrypted file
```

## Setup

### 1. Configure environment

```bash
cp .env.example .env
```

Fill in `.env`:
- `MASTER_KEY_B64` &mdash; generate with `python3 -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"`.
  **Back this up separately from your database backups.** If it's lost, every stored document is
  permanently unrecoverable — that's the point of encryption at rest, but it means the key is precious.
- `JWT_SECRET` &mdash; generate with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `ANTHROPIC_API_KEY` &mdash; from [console.anthropic.com](https://console.anthropic.com/) (required for AI
  scanning; the app still runs without it, documents just won't be classified/tagged).
- `VOYAGE_API_KEY` &mdash; from [dash.voyageai.com](https://dash.voyageai.com/) (required for semantic
  search; without it, search is unavailable but everything else still works).
- `POSTGRES_PASSWORD` &mdash; any strong password.

### 2. Run it

```bash
docker compose up --build
```

This starts Postgres (with pgvector), runs migrations automatically, and serves the app at
**http://localhost:8080**.

### 3. Create the first admin account

There's no public sign-up. The very first account must be created directly against the API (it becomes an
admin automatically; this endpoint refuses to run again once any user exists):

```bash
curl -X POST http://localhost:8000/api/auth/bootstrap-admin \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "a-strong-password", "full_name": "Your Name"}'
```

Then log in at http://localhost:8080. As admin, create additional users (with `admin`, `editor`, or
`viewer` roles) from `POST /api/users` — there's no UI for user management yet, so use `curl` or the
interactive API docs at http://localhost:8000/docs.

## Roles

| Role   | Can do |
|--------|--------|
| viewer | View files, sections, documents; search; download |
| editor | Everything viewer can, plus create files/sections, upload documents, trigger rescans |
| admin  | Everything editor can, plus delete files/sections/documents, manage users |

## Security model

- **At rest**: file contents are encrypted with AES-256-GCM using a random key generated per document. That
  data key is itself encrypted ("wrapped") with a single master key before being stored in the database
  (envelope encryption). A database leak alone doesn't expose file contents; a leak of the encrypted blobs on
  disk alone doesn't either — both the DB *and* the master key (which lives only in your `.env`/deployment
  secrets, never in the DB or on disk with the files) are needed.
- **Extracted text and AI summaries** are encrypted at rest the same way, using each document's own data key.
- **Trade-off, by design**: the semantic-search embedding vector for each document is stored as plaintext
  numbers in Postgres (via pgvector) — vector similarity search requires readable vectors, so this can't be
  encrypted the same way. An embedding is a lossy numeric projection, not a reversible copy of the original
  text, but a sufficiently motivated attacker with database access and knowledge of the embedding model could
  attempt inference attacks against it. If that residual exposure isn't acceptable, disable
  `SEMANTIC_SEARCH_ENABLED` and rely on the metadata/tag filters only.
- **In transit to AI providers**: when AI scanning or semantic search is enabled, extracted document text is
  sent over HTTPS to Anthropic (Claude) and Voyage AI at scan/search time. This is *not* a fully air-gapped
  setup. If that's a hard requirement, set `AI_SCAN_ENABLED=false` and `SEMANTIC_SEARCH_ENABLED=false` —
  documents are still stored encrypted and organized into files/sections, just without AI tagging or
  semantic search.
- **Passwords** are hashed with bcrypt; sessions are JWTs with an 8-hour default expiry
  (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- **Not yet implemented** (roadmap candidates, not needed for the current scope): per-file/per-section access
  control lists (today access is role-based org-wide, not per-document), audit logging of who viewed/
  downloaded what, virus/malware scanning of uploads, at-rest encryption key rotation tooling.

## Local development (without Docker)

Backend:
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# also requires a local Postgres+pgvector instance and `tesseract` installed
alembic upgrade head
uvicorn app.main:app --reload
```

Frontend:
```bash
cd frontend
npm install
npm run dev  # proxies /api to http://localhost:8000 by default
```

Backend tests (encryption/storage round-trip, no live DB required):
```bash
cd backend && source .venv/bin/activate && pytest
```

## Known limitations / next steps

- Document processing (OCR + AI scan + embedding) runs as an in-process FastAPI background task. That's fine
  for a small team's upload volume; if throughput becomes a bottleneck, swap it for a real task queue
  (Celery/RQ + Redis) without changing the API contract.
- No per-document access control yet — access is role-based across the whole cabinet.
- No user-management UI yet (`POST /api/users` works, but only via API/`curl`/the `/docs` page).
- The 50MB per-upload limit (`MAX_UPLOAD_BYTES` in `backend/app/routers/documents.py`) is a sane default;
  raise it if you expect larger scanned files.
