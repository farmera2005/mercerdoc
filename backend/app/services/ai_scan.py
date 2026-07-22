"""Background pipeline run after a document is uploaded:

  1. Decrypt the file (in memory only).
  2. Extract text (OCR for scans/images, native extraction for text PDFs).
  3. Classify it with Claude (document type, summary, tags, key entities).
  4. Embed the text with Voyage AI for semantic search.
  5. Encrypt and store the extracted text / summary, store tags + embedding,
     mark the document as scan complete (or failed, with a reason).
"""

import json
import logging
import uuid

from app.config import get_settings
from app.core.encryption import encrypt_text
from app.database import SessionLocal
from app.models.document import Document, ScanStatus
from app.services import ai_config, embeddings, storage, storage_backends
from app.services.claude_scan import classify_document
from app.services.ocr import extract_text

logger = logging.getLogger(__name__)


def process_document_scan(document_id: uuid.UUID) -> None:
    settings = get_settings()
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if not document:
            return

        document.scan_status = ScanStatus.processing
        document.scan_error = None
        db.commit()

        try:
            backend = storage_backends.get_backend_for_document(document)
            data_key = storage.unwrap_document_data_key(document.encrypted_data_key, document.data_key_nonce)
            plaintext = storage.load_decrypted_file(backend, document.storage_path, document.file_nonce, data_key)

            extracted_text = extract_text(plaintext, document.mime_type)

            if extracted_text.strip():
                ciphertext, nonce = encrypt_text(data_key, extracted_text)
                document.encrypted_extracted_text = ciphertext
                document.extracted_text_nonce = nonce

            summary_text_for_embedding = ""
            anthropic_key = ai_config.get_effective_anthropic_key(db) if settings.ai_scan_enabled else None
            if anthropic_key:
                result = classify_document(extracted_text, document.original_filename, anthropic_key)
                document.ai_tags = result.tags
                summary_text_for_embedding = result.as_summary_text()

                # Stored structured (not the flattened text above) so the UI can render a
                # type badge, a plain summary paragraph, and entity chips separately
                # instead of one run-on string.
                summary_payload = json.dumps(
                    {
                        "document_type": result.document_type,
                        "summary": result.summary,
                        "key_entities": result.key_entities,
                    }
                )
                ciphertext, nonce = encrypt_text(data_key, summary_payload)
                document.encrypted_ai_summary = ciphertext
                document.ai_summary_nonce = nonce

            voyage_key = ai_config.get_effective_voyage_key(db) if settings.semantic_search_enabled else None
            if voyage_key:
                embedding_input = (
                    summary_text_for_embedding + "\n\n" + extracted_text
                ).strip() or document.original_filename
                document.embedding = embeddings.embed_document_text(embedding_input, voyage_key)

            document.scan_status = ScanStatus.complete
        except Exception as exc:  # noqa: BLE001 - report any pipeline failure on the document
            logger.exception("AI scan failed for document %s", document_id)
            document.scan_status = ScanStatus.failed
            document.scan_error = str(exc)[:2000]

        db.commit()
    finally:
        db.close()
