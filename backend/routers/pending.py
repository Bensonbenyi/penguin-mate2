from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from state.memory import memory_state


class PendingItem(BaseModel):
    id: str
    user_id: str
    username: str
    question: str
    created_at: str
    status: str


class PendingResponse(BaseModel):
    pending: list[PendingItem]


router = APIRouter(prefix="/api", tags=["pending"])


@router.get("/pending", response_model=PendingResponse)
def get_pending() -> dict:
    return {"pending": memory_state.list_pending()}
