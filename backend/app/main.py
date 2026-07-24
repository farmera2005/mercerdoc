from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    auth,
    backup,
    cabinets,
    custom_fields,
    documents,
    file_templates,
    files,
    search,
    sections,
    setup,
    update,
    users,
    version,
)
from app.services.version import get_current_version

settings = get_settings()

app = FastAPI(title="Mercer Filing Cabinet", version=get_current_version())

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(setup.router)
app.include_router(users.router)
app.include_router(cabinets.router)
app.include_router(custom_fields.router)
app.include_router(file_templates.router)
app.include_router(files.router)
app.include_router(files.file_lookup_router)
app.include_router(sections.router)
app.include_router(sections.section_lookup_router)
app.include_router(documents.router)
app.include_router(search.router)
app.include_router(backup.router)
app.include_router(version.router)
app.include_router(update.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
