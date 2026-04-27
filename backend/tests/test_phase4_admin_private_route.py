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


class FakeEmbeddingService:
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]


class FakeKnowledgeBase:
    def __init__(self) -> None:
        self.upsert_calls: list[dict] = []
        self.documents: list[str] = []

    def upsert(self, *, ids: list[str], documents: list[str], embeddings: list[list[float]], metadatas: list[dict]) -> None:
        self.documents.extend(documents)
        self.upsert_calls.append(
            {
                "ids": ids,
                "documents": documents,
                "embeddings": embeddings,
                "metadatas": metadatas,
            }
        )

    def count(self) -> int:
        return len(self.documents)

    def list_records(self, *, limit: int = 200) -> list:
        class _Record:
            def __init__(self, document: str) -> None:
                self.document = document

        return [_Record(document) for document in self.documents[:limit]]


class FakeRagAnswerService:
    def generate_pending_resolution(self, *, question: str, official_update: str, knowledge_chunks: list[str]) -> str:
        return f"关于「{question}」，根据主办方确认：本次比赛设有奖金与奖励，详情已公布。"


class FakeServices:
    def __init__(self) -> None:
        self.private_intent_service = PrivateIntentService(provider=RuleBasedPrivateIntentProvider())
        self.embedding_service = FakeEmbeddingService()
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

    def test_text_supplement_updates_kb_and_keeps_group_silent(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            json={"content": "在大赛群补充：报名截止时间是5月1日23:59。"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["group_notification"], None)
        self.assertIn("知识库已更新", data["xiaoq_reply"]["content"])
        self.assertEqual(len(self.fake_services.knowledge_base.upsert_calls), 1)
        self.assertEqual(len(self.fake_services.knowledge_base.upsert_calls[0]["documents"]), 1)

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
            json={"content": "一等奖10000元，二等奖5000元，三等奖2000元。"},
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

        snapshot = memory_state.snapshot()
        self.assertEqual(len(snapshot["private_messages"]["user_001"]), 1)

    def test_file_over_10mb_is_rejected(self) -> None:
        oversized = b"a" * (10 * 1024 * 1024 + 1)
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("big.csv", oversized, "text/csv")},
        )
        self.assertEqual(response.status_code, 413)
        self.assertIn("10MB", response.json()["detail"])

    def test_non_utf8_csv_is_rejected(self) -> None:
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("invalid.csv", b"\xff\xfe\xfd", "text/csv")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("UTF-8", response.json()["detail"])

    def test_missing_column_name_is_rejected(self) -> None:
        csv_bytes = ",字段2\n值1,值2\n".encode("utf-8")
        response = self.client.post(
            "/api/chat/private/admin",
            data={"content": "在大赛群补充以下信息"},
            files={"file": ("missing_column.csv", csv_bytes, "text/csv")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("column", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
