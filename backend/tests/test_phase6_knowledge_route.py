from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from routers.knowledge import router as knowledge_router
except ModuleNotFoundError:
    FastAPI = None
    TestClient = None
    knowledge_router = None


class FakeKnowledgeBase:
    def list_records(self, *, limit: int = 200) -> list[SimpleNamespace]:
        _ = limit
        return [
            SimpleNamespace(
                id="supplement_1",
                document="奖项设置: 一等奖 10000 元",
                metadata={
                    "source": "supplement",
                    "filename": "bonus.csv",
                    "uploaded_at": "2026-04-27T12:00:00+00:00",
                },
            ),
            SimpleNamespace(
                id="preset_0",
                document="截止时间: 5月20日 23:59",
                metadata={
                    "source": "preset",
                    "filename": "contest_info.csv",
                    "uploaded_at": "2026-04-27T10:00:00+00:00",
                },
            ),
        ]


class FakeServices:
    def __init__(self) -> None:
        self.knowledge_base = FakeKnowledgeBase()


@unittest.skipIf(
    FastAPI is None or TestClient is None or knowledge_router is None,
    "fastapi stack is required",
)
class KnowledgeRoutePhase6Tests(unittest.TestCase):
    def setUp(self) -> None:
        app = FastAPI()
        app.include_router(knowledge_router)
        self.client = TestClient(app)
        self.patcher = patch("routers.knowledge.get_phase2_services", return_value=FakeServices())
        self.patcher.start()

    def tearDown(self) -> None:
        self.patcher.stop()

    def test_list_knowledge_returns_items(self) -> None:
        response = self.client.get("/api/knowledge")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("items", payload)
        self.assertEqual(len(payload["items"]), 2)
        self.assertEqual(payload["items"][0]["source"], "supplement")
        self.assertIn("奖项设置", payload["items"][0]["document"])


if __name__ == "__main__":
    unittest.main()
