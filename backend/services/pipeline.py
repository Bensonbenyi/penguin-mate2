from __future__ import annotations

import logging
from dataclasses import dataclass

from services.rag_engine import RagEngine, RetrievalItem

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GroupPipelineResult:
    prefilter_passed: bool
    top_score: float
    next_stage_entered: bool


class GroupMessagePipeline:
    def __init__(
        self,
        *,
        rag_engine: RagEngine,
        prefilter_top_k: int,
        prefilter_threshold: float,
    ) -> None:
        self._rag_engine = rag_engine
        self._prefilter_top_k = prefilter_top_k
        self._prefilter_threshold = prefilter_threshold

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

        self._enter_phase3_placeholder(message=message, retrieval_items=prefilter.items)
        return GroupPipelineResult(
            prefilter_passed=True,
            top_score=prefilter.top_score,
            next_stage_entered=True,
        )

    def _enter_phase3_placeholder(self, *, message: str, retrieval_items: list[RetrievalItem]) -> None:
        logger.debug(
            "Phase2 prefilter passed; waiting for phase3 implementation. message=%s top_match_count=%s",
            message,
            len(retrieval_items),
        )
