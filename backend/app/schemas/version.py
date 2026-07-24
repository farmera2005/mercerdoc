from pydantic import BaseModel


class VersionOut(BaseModel):
    version: str


class UpdateCheckOut(BaseModel):
    current: str
    checked: bool
    latest: str | None = None
    update_available: bool | None = None
    url: str | None = None
    reason: str | None = None
