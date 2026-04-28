from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from typing import Optional

from core.security import require_demo_admin
from state.memory import memory_state


class PendingItem(BaseModel):
    id: str
    user_id: str
    username: str
    question: str
    created_at: str
    status: str
    answered_at: Optional[str] = None
    ignored_at: Optional[str] = None
    answer: Optional[str] = None
    source: Optional[str] = None


class PendingResponse(BaseModel):
    pending: list[PendingItem]


router = APIRouter(prefix="/api", tags=["pending"])


@router.get("/pending", response_model=PendingResponse)
def get_pending() -> dict:
    return {"pending": memory_state.list_pending()}


@router.post("/pending/{pending_id}/ignore", response_model=PendingItem)
def ignore_pending(pending_id: str, request: Request) -> dict:
    require_demo_admin(request)
    target = memory_state.get_pending_question(pending_id=pending_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="pending question not found")
    if target.get("status") != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="pending question is not active")

    ignored = memory_state.mark_pending_as_ignored(pending_id=pending_id)
    if ignored is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="pending question not found")
    return ignored
