from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, field_validator

from state.memory import memory_state


class GroupChatRequest(BaseModel):
    user_id: str
    username: str
    content: str

    @field_validator("user_id", "username", "content")
    @classmethod
    def validate_text_field(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field cannot be empty")
        return value


class ChatMessage(BaseModel):
    id: str
    user_id: Optional[str] = None
    username: str
    avatar: str
    content: str
    timestamp: str
    type: str


class GroupChatResponse(BaseModel):
    user_message: ChatMessage
    xiaoq_reply: Optional[ChatMessage] = None


def _resolve_avatar(user_id: str, username: str) -> str:
    if user_id == "admin_001" or username == "主办方":
        return "admin"
    return "user"


router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/group", response_model=GroupChatResponse)
def chat_group(payload: GroupChatRequest) -> dict:
    user_message = memory_state.append_group_message(
        user_id=payload.user_id,
        username=payload.username,
        avatar=_resolve_avatar(payload.user_id, payload.username),
        content=payload.content,
    )
    return {"user_message": user_message, "xiaoq_reply": None}
