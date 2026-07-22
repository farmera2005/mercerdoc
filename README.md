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

### Quick start

```bash
./setup.sh
```

This one command does everything needed to go from a fresh clone to a running app:
1. Creates `.env` from `.env.example` if it doesn't exist yet.
2. Generates a random `POSTGRES_PASSWORD` if one isn't already set.
3. Prompts for your Anthropic and Voyage API keys (optional — press enter to skip either one and add it
   later; the corresponding feature just stays disabled until you do).
4. Runs `docker compose up -d --build` and waits until the app responds.
5. Walks you through creating the first admin account (prompts for name/email/password interactively; in a
   non-interactive/CI shell it reads `ADMIN_EMAIL`/`ADMIN_PASSWORD`/`ADMIN_FULL_NAME` env vars, or generates
   and prints a random password if none are set).

It's safe to re-run any time — every step is idempotent (existing `.env` values are left alone, and it
detects an existing admin account and skips creating another one).

The document encryption key (`MASTER_KEY_B64`) and JWT signing secret are **not** something you need to
generate yourself: the backend creates them automatically the first time it starts and persists them inside
the `document_storage` Docker volume, so they survive container restarts/rebuilds. `setup.sh` prints the
command to view/back up the encryption key at the end — **do that**, since losing it makes every stored
document permanently unrecoverable.

### Manual setup

If you'd rather do it by hand instead of running `setup.sh`:

```bash
cp .env.example .env
```

Fill in `.env`:
- `POSTGRES_PASSWORD` &mdash; any strong password.
- `ANTHROPIC_API_KEY` &mdash; from [console.anthropic.com](https://console.anthropic.com/) (optional; without
  it, documents still upload and store, they just won't be classified/tagged).
- `VOYAGE_API_KEY` &mdash; from [dash.voyageai.com](https://dash.voyageai.com/) (optional; without it,
  semantic search is unavailable but everything else still works).
- `MASTER_KEY_B64` / `JWT_SECRET` &mdash; leave blank to have the backend auto-generate and persist them on
  first start (recommended), or set them explicitly if you need reproducible values (e.g. restoring a
  previous deployment's encryption key).

Then:

```bash
docker compose up --build
```

This starts Postgres (with pgvector), runs migrations automatically, and serves the app at
**http://localhost:8080**.

There's no public sign-up. The very first account must be created directly against the API (it becomes an
admin automatically; this endpoint refuses to run again once any user exists):

```bash
curl -X POST http://localhost:8080/api/auth/bootstrap-admin \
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
  (envelope encryption). The master key lives in `.env` (if you set it explicitly) or in a small file inside
  the `document_storage` volume (if auto-generated on first start) — either way, never in the database. A
  database leak alone doesn't expose file contents (the wrapped per-document keys are useless without the
  master key); a leak of the encrypted blobs/master-key file on disk alone doesn't either (unwrapping a
  specific document's key still requires that document's row in the database) — both are needed together.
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
