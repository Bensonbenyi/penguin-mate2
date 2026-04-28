from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from threading import Lock
from typing import Any
from uuid import uuid4


def _now_hhmm() -> str:
    return datetime.now().strftime("%H:%M")


def _preset_welcome_message() -> dict[str, Any]:
    return {
        "id": "msg_preset_001",
        "user_id": "admin_001",
        "username": "主办方",
        "avatar": "admin",
        "content": "欢迎大家加入腾讯PCG AI大赛交流群！本群用于赛事答疑与通知发布，大赛相关规则和安排请查看群公告，有任何问题可以直接在群里提问，小Q会为大家解答，祝大家比赛顺利！🎉",
        "timestamp": "09:00",
        "type": "text",
    }


class MemoryState:
    def __init__(self) -> None:
        self._lock = Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.group_messages: list[dict[str, Any]] = [_preset_welcome_message()]
            self.private_messages: dict[str, list[dict[str, Any]]] = {
                "admin_001": [],
                "user_001": [],
            }
            self.pending_questions: list[dict[str, Any]] = []

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "group_messages": deepcopy(self.group_messages),
                "private_messages": deepcopy(self.private_messages),
                "pending": deepcopy(self.pending_questions),
            }

    def append_group_message(self, *, user_id: str, username: str, avatar: str, content: str) -> dict[str, Any]:
        message = {
            "id": str(uuid4()),
            "user_id": user_id,
            "username": username,
            "avatar": avatar,
            "content": content,
            "timestamp": _now_hhmm(),
            "type": "text",
        }
        with self._lock:
            self.group_messages.append(message)
        return deepcopy(message)

    def append_private_message(self, *, user_id: str, username: str, avatar: str, content: str) -> dict[str, Any]:
        message = {
            "id": str(uuid4()),
            "user_id": user_id,
            "username": username,
            "avatar": avatar,
            "content": content,
            "timestamp": _now_hhmm(),
            "type": "text",
        }
        with self._lock:
            self.private_messages.setdefault(user_id, []).append(message)
        return deepcopy(message)

    def append_xiaoq_private_message(self, *, target_user_id: str, content: str) -> dict[str, Any]:
        message = {
            "id": str(uuid4()),
            "username": "小Q",
            "avatar": "xiaoq",
            "content": content,
            "timestamp": _now_hhmm(),
            "type": "xiaoq",
        }
        with self._lock:
            self.private_messages.setdefault(target_user_id, []).append(message)
        return deepcopy(message)

    def append_xiaoq_group_message(
        self,
        *,
        content: str,
        confidence: str,
        has_answer: bool,
        answer_source: str,
        pending_id: str | None = None,
    ) -> dict[str, Any]:
        message: dict[str, Any] = {
            "id": str(uuid4()),
            "username": "小Q",
            "avatar": "xiaoq",
            "content": content,
            "timestamp": _now_hhmm(),
            "type": "xiaoq",
            "confidence": confidence,
            "has_answer": has_answer,
            "answer_source": answer_source,
        }
        if pending_id:
            message["pending_id"] = pending_id

        with self._lock:
            self.group_messages.append(message)
        return deepcopy(message)

    def append_xiaoq_group_notification(self, *, content: str, answer_source: str | None = None) -> dict[str, Any]:
        message: dict[str, Any] = {
            "id": str(uuid4()),
            "username": "小Q",
            "avatar": "xiaoq",
            "content": content,
            "timestamp": _now_hhmm(),
            "type": "xiaoq",
        }
        if answer_source:
            message["answer_source"] = answer_source
        with self._lock:
            self.group_messages.append(message)
        return deepcopy(message)

    def add_pending_question(self, *, user_id: str, username: str, question: str) -> dict[str, Any]:
        pending = {
            "id": str(uuid4()),
            "user_id": user_id,
            "username": username,
            "question": question,
            "created_at": _now_hhmm(),
            "status": "pending",
            "answered_at": None,
            "ignored_at": None,
            "answer": None,
            "source": None,
        }
        with self._lock:
            self.pending_questions.append(pending)
        return deepcopy(pending)

    def get_latest_pending_question(self) -> dict[str, Any] | None:
        with self._lock:
            for item in reversed(self.pending_questions):
                if item.get("status") == "pending":
                    return deepcopy(item)
        return None

    def get_pending_question(self, *, pending_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self.pending_questions:
                if item.get("id") == pending_id:
                    return deepcopy(item)
        return None

    def mark_pending_as_answered(
        self,
        *,
        pending_id: str,
        answer: str,
        source: str = "organizer_confirmed",
    ) -> dict[str, Any] | None:
        with self._lock:
            for item in self.pending_questions:
                if item.get("id") != pending_id:
                    continue
                item["status"] = "answered"
                item["answered_at"] = _now_hhmm()
                item["answer"] = answer
                item["source"] = source
                return deepcopy(item)
        return None

    def mark_pending_as_ignored(
        self,
        *,
        pending_id: str,
        source: str = "organizer_ignored",
    ) -> dict[str, Any] | None:
        with self._lock:
            for item in self.pending_questions:
                if item.get("id") != pending_id:
                    continue
                item["status"] = "ignored"
                item["ignored_at"] = _now_hhmm()
                item["source"] = source
                return deepcopy(item)
        return None

    def list_pending(self) -> list[dict[str, Any]]:
        with self._lock:
            return deepcopy(self.pending_questions)


memory_state = MemoryState()
