import uuid
from datetime import datetime

from pydantic import BaseModel


class SectionCreate(BaseModel):
    title: str
    position: int = 0


class SectionOut(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    title: str
    position: int
    created_at: datetime

    class Config:
        from_attributes = True
