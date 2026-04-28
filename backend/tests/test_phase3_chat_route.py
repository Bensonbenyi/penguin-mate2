from __future__ import annotations

import unittest
from unittest.mock import patch

from services.pipeline import GroupPipelineResult, XiaoQReplyPlan

try:
    from routers.chat import GroupChatRequest, chat_group
    from state.memory import memory_state
except ModuleNotFoundError:
    GroupChatRequest = None
    chat_group = None
    memory_state = None


class FakePipeline:
    def __init__(self, result: GroupPipelineResult) -> None:
        self._result = result
        self.last_message: str | None = None
        self.last_force_response: bool | None = None
        self.process_call_count = 0

    @property
    def prefilter_threshold(self) -> float:
        return 0.4

    def process(self, *, message: str, force_response: bool = False) -> GroupPipelineResult:
        self.process_call_count += 1
        self.last_message = message
        self.last_force_response = force_response
        return self._result


class FakeServices:
    def __init__(self, result: GroupPipelineResult) -> None:
        self.group_pipeline = FakePipeline(result)


@unittest.skipIf(GroupChatRequest is None or chat_group is None or memory_state is None, "fastapi stack is required")
class ChatGroupPhase3RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        memory_state.reset()

    def test_pending_branch_creates_pending_and_returns_pending_id(self) -> None:
        pipeline_result = GroupPipelineResult(
            route="TO_PENDING_LLM",
            xiaoq_reply=XiaoQReplyPlan(
                content="这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
                confidence="low",
                has_answer=False,
                pending_required=True,
                answer_source="pending_required",
                raw_confidence=0.0,
            ),
        )

        with patch("routers.chat.get_phase2_services", return_value=FakeServices(pipeline_result)):
            response = chat_group(
                GroupChatRequest(user_id="user_001", username="参赛者", content="奖品是什么？")
            )

        self.assertIsNotNone(response["xiaoq_reply"])
        self.assertFalse(response["xiaoq_reply"]["has_answer"])
        self.assertEqual(response["xiaoq_reply"]["confidence"], "low")
        self.assertEqual(response["xiaoq_reply"]["answer_source"], "pending_required")
        self.assertIn("pending_id", response["xiaoq_reply"])
        self.assertEqual(len(memory_state.list_pending()), 1)

    def test_ignore_branch_returns_null_reply(self) -> None:
        pipeline_result = GroupPipelineResult(
            route="IGNORE_LLM",
            xiaoq_reply=None,
        )

        with patch("routers.chat.get_phase2_services", return_value=FakeServices(pipeline_result)):
            response = chat_group(
                GroupChatRequest(user_id="user_001", username="参赛者", content="谢谢")
            )

        self.assertIsNone(response["xiaoq_reply"])
        self.assertEqual(len(memory_state.list_pending()), 0)

    def test_xiaoq_mention_forces_response_and_strips_pending_question(self) -> None:
        pipeline_result = GroupPipelineResult(
            route="TO_PENDING_MENTION_FORCED",
            xiaoq_reply=XiaoQReplyPlan(
                content="这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
                confidence="low",
                has_answer=False,
                pending_required=True,
                answer_source="pending_required",
                raw_confidence=0.0,
            ),
        )
        fake_services = FakeServices(pipeline_result)

        with patch("routers.chat.get_phase2_services", return_value=fake_services):
            response = chat_group(
                GroupChatRequest(user_id="user_001", username="参赛者", content="@小q 奖项什么时候公布？")
            )

        self.assertIsNotNone(response["xiaoq_reply"])
        self.assertTrue(fake_services.group_pipeline.last_force_response)
        self.assertEqual(fake_services.group_pipeline.last_message, "奖项什么时候公布？")
        self.assertEqual(memory_state.list_pending()[0]["question"], "奖项什么时候公布？")

    def test_only_mention_mode_ignores_non_mention_before_pipeline(self) -> None:
        pipeline_result = GroupPipelineResult(
            route="ANSWER_HIGH",
            xiaoq_reply=XiaoQReplyPlan(
                content="根据现有资料，截止时间是5月20日。",
                confidence="high",
                has_answer=True,
                pending_required=False,
                answer_source="knowledge_base",
                raw_confidence=0.9,
            ),
        )
        fake_services = FakeServices(pipeline_result)

        with patch("routers.chat.get_phase2_services", return_value=fake_services):
            response = chat_group(
                GroupChatRequest(
                    user_id="user_001",
                    username="参赛者",
                    content="作品提交截止时间是什么时候？",
                    only_mention_mode=True,
                )
            )

        self.assertIsNone(response["xiaoq_reply"])
        self.assertEqual(fake_services.group_pipeline.process_call_count, 0)
        self.assertEqual(len(memory_state.group_messages), 2)

    def test_only_mention_mode_allows_mention(self) -> None:
        pipeline_result = GroupPipelineResult(
            route="ANSWER_HIGH",
            xiaoq_reply=XiaoQReplyPlan(
                content="根据现有资料，截止时间是5月20日。",
                confidence="high",
                has_answer=True,
                pending_required=False,
                answer_source="knowledge_base",
                raw_confidence=0.9,
            ),
        )
        fake_services = FakeServices(pipeline_result)

        with patch("routers.chat.get_phase2_services", return_value=fake_services):
            response = chat_group(
                GroupChatRequest(
                    user_id="user_001",
                    username="参赛者",
                    content="@小Q 作品提交截止时间是什么时候？",
                    only_mention_mode=True,
                )
            )

        self.assertIsNotNone(response["xiaoq_reply"])
        self.assertEqual(fake_services.group_pipeline.process_call_count, 1)
        self.assertTrue(fake_services.group_pipeline.last_force_response)
        self.assertEqual(fake_services.group_pipeline.last_message, "作品提交截止时间是什么时候？")


if __name__ == "__main__":
    unittest.main()
