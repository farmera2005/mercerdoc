import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.document import ScanStatus


class SearchRequest(BaseModel):
    query: str
    tags: list[str] = []
    file_id: uuid.UUID | None = None
    section_id: uuid.UUID | None = None
    uploaded_after: datetime | None = None
    uploaded_before: datetime | None = None
    limit: int = 20


class SearchResult(BaseModel):
    document_id: uuid.UUID
    section_id: uuid.UUID
    file_id: uuid.UUID
    file_title: str
    section_title: str
    original_filename: str
    ai_tags: list[str]
    scan_status: ScanStatus
    similarity: float
    snippet: str | None = None
    summary: str | None = None
    document_type: str | None = None
    key_entities: list[str] = []
