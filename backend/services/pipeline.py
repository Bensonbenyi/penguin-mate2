from __future__ import annotations

import logging
from dataclasses import dataclass

from services.knowledge_base import KnowledgeBase
from services.llm import DEFAULT_PENDING_REPLY, LLMServiceError, RagAnswerService

logger = logging.getLogger(__name__)

AI_UNAVAILABLE_REPLY = "暂时无法回答，请稍后再试"


@dataclass(frozen=True)
class XiaoQReplyPlan:
    content: str
    confidence: str
    has_answer: bool
    pending_required: bool
    raw_confidence: float | None = None


@dataclass(frozen=True)
class GroupPipelineResult:
    route: str
    xiaoq_reply: XiaoQReplyPlan | None = None


class GroupMessagePipeline:
    def __init__(
        self,
        *,
        knowledge_base: KnowledgeBase,
        answer_service: RagAnswerService,
    ) -> None:
        self._knowledge_base = knowledge_base
        self._answer_service = answer_service

    def process(self, *, message: str) -> GroupPipelineResult:
        knowledge_count = self._knowledge_base.count()
        knowledge_records = self._knowledge_base.list_records(limit=max(knowledge_count, 1))
        knowledge_chunks = [record.document for record in knowledge_records if record.document.strip()]

        try:
            decision = self._answer_service.generate(question=message, knowledge_chunks=knowledge_chunks)
        except LLMServiceError:
            logger.warning("Group decision generation failed.", exc_info=True)
            return GroupPipelineResult(
                route="AI_UNAVAILABLE",
                xiaoq_reply=XiaoQReplyPlan(
                    content=AI_UNAVAILABLE_REPLY,
                    confidence="low",
                    has_answer=False,
                    pending_required=False,
                    raw_confidence=0.0,
                ),
            )

        if decision.action == "IGNORE":
            return GroupPipelineResult(route="IGNORE_LLM", xiaoq_reply=None)

        if decision.action == "PENDING":
            return GroupPipelineResult(
                route="TO_PENDING_LLM",
                xiaoq_reply=XiaoQReplyPlan(
                    content=decision.content or DEFAULT_PENDING_REPLY,
                    confidence="low",
                    has_answer=False,
                    pending_required=True,
                    raw_confidence=0.0,
                ),
            )

        confidence = decision.confidence
        return GroupPipelineResult(
            route=f"ANSWER_{confidence.upper()}",
            xiaoq_reply=XiaoQReplyPlan(
                content=decision.content,
                confidence=confidence,
                has_answer=True,
                pending_required=False,
                raw_confidence=_confidence_to_score(confidence),
            ),
        )


def _confidence_to_score(confidence: str) -> float:
    mapping = {
        "high": 0.9,
        "medium": 0.6,
        "low": 0.3,
    }
    return mapping.get(confidence, 0.6)
