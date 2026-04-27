from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from services.knowledge_base import KnowledgeBaseError
from services.runtime import get_phase2_services


class KnowledgeItem(BaseModel):
    id: str
    document: str
    source: Literal["preset", "supplement"] | str
    filename: str
    uploaded_at: str


class KnowledgeResponse(BaseModel):
    items: list[KnowledgeItem]


router = APIRouter(prefix="/api", tags=["knowledge"])


@router.get("/knowledge", response_model=KnowledgeResponse)
def get_knowledge(
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, list[dict[str, str]]]:
    try:
        services = get_phase2_services()
        records = services.knowledge_base.list_records(limit=limit)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="services are not initialized",
        ) from exc
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to read knowledge base",
        ) from exc

    items: list[dict[str, str]] = []
    for record in records:
        metadata = record.metadata
        items.append(
            {
                "id": record.id,
                "document": record.document,
                "source": str(metadata.get("source", "supplement")),
                "filename": str(metadata.get("filename", "")),
                "uploaded_at": str(metadata.get("uploaded_at", "")),
            }
        )
    return {"items": items}
