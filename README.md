# Mercer Filing Cabinet

A self-hosted, encrypted document filing cabinet for company records: upload documents, have them
automatically OCR'd and classified by Claude, organize them into multi-section "files" inside access-controlled
cabinets, and find anything again with semantic search.

## Feature summary

1. **Cabinets** &mdash; the top-level container. Every file lives inside exactly one cabinet, and a cabinet is
   only visible to admins (always) and to users an admin has explicitly granted access to (**Manage access**
   on the cabinet page). Each cabinet also picks where its documents physically live: this server's local
   disk, or a network SMB/CIFS share the app connects to directly with credentials you provide.
2. **Encrypted storage** &mdash; every document is encrypted at rest with AES-256-GCM using envelope
   encryption (a random per-document key, wrapped by a single master key). See "Security model" below.
   Documents can also be **viewed in-browser** (PDF/image/text rendered in a modal) as well as downloaded.
3. **AI scanning** &mdash; on upload, a background job OCRs the document (Tesseract, with native text
   extraction for text-based PDFs), then sends the extracted text to Claude for classification, tagging,
   and summarization. Results display as a document-type badge, a plain-English summary paragraph, and
   chips for key entities mentioned &mdash; not a wall of run-on text.
4. **Files with multiple sections** &mdash; a "File" (e.g. *123 Main St Property*) is a container for one or
   more ordered "Sections" (e.g. *Deeds*, *Correspondence*, *Invoices*), each holding any number of uploaded
   documents. **Templates** (Templates in the nav, editor+) let you predefine a set of sections once (e.g.
   "Real Estate Property" &rarr; Deeds/Correspondence/Surveys/Title Insurance) and apply it when creating a
   new file, instead of adding each section by hand every time.
5. **Robust search** &mdash; semantic search (Voyage AI embeddings + pgvector cosine similarity) lets you
   search by meaning, not just exact keywords, with optional filters by tag, file, section, and date range.
   Results only ever surface documents from cabinets you have access to.
6. **Editing** &mdash; cabinets, files, sections, and templates can all be renamed/updated after creation, not
   just deleted and recreated. Edit permission on a resource always mirrors that resource's create permission
   (see "Roles" below), so admins can edit everything. **Settings** (admin-only, AI keys and user management)
   lists every user with an **Edit** action &mdash; change name, email, role, active status, or reset a
   password &mdash; alongside the existing add/deactivate actions.
7. **Backup and restore** (Settings, admin-only) &mdash; export every cabinet, file, section, document, user,
   and template into one password-protected ZIP, and restore from one later. See "Backup and restore" below.
8. **Updating** (Settings, admin-only) &mdash; the app shows its current version, can check whether a newer
   one exists, and can trigger an update directly with an in-app **Update now** button (in addition to the
   admin-run `./update.sh` script). See "Updating" below.
9. **Custom fields** &mdash; an admin can add fields (text, number, date, or a dropdown of fixed choices) to
   a cabinet from **Custom fields** on the cabinet page; every file in that cabinet shares the same set of
   fields to fill in and edit. See "Custom fields" below.

## Architecture

- **Backend**: Python 3.11 + FastAPI, SQLAlchemy, Alembic migrations
- **Database**: PostgreSQL 16 + the `pgvector` extension
- **Frontend**: React + TypeScript (Vite), served in production via nginx
- **Auth**: JWT bearer tokens, role-based access control (`admin` / `editor` / `viewer`), plus per-cabinet
  access grants (see "Cabinets and storage locations" below)
- **AI**: Anthropic Claude API for document classification/summarization; Voyage AI for embeddings
- **Storage**: local disk, or a network SMB/CIFS share via `smbprotocol` (pure Python, no OS-level mount needed)
- **Deployment**: Docker Compose (db + backend + frontend), designed to run on a local/on-prem server

