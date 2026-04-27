from __future__ import annotations

import unittest

from services.llm import GroupReplyDecision, LLMServiceError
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


class FakeKnowledgeRecord:
    def __init__(self, document: str) -> None:
        self.document = document


class FakeKnowledgeBase:
    def __init__(self, documents: list[str]) -> None:
        self._records = [FakeKnowledgeRecord(document) for document in documents]

    def count(self) -> int:
        return len(self._records)

    def list_records(self, *, limit: int = 200) -> list[FakeKnowledgeRecord]:
        return self._records[:limit]


class StaticAnswerService:
    def __init__(self, decision: GroupReplyDecision) -> None:
        self._decision = decision

    def generate(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        return self._decision


class ErrorAnswerService:
    def generate(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        raise LLMServiceError("llm failed")


class GroupPipelinePhase3Tests(unittest.TestCase):
    def test_prefilter_rejects_message(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.1),
            knowledge_base=FakeKnowledgeBase(["作品提交截止时间: 2026-05-20 23:59"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="根据现有资料，截止时间是5月20日", confidence="high")
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="无关消息")
        self.assertFalse(result.prefilter_passed)
        self.assertIsNone(result.xiaoq_reply)
        self.assertEqual(result.route, "PREFILTER_REJECT")

    def test_llm_ignore_is_ignored(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.8),
            knowledge_base=FakeKnowledgeBase(["作品提交截止时间: 2026-05-20 23:59"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="IGNORE", content="", confidence="low")
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="谢谢小Q")
        self.assertTrue(result.prefilter_passed)
        self.assertEqual(result.route, "IGNORE_LLM")
        self.assertIsNone(result.xiaoq_reply)

    def test_llm_pending_routes_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.7),
            knowledge_base=FakeKnowledgeBase(["作品提交截止时间: 2026-05-20 23:59"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(
                    action="PENDING",
                    content="这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
                    confidence="low",
                )
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="奖品是什么")
        self.assertEqual(result.route, "TO_PENDING_LLM")
        self.assertIsNotNone(result.xiaoq_reply)
        assert result.xiaoq_reply is not None
        self.assertTrue(result.xiaoq_reply.pending_required)
        self.assertEqual(result.xiaoq_reply.confidence, "low")
        self.assertFalse(result.xiaoq_reply.has_answer)

    def test_llm_answer_high_confidence_direct_reply(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.9),
            knowledge_base=FakeKnowledgeBase(["作品提交截止时间: 2026-05-20 23:59"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="根据现有资料，截止时间是5月20日", confidence="high")
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="提交截止时间是什么时候？")
        self.assertEqual(result.route, "ANSWER_HIGH")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "high")
        self.assertTrue(result.xiaoq_reply.has_answer)
        self.assertFalse(result.xiaoq_reply.pending_required)

    def test_llm_answer_medium_confidence_direct_reply(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.75),
            knowledge_base=FakeKnowledgeBase(["报名需在官网提交"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="根据现有资料，报名需要在官网提交", confidence="medium")
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="怎么报名？")
        self.assertEqual(result.route, "ANSWER_MEDIUM")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "medium")
        self.assertEqual(result.xiaoq_reply.content, "根据现有资料，报名需要在官网提交")

    def test_llm_answer_low_confidence_still_replies(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.6),
            knowledge_base=FakeKnowledgeBase(["奖项信息待补充"]),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="可能有奖金", confidence="low")
            ),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )

        result = pipeline.process(message="奖品是什么？")
        self.assertEqual(result.route, "ANSWER_LOW")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "low")
        self.assertTrue(result.xiaoq_reply.has_answer)
        self.assertFalse(result.xiaoq_reply.pending_required)

    def test_ai_unavailable_when_decision_generation_fails(self) -> None:
        pipeline = GroupMessagePipeline(
            rag_engine=FakeRagEngine(top_score=0.8),
            knowledge_base=FakeKnowledgeBase(["作品提交截止时间: 2026-05-20 23:59"]),
            answer_service=ErrorAnswerService(),
            prefilter_top_k=1,
            prefilter_threshold=0.4,
        )
        result = pipeline.process(message="请问规则")
        self.assertEqual(result.route, "AI_UNAVAILABLE")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.content, "暂时无法回答，请稍后再试")


if __name__ == "__main__":
    unittest.main()
