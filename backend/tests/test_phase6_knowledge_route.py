from __future__ import annotations

import unittest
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
    def get_text(self) -> str:
        return "奖项设置: 一等奖 10000 元\n截止时间: 5月20日 23:59"

    def set_text(self, content: str) -> None:
        self._last_set = content

    def is_empty(self) -> bool:
        return False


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
        self.fake_services = FakeServices()
        self.patcher = patch("routers.knowledge.get_phase2_services", return_value=self.fake_services)
        self.patcher.start()

    def tearDown(self) -> None:
        self.patcher.stop()

    @property
    def admin_headers(self) -> dict[str, str]:
        return {"X-Demo-Role": "admin"}

    def test_get_knowledge_returns_content_string(self) -> None:
        response = self.client.get("/api/knowledge")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("content", payload)
        self.assertIn("updated_at", payload)
        self.assertIn("version", payload)
        self.assertIsInstance(payload["content"], str)
        self.assertIn("奖项设置", payload["content"])

    def test_put_knowledge_updates_content(self) -> None:
        response = self.client.put(
            "/api/knowledge",
            json={"content": "新的知识库内容"},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("content", payload)
        self.assertIn("updated_at", payload)
        self.assertIn("version", payload)
        self.assertEqual(payload["content"], "新的知识库内容")

    def test_put_knowledge_requires_admin_role(self) -> None:
        response = self.client.put(
            "/api/knowledge",
            json={"content": "普通用户不应直接写入"},
            headers={"X-Demo-Role": "user"},
        )
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
