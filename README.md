# Mercer Filing Cabinet

A self-hosted, encrypted document filing cabinet for company records: upload documents, have them
automatically OCR'd and classified by Claude, organize them into multi-section "files," and find anything
again with semantic search.

## Feature summary

1. **Encrypted storage** &mdash; every document is encrypted at rest with AES-256-GCM using envelope
   encryption (a random per-document key, wrapped by a single master key). See "Security model" below.
   Documents can also be **viewed in-browser** (PDF/image/text rendered in a modal) as well as downloaded.
2. **AI scanning** &mdash; on upload, a background job OCRs the document (Tesseract, with native text
   extraction for text-based PDFs), then sends the extracted text to Claude for classification, tagging,
   and summarization. Results display as a document-type badge, a plain-English summary paragraph, and
   chips for key entities mentioned &mdash; not a wall of run-on text.
3. **Files with multiple sections** &mdash; a "File" (e.g. *123 Main St Property*) is a container for one or
   more ordered "Sections" (e.g. *Deeds*, *Correspondence*, *Invoices*), each holding any number of uploaded
   documents. **Templates** (Templates in the nav, editor+) let you predefine a set of sections once (e.g.
   "Real Estate Property" &rarr; Deeds/Correspondence/Surveys/Title Insurance) and apply it when creating a
   new file, instead of adding each section by hand every time.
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

### 1. Bring up the stack

```bash
docker compose up --build
```

Only `POSTGRES_PASSWORD` needs a real value before this step — copy `.env.example` to `.env` and set it
(anything else can be left blank; see "What setup.sh automates" below for what happens if you skip that).
This starts Postgres (with pgvector), runs migrations automatically, and serves the app at
**http://localhost:8080**.

### 2. Finish setup in your browser

Open **http://localhost:8080**. Since no account exists yet, you'll land on a first-run setup wizard instead
of a login screen:

1. **Admin account** &mdash; name, email, password. This becomes the first (and initially only) user, with
   full admin rights.
2. **AI features** &mdash; optionally paste an Anthropic API key (for document scanning) and/or a Voyage AI
   key (for semantic search), right in the browser. Skip either one and add it later &mdash; nothing else
   requires them, documents still upload and store encrypted regardless.

That's it — no `curl`, no shell access, no editing `.env` for the keys. Once submitted you're logged in as
admin and land on the dashboard. Keys entered this way are encrypted at rest in the database (see "Security
model" below) and can be viewed/replaced/removed later from **Settings** (admin-only, in the top nav).

As admin, create additional users (with `admin`, `editor`, or `viewer` roles) from **Settings** in the top
nav &mdash; add a name/email/temporary password/role, or deactivate an existing user (you can't deactivate
your own account, to avoid locking yourself out).

### Optional: `./setup.sh` for a fully scripted install

```bash
./setup.sh
```

Does the same thing end-to-end from the command line instead of the browser wizard &mdash; useful for
scripted/non-interactive installs (e.g. `ADMIN_EMAIL`/`ADMIN_PASSWORD`/`ADMIN_FULL_NAME` env vars instead of
prompts). It creates `.env`, generates a random `POSTGRES_PASSWORD`, optionally prompts for the AI keys, runs
`docker compose up -d --build`, waits for the app to respond, and calls the same bootstrap-admin endpoint the
wizard uses. Safe to re-run: every step is idempotent, and it detects an existing admin account and skips
creating another one (if you've already gone through the browser wizard, running this afterward is a no-op
past the `docker compose` step).

If you use `setup.sh` non-interactively and never provide `ANTHROPIC_API_KEY`/`VOYAGE_API_KEY`, the browser
wizard has already been "used up" by the admin account it created — add or change keys afterward from
**Settings**, not by re-running the wizard.

The document encryption key (`MASTER_KEY_B64`) and JWT signing secret are **not** something you need to
generate yourself either way: the backend creates them automatically the first time it starts and persists
them inside the `document_storage` Docker volume, so they survive container restarts/rebuilds. `setup.sh`
prints the command to view/back up the encryption key at the end — **do that**, since losing it makes every
stored document permanently unrecoverable.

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
- **Anthropic/Voyage API keys** entered through the setup wizard or Settings are encrypted directly with the
  master key before being stored (see `app/services/ai_config.py`) and are never returned by the API once
  set &mdash; only whether a key is configured, not its value. Keys set via `.env`/environment variables
  instead still work exactly as before; a database-stored key just takes precedence if both are present.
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
- The in-browser document viewer previews PDFs, images, and text files (the types the OCR pipeline already
  handles); anything else (e.g. Word/Excel files) falls back to "download instead" rather than an inline
  preview.
- The 50MB per-upload limit (`MAX_UPLOAD_BYTES` in `backend/app/routers/documents.py`) is a sane default;
  raise it if you expect larger scanned files.
