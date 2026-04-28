from __future__ import annotations

import unittest

from services.llm import GroupReplyDecision, LLMServiceError
from services.pipeline import GroupMessagePipeline


class FakeKnowledgeBase:
    def __init__(self, text: str = "") -> None:
        self._text = text

    def get_text(self) -> str:
        return self._text


class StaticAnswerService:
    def __init__(self, decision: GroupReplyDecision) -> None:
        self._decision = decision

    def generate(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        return self._decision


class ErrorAnswerService:
    def generate(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        raise LLMServiceError("llm failed")


class GroupPipelinePhase3Tests(unittest.TestCase):
    def test_llm_ignore_is_ignored(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="IGNORE", content="", confidence="low")
            ),
        )
        result = pipeline.process(message="谢谢小Q")
        self.assertEqual(result.route, "IGNORE_LLM")
        self.assertIsNone(result.xiaoq_reply)

    def test_forced_mention_ignore_routes_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="IGNORE", content="", confidence="low")
            ),
        )
        result = pipeline.process(message="谢谢小Q", force_response=True)
        self.assertEqual(result.route, "TO_PENDING_MENTION_FORCED")
        assert result.xiaoq_reply is not None
        self.assertTrue(result.xiaoq_reply.pending_required)

    def test_forced_mention_ai_unavailable_routes_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=ErrorAnswerService(),
        )
        result = pipeline.process(message="帮我确认一下", force_response=True)
        self.assertEqual(result.route, "TO_PENDING_MENTION_AI_UNAVAILABLE")
        assert result.xiaoq_reply is not None
        self.assertTrue(result.xiaoq_reply.pending_required)

    def test_llm_pending_routes_to_pending(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(
                    action="PENDING",
                    content="这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
                    confidence="low",
                )
            ),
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
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="根据现有资料，截止时间是5月20日", confidence="high")
            ),
        )
        result = pipeline.process(message="提交截止时间是什么时候？")
        self.assertEqual(result.route, "ANSWER_HIGH")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "high")
        self.assertTrue(result.xiaoq_reply.has_answer)
        self.assertFalse(result.xiaoq_reply.pending_required)

    def test_llm_answer_medium_confidence_direct_reply(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("报名需在官网提交"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="根据现有资料，报名需要在官网提交", confidence="medium")
            ),
        )
        result = pipeline.process(message="怎么报名？")
        self.assertEqual(result.route, "ANSWER_MEDIUM")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "medium")
        self.assertEqual(result.xiaoq_reply.content, "根据现有资料，报名需要在官网提交")

    def test_llm_answer_low_confidence_still_replies(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("奖项信息待补充"),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="ANSWER", content="可能有奖金", confidence="low")
            ),
        )
        result = pipeline.process(message="奖品是什么？")
        self.assertEqual(result.route, "ANSWER_LOW")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.confidence, "low")
        self.assertTrue(result.xiaoq_reply.has_answer)
        self.assertFalse(result.xiaoq_reply.pending_required)

    def test_ai_unavailable_when_decision_generation_fails(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase("作品提交截止时间: 2026-05-20 23:59"),
            answer_service=ErrorAnswerService(),
        )
        result = pipeline.process(message="请问规则")
        self.assertEqual(result.route, "AI_UNAVAILABLE")
        assert result.xiaoq_reply is not None
        self.assertEqual(result.xiaoq_reply.content, "暂时无法回答，请稍后再试")

    def test_empty_knowledge_base_passes_empty_chunks(self) -> None:
        pipeline = GroupMessagePipeline(
            knowledge_base=FakeKnowledgeBase(""),
            answer_service=StaticAnswerService(
                GroupReplyDecision(action="IGNORE", content="", confidence="low")
            ),
        )
        result = pipeline.process(message="你好")
        self.assertEqual(result.route, "IGNORE_LLM")


if __name__ == "__main__":
    unittest.main()
