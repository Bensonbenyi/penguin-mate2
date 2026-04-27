from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Literal, Protocol


class LLMServiceError(RuntimeError):
    pass


GroupAction = Literal["ANSWER", "PENDING", "IGNORE"]
ReplyConfidence = Literal["high", "medium", "low"]
DEFAULT_PENDING_REPLY = "这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～"


@dataclass(frozen=True)
class GroupReplyDecision:
    action: GroupAction
    content: str
    confidence: ReplyConfidence = "low"


class GroupReplyProvider(Protocol):
    def decide_group_message(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        ...

    def compose_pending_resolution(
        self,
        *,
        question: str,
        official_update: str,
        knowledge_chunks: list[str],
    ) -> str:
        ...


class UnavailableGroupReplyProvider:
    def __init__(self, *, reason: str = "LLM provider is unavailable") -> None:
        self._reason = reason

    def decide_group_message(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        raise LLMServiceError(self._reason)

    def compose_pending_resolution(
        self,
        *,
        question: str,
        official_update: str,
        knowledge_chunks: list[str],
    ) -> str:
        raise LLMServiceError(self._reason)


class ZhipuAnswerProvider:
    def __init__(self, *, api_key: str, model_name: str) -> None:
        try:
            from zhipuai import ZhipuAI
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency issue
            raise LLMServiceError("zhipuai is not installed") from exc

        self._client = ZhipuAI(api_key=api_key)
        self._model_name = model_name

    def decide_group_message(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        knowledge_context = _build_knowledge_context(knowledge_chunks)
        system_prompt = (
            "你是『小Q』，腾讯PCG AI大赛官方群助手。\\n"
            "你必须仅根据提供的【知识库上下文】作答，不允许编造。\\n\\n"
            "你需要做三类决策：\\n"
            "1) ANSWER：问题与大赛相关，且知识库可支持回答。\\n"
            "2) PENDING：问题与大赛相关，但知识库没有明确答案。\\n"
            "3) IGNORE：与大赛无关的闲聊/寒暄/无效内容，不回复。\\n\\n"
            "输出规则：\\n"
            "- 你只能输出一个 JSON 对象；\\n"
            "- ANSWER 时 content 为直接回复参赛者的话（<=80字）；\\n"
            "- PENDING 时 content 为：这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～；\\n"
            "- IGNORE 时 content 为空字符串；\\n"
            "- confidence 只能是 high/medium/low。"
        )
        user_prompt = (
            "【参赛者问题】\\n"
            f"{question.strip()}\\n\\n"
            "【知识库上下文（全量注入）】\\n"
            f"{knowledge_context}\\n\\n"
            "请输出 JSON，格式："
            '{"action":"ANSWER|PENDING|IGNORE","content":"...","confidence":"high|medium|low"}'
        )

        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                temperature=0.0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise LLMServiceError("GLM group-decision request failed") from exc

        content = _extract_chat_content(response).strip()
        if not content:
            raise LLMServiceError("GLM returned empty group decision")

        return _parse_group_decision(content)

    def compose_pending_resolution(
        self,
        *,
        question: str,
        official_update: str,
        knowledge_chunks: list[str],
    ) -> str:
        knowledge_context = _build_knowledge_context(knowledge_chunks)
        system_prompt = (
            "你是『小Q』，需要把主办方补充信息转成对参赛者问题的直接回答。\\n"
            "要求：\\n"
            "1. 只回答参赛者问题本身，不要照抄整段补充信息；\\n"
            "2. 可结合知识库上下文，但不能编造；\\n"
            "3. 语句简洁自然，不超过80字；\\n"
            "4. 只输出回答正文，不要解释。"
        )
        user_prompt = (
            "【参赛者原问题】\\n"
            f"{question.strip()}\\n\\n"
            "【主办方补充原文】\\n"
            f"{official_update.strip()}\\n\\n"
            "【知识库上下文（全量注入）】\\n"
            f"{knowledge_context}"
        )

        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                temperature=0.0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise LLMServiceError("GLM pending-resolution request failed") from exc

        answer = _extract_chat_content(response).strip()
        if not answer:
            raise LLMServiceError("GLM returned empty pending resolution")

        return _truncate_text(answer.replace("\n", " "), max_length=80)


class RagAnswerService:
    def __init__(self, *, provider: GroupReplyProvider) -> None:
        self._provider = provider

    def generate(self, *, question: str, knowledge_chunks: list[str]) -> GroupReplyDecision:
        cleaned_question = question.strip()
        if not cleaned_question:
            raise LLMServiceError("Question is empty")

        cleaned_chunks = [chunk.strip() for chunk in knowledge_chunks if chunk.strip()]

        try:
            decision = self._provider.decide_group_message(
                question=cleaned_question,
                knowledge_chunks=cleaned_chunks,
            )
        except LLMServiceError:
            raise
        except Exception as exc:
            raise LLMServiceError("Answer provider failed") from exc

        if decision.action == "ANSWER" and not decision.content.strip():
            raise LLMServiceError("ANSWER action requires non-empty content")
        if decision.action == "PENDING" and not decision.content.strip():
            return GroupReplyDecision(action="PENDING", content=DEFAULT_PENDING_REPLY, confidence="low")

        return decision

    def generate_pending_resolution(
        self,
        *,
        question: str,
        official_update: str,
        knowledge_chunks: list[str],
    ) -> str:
        cleaned_question = question.strip()
        cleaned_update = official_update.strip()
        cleaned_chunks = [chunk.strip() for chunk in knowledge_chunks if chunk.strip()]

        if not cleaned_question:
            raise LLMServiceError("Pending question is empty")
        if not cleaned_update:
            raise LLMServiceError("Official update is empty")

        try:
            answer = self._provider.compose_pending_resolution(
                question=cleaned_question,
                official_update=cleaned_update,
                knowledge_chunks=cleaned_chunks,
            )
        except LLMServiceError:
            raise
        except Exception as exc:
            raise LLMServiceError("Pending resolution generation failed") from exc

        final_answer = _truncate_text(answer.strip().replace("\n", " "), max_length=80)
        if not final_answer:
            raise LLMServiceError("Pending resolution is empty")
        return final_answer


def build_answer_provider(*, api_key: str | None, model_name: str) -> GroupReplyProvider:
    if not api_key:
        raise LLMServiceError("ZHIPU_API_KEY is required for group decision")
    return ZhipuAnswerProvider(api_key=api_key, model_name=model_name)


def build_unavailable_answer_provider(*, reason: str) -> GroupReplyProvider:
    return UnavailableGroupReplyProvider(reason=reason)


def _build_knowledge_context(knowledge_chunks: list[str]) -> str:
    if not knowledge_chunks:
        return "（知识库为空）"

    lines: list[str] = []
    for index, chunk in enumerate(knowledge_chunks, start=1):
        lines.append(f"{index}. {chunk.strip().replace(chr(10), ' ')}")
    return "\n".join(lines)


def _parse_group_decision(content: str) -> GroupReplyDecision:
    payload = _extract_json_payload(content)

    action = str(payload.get("action", "")).strip().upper()
    if action not in {"ANSWER", "PENDING", "IGNORE"}:
        raise LLMServiceError(f"Unsupported group decision action: {action}")

    if action == "IGNORE":
        return GroupReplyDecision(action="IGNORE", content="", confidence="low")

    confidence = _normalize_confidence(payload.get("confidence"))
    raw_content = str(payload.get("content", "")).strip()

    if action == "PENDING":
        pending_content = raw_content or DEFAULT_PENDING_REPLY
        return GroupReplyDecision(
            action="PENDING",
            content=_truncate_text(pending_content.replace("\n", " "), max_length=120),
            confidence="low",
        )

    if not raw_content:
        raise LLMServiceError("ANSWER action requires non-empty content")

    return GroupReplyDecision(
        action="ANSWER",
        content=_truncate_text(raw_content.replace("\n", " "), max_length=80),
        confidence=confidence,
    )


def _extract_json_payload(content: str) -> dict:
    text = content.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    matched = re.search(r"\{[\s\S]*\}", text)
    if not matched:
        raise LLMServiceError(f"Group decision is not valid JSON: {content}")

    try:
        parsed = json.loads(matched.group(0))
    except json.JSONDecodeError as exc:
        raise LLMServiceError(f"Group decision JSON parse failed: {content}") from exc

    if not isinstance(parsed, dict):
        raise LLMServiceError("Group decision payload must be a JSON object")
    return parsed


def _normalize_confidence(raw_value: object) -> ReplyConfidence:
    value = str(raw_value or "").strip().lower()
    if value in {"high", "medium", "low"}:
        return value  # type: ignore[return-value]
    return "medium"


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
