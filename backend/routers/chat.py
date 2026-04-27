from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, field_validator
from starlette.datastructures import UploadFile as StarletteUploadFile

from services.embedding import EmbeddingError
from services.intent import IntentClassificationError
from services.knowledge_base import KnowledgeBaseError
from services.llm import LLMServiceError
from services.notifier import build_group_answer_notification, build_pending_notify_to_admin
from services.runtime import Phase2Services, get_phase2_services
from state.memory import memory_state

logger = logging.getLogger(__name__)
MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024
SUPPORTED_UPLOAD_SUFFIXES = {".csv", ".xlsx"}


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


class PrivateAdminReply(BaseModel):
    sender: Literal["xiaoq"]
    content: str
    timestamp: str


class AdminPrivateResponse(BaseModel):
    xiaoq_reply: PrivateAdminReply
    group_notification: Optional[ChatMessage] = None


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
            "Message ignored after phase3 routing. route=%s",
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
        memory_state.append_xiaoq_private_message(
            target_user_id="admin_001",
            content=build_pending_notify_to_admin(username=payload.username, question=payload.content),
        )

    xiaoq_reply = memory_state.append_xiaoq_group_message(
        content=pipeline_result.xiaoq_reply.content,
        confidence=pipeline_result.xiaoq_reply.confidence,
        has_answer=pipeline_result.xiaoq_reply.has_answer,
        pending_id=pending_id,
    )
    logger.info(
        "Phase3 handled group message. route=%s confidence=%s raw_confidence=%s pending_id=%s",
        pipeline_result.route,
        pipeline_result.xiaoq_reply.confidence,
        pipeline_result.xiaoq_reply.raw_confidence,
        pending_id,
    )
    return {"user_message": user_message, "xiaoq_reply": xiaoq_reply}


@router.post("/private/admin", response_model=AdminPrivateResponse)
async def chat_private_admin(request: Request) -> dict:
    content, upload_file = await _parse_admin_private_request(request)
    if not content and upload_file is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="content cannot be empty when file is not provided",
        )

    record_content = content
    if not record_content and upload_file is not None:
        record_content = f"[上传文件] {upload_file.filename or 'untitled'}"

    try:
        phase2_services = get_phase2_services()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="service is not initialized",
        ) from exc

    try:
        intent = phase2_services.private_intent_service.classify_admin_private_message(
            message=content,
            has_file=upload_file is not None,
        )
    except IntentClassificationError:
        logger.warning("Private intent classification failed, fallback to OTHER.", exc_info=True)
        intent = "OTHER"
    if upload_file is not None and intent != "SUPPLEMENT":
        intent = "SUPPLEMENT"

    group_notification: dict | None = None

    if intent == "SUPPLEMENT":
        chunks: list[str] = []
        filename: str | None = None
        if content:
            chunks.append(content)
        if upload_file is not None:
            parsed_chunks, filename = await _parse_uploaded_supplement_file(upload_file)
            chunks.extend(parsed_chunks)
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="supplement content cannot be empty",
            )

        _ingest_supplement_chunks(
            chunks=chunks,
            filename=filename,
            phase2_services=phase2_services,
        )
        reply_content = "收到！知识库已更新 ✅"
    elif intent == "ANSWER":
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="answer content cannot be empty",
            )
        _ingest_supplement_chunks(
            chunks=[content],
            filename=None,
            phase2_services=phase2_services,
        )
        latest_pending = memory_state.get_latest_pending_question()
        if latest_pending is None:
            reply_content = "收到！知识库已更新 ✅ 当前没有待确认问题。"
        else:
            memory_state.mark_pending_as_answered(pending_id=latest_pending["id"])
            user_facing_answer = _generate_user_facing_answer_for_pending(
                pending_question=latest_pending["question"],
                official_update=content,
                phase2_services=phase2_services,
            )
            group_notification = memory_state.append_xiaoq_group_notification(
                content=build_group_answer_notification(
                    username=latest_pending["username"],
                    question=latest_pending["question"],
                    answer=user_facing_answer,
                )
            )
            memory_state.append_xiaoq_private_message(
                target_user_id=latest_pending["user_id"],
                content=f"关于「{latest_pending['question']}」，主办方已确认：{user_facing_answer}",
            )
            reply_content = f"收到！知识库已更新 ✅ 我已经去群里通知「{latest_pending['username']}」了～"
    else:
        reply_content = "收到～如果您要补充资料或回答待确认问题，直接发我就好。"

    memory_state.append_private_message(
        user_id="admin_001",
        username="主办方",
        avatar="admin",
        content=record_content,
    )
    private_reply = memory_state.append_xiaoq_private_message(
        target_user_id="admin_001",
        content=reply_content,
    )
    return {
        "xiaoq_reply": {
            "sender": "xiaoq",
            "content": private_reply["content"],
            "timestamp": private_reply["timestamp"],
        },
        "group_notification": group_notification,
    }


