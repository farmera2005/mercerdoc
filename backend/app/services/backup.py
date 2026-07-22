"""Full-instance backup: export everything (database rows + decrypted document
content + decrypted secrets) into a single AES-encrypted ZIP, and restore it
back with a full wipe-and-replace.

Documents are normally encrypted at rest with this server's own master key
(see app.core.encryption), which makes a backup tied to one server's key
useless anywhere else. Instead, export decrypts everything and re-encrypts
the whole archive with a passphrase the admin chooses; import decrypts the
archive with that passphrase and re-encrypts document content/secrets with
whatever master key the destination server currently has. That makes a
backup portable across servers and master-key rotations, at the cost of the
passphrase being the only thing protecting the plaintext inside the archive.

Import is a full wipe: every existing user, cabinet, file, section, and
document is replaced with what's in the backup. To avoid ever losing data on
a failed restore, nothing on disk/SMB is deleted until after the new data has
been fully validated, written, and committed to the database -- a failure at
any point before that leaves the original system completely untouched (at
worst, the previous generation's document blobs become orphaned bytes that
have to be cleaned up manually; nothing already there is destroyed on the
same run that failed to replace it).
"""

import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pyzipper
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.encryption import (
    decrypt_text,
    decrypt_with_master_key,
    encrypt_bytes,
    encrypt_text,
    encrypt_with_master_key,
    generate_data_key,
    wrap_data_key,
)
from app.models.app_settings import AppSettings
from app.models.cabinet import Cabinet, CabinetAccess, StorageType
from app.models.document import Document, ScanStatus
from app.models.file import CabinetFile
from app.models.file_template import FileTemplate
from app.models.section import Section
from app.models.user import Role, User
from app.services import storage, storage_backends
from app.services.storage_backends import StorageError

BACKUP_FORMAT = "mercer-filing-cabinet-backup"
BACKUP_VERSION = 1
IMPORT_CONFIRM_PHRASE = "DELETE ALL EXISTING DATA"


class BackupError(RuntimeError):
    """Raised for any export/import failure meant to be shown to the admin."""


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _parse_iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _floats(vector) -> list[float] | None:
    return None if vector is None else [float(x) for x in vector]


