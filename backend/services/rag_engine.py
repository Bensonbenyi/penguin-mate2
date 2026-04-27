from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.embedding import EmbeddingService
from services.knowledge_base import KnowledgeBase


@dataclass(frozen=True)
class RetrievalItem:
    id: str
    chunk: str
    score: float
    metadata: dict[str, Any]


@dataclass(frozen=True)
class PrefilterResult:
    passed: bool
    top_score: float
    items: list[RetrievalItem]


class RagEngine:
    def __init__(self, *, knowledge_base: KnowledgeBase, embedding_service: EmbeddingService) -> None:
        self._knowledge_base = knowledge_base
        self._embedding_service = embedding_service

    def retrieve(self, *, query: str, top_k: int) -> list[RetrievalItem]:
        query_embedding = self._embedding_service.embed_text(query)
        matches = self._knowledge_base.query_by_embedding(query_embedding=query_embedding, top_k=top_k)
        return [
            RetrievalItem(
                id=match.id,
                chunk=match.document,
                score=match.score,
                metadata=match.metadata,
            )
            for match in matches
        ]

    def prefilter(self, *, query: str, top_k: int, threshold: float) -> PrefilterResult:
        items = self.retrieve(query=query, top_k=top_k)
        top_score = items[0].score if items else 0.0
        return PrefilterResult(passed=top_score >= threshold, top_score=top_score, items=items)
