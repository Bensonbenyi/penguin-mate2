from __future__ import annotations

import logging
from dataclasses import dataclass

from services.intent import GroupIntentService, IntentClassificationError
from services.llm import LLMServiceError, RagAnswerService
from services.rag_engine import RagEngine

logger = logging.getLogger(__name__)

AI_UNAVAILABLE_REPLY = "暂时无法回答，请稍后再试"
PENDING_REPLY = "这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～"
MEDIUM_CONFIDENCE_DISCLAIMER = "（仅基于现有资料，建议以主办方最新通知为准）"


@dataclass(frozen=True)
class XiaoQReplyPlan:
    content: str
    confidence: str
    has_answer: bool
    pending_required: bool
    raw_confidence: float | None = None


@dataclass(frozen=True)
class GroupPipelineResult:
    prefilter_passed: bool
    top_score: float
    next_stage_entered: bool
    intent: str | None = None
    route: str = "PREFILTER_REJECT"
    xiaoq_reply: XiaoQReplyPlan | None = None


class GroupMessagePipeline:
    def __init__(
        self,
        *,
        rag_engine: RagEngine,
        intent_service: GroupIntentService,
        answer_service: RagAnswerService,
        prefilter_top_k: int,
        prefilter_threshold: float,
        retrieval_top_k: int,
        medium_confidence_threshold: float = 0.5,
        high_confidence_threshold: float = 0.75,
    ) -> None:
        self._rag_engine = rag_engine
        self._intent_service = intent_service
        self._answer_service = answer_service
        self._prefilter_top_k = prefilter_top_k
        self._prefilter_threshold = prefilter_threshold
        self._retrieval_top_k = retrieval_top_k
        self._medium_confidence_threshold = medium_confidence_threshold
        self._high_confidence_threshold = high_confidence_threshold

    @property
    def prefilter_threshold(self) -> float:
        return self._prefilter_threshold

    def process(self, *, message: str) -> GroupPipelineResult:
        prefilter = self._rag_engine.prefilter(
            query=message,
            top_k=self._prefilter_top_k,
            threshold=self._prefilter_threshold,
        )
        if not prefilter.passed:
            return GroupPipelineResult(
                prefilter_passed=False,
                top_score=prefilter.top_score,
                next_stage_entered=False,
            )

        try:
            intent = self._intent_service.classify_group_message(message=message)
        except IntentClassificationError:
            logger.warning("Intent classification failed.", exc_info=True)
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                route="AI_UNAVAILABLE",
                xiaoq_reply=XiaoQReplyPlan(
                    content=AI_UNAVAILABLE_REPLY,
                    confidence="low",
                    has_answer=False,
                    pending_required=False,
                    raw_confidence=0.0,
                ),
            )

        if intent == "C":
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                intent=intent,
                route="IGNORE_C",
                xiaoq_reply=None,
            )

        if intent == "B":
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                intent=intent,
                route="TO_PENDING_B",
                xiaoq_reply=XiaoQReplyPlan(
                    content=PENDING_REPLY,
                    confidence="low",
                    has_answer=False,
                    pending_required=True,
                    raw_confidence=0.0,
                ),
            )

        retrieval_items = self._rag_engine.retrieve(query=message, top_k=self._retrieval_top_k)
        try:
            generation = self._answer_service.generate(question=message, retrieval_items=retrieval_items)
        except LLMServiceError:
            logger.warning("Answer generation failed.", exc_info=True)
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                intent=intent,
                route="AI_UNAVAILABLE",
                xiaoq_reply=XiaoQReplyPlan(
                    content=AI_UNAVAILABLE_REPLY,
                    confidence="low",
                    has_answer=False,
                    pending_required=False,
                    raw_confidence=0.0,
                ),
            )

        if generation.confidence >= self._high_confidence_threshold:
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                intent=intent,
                route="ANSWER_HIGH",
                xiaoq_reply=XiaoQReplyPlan(
                    content=generation.answer,
                    confidence="high",
                    has_answer=True,
                    pending_required=False,
                    raw_confidence=generation.confidence,
                ),
            )

        if generation.confidence >= self._medium_confidence_threshold:
            return GroupPipelineResult(
                prefilter_passed=True,
                top_score=prefilter.top_score,
                next_stage_entered=True,
                intent=intent,
                route="ANSWER_MEDIUM",
                xiaoq_reply=XiaoQReplyPlan(
                    content=self._append_medium_disclaimer(generation.answer),
                    confidence="medium",
                    has_answer=True,
                    pending_required=False,
                    raw_confidence=generation.confidence,
                ),
            )

        return GroupPipelineResult(
            prefilter_passed=True,
            top_score=prefilter.top_score,
            next_stage_entered=True,
            intent=intent,
            route="TO_PENDING_A_LOW",
            xiaoq_reply=XiaoQReplyPlan(
                content=PENDING_REPLY,
                confidence="low",
                has_answer=False,
                pending_required=True,
                raw_confidence=generation.confidence,
            ),
        )

    def _append_medium_disclaimer(self, answer: str) -> str:
        if answer.endswith(("。", "！", "？", ".", "!", "?")):
            return f"{answer}{MEDIUM_CONFIDENCE_DISCLAIMER}"
        return f"{answer} {MEDIUM_CONFIDENCE_DISCLAIMER}"