def export_backup(db: Session, password: str, dest_path: Path) -> None:
    users = db.scalars(select(User)).all()
    cabinets = db.scalars(select(Cabinet)).all()
    cabinet_access = db.scalars(select(CabinetAccess)).all()
    file_templates = db.scalars(select(FileTemplate)).all()
    cabinet_files = db.scalars(select(CabinetFile)).all()
    sections = db.scalars(select(Section)).all()
    documents = db.scalars(select(Document)).all()
    app_settings = db.get(AppSettings, 1)

    cabinets_by_id = {c.id: c for c in cabinets}
    file_to_cabinet_id = {f.id: f.cabinet_id for f in cabinet_files}
    section_to_cabinet_id = {s.id: file_to_cabinet_id[s.file_id] for s in sections}

    backend_cache: dict[uuid.UUID, storage_backends.StorageBackend] = {}

    def _backend(cabinet_id: uuid.UUID) -> storage_backends.StorageBackend:
        if cabinet_id not in backend_cache:
            backend_cache[cabinet_id] = storage_backends.get_backend_for_cabinet(cabinets_by_id[cabinet_id])
        return backend_cache[cabinet_id]

    with pyzipper.AESZipFile(
        dest_path, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES
    ) as zf:
        zf.setpassword(password.encode("utf-8"))

        documents_meta = []
        for doc in documents:
            cabinet_id = section_to_cabinet_id[doc.section_id]
            try:
                backend = _backend(cabinet_id)
                data_key = storage.unwrap_document_data_key(doc.encrypted_data_key, doc.data_key_nonce)
                plaintext = storage.load_decrypted_file(backend, doc.storage_path, doc.file_nonce, data_key)
            except StorageError as exc:
                raise BackupError(
                    f"Could not read document {doc.original_filename!r} ({doc.id}) for export: {exc}"
                ) from exc

            extracted_text = None
            if doc.encrypted_extracted_text is not None and doc.extracted_text_nonce is not None:
                extracted_text = decrypt_text(data_key, doc.encrypted_extracted_text, doc.extracted_text_nonce)
            ai_summary_raw = None
            if doc.encrypted_ai_summary is not None and doc.ai_summary_nonce is not None:
                ai_summary_raw = decrypt_text(data_key, doc.encrypted_ai_summary, doc.ai_summary_nonce)

            content_file = f"documents/{doc.id}.bin"
            zf.writestr(content_file, plaintext)

            documents_meta.append(
                {
                    "id": str(doc.id),
                    "section_id": str(doc.section_id),
                    "original_filename": doc.original_filename,
                    "mime_type": doc.mime_type,
                    "size_bytes": doc.size_bytes,
                    "uploaded_by": str(doc.uploaded_by),
                    "uploaded_at": _iso(doc.uploaded_at),
                    "scan_status": doc.scan_status.value,
                    "scan_error": doc.scan_error,
                    "ai_tags": doc.ai_tags,
                    "embedding": _floats(doc.embedding),
                    "extracted_text": extracted_text,
                    "ai_summary_raw": ai_summary_raw,
                    "content_file": content_file,
                }
            )

        app_settings_meta = None
        if app_settings is not None:
            app_settings_meta = {
                "anthropic_api_key": (
                    decrypt_with_master_key(app_settings.encrypted_anthropic_key, app_settings.anthropic_key_nonce)
                    if app_settings.encrypted_anthropic_key is not None
                    else None
                ),
                "voyage_api_key": (
                    decrypt_with_master_key(app_settings.encrypted_voyage_key, app_settings.voyage_key_nonce)
                    if app_settings.encrypted_voyage_key is not None
                    else None
                ),
            }

        manifest = {
            "format": BACKUP_FORMAT,
            "version": BACKUP_VERSION,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "users": [
                {
                    "id": str(u.id),
                    "email": u.email,
                    "hashed_password": u.hashed_password,
                    "full_name": u.full_name,
                    "role": u.role.value,
                    "is_active": u.is_active,
                    "created_at": _iso(u.created_at),
                }
                for u in users
            ],
            "cabinets": [
                {
                    "id": str(c.id),
                    "name": c.name,
                    "description": c.description,
                    "storage_type": c.storage_type.value,
                    "smb_server": c.smb_server,
                    "smb_share": c.smb_share,
                    "smb_path": c.smb_path,
                    "smb_domain": c.smb_domain,
                    "smb_username": c.smb_username,
                    "smb_password": (
                        decrypt_with_master_key(c.encrypted_smb_password, c.smb_password_nonce)
                        if c.storage_type == StorageType.smb
                        else None
                    ),
                    "created_by": str(c.created_by),
                    "created_at": _iso(c.created_at),
                    "updated_at": _iso(c.updated_at),
                }
                for c in cabinets
            ],
            "cabinet_access": [
                {
                    "id": str(a.id),
                    "cabinet_id": str(a.cabinet_id),
                    "user_id": str(a.user_id),
                    "granted_by": str(a.granted_by),
                    "granted_at": _iso(a.granted_at),
                }
                for a in cabinet_access
            ],
            "file_templates": [
                {
                    "id": str(t.id),
                    "name": t.name,
                    "description": t.description,
                    "section_titles": t.section_titles,
                    "created_by": str(t.created_by),
                    "created_at": _iso(t.created_at),
                }
                for t in file_templates
            ],
            "cabinet_files": [
                {
                    "id": str(f.id),
                    "cabinet_id": str(f.cabinet_id),
                    "title": f.title,
                    "description": f.description,
                    "tags": f.tags,
                    "created_by": str(f.created_by),
                    "created_at": _iso(f.created_at),
                    "updated_at": _iso(f.updated_at),
                }
                for f in cabinet_files
            ],
            "sections": [
                {
                    "id": str(s.id),
                    "file_id": str(s.file_id),
                    "title": s.title,
                    "position": s.position,
                    "created_at": _iso(s.created_at),
                }
                for s in sections
            ],
            "documents": documents_meta,
            "app_settings": app_settings_meta,
        }
        zf.writestr("data.json", json.dumps(manifest).encode("utf-8"))


def _open_and_read_manifest(zip_path: Path, password: str) -> tuple[pyzipper.AESZipFile, dict]:
    try:
        zf = pyzipper.AESZipFile(zip_path)
    except zipfile.BadZipFile as exc:
        raise BackupError("This isn't a valid ZIP file.") from exc

    zf.setpassword(password.encode("utf-8"))
    try:
        raw_manifest = zf.read("data.json")
    except RuntimeError as exc:
        zf.close()
        raise BackupError("Incorrect backup password, or the file is corrupted.") from exc
    except KeyError as exc:
        zf.close()
        raise BackupError("This doesn't look like a Mercer Filing Cabinet backup.") from exc

    try:
        manifest = json.loads(raw_manifest)
    except json.JSONDecodeError as exc:
        zf.close()
        raise BackupError("Backup manifest is not valid JSON.") from exc

    if manifest.get("format") != BACKUP_FORMAT:
        zf.close()
        raise BackupError("This doesn't look like a Mercer Filing Cabinet backup.")
    if manifest.get("version") != BACKUP_VERSION:
        zf.close()
        raise BackupError(f"Unsupported backup version: {manifest.get('version')!r}")

    return zf, manifest


