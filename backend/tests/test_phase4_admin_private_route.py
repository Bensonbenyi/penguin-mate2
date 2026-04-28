from __future__ import annotations

import unittest
from unittest.mock import patch

try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from routers.chat import router as chat_router
    from services.intent import PrivateIntentService, RuleBasedPrivateIntentProvider
    from state.memory import memory_state
except ModuleNotFoundError:
    FastAPI = None
    TestClient = None
    chat_router = None
    PrivateIntentService = None
    RuleBasedPrivateIntentProvider = None
    memory_state = None

class FakeKnowledgeBase:
    def __init__(self) -> None:
        self._text: str = ""
        self.set_text_calls: list[str] = []

    def get_text(self) -> str:
        return self._text

    def set_text(self, content: str) -> None:
        self._text = content
        self.set_text_calls.append(content)

    def is_empty(self) -> bool:
        return not self._text.strip()


class FakeRagAnswerService:
    def generate_pending_resolution(self, *, question: str, official_update: str, knowledge_chunks: list[str]) -> str:
        return f"关于「{question}」，根据主办方确认：本次比赛设有奖金与奖励，详情已公布。"


class FakeServices:
    def __init__(self) -> None:
        self.private_intent_service = PrivateIntentService(provider=RuleBasedPrivateIntentProvider())
        self.knowledge_base = FakeKnowledgeBase()
        self.rag_answer_service = FakeRagAnswerService()


@unittest.skipIf(
    FastAPI is None
    or TestClient is None
    or chat_router is None
    or PrivateIntentService is None
    or RuleBasedPrivateIntentProvider is None
    or memory_state is None,
    "fastapi stack is required",
)
class AdminPrivateRoutePhase4Tests(unittest.TestCase):
    def setUp(self) -> None:
        memory_state.reset()
        app = FastAPI()
        app.include_router(chat_router)
        self.client = TestClient(app)
        self.fake_services = FakeServices()
        self.patcher = patch("routers.chat.get_phase2_services", return_value=self.fake_services)
        self.patcher.start()

    def tearDown(self) -> None:
        self.patcher.stop()

    @property
    def admin_headers(self) -> dict[str, str]:
        return {"X-Demo-Role": "admin"}

    def test_text_supplement_updates_kb_and_keeps_group_silent(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "在大赛群补充：报名截止时间是5月1日23:59。"},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["group_notification"], None)
        self.assertIn("知识库已更新", data["xiaoq_reply"]["content"])
        self.assertEqual(len(self.fake_services.knowledge_base.set_text_calls), 1)
        self.assertIn("报名截止时间是5月1日23:59", self.fake_services.knowledge_base.set_text_calls[0])

        snapshot = memory_state.snapshot()
        self.assertEqual(len(snapshot["private_messages"]["admin_001"]), 2)
        self.assertEqual(len(snapshot["group_messages"]), 1)

    def test_answer_updates_latest_pending_and_notifies_group(self) -> None:
        pending = memory_state.add_pending_question(
            user_id="user_001",
            username="参赛者",
            question="奖品是什么？",
        )

        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "一等奖10000元，二等奖5000元，三等奖2000元。", "pending_id": pending["id"]},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNotNone(data["group_notification"])
        self.assertIn("@参赛者", data["group_notification"]["content"])
        self.assertIn("奖品是什么", data["group_notification"]["content"])
        self.assertNotIn("一等奖10000元，二等奖5000元，三等奖2000元。", data["group_notification"]["content"])
        self.assertIn("通知", data["xiaoq_reply"]["content"])

        pending_after = memory_state.list_pending()
        self.assertEqual(len(pending_after), 1)
        self.assertEqual(pending_after[0]["id"], pending["id"])
        self.assertEqual(pending_after[0]["status"], "answered")
        self.assertEqual(pending_after[0]["source"], "organizer_confirmed")
        self.assertIsNotNone(pending_after[0]["answered_at"])
        self.assertIn("主办方确认", pending_after[0]["answer"])
        self.assertEqual(len(self.fake_services.knowledge_base.set_text_calls), 1)
        saved_knowledge = self.fake_services.knowledge_base.set_text_calls[0]
        self.assertIn("【主办方确认问答】", saved_knowledge)
        self.assertIn("问题：奖品是什么？", saved_knowledge)
        self.assertIn("回答：一等奖10000元，二等奖5000元，三等奖2000元。", saved_knowledge)

        snapshot = memory_state.snapshot()
        self.assertEqual(len(snapshot["private_messages"]["user_001"]), 1)

    def test_answer_uses_explicit_pending_id_not_latest_pending(self) -> None:
        first = memory_state.add_pending_question(
            user_id="user_001",
            username="参赛者",
            question="第一条问题？",
        )
        second = memory_state.add_pending_question(
            user_id="user_002",
            username="参赛者B",
            question="第二条问题？",
        )

        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "先回答第一条。", "pending_id": first["id"]},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        pending_after = {item["id"]: item for item in memory_state.list_pending()}
        self.assertEqual(pending_after[first["id"]]["status"], "answered")
        self.assertEqual(pending_after[second["id"]]["status"], "pending")
        self.assertIn("第一条问题", response.json()["group_notification"]["content"])

    def test_admin_private_requires_demo_admin_role(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "一等奖10000元。"},
            headers={"X-Demo-Role": "user"},
        )
        self.assertEqual(response.status_code, 403)

    def test_unknown_pending_id_is_rejected_before_kb_update(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "这是一条无效 pending 的回答。", "pending_id": "missing_pending"},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.fake_services.knowledge_base.set_text_calls, [])

    def test_file_over_10mb_is_rejected(self) -> None:
        oversized = b"a" * (10 * 1024 * 1024 + 1)
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("big.csv", oversized, "text/csv")},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 413)
        self.assertIn("10MB", response.json()["detail"])

    def test_non_utf8_csv_is_rejected(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("invalid.csv", b"\xff\xfe\xfd", "text/csv")},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("UTF-8", response.json()["detail"])

    def test_missing_column_name_is_rejected(self) -> None:
        csv_bytes = ",字段2\n值1,值2\n".encode("utf-8")
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("missing_column.csv", csv_bytes, "text/csv")},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("column", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
