import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.custom_field import CustomFieldType


class CustomFieldCreate(BaseModel):
    label: str
    field_type: CustomFieldType = CustomFieldType.text
    options: list[str] = []
    position: int = 0


class CustomFieldUpdate(BaseModel):
    label: str | None = None
    field_type: CustomFieldType | None = None
    options: list[str] | None = None
    position: int | None = None


class CustomFieldOut(BaseModel):
    id: uuid.UUID
    cabinet_id: uuid.UUID
    label: str
    field_type: CustomFieldType
    options: list[str]
    position: int
    created_at: datetime

    class Config:
        from_attributes = True