def import_backup(db: Session, zip_path: Path, password: str) -> dict:
    zf, manifest = _open_and_read_manifest(zip_path, password)
    try:
        return _restore_from_manifest(db, zf, manifest)
    finally:
        zf.close()


def _restore_from_manifest(db: Session, zf: pyzipper.AESZipFile, manifest: dict) -> dict:
    # Gather (backend, storage_path) for every document that exists *before*
    # the wipe, but don't delete anything yet -- see module docstring on why
    # cleanup is deferred until after a successful commit.
    stale_blobs: list[tuple[storage_backends.StorageBackend, str]] = []
    for doc in db.scalars(select(Document)).all():
        try:
            stale_blobs.append((storage_backends.get_backend_for_document(doc), doc.storage_path))
        except StorageError:
            pass  # can't resolve its backend any more; nothing we can do about that blob

    db.execute(delete(Cabinet))  # cascades to cabinet_files, sections, documents, cabinet_access
    db.execute(delete(FileTemplate))
    db.execute(delete(User))
    db.execute(delete(AppSettings))
    db.flush()

    for u in manifest.get("users", []):
        db.add(
            User(
                id=uuid.UUID(u["id"]),
                email=u["email"],
                hashed_password=u["hashed_password"],
                full_name=u["full_name"],
                role=Role(u["role"]),
                is_active=u["is_active"],
                created_at=_parse_iso(u["created_at"]),
            )
        )
    db.flush()

    cabinets_by_id: dict[uuid.UUID, Cabinet] = {}
    for c in manifest.get("cabinets", []):
        storage_type = StorageType(c["storage_type"])
        cabinet = Cabinet(
            id=uuid.UUID(c["id"]),
            name=c["name"],
            description=c.get("description"),
            storage_type=storage_type,
            smb_server=c.get("smb_server"),
            smb_share=c.get("smb_share"),
            smb_path=c.get("smb_path"),
            smb_domain=c.get("smb_domain"),
            smb_username=c.get("smb_username"),
            created_by=uuid.UUID(c["created_by"]),
            created_at=_parse_iso(c["created_at"]),
            updated_at=_parse_iso(c["updated_at"]),
        )
        if storage_type == StorageType.smb and c.get("smb_password"):
            ciphertext, nonce = encrypt_with_master_key(c["smb_password"])
            cabinet.encrypted_smb_password = ciphertext
            cabinet.smb_password_nonce = nonce
        db.add(cabinet)
        cabinets_by_id[cabinet.id] = cabinet
    db.flush()

    for a in manifest.get("cabinet_access", []):
        db.add(
            CabinetAccess(
                id=uuid.UUID(a["id"]),
                cabinet_id=uuid.UUID(a["cabinet_id"]),
                user_id=uuid.UUID(a["user_id"]),
                granted_by=uuid.UUID(a["granted_by"]),
                granted_at=_parse_iso(a["granted_at"]),
            )
        )

    for t in manifest.get("file_templates", []):
        db.add(
            FileTemplate(
                id=uuid.UUID(t["id"]),
                name=t["name"],
                description=t.get("description"),
                section_titles=t.get("section_titles", []),
                created_by=uuid.UUID(t["created_by"]),
                created_at=_parse_iso(t["created_at"]),
            )
        )

    files_by_id: dict[uuid.UUID, CabinetFile] = {}
    for f in manifest.get("cabinet_files", []):
        cabinet_file = CabinetFile(
            id=uuid.UUID(f["id"]),
            cabinet_id=uuid.UUID(f["cabinet_id"]),
            title=f["title"],
            description=f.get("description"),
            tags=f.get("tags", []),
            created_by=uuid.UUID(f["created_by"]),
            created_at=_parse_iso(f["created_at"]),
            updated_at=_parse_iso(f["updated_at"]),
        )
        db.add(cabinet_file)
        files_by_id[cabinet_file.id] = cabinet_file
    db.flush()

    section_to_cabinet_id: dict[uuid.UUID, uuid.UUID] = {}
    for s in manifest.get("sections", []):
        file_id = uuid.UUID(s["file_id"])
        section = Section(
            id=uuid.UUID(s["id"]),
            file_id=file_id,
            title=s["title"],
            position=s.get("position", 0),
            created_at=_parse_iso(s["created_at"]),
        )
        db.add(section)
        section_to_cabinet_id[section.id] = files_by_id[file_id].cabinet_id
    db.flush()

    backend_cache: dict[uuid.UUID, storage_backends.StorageBackend] = {}

    def _backend(cabinet_id: uuid.UUID) -> storage_backends.StorageBackend:
        if cabinet_id not in backend_cache:
            backend_cache[cabinet_id] = storage_backends.get_backend_for_cabinet(cabinets_by_id[cabinet_id])
        return backend_cache[cabinet_id]

    restored_documents = 0
    for d in manifest.get("documents", []):
        section_id = uuid.UUID(d["section_id"])
        cabinet_id = section_to_cabinet_id[section_id]
        try:
            plaintext = zf.read(d["content_file"])
        except (KeyError, RuntimeError) as exc:
            raise BackupError(f"Could not read document {d.get('original_filename')!r} from the backup: {exc}") from exc

        data_key = generate_data_key()
        ciphertext, file_nonce = encrypt_bytes(data_key, plaintext)
        encrypted_data_key, data_key_nonce = wrap_data_key(data_key)
        relative_path = f"{uuid.uuid4()}.enc"
        try:
            _backend(cabinet_id).write(relative_path, ciphertext)
        except StorageError as exc:
            raise BackupError(f"Failed writing document {d['original_filename']!r}: {exc}") from exc

        encrypted_extracted_text = extracted_text_nonce = None
        if d.get("extracted_text"):
            encrypted_extracted_text, extracted_text_nonce = encrypt_text(data_key, d["extracted_text"])
        encrypted_ai_summary = ai_summary_nonce = None
        if d.get("ai_summary_raw"):
            encrypted_ai_summary, ai_summary_nonce = encrypt_text(data_key, d["ai_summary_raw"])

        db.add(
            Document(
                id=uuid.UUID(d["id"]),
                section_id=section_id,
                original_filename=d["original_filename"],
                mime_type=d["mime_type"],
                size_bytes=d["size_bytes"],
                storage_path=relative_path,
                file_nonce=file_nonce,
                encrypted_data_key=encrypted_data_key,
                data_key_nonce=data_key_nonce,
                uploaded_by=uuid.UUID(d["uploaded_by"]),
                uploaded_at=_parse_iso(d["uploaded_at"]),
                scan_status=ScanStatus(d["scan_status"]),
                scan_error=d.get("scan_error"),
                ai_tags=d.get("ai_tags", []),
                embedding=d.get("embedding"),
                encrypted_extracted_text=encrypted_extracted_text,
                extracted_text_nonce=extracted_text_nonce,
                encrypted_ai_summary=encrypted_ai_summary,
                ai_summary_nonce=ai_summary_nonce,
            )
        )
        restored_documents += 1

    app_settings_data = manifest.get("app_settings")
    if app_settings_data:
        settings_row = AppSettings(id=1)
        if app_settings_data.get("anthropic_api_key"):
            ciphertext, nonce = encrypt_with_master_key(app_settings_data["anthropic_api_key"])
            settings_row.encrypted_anthropic_key = ciphertext
            settings_row.anthropic_key_nonce = nonce
        if app_settings_data.get("voyage_api_key"):
            ciphertext, nonce = encrypt_with_master_key(app_settings_data["voyage_api_key"])
            settings_row.encrypted_voyage_key = ciphertext
            settings_row.voyage_key_nonce = nonce
        db.add(settings_row)

    db.commit()

    # Only now, after the new data is durably committed, reclaim space used by
    # the previous generation's document blobs. Best-effort: an unreachable
    # backend here just means some orphaned bytes, not a data-loss risk.
    for backend, storage_path in stale_blobs:
        try:
            storage.delete_file(backend, storage_path)
        except StorageError:
            pass

    return {
        "users": len(manifest.get("users", [])),
        "cabinets": len(manifest.get("cabinets", [])),
        "cabinet_files": len(manifest.get("cabinet_files", [])),
        "sections": len(manifest.get("sections", [])),
        "documents": restored_documents,
    }
