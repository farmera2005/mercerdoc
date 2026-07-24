"""Validation for a Cabinet's custom field schema and the values a
CabinetFile stores against it. Values are always kept as strings (see
CabinetFile.custom_field_values); an empty string always means "not set",
regardless of the field's type, so partially-filled-in files are fine.
"""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custom_field import CustomField, CustomFieldType


class CustomFieldError(ValueError):
    """Raised for an invalid field definition or an invalid value against one."""


def clean_options(field_type: CustomFieldType, options: list[str]) -> list[str]:
    if field_type != CustomFieldType.dropdown:
        return []
    cleaned = [o.strip() for o in options if o.strip()]
    if not cleaned:
        raise CustomFieldError("A dropdown field needs at least one option.")
    return cleaned


def validate_values(db: Session, cabinet_id: UUID, values: dict[str, str]) -> None:
    if not values:
        return

    fields_by_id = {
        str(f.id): f for f in db.scalars(select(CustomField).where(CustomField.cabinet_id == cabinet_id)).all()
    }

    for field_id, value in values.items():
        field = fields_by_id.get(field_id)
        if field is None:
            raise CustomFieldError(f"Unknown custom field: {field_id}")
        if value == "":
            continue  # always valid: "not set"

        if field.field_type == CustomFieldType.number:
            try:
                float(value)
            except ValueError as exc:
                raise CustomFieldError(f'"{field.label}" needs a number, got {value!r}.') from exc
        elif field.field_type == CustomFieldType.date:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise CustomFieldError(f'"{field.label}" needs a date (YYYY-MM-DD), got {value!r}.') from exc
        elif field.field_type == CustomFieldType.dropdown:
            if value not in field.options:
                raise CustomFieldError(f'"{field.label}" must be one of {field.options}, got {value!r}.')