```
company records
  └─ Cabinet                         e.g. "Main Office Records" (local) or "Branch Office" (network share)
       └─ CabinetFile ("File")       e.g. "123 Main St Property"
            └─ Section               e.g. "Deeds", "Correspondence", "Invoices"
                 └─ Document         the actual uploaded, encrypted file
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
admin and land on the (empty) Cabinets list. Keys entered this way are encrypted at rest in the database (see
"Security model" below) and can be viewed/replaced/removed later from **Settings** (admin-only, in the top nav).

Create your first **cabinet** from that page (name it, pick local or network storage — see "Cabinets and
storage locations" below), then create a file inside it to start uploading documents.

As admin, create additional users (with `admin`, `editor`, or `viewer` roles) from **Settings** in the top
nav &mdash; add a name/email/temporary password/role, or deactivate an existing user (you can't deactivate
your own account, to avoid locking yourself out). A new user can't see any cabinet until you grant them
access to it from that cabinet's **Manage access** panel.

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

Role governs *what* a user can do; it's a separate axis from cabinet access, which governs *which cabinets*
they can see at all (below). A viewer with access to a cabinet can browse and download within it; a viewer
with no access to a cabinet can't tell it exists.

| Role   | Can do |
|--------|--------|
| viewer | View files, sections, documents (in cabinets they have access to); search; download |
| editor | Everything viewer can, plus create *and edit* cabinet files/sections/templates, upload documents, trigger rescans |
| admin  | Everything editor can, plus create/delete/edit cabinets, grant/revoke cabinet access, delete files/sections/documents, manage users (including editing any user), and access **Settings** &mdash; the only role that can see it, whether from the nav or by URL |

Editing a resource always requires the same role as creating it, so nothing an editor can build is locked to
admin-only afterwards &mdash; and since admin satisfies every lower check, admins can edit anything above.

## Cabinets and storage locations

A **cabinet** is the top-level container everything else lives inside. Only admins can create, delete, or
grant/revoke access to a cabinet (**Manage access** on the cabinet page); admins can always see every
cabinet, and everyone else sees only the ones they've been granted. A cabinet a user can't access behaves
exactly like one that doesn't exist (the API returns 404, not 403, so its existence isn't leaked).

Each cabinet picks its storage type once, at creation time, and that choice is permanent (there's no tool
to move a cabinet from local to network storage or back):

- **Local** &mdash; documents are encrypted and written under this server's own storage volume, in a
  subdirectory unique to that cabinet.
- **Network (SMB/CIFS share)** &mdash; documents are encrypted and written directly to a Windows-style file
  share over the network, using the server address, share name, optional subfolder, and credentials you
  provide. The app connects to the share itself (via `smbprotocol`) — nothing needs to be pre-mounted at the
  OS/Docker level. The connection is tested (and the target folder created if needed) before the cabinet is
  saved, so a typo in the server address or a rejected password fails immediately with a clear error instead
  of silently failing on the first upload. The SMB password is encrypted at rest the same way as the AI API
  keys and is never returned by the API once set.

While the storage *type* is fixed, a network cabinet's connection settings are not: **Edit cabinet** on a
network-storage cabinet lets an admin update the server address, share, subfolder, domain, username, and/or
password (leave the password blank to keep the current one). The new settings are re-tested the same way as
at creation time before anything is saved, so a bad update is rejected up front rather than breaking uploads
later. Changing the server/share/folder does **not** move any already-uploaded documents — they stay at the
old location on the file server, so pointing a cabinet at a different path/share can make its existing
documents unreadable until you either change the setting back or move the files yourself. The UI warns about
this whenever you edit a network cabinet's settings.

Cabinets (and everything inside them — files, sections, documents) can be deleted permanently by an admin.
Because this cascades to every document in the cabinet, the UI requires typing the cabinet's exact name into
a confirmation field before the delete button enables, similar to the backup restore's confirmation phrase.

## Custom fields

**Custom fields** on a cabinet page (admin-only to manage) let you define extra enterable fields beyond the
built-in title/description/tags — e.g. *Case Number* (text), *Property Value* (number), *Closing Date*
(date), or *Status* (a dropdown of fixed choices you define). The field schema lives on the **cabinet**, so
every file inside it shares the same set of fields; anyone who can edit a file (editor+) can fill in or
change its values, and the values show up right on the file page.

Values are validated against the field's type before saving: a number field rejects non-numeric input, a
date field requires `YYYY-MM-DD`, and a dropdown only accepts one of its defined options — an empty value is
always allowed regardless of type, so a file doesn't need every field filled in immediately. Deleting a
field definition doesn't touch files that already had a value for it; that value just stops being shown,
since the display is driven by the cabinet's current field list, not a scan of old data.

## Backup and restore

**Settings → Backup** (admin-only) can export the entire instance &mdash; every user, cabinet, cabinet
access grant, file template, file, section, document (content included), and the AI/SMB secrets &mdash; into
a single ZIP, and restore from one later.

- **Export** decrypts everything (document content, extracted text, AI summaries, SMB passwords, AI API
  keys) and re-encrypts the whole archive with a passphrase you choose at export time (AES via `pyzipper`).
  That makes the backup portable to any server regardless of its master key, at the cost of the passphrase
  being the only thing protecting the plaintext inside &mdash; store it like you would the documents
  themselves.
- **Import is a full restore, not a merge.** Every existing user, cabinet, file, section, and document is
  deleted and replaced with what's in the backup, preserving the backup's original IDs. This is destructive
  and can't be undone, so the UI requires typing an exact confirmation phrase before the restore button
  enables. Because your own account may not exist in the backup you're restoring, you're signed out
  immediately afterward and need to log in again with an account from the restored data.
- **Failure safety**: nothing on disk or on an SMB share is deleted until the new data has been fully
  written and committed to the database. If a restore fails partway through (bad password, unreachable SMB
  share, corrupted archive), the original data is completely untouched — worst case, restoring successfully
  leaves the *previous* generation's document files as orphaned bytes in local/SMB storage, which is safe to
  clean up manually once you've confirmed the restore worked.
- Restoring re-encrypts documents and secrets with whatever master key the destination server currently has,
  and carries semantic-search embeddings forward as-is (no API key needed to make search work again
  immediately after a restore).

## Updating

**Settings → Software version** (admin-only) shows the version currently running and has a **Check for
updates** button, which does a best-effort lookup against this repository's GitHub releases/tags. If that
repo is private, rate-limited, or unreachable (air-gapped deployments), the check just reports that it
couldn't tell — that's expected, not an error, and doesn't block anything.

There are two ways to actually install an update: the in-app **Update now** button, or running `./update.sh`
by hand. Both take a full backup first and run the exact same pull/build/restart sequence — the button is
just a convenient trigger for it.

### Option A: `./update.sh` (no extra setup required)

Run directly on the server:

```
./update.sh
```

What it does, in order, refusing to continue if any step looks unsafe:

1. Refuses to run if there are uncommitted changes to tracked files, or if the backend container isn't
   currently running.
2. Fetches from `origin` and shows what commits (if any) are new on the tracked branch, then asks for
   confirmation.
3. **Always takes a full encrypted backup first** (prompts for a backup password, same mechanism as
   Settings → Backup, run directly inside the container via a small CLI so it doesn't need an admin login).
   The backup is copied out to `./backups/` on the host and verified non-empty before anything else happens
   — if the backup fails for any reason, the script stops right there.
4. `git pull --ff-only` (refuses a non-fast-forward pull rather than guessing how to merge/rebase for you),
   `docker compose build`, `docker compose up -d`. Database migrations run automatically on backend startup,
   same as they do on every boot — there's no separate migration step.
5. Polls `/api/health` until the app responds, then prints the version change and where the backup landed.

If something goes wrong after updating, the printed instructions cover both options: restore the pre-update
backup from Settings → Backup (replaces all data with the backed-up state), or roll back the code with
`git checkout <previous commit> && docker compose build && docker compose up -d` if the problem is
code-only and the data is fine.

### Option B: the in-app "Update now" button (requires `update-daemon.sh` running on the host)

Updating the backend means stopping and replacing the very container that would be running the update — a
process doing that from inside its own soon-to-be-replaced container risks being killed mid-sequence (e.g.
after `docker compose up -d` stops the old container but before the new one is confirmed healthy), leaving
the stack down with nothing left to finish the job. So the button doesn't update anything by itself: it just
queues a request. A small companion script, **`update-daemon.sh`**, runs directly on the host (outside any
container, so it's never a casualty of the containers it's restarting) and polls for that request every few
seconds, running the same backup → pull → build → restart sequence as `update.sh`.

To enable the button, install the daemon as a systemd service once per server:

```
sudo cp mercerdoc-update-daemon.service.example /etc/systemd/system/mercerdoc-update-daemon.service
sudo sed -i 's#/opt/mercerdoc#/actual/path/to/this/checkout#' /etc/systemd/system/mercerdoc-update-daemon.service
sudo systemctl daemon-reload
sudo systemctl enable --now mercerdoc-update-daemon
```

(`Restart=always` means it comes back after a crash or reboot — a bare `nohup ... &` wouldn't.) Then, from
**Settings → Software version**, click **Update now**, enter a backup password, and confirm. The page polls
`/api/update/status` every few seconds and shows progress (queued → backing up → updating), tolerating the
brief window where the backend is unreachable mid-restart, then reports success (with the version change) or
failure (with the error and where the pre-update backup landed) once the daemon finishes. If the daemon isn't
installed/running, the trigger just sits queued forever — falling back to `./update.sh` always works
regardless.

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
- **SMB/network share credentials** are encrypted at rest the same way as the AI API keys (master-key
  encryption, never returned by the API once set). Each cabinet's SMB connection uses its own private
  connection cache in the backend process — verified empirically (not just assumed), the underlying SMB
  client library otherwise silently reuses a cached session for a server regardless of which
  username/password is passed on a later call, which would let two cabinets pointing at the same file server
  cross-contaminate credentials without per-cabinet isolation.
- **Passwords** are hashed with bcrypt; sessions are JWTs with an 8-hour default expiry
  (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- **Not yet implemented** (roadmap candidates, not needed for the current scope): per-file/per-section access
  control within a cabinet (today access is granted per-cabinet, not per-document, and role still governs
  what a user with cabinet access can do), audit logging of who viewed/downloaded what, virus/malware
  scanning of uploads, at-rest encryption key rotation tooling, moving an existing cabinet to a different
  storage backend.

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

The SMB storage backend tests (`app/tests/test_smb_storage_backend.py`) skip automatically unless a real SMB
server is reachable at `127.0.0.1:445` — they exercise `smbclient` against a real share on purpose (a mocked
SMB client would only prove the mock is self-consistent). To run them locally: install Samba, add a share and
a user, start `smbd`, then set `SMB_TEST_SERVER`/`SMB_TEST_SHARE`/`SMB_TEST_USERNAME`/`SMB_TEST_PASSWORD` env
vars if they differ from the defaults in that file.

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
- A network (SMB) cabinet needs the backend container to actually be able to reach that server (same
  network/VPN, port 445 open). There's no share-browsing UI — you type in the exact server, share, and
  optional subfolder, and creation fails with a clear error if any of it doesn't check out.
- No per-document access control within a cabinet yet — anyone with access to a cabinet (granted by an
  admin) can see everything in it, subject to their role.
