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

    @property
    def prefilter_threshold(self) -> float:
        return 0.4

    def process(self, *, message: str) -> GroupPipelineResult:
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
            prefilter_passed=True,
            top_score=0.8,
            next_stage_entered=True,
            intent="B",
            route="TO_PENDING_B",
            xiaoq_reply=XiaoQReplyPlan(
                content="这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
                confidence="low",
                has_answer=False,
                pending_required=True,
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
        self.assertIn("pending_id", response["xiaoq_reply"])
        self.assertEqual(len(memory_state.list_pending()), 1)

    def test_ignore_branch_returns_null_reply(self) -> None:
        pipeline_result = GroupPipelineResult(
            prefilter_passed=True,
            top_score=0.82,
            next_stage_entered=True,
            intent="C",
            route="IGNORE_C",
            xiaoq_reply=None,
        )

        with patch("routers.chat.get_phase2_services", return_value=FakeServices(pipeline_result)):
            response = chat_group(
                GroupChatRequest(user_id="user_001", username="参赛者", content="谢谢")
            )

        self.assertIsNone(response["xiaoq_reply"])
        self.assertEqual(len(memory_state.list_pending()), 0)


if __name__ == "__main__":
    unittest.main()
