from pydantic import BaseModel, Field


class BackupExportRequest(BaseModel):
    password: str = Field(min_length=8)


class BackupImportSummary(BaseModel):
    users: int
    cabinets: int
    cabinet_files: int
    sections: int
    documents: int
