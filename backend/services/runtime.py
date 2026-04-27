from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from core.config import Settings
from services.document_parser import DocumentParseError, parse_tabular_file
from services.intent import IntentClassificationError, PrivateIntentService, build_private_intent_provider
from services.knowledge_base import KnowledgeBase
from services.llm import (
    LLMServiceError,
    RagAnswerService,
    build_answer_provider,
    build_unavailable_answer_provider,
)
from services.pipeline import GroupMessagePipeline

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Phase2Services:
    knowledge_base: KnowledgeBase
    private_intent_service: PrivateIntentService
    rag_answer_service: RagAnswerService
    group_pipeline: GroupMessagePipeline


_phase2_services: Phase2Services | None = None


def initialize_phase2_services(settings: Settings) -> Phase2Services:
    global _phase2_services

    knowledge_base = KnowledgeBase(database_path=settings.sqlite_db_path)

    if settings.ZHIPU_API_KEY:
        logger.info("LLM provider initialized with GLM model: %s", settings.ZHIPU_MODEL)
    else:
        logger.warning("ZHIPU_API_KEY is not configured, direct LLM decision will be unavailable.")

    try:
        private_intent_provider = build_private_intent_provider(
            api_key=settings.ZHIPU_API_KEY,
            model_name=settings.ZHIPU_MODEL,
        )
    except IntentClassificationError:
        logger.warning("Failed to initialize GLM private intent provider, using local fallback.", exc_info=True)
        private_intent_provider = build_private_intent_provider(api_key=None, model_name=settings.ZHIPU_MODEL)
    private_intent_service = PrivateIntentService(provider=private_intent_provider)

    try:
        answer_provider = build_answer_provider(
            api_key=settings.ZHIPU_API_KEY,
            model_name=settings.ZHIPU_MODEL,
        )
    except LLMServiceError as exc:
        logger.warning("Failed to initialize GLM answer provider, using unavailable provider.", exc_info=True)
        answer_provider = build_unavailable_answer_provider(reason=str(exc))
    rag_answer_service = RagAnswerService(provider=answer_provider)

    ingest_preset_if_needed(
        knowledge_base=knowledge_base,
        preset_path=settings.preset_data_path,
    )

    _phase2_services = Phase2Services(
        knowledge_base=knowledge_base,
        private_intent_service=private_intent_service,
        rag_answer_service=rag_answer_service,
        group_pipeline=GroupMessagePipeline(
            knowledge_base=knowledge_base,
            answer_service=rag_answer_service,
        ),
    )
    return _phase2_services


def get_phase2_services() -> Phase2Services:
    if _phase2_services is None:
        raise RuntimeError("Phase2 services are not initialized")
    return _phase2_services


def ingest_preset_if_needed(
    *,
    knowledge_base: KnowledgeBase,
    preset_path: str | Path | None,
) -> int:
    if not knowledge_base.is_empty():
        logger.info("SQLite knowledge base already has %s records, skipping preset import.", knowledge_base.count())
        return 0

    if not preset_path:
        logger.warning("Preset path is empty, starting with an empty knowledge base.")
        return 0

    path = Path(preset_path)

    if not path.exists():
        logger.warning("Preset file not found: %s. Service starts with an empty knowledge base.", path)
        return 0

    try:
        chunks = parse_tabular_file(path)
    except DocumentParseError:
        logger.warning("Failed to parse preset file, service starts with empty knowledge base.", exc_info=True)
        return 0

    if not chunks:
        logger.warning("Preset file has no valid rows: %s", path)
        return 0

    uploaded_at = datetime.now(tz=timezone.utc).isoformat()
    ids = [f"preset_{chunk.row_index}" for chunk in chunks]
    documents = [chunk.text for chunk in chunks]
    metadatas = [
        {
            "source": "preset",
            "filename": path.name,
            "uploaded_at": uploaded_at,
        }
        for _ in chunks
    ]
    knowledge_base.add_records(ids=ids, documents=documents, metadatas=metadatas)
    logger.info("Imported %s preset rows into SQLite knowledge base.", len(chunks))
    return len(chunks)


def reset_phase2_services() -> None:
    global _phase2_services
    _phase2_services = None
