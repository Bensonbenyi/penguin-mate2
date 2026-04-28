from __future__ import annotations

import logging
from dataclasses import dataclass

from core.config import Settings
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

    knowledge_base = KnowledgeBase(file_path=settings.knowledge_base_path)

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


def reset_phase2_services() -> None:
    global _phase2_services
    _phase2_services = None
