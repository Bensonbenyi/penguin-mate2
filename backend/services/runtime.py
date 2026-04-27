from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from core.config import Settings
from services.document_parser import DocumentParseError, parse_tabular_file
from services.embedding import EmbeddingError, EmbeddingService, build_embedding_provider
from services.intent import (
    GroupIntentService,
    IntentClassificationError,
    PrivateIntentService,
    build_group_intent_provider,
    build_private_intent_provider,
)
from services.knowledge_base import KnowledgeBase
from services.llm import LLMServiceError, RagAnswerService, build_answer_provider
from services.pipeline import GroupMessagePipeline
from services.rag_engine import RagEngine

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Phase2Services:
    knowledge_base: KnowledgeBase
    embedding_service: EmbeddingService
    rag_engine: RagEngine
    group_intent_service: GroupIntentService
    private_intent_service: PrivateIntentService
    rag_answer_service: RagAnswerService
    group_pipeline: GroupMessagePipeline


_phase2_services: Phase2Services | None = None


def initialize_phase2_services(settings: Settings) -> Phase2Services:
    global _phase2_services

    knowledge_base = KnowledgeBase(
        persist_directory=settings.chroma_persist_path,
        collection_name=settings.CHROMA_COLLECTION,
    )

    provider = build_embedding_provider(
        api_key=settings.DASHSCOPE_API_KEY,
        model_name=settings.EMBEDDING_MODEL,
    )
    if settings.DASHSCOPE_API_KEY:
        logger.info("Embedding provider initialized with DashScope model: %s", settings.EMBEDDING_MODEL)
    else:
        logger.warning(
            "DASHSCOPE_API_KEY is not configured, using deterministic local fallback embeddings for development."
        )

    embedding_service = EmbeddingService(provider=provider, model_name=settings.EMBEDDING_MODEL)
    rag_engine = RagEngine(knowledge_base=knowledge_base, embedding_service=embedding_service)

    if settings.ZHIPU_API_KEY:
        logger.info("LLM provider initialized with GLM model: %s", settings.ZHIPU_MODEL)
    else:
        logger.warning("ZHIPU_API_KEY is not configured, using local rule-based intent/answer fallback.")

    try:
        group_intent_provider = build_group_intent_provider(
            api_key=settings.ZHIPU_API_KEY,
            model_name=settings.ZHIPU_MODEL,
        )
    except IntentClassificationError:
        logger.warning("Failed to initialize GLM intent provider, using local fallback.", exc_info=True)
        group_intent_provider = build_group_intent_provider(api_key=None, model_name=settings.ZHIPU_MODEL)
    group_intent_service = GroupIntentService(provider=group_intent_provider)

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
    except LLMServiceError:
        logger.warning("Failed to initialize GLM answer provider, using local fallback.", exc_info=True)
        answer_provider = build_answer_provider(api_key=None, model_name=settings.ZHIPU_MODEL)
    rag_answer_service = RagAnswerService(provider=answer_provider)

    ingest_preset_if_needed(
        knowledge_base=knowledge_base,
        embedding_service=embedding_service,
        preset_path=settings.preset_data_path,
    )

    _phase2_services = Phase2Services(
        knowledge_base=knowledge_base,
        embedding_service=embedding_service,
        rag_engine=rag_engine,
        group_intent_service=group_intent_service,
        private_intent_service=private_intent_service,
        rag_answer_service=rag_answer_service,
        group_pipeline=GroupMessagePipeline(
            rag_engine=rag_engine,
            intent_service=group_intent_service,
            answer_service=rag_answer_service,
            prefilter_top_k=settings.RAG_PREFILTER_TOP_K,
            prefilter_threshold=settings.RAG_PREFILTER_THRESHOLD,
            retrieval_top_k=settings.RAG_RETRIEVAL_TOP_K,
            medium_confidence_threshold=settings.RAG_CONFIDENCE_MEDIUM_THRESHOLD,
            high_confidence_threshold=settings.RAG_CONFIDENCE_HIGH_THRESHOLD,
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
    embedding_service: EmbeddingService,
    preset_path: str | Path | None,
) -> int:
    if not knowledge_base.is_empty():
        logger.info("ChromaDB already has %s records, skipping preset import.", knowledge_base.count())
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

    try:
        documents = [chunk.text for chunk in chunks]
        embeddings = embedding_service.embed_texts(documents)
    except EmbeddingError:
        logger.warning("Failed to embed preset rows, service starts with empty knowledge base.", exc_info=True)
        return 0

    uploaded_at = datetime.now(tz=timezone.utc).isoformat()
    ids = [f"preset_{chunk.row_index}" for chunk in chunks]
    metadatas = [
        {
            "source": "preset",
            "filename": path.name,
            "uploaded_at": uploaded_at,
        }
        for _ in chunks
    ]
    knowledge_base.upsert(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
    logger.info("Imported %s preset rows into ChromaDB collection.", len(chunks))
    return len(chunks)


def reset_phase2_services() -> None:
    global _phase2_services
    _phase2_services = None
