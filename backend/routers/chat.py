from __future__ import annotations

import logging
from typing import Literal
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, field_validator

from services.embedding import EmbeddingError
from services.knowledge_base import KnowledgeBaseError
from services.runtime import get_phase2_services
from state.memory import memory_state

logger = logging.getLogger(__name__)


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


class XiaoQReply(ChatMessage):
    confidence: Literal["high", "medium", "low"]
    has_answer: bool
    pending_id: Optional[str] = None


class GroupChatResponse(BaseModel):
    user_message: ChatMessage
    xiaoq_reply: Optional[XiaoQReply] = None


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

    try:
        phase2_services = get_phase2_services()
        pipeline_result = phase2_services.group_pipeline.process(message=payload.content)
    except (RuntimeError, EmbeddingError, KnowledgeBaseError):
        logger.warning("RAG prefilter unavailable, skipping xiaoq reply.", exc_info=True)
        return {"user_message": user_message, "xiaoq_reply": None}

    if not pipeline_result.prefilter_passed:
        logger.info(
            "Message ignored by RAG prefilter. top_score=%.4f threshold=%s",
            pipeline_result.top_score,
            phase2_services.group_pipeline.prefilter_threshold,
        )
        return {"user_message": user_message, "xiaoq_reply": None}

    if pipeline_result.xiaoq_reply is None:
        logger.info(
            "Message ignored after phase3 routing. intent=%s route=%s",
            pipeline_result.intent,
            pipeline_result.route,
        )
        return {"user_message": user_message, "xiaoq_reply": None}

    pending_id: str | None = None
    if pipeline_result.xiaoq_reply.pending_required:
        pending = memory_state.add_pending_question(
            user_id=payload.user_id,
            username=payload.username,
            question=payload.content,
        )
        pending_id = pending["id"]

    xiaoq_reply = memory_state.append_xiaoq_group_message(
        content=pipeline_result.xiaoq_reply.content,
        confidence=pipeline_result.xiaoq_reply.confidence,
        has_answer=pipeline_result.xiaoq_reply.has_answer,
        pending_id=pending_id,
    )
    logger.info(
        "Phase3 handled group message. intent=%s route=%s confidence=%s raw_confidence=%s pending_id=%s",
        pipeline_result.intent,
        pipeline_result.route,
        pipeline_result.xiaoq_reply.confidence,
        pipeline_result.xiaoq_reply.raw_confidence,
        pending_id,
    )
    return {"user_message": user_message, "xiaoq_reply": xiaoq_reply}
