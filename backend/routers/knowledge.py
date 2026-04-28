from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel

from core.security import require_demo_admin
from services.knowledge_base import KnowledgeBaseError
from services.runtime import get_phase2_services


class KnowledgeResponse(BaseModel):
    content: str
    updated_at: Optional[str] = None
    version: int = 0


class KnowledgeUpdateRequest(BaseModel):
    content: str
    version: Optional[int] = None


router = APIRouter(prefix="/api", tags=["knowledge"])


def _get_kb():
    try:
        return get_phase2_services().knowledge_base
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="services are not initialized",
        ) from exc


@router.get("/knowledge", response_model=KnowledgeResponse)
def get_knowledge() -> dict[str, str | int | None]:
    kb = _get_kb()
    try:
        content = kb.get_text()
        metadata = _knowledge_metadata(kb)
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to read knowledge base",
        ) from exc
    return {"content": content, **metadata}


@router.put("/knowledge", response_model=KnowledgeResponse)
def update_knowledge(body: KnowledgeUpdateRequest, request: Request) -> dict[str, str | int | None]:
    require_demo_admin(request)
    kb = _get_kb()
    try:
        kb.set_text(body.content)
        metadata = _knowledge_metadata(kb)
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to update knowledge base",
        ) from exc
    return {"content": body.content, **metadata}


def _knowledge_metadata(kb: object) -> dict[str, str | int | None]:
    metadata = getattr(kb, "metadata", None)
    if callable(metadata):
        raw = metadata()
        return {
            "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
            "version": raw.get("version") if isinstance(raw.get("version"), int) else 0,
        }
    return {"updated_at": datetime.now().isoformat(timespec="seconds"), "version": 0}
