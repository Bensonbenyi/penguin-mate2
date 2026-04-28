from __future__ import annotations

from pathlib import Path
from datetime import datetime


class KnowledgeBaseError(RuntimeError):
    pass


class KnowledgeBase:
    def __init__(self, *, file_path: str | Path) -> None:
        self._file_path = Path(file_path)
        self._file_path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def file_path(self) -> Path:
        return self._file_path

    def get_text(self) -> str:
        if not self._file_path.exists():
            return ""
        try:
            return self._file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise KnowledgeBaseError("failed to read knowledge base file") from exc

    def set_text(self, content: str) -> None:
        try:
            self._file_path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise KnowledgeBaseError("failed to write knowledge base file") from exc

    def is_empty(self) -> bool:
        return not self.get_text().strip()

    def metadata(self) -> dict[str, str | int | None]:
        if not self._file_path.exists():
            return {"updated_at": None, "version": 0}
        try:
            stat = self._file_path.stat()
        except OSError as exc:
            raise KnowledgeBaseError("failed to read knowledge base metadata") from exc
        return {
            "updated_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            "version": stat.st_mtime_ns,
        }
