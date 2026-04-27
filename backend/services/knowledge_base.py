from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class KnowledgeBaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class KnowledgeRecord:
    id: str
    document: str
    metadata: dict[str, Any]


class KnowledgeBase:
    def __init__(self, *, database_path: str | Path) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    @property
    def database_path(self) -> Path:
        return self._database_path

    def count(self) -> int:
        query = "SELECT COUNT(*) FROM knowledge_records"
        try:
            with self._connect() as connection:
                row = connection.execute(query).fetchone()
        except sqlite3.Error as exc:
            raise KnowledgeBaseError("failed to count knowledge records") from exc
        return int(row[0] if row else 0)

    def is_empty(self) -> bool:
        return self.count() == 0

    def add_records(
        self,
        *,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not (len(ids) == len(documents) == len(metadatas)):
            raise KnowledgeBaseError("ids/documents/metadatas length mismatch")

        rows = []
        for record_id, document, metadata in zip(ids, documents, metadatas):
            rows.append(
                (
                    str(record_id),
                    str(document),
                    str(metadata.get("source", "supplement")),
                    str(metadata.get("filename", "")),
                    str(metadata.get("uploaded_at", "")),
                )
            )

        statement = """
            INSERT OR REPLACE INTO knowledge_records (
                id,
                document,
                source,
                filename,
                uploaded_at
            ) VALUES (?, ?, ?, ?, ?)
        """
        try:
            with self._connect() as connection:
                connection.executemany(statement, rows)
                connection.commit()
        except sqlite3.Error as exc:
            raise KnowledgeBaseError("failed to write knowledge records") from exc

    def list_records(self, *, limit: int = 200) -> list[KnowledgeRecord]:
        if limit <= 0:
            raise KnowledgeBaseError("limit must be greater than 0")

        query = """
            SELECT id, document, source, filename, uploaded_at
            FROM knowledge_records
            ORDER BY uploaded_at DESC, id DESC
            LIMIT ?
        """
        try:
            with self._connect() as connection:
                rows = connection.execute(query, (limit,)).fetchall()
        except sqlite3.Error as exc:
            raise KnowledgeBaseError("failed to read knowledge records") from exc

        records: list[KnowledgeRecord] = []
        for row in rows:
            records.append(
                KnowledgeRecord(
                    id=str(row["id"]),
                    document=str(row["document"]),
                    metadata={
                        "source": str(row["source"] or "supplement"),
                        "filename": str(row["filename"] or ""),
                        "uploaded_at": str(row["uploaded_at"] or ""),
                    },
                )
            )
        return records

    def _initialize_schema(self) -> None:
        statement = """
            CREATE TABLE IF NOT EXISTS knowledge_records (
                id TEXT PRIMARY KEY,
                document TEXT NOT NULL,
                source TEXT NOT NULL,
                filename TEXT NOT NULL DEFAULT '',
                uploaded_at TEXT NOT NULL
            )
        """
        try:
            with self._connect() as connection:
                connection.execute(statement)
                connection.commit()
        except sqlite3.Error as exc:
            raise KnowledgeBaseError("failed to initialize knowledge database") from exc

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.row_factory = sqlite3.Row
        return connection
