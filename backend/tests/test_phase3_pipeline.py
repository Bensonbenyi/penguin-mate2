from __future__ import annotations

import unittest

from services.intent import IntentClassificationError
from services.llm import AnswerGeneration, LLMServiceError
from services.pipeline import GroupMessagePipeline
from services.rag_engine import PrefilterResult, RetrievalItem


class FakeRagEngine:
    def __init__(self, *, top_score: float, retrieval_scores: list[float] | None = None) -> None:
        self._top_score = top_score
        scores = retrieval_scores if retrieval_scores is not None else [top_score]
        self._retrieval_items = [
            RetrievalItem(
                id=f"doc_{index}",
                chunk=f"chunk {index}",
                score=score,
                metadata={"source": "preset"},
            )
            for index, score in enumerate(scores, start=1)
        ]

    def prefilter(self, *, query: str, top_k: int, threshold: float) -> PrefilterResult:
        items = self._retrieval_items[:top_k]
        return PrefilterResult(passed=self._top_score >= threshold, top_score=self._top_score, items=items)

    def retrieve(self, *, query: str, top_k: int) -> list[RetrievalItem]:
        return self._retrieval_items[:top_k]


class StaticIntentService:
    def __init__(self, intent: str) -> None:
        self._intent = intent

    def classify_group_message(self, *, message: str) -> str:
        return self._intent


class ErrorIntentService:
    def classify_group_message(self, *, message: str) -> str:
        raise IntentClassificationError("intent failed")


class StaticAnswerService:
    def __init__(self, *, confidence: float, answer: str = "根据大赛规则，答案") -> None:
        self._confidence = confidence
        self._answer = answer

    def generate(self, *, question: str, retrieval_items: list[RetrievalItem]) -> AnswerGeneration:
        return AnswerGeneration(answer=self._answer, confidence=self._confidence)


class ErrorAnswerService:
    def generate(self, *, question: str, retrieval_items: list[RetrievalItem]) -> AnswerGeneration:
        raise LLMServiceError("llm failed")


class GroupPipelinePhase3Tests(unittest.TestCase):
    def test_prefilter_rejects_message(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.1),
            intent_service=StaticIntentService("A"),
            answer_service=StaticAnswerService(confidence=0.9),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="无关消息")
        self.assertFalse(result.prefilter_passed)
        self.assertIsNone(result.xiaoq_reply)
        self.assertEqual(result.route, "PREFILTER_REJECT")

    def test_intent_c_is_ignored(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.8),
            intent_service=StaticIntentService("C"),
            answer_service=StaticAnswerService(confidence=0.9),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="谢谢小Q")
        self.assertTrue(result.prefilter_passed)
        self.assertEqual(result.route, "IGNORE_C")
        self.assertIsNone(result.xiaoq_reply)

    def test_intent_b_routes_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.7),
            intent_service=StaticIntentService("B"),
            answer_service=StaticAnswerService(confidence=0.9),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="奖品是什么")
        self.assertEqual(result.route, "TO_PENDING_B")
        self.assertIsNotNone(result.xiaoq_reply)
        assert result.xiaoq_reply is not None
        self.assertTrue(result.xiaoq_reply.pending_required)
        self.assertEqual(result.xiaoq_reply.confidence, "low")
        self.assertFalse(result.xiaoq_reply.has_answer)

    def test_intent_a_high_confidence_direct_reply(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.9),
            intent_service=StaticIntentService("A"),
            answer_service=StaticAnswerService(confidence=0.9, answer="根据大赛规则，截止时间是5月20日"),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="提交截止时间是什么时候？")
        self.assertEqual(result.route, "ANSWER_HIGH")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "high")
        self.assertTrue(result.xiaoq_reply.has_answer)
        self.assertFalse(result.xiaoq_reply.pending_required)

    def test_intent_a_medium_confidence_adds_disclaimer(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.75),
            intent_service=StaticIntentService("A"),
            answer_service=StaticAnswerService(confidence=0.6, answer="根据大赛规则，报名需要在官网提交"),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="怎么报名？")
        self.assertEqual(result.route, "ANSWER_MEDIUM")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "medium")
        self.assertIn("建议以主办方最新通知为准", result.xiaoq_reply.content)

    def test_intent_a_low_confidence_falls_back_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.6),
            intent_service=StaticIntentService("A"),
            answer_service=StaticAnswerService(confidence=0.3),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )

        result = pipeline.process(message="奖品是什么？")
        self.assertEqual(result.route, "TO_PENDING_A_LOW")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "low")
        self.assertTrue(result.xiaoq_reply.pending_required)

    def test_ai_unavailable_when_intent_or_answer_fails(self) -> None:
        intent_failed = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.7),
            intent_service=ErrorIntentService(),
            answer_service=StaticAnswerService(confidence=0.9),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )
        result_intent_failed = intent_failed.process(message="请问规则")
        self.assertEqual(result_intent_failed.route, "AI_UNAVAILABLE")
        assert result_intent_failed.xiaoq_reply is not None
        self.assertEqual(result_intent_failed.xiaoq_reply.content, "暂时无法回答，请稍后再试")

        answer_failed = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.8),
            intent_service=StaticIntentService("A"),
            answer_service=ErrorAnswerService(),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
            retrieval_top_k=3,
        )
        result_answer_failed = answer_failed.process(message="请问规则")
        self.assertEqual(result_answer_failed.route, "AI_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
