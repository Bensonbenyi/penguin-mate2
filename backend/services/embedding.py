from __future__ import annotations

from http import HTTPStatus
from math import sqrt
from typing import Protocol


class EmbeddingError(RuntimeError):
    pass


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class DashScopeEmbeddingProvider:
    def __init__(self, *, api_key: str, model_name: str) -> None:
        self._api_key = api_key
        self._model_name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        import dashscope
        from dashscope import TextEmbedding

        dashscope.api_key = self._api_key
        response = TextEmbedding.call(model=self._model_name, input=texts)
        status_code = _read_response_field(response, "status_code")
        if status_code != HTTPStatus.OK:
            message = _read_response_field(response, "message") or "unknown embedding error"
            raise EmbeddingError(f"DashScope embedding request failed: {message}")

        output = _read_response_field(response, "output") or {}
        embeddings_payload = output.get("embeddings", [])
        embeddings: list[list[float]] = []
        for item in embeddings_payload:
            vector = item.get("embedding")
            if not vector:
                continue
            embeddings.append([float(value) for value in vector])
        return embeddings


class HashEmbeddingProvider:
    """Deterministic fallback embedding provider for local/offline development."""

    def __init__(self, *, dimension: int = 256) -> None:
        self._dimension = dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for index, char in enumerate(text):
            bucket = (ord(char) + index) % self._dimension
            vector[bucket] += 1.0

        length = sqrt(sum(value * value for value in vector))
        if length == 0:
            return vector
        return [value / length for value in vector]


def build_embedding_provider(*, api_key: str | None, model_name: str) -> EmbeddingProvider:
    if api_key:
        return DashScopeEmbeddingProvider(api_key=api_key, model_name=model_name)
    return HashEmbeddingProvider()


class EmbeddingService:
    def __init__(self, *, provider: EmbeddingProvider, model_name: str) -> None:
        self._provider = provider
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        cleaned_texts = [_normalize_text(text) for text in texts]
        if not cleaned_texts:
            raise EmbeddingError("Embedding input is empty")

        try:
            embeddings = self._provider.embed(cleaned_texts)
        except EmbeddingError:
            raise
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise EmbeddingError("Embedding provider failed") from exc

        if len(embeddings) != len(cleaned_texts):
            raise EmbeddingError("Embedding provider returned unexpected result length")

        expected_dimension = len(embeddings[0]) if embeddings else 0
        if expected_dimension <= 0:
            raise EmbeddingError("Embedding provider returned empty vectors")
        for vector in embeddings:
            if len(vector) != expected_dimension:
                raise EmbeddingError("Embedding vectors have inconsistent dimensions")

        return embeddings


def _normalize_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        raise EmbeddingError("Embedding input contains empty text")
    return cleaned


def _read_response_field(response: object, field_name: str) -> object:
    if isinstance(response, dict):
        return response.get(field_name)
    return getattr(response, field_name, None)
