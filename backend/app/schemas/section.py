import uuid
from datetime import datetime

from pydantic import BaseModel


class SectionCreate(BaseModel):
    title: str
    position: int = 0


class SectionUpdate(BaseModel):
    title: str | None = None
    position: int | None = None


class SectionOut(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    title: str
    position: int
    created_at: datetime

    class Config:
        from_attributes = True
