from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


class KnowledgeBaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class KnowledgeMatch:
    id: str
    document: str
    score: float
    metadata: dict[str, Any]


@dataclass(frozen=True)
class KnowledgeRecord:
    id: str
    document: str
    metadata: dict[str, Any]


class KnowledgeBase:
    def __init__(self, *, persist_directory: str | Path, collection_name: str) -> None:
        self._persist_path = Path(persist_directory)
        self._persist_path.mkdir(parents=True, exist_ok=True)

        try:
            import chromadb
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency issue
            raise KnowledgeBaseError("chromadb is not installed") from exc

        self._client = chromadb.PersistentClient(path=str(self._persist_path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def persist_directory(self) -> Path:
        return self._persist_path

    def count(self) -> int:
        return int(self._collection.count())

    def is_empty(self) -> bool:
        return self.count() == 0

    def upsert(
        self,
        *,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not (len(ids) == len(documents) == len(embeddings) == len(metadatas)):
            raise KnowledgeBaseError("ids/documents/embeddings/metadatas length mismatch")

        self._collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )

    def query_by_embedding(self, *, query_embedding: list[float], top_k: int) -> list[KnowledgeMatch]:
        if top_k <= 0:
            raise KnowledgeBaseError("top_k must be greater than 0")

        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "distances", "metadatas"],
        )

        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        distances = result.get("distances", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]

        matches: list[KnowledgeMatch] = []
        for doc_id, document, distance, metadata in zip(ids, documents, distances, metadatas):
            if not document:
                continue
            matches.append(
                KnowledgeMatch(
                    id=str(doc_id),
                    document=str(document),
                    score=_distance_to_similarity(distance),
                    metadata=dict(metadata or {}),
                )
            )

        matches.sort(key=lambda item: item.score, reverse=True)
        return matches

    def list_records(self, *, limit: int = 200) -> list[KnowledgeRecord]:
        if limit <= 0:
            raise KnowledgeBaseError("limit must be greater than 0")

        result = self._collection.get(
            limit=limit,
            include=["documents", "metadatas"],
        )
        ids = result.get("ids", [])
        documents = result.get("documents", [])
        metadatas = result.get("metadatas", [])

        records: list[KnowledgeRecord] = []
        for doc_id, document, metadata in zip(ids, documents, metadatas):
            if not document:
                continue
            records.append(
                KnowledgeRecord(
                    id=str(doc_id),
                    document=str(document),
                    metadata=dict(metadata or {}),
                )
            )

        records.sort(key=lambda item: str(item.metadata.get("uploaded_at", "")), reverse=True)
        return records


def _distance_to_similarity(distance: Any) -> float:
    try:
        numeric_distance = float(distance)
    except (TypeError, ValueError):
        return 0.0
    similarity = 1.0 - numeric_distance
    if similarity < 0:
        return 0.0
    if similarity > 1:
        return 1.0
    return similarity
