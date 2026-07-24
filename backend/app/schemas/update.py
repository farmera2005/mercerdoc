from pydantic import BaseModel, Field


class ApplyUpdateRequest(BaseModel):
    backup_password: str = Field(min_length=8)
