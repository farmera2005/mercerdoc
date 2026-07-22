import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator


class FileTemplateCreate(BaseModel):
    name: str
    description: str | None = None
    section_titles: list[str]

    @field_validator("section_titles")
    @classmethod
    def _non_empty_titles(cls, value: list[str]) -> list[str]:
        cleaned = [title.strip() for title in value if title.strip()]
        if not cleaned:
            raise ValueError("A template needs at least one section title.")
        return cleaned


class FileTemplateUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    section_titles: list[str] | None = None

    @field_validator("section_titles")
    @classmethod
    def _non_empty_titles(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        cleaned = [title.strip() for title in value if title.strip()]
        if not cleaned:
            raise ValueError("A template needs at least one section title.")
        return cleaned


class FileTemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    section_titles: list[str]
    created_by: uuid.UUID
    created_at: datetime

    class Config:
        from_attributes = True
