from __future__ import annotations

import unittest

try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from routers.pending import router as pending_router
    from state.memory import memory_state
except ModuleNotFoundError:
    FastAPI = None
    TestClient = None
    pending_router = None
    memory_state = None


@unittest.skipIf(
    FastAPI is None or TestClient is None or pending_router is None or memory_state is None,
    "fastapi stack is required",
)
class PendingRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        memory_state.reset()
        app = FastAPI()
        app.include_router(pending_router)
        self.client = TestClient(app)

    def test_ignore_pending_marks_status_ignored(self) -> None:
        pending = memory_state.add_pending_question(
            user_id="user_001",
            username="参赛者",
            question="这个问题不需要回答吗？",
        )

        response = self.client.post(
            f"/api/pending/{pending['id']}/ignore",
            headers={"X-Demo-Role": "admin"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ignored")
        self.assertEqual(payload["source"], "organizer_ignored")
        self.assertIsNotNone(payload["ignored_at"])
        self.assertEqual(memory_state.list_pending()[0]["status"], "ignored")

    def test_ignore_pending_requires_admin_role(self) -> None:
        pending = memory_state.add_pending_question(
            user_id="user_001",
            username="参赛者",
            question="普通用户不能忽略的问题",
        )

        response = self.client.post(
            f"/api/pending/{pending['id']}/ignore",
            headers={"X-Demo-Role": "user"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(memory_state.list_pending()[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
