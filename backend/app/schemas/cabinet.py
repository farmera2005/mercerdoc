import uuid
from datetime import datetime

from pydantic import BaseModel, model_validator

from app.models.cabinet import StorageType
from app.models.user import Role


class CabinetCreate(BaseModel):
    name: str
    description: str | None = None
    storage_type: StorageType = StorageType.local

    # Required when storage_type == smb; ignored for local storage.
    smb_server: str | None = None
    smb_share: str | None = None
    smb_path: str | None = None
    smb_domain: str | None = None
    smb_username: str | None = None
    smb_password: str | None = None

    @model_validator(mode="after")
    def _validate_smb_fields(self) -> "CabinetCreate":
        if self.storage_type == StorageType.smb:
            required = {
                "smb_server": self.smb_server,
                "smb_share": self.smb_share,
                "smb_username": self.smb_username,
                "smb_password": self.smb_password,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise ValueError(f"Missing required SMB fields: {', '.join(missing)}")
        return self


class CabinetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None

    # Only meaningful for cabinets already using network storage. Any field
    # left as None keeps that cabinet's current value; the connection is
    # re-tested with the merged result before anything is saved.
    smb_server: str | None = None
    smb_share: str | None = None
    smb_path: str | None = None
    smb_domain: str | None = None
    smb_username: str | None = None
    smb_password: str | None = None


class CabinetOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    storage_type: StorageType
    smb_server: str | None
    smb_share: str | None
    smb_path: str | None
    smb_domain: str | None
    smb_username: str | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CabinetAccessGrant(BaseModel):
    user_id: uuid.UUID


class CabinetAccessOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    granted_at: datetime
    granted_by: uuid.UUID
