import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.section import SectionOut


class CabinetFileCreate(BaseModel):
    title: str
    description: str | None = None
    tags: list[str] = []
    template_id: uuid.UUID | None = None


class CabinetFileUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    tags: list[str] | None = None


class CabinetFileOut(BaseModel):
    id: uuid.UUID
    cabinet_id: uuid.UUID
    title: str
    description: str | None
    tags: list[str]
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CabinetFileDetail(CabinetFileOut):
    sections: list[SectionOut] = []