async def _parse_admin_private_request(request: Request) -> tuple[str, StarletteUploadFile | None]:
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        try:
            payload = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid JSON payload") from exc

        if not isinstance(payload, dict):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid JSON payload")
        content = str(payload.get("content", "")).strip()
        return content, None

    if "multipart/form-data" in content_type:
        form = await request.form()
        content = str(form.get("content", "")).strip()
        upload = form.get("file")
        if upload is not None and not isinstance(upload, StarletteUploadFile):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid upload file")
        return content, upload

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="content type must be application/json or multipart/form-data",
    )


async def _parse_uploaded_supplement_file(upload_file: StarletteUploadFile) -> tuple[list[str], str]:
    try:
        from services.document_parser import DocumentParseError, parse_tabular_file
    except ModuleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="document parser dependencies are not installed",
        ) from exc

    filename = upload_file.filename or "supplement.csv"
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_UPLOAD_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="only CSV/XLSX files are supported",
        )

    data = await upload_file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="uploaded file is empty")
    if len(data) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="uploaded file exceeds 10MB limit",
        )

    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(data)
        temp_path = Path(temp_file.name)

    try:
        parsed = parse_tabular_file(temp_path)
    except DocumentParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)

    chunks = [item.text.strip() for item in parsed if item.text.strip()]
    return chunks, filename


def _ingest_supplement_chunks(*, chunks: list[str], filename: str | None, phase2_services: Phase2Services) -> int:
    documents = [chunk.strip() for chunk in chunks if chunk.strip()]
    if not documents:
        return 0

    now_iso = datetime.now(tz=timezone.utc).isoformat()
    ids = [f"supplement_{uuid4()}" for _ in documents]
    metadatas = [
        {
            "source": "supplement",
            "filename": filename or "",
            "uploaded_at": now_iso,
        }
        for _ in documents
    ]

    try:
        embeddings = phase2_services.embedding_service.embed_texts(documents)
        phase2_services.knowledge_base.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
    except (EmbeddingError, KnowledgeBaseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to update knowledge base",
        ) from exc
    except Exception as exc:
        logger.warning("Knowledge base update failed.", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="failed to update knowledge base",
        ) from exc
    return len(documents)


def _generate_user_facing_answer_for_pending(
    *,
    pending_question: str,
    official_update: str,
    phase2_services: Phase2Services,
) -> str:
    knowledge_chunks = _collect_all_knowledge_chunks(phase2_services=phase2_services)
    try:
        return phase2_services.rag_answer_service.generate_pending_resolution(
            question=pending_question,
            official_update=official_update,
            knowledge_chunks=knowledge_chunks,
        )
    except LLMServiceError:
        logger.warning("Failed to generate user-facing pending resolution, fallback to truncated official update.", exc_info=True)
        return _truncate_for_user(official_update)


def _collect_all_knowledge_chunks(*, phase2_services: Phase2Services) -> list[str]:
    count = phase2_services.knowledge_base.count()
    records = phase2_services.knowledge_base.list_records(limit=max(count, 1))
    return [record.document.strip() for record in records if record.document.strip()]


def _truncate_for_user(text: str, *, max_length: int = 80) -> str:
    cleaned = text.strip().replace("\n", " ")
    if len(cleaned) <= max_length:
        return cleaned
    return f"{cleaned[: max_length - 3]}..."
