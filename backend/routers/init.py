from __future__ import annotations

from typing import Literal
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from state.memory import memory_state


class Message(BaseModel):
    id: str
    user_id: Optional[str] = None
    username: str
    avatar: str
    content: str
    timestamp: str
    type: str
    confidence: Optional[Literal["high", "medium", "low"]] = None
    has_answer: Optional[bool] = None
    pending_id: Optional[str] = None
    answer_source: Optional[str] = None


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


class InitResponse(BaseModel):
    group_messages: list[Message]
    private_messages: dict[str, list[Message]]
    pending: list[PendingItem]


router = APIRouter(prefix="/api", tags=["system"])


@router.get("/init", response_model=InitResponse)
def get_init() -> dict:
    return memory_state.snapshot()
