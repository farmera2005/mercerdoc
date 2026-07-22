import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.document import ScanStatus


class DocumentOut(BaseModel):
    id: uuid.UUID
    section_id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_by: uuid.UUID
    uploaded_at: datetime
    scan_status: ScanStatus
    scan_error: str | None
    ai_tags: list[str]

    class Config:
        from_attributes = True


class DocumentDetail(DocumentOut):
    extracted_text: str | None = None
    ai_summary: str | None = None
    document_type: str | None = None
    key_entities: list[str] = []
