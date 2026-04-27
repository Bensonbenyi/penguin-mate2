from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from services.rag_engine import RetrievalItem


class LLMServiceError(RuntimeError):
    pass


class AnswerProvider(Protocol):
    def generate_answer(self, *, question: str, retrieved_chunks: list[str]) -> str:
        ...


class RuleBasedAnswerProvider:
    """Fallback answer generator for local/offline development."""

    def generate_answer(self, *, question: str, retrieved_chunks: list[str]) -> str:
        if not retrieved_chunks:
            return "这个我暂时没有确切答案"

        first_chunk = retrieved_chunks[0].strip().replace("\n", " ")
        if not first_chunk:
            return "这个我暂时没有确切答案"

        if first_chunk.startswith("根据"):
            return _truncate_text(first_chunk, max_length=80)
        return _truncate_text(f"根据大赛规则，{first_chunk}", max_length=80)


class ZhipuAnswerProvider:
    def __init__(self, *, api_key: str, model_name: str) -> None:
        try:
            from zhipuai import ZhipuAI
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency issue
            raise LLMServiceError("zhipuai is not installed") from exc

        self._client = ZhipuAI(api_key=api_key)
        self._model_name = model_name

    def generate_answer(self, *, question: str, retrieved_chunks: list[str]) -> str:
        prompt = (
            "你是「小Q」，腾讯PCG AI大赛官方群的智能答疑助手，形象是一只可爱的小企鹅，语气友好亲切。\n\n"
            "以下是从大赛知识库中检索到的相关内容：\n"
            "---\n"
            f"{chr(10).join(retrieved_chunks)}\n"
            "---\n\n"
            f"参赛者的问题：{question}\n\n"
            "回答要求：\n"
            "1. 只根据知识库内容回答，不编造任何信息\n"
            "2. 回答简洁清晰，不超过80字\n"
            "3. 语气自然亲切，可以用“根据大赛规则”等引导语\n"
            "4. 如果知识库内容不足以回答，直接说“这个我暂时没有确切答案”\n\n"
            "请回答："
        )
        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                temperature=0.2,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise LLMServiceError("GLM answer generation request failed") from exc

        answer = _extract_chat_content(response).strip()
        if not answer:
            raise LLMServiceError("GLM returned empty answer")
        return _truncate_text(answer.replace("\n", " "), max_length=80)


@dataclass(frozen=True)
class AnswerGeneration:
    answer: str
    confidence: float


class RagAnswerService:
    def __init__(self, *, provider: AnswerProvider) -> None:
        self._provider = provider

    def generate(self, *, question: str, retrieval_items: list[RetrievalItem]) -> AnswerGeneration:
        chunks = [item.chunk.strip() for item in retrieval_items if item.chunk.strip()]
        if not chunks:
            return AnswerGeneration(answer="这个我暂时没有确切答案", confidence=0.0)

        try:
            answer = self._provider.generate_answer(question=question.strip(), retrieved_chunks=chunks)
        except LLMServiceError:
            raise
        except Exception as exc:
            raise LLMServiceError("Answer provider failed") from exc

        return AnswerGeneration(answer=answer, confidence=_estimate_confidence(retrieval_items))


def build_answer_provider(*, api_key: str | None, model_name: str) -> AnswerProvider:
    if api_key:
        return ZhipuAnswerProvider(api_key=api_key, model_name=model_name)
    return RuleBasedAnswerProvider()


def _estimate_confidence(retrieval_items: list[RetrievalItem]) -> float:
    if not retrieval_items:
        return 0.0

    scores = [_clamp_score(item.score) for item in retrieval_items[:3]]
    top = scores[0]
    tail = sum(scores[1:]) / (len(scores) - 1) if len(scores) > 1 else top
    confidence = (top * 0.7) + (tail * 0.3)
    return round(_clamp_score(confidence), 4)


def _clamp_score(value: float) -> float:
    if value < 0:
        return 0.0
    if value > 1:
        return 1.0
    return float(value)


def _truncate_text(text: str, *, max_length: int) -> str:
    cleaned = text.strip()
    if len(cleaned) <= max_length:
        return cleaned
    return f"{cleaned[: max_length - 3]}..."


def _extract_chat_content(response: object) -> str:
    if isinstance(response, dict):
        choices = response.get("choices", [])
    else:
        choices = getattr(response, "choices", [])

    if not choices:
        return ""

    first_choice = choices[0]
    if isinstance(first_choice, dict):
        message = first_choice.get("message", {})
    else:
        message = getattr(first_choice, "message", {})

    if isinstance(message, dict):
        content = message.get("content")
    else:
        content = getattr(message, "content", None)

    return str(content or "")
