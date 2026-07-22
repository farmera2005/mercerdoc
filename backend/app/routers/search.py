from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import require_viewer
from app.database import get_db
from app.models.document import Document, ScanStatus
from app.models.file import CabinetFile
from app.models.section import Section
from app.models.user import User
from app.schemas.search import SearchRequest, SearchResult
from app.services import ai_config, cabinet_access, embeddings
from app.services.decrypt import decrypt_document_text_fields

router = APIRouter(prefix="/api/search", tags=["search"])

SNIPPET_LENGTH = 400


@router.post("", response_model=list[SearchResult])
def search(payload: SearchRequest, db: Session = Depends(get_db), user: User = Depends(require_viewer)):
    if not payload.query.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Query must not be empty")

    accessible_ids = cabinet_access.accessible_cabinet_ids(db, user)
    if accessible_ids is not None and not accessible_ids:
        return []

    voyage_key = ai_config.get_effective_voyage_key(db)
    if not voyage_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Semantic search isn't configured yet. An admin can add a Voyage AI key from Settings.",
        )

    try:
        query_embedding = embeddings.embed_query(payload.query, voyage_key)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Voyage AI request failed: {exc}"
        ) from exc

    stmt = (
        select(Document)
        .join(Section, Document.section_id == Section.id)
        .join(CabinetFile, Section.file_id == CabinetFile.id)
        .options(joinedload(Document.section).joinedload(Section.cabinet_file))
        .where(Document.scan_status == ScanStatus.complete, Document.embedding.is_not(None))
    )

    if accessible_ids is not None:
        stmt = stmt.where(CabinetFile.cabinet_id.in_(accessible_ids))
    if payload.tags:
        stmt = stmt.where(Document.ai_tags.overlap(payload.tags))
    if payload.file_id:
        stmt = stmt.where(CabinetFile.id == payload.file_id)
    if payload.section_id:
        stmt = stmt.where(Section.id == payload.section_id)
    if payload.uploaded_after:
        stmt = stmt.where(Document.uploaded_at >= payload.uploaded_after)
    if payload.uploaded_before:
        stmt = stmt.where(Document.uploaded_at <= payload.uploaded_before)

    stmt = stmt.order_by(Document.embedding.cosine_distance(query_embedding)).limit(payload.limit)

    documents = db.scalars(stmt).all()

    results = []
    for document in documents:
        extracted_text, ai_summary = decrypt_document_text_fields(document)
        snippet = (extracted_text or "")[:SNIPPET_LENGTH]
        section = document.section
        results.append(
            SearchResult(
                document_id=document.id,
                section_id=section.id,
                file_id=section.cabinet_file.id,
                file_title=section.cabinet_file.title,
                section_title=section.title,
                original_filename=document.original_filename,
                ai_tags=document.ai_tags,
                scan_status=document.scan_status,
                similarity=_cosine_similarity(document, query_embedding),
                snippet=snippet or None,
                summary=ai_summary.summary if ai_summary else None,
                document_type=ai_summary.document_type if ai_summary else None,
                key_entities=ai_summary.key_entities if ai_summary else [],
            )
        )
    return results


def _cosine_similarity(document: Document, query_embedding: list[float]) -> float:
    """1 - cosine distance, computed in Python since we already have both vectors in memory."""
    a = document.embedding
    b = query_embedding
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
