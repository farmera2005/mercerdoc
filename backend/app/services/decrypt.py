from app.core.encryption import decrypt_text
from app.models.document import Document
from app.services import storage


def decrypt_document_text_fields(document: Document) -> tuple[str | None, str | None]:
    """Decrypt a document's extracted OCR text and AI summary, if present."""
    if document.encrypted_extracted_text is None and document.encrypted_ai_summary is None:
        return None, None

    data_key = storage.unwrap_document_data_key(document.encrypted_data_key, document.data_key_nonce)

    extracted_text = None
    if document.encrypted_extracted_text is not None and document.extracted_text_nonce is not None:
        extracted_text = decrypt_text(
            data_key, document.encrypted_extracted_text, document.extracted_text_nonce
        )

    ai_summary = None
    if document.encrypted_ai_summary is not None and document.ai_summary_nonce is not None:
        ai_summary = decrypt_text(data_key, document.encrypted_ai_summary, document.ai_summary_nonce)

    return extracted_text, ai_summary
