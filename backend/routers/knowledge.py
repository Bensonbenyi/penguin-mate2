from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from services.knowledge_base import KnowledgeBaseError
from services.runtime import get_phase2_services


class KnowledgeResponse(BaseModel):
    content: str


class KnowledgeUpdateRequest(BaseModel):
    content: str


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
def get_knowledge() -> dict[str, str]:
    kb = _get_kb()
    try:
        content = kb.get_text()
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to read knowledge base",
        ) from exc
    return {"content": content}


@router.put("/knowledge", response_model=KnowledgeResponse)
def update_knowledge(body: KnowledgeUpdateRequest) -> dict[str, str]:
    kb = _get_kb()
    try:
        kb.set_text(body.content)
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to update knowledge base",
        ) from exc
    return {"content": body.content}
