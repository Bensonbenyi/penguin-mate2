from __future__ import annotations

from typing import Literal, Protocol

GroupIntent = Literal["A", "B", "C"]


class IntentClassificationError(RuntimeError):
    pass


class GroupIntentProvider(Protocol):
    def classify(self, *, message: str) -> str:
        ...


class RuleBasedGroupIntentProvider:
    """Fallback classifier for local/offline development."""

    _RELEVANT_KEYWORDS = (
        "大赛",
        "比赛",
        "赛题",
        "报名",
        "提交",
        "截止",
        "评审",
        "奖项",
        "奖金",
        "参赛",
        "组队",
        "资格",
        "作品",
        "主办方",
        "规则",
    )
    _SMALL_TALK_KEYWORDS = (
        "天气",
        "早上好",
        "晚上好",
        "中午好",
        "谢谢",
        "感谢",
        "哈哈",
        "吃饭",
        "电影",
        "游戏",
        "在吗",
        "hello",
        "hi",
    )
    _QUESTION_HINTS = ("?", "？", "吗", "么", "怎么", "如何", "多少", "几号", "什么时候", "是否", "能不能")

    def classify(self, *, message: str) -> str:
        text = message.strip().lower()
        if not text:
            return "C"

        contains_relevant = any(keyword in text for keyword in self._RELEVANT_KEYWORDS)
        contains_small_talk = any(keyword in text for keyword in self._SMALL_TALK_KEYWORDS)
        if contains_small_talk and not contains_relevant:
            return "C"
        if contains_relevant:
            return "A"
        if any(token in text for token in self._QUESTION_HINTS):
            return "B"
        return "C"


class ZhipuGroupIntentProvider:
    def __init__(self, *, api_key: str, model_name: str) -> None:
        try:
            from zhipuai import ZhipuAI
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency issue
            raise IntentClassificationError("zhipuai is not installed") from exc

        self._client = ZhipuAI(api_key=api_key)
        self._model_name = model_name

    def classify(self, *, message: str) -> str:
        prompt = (
            "你是小Q，腾讯PCG AI大赛官方群的智能助手。\n\n"
            "本群主题：腾讯PCG AI大赛\n"
            "相关范围：赛题规则、作品提交要求、截止时间、评审标准、奖项设置、参赛资格、组队要求等。\n\n"
            f"群消息：{message}\n\n"
            "判断该消息类型：\n"
            "A = 与本次大赛直接相关、需要查询文档来回答的问题\n"
            "B = 可能与大赛相关，但不确定文档是否有答案的问题\n"
            "C = 与大赛无关的内容，或不需要回答的内容（闲聊、感谢、打招呼、纯表情、技术通用问题等）\n\n"
            "只回复 A、B 或 C。"
        )
        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                temperature=0.0,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise IntentClassificationError("GLM intent classification request failed") from exc

        content = _extract_chat_content(response).strip().upper()
        for intent in ("A", "B", "C"):
            if intent in content:
                return intent
        raise IntentClassificationError(f"Unexpected GLM intent output: {content}")


class GroupIntentService:
    def __init__(self, *, provider: GroupIntentProvider) -> None:
        self._provider = provider

    def classify_group_message(self, *, message: str) -> GroupIntent:
        cleaned_message = message.strip()
        if not cleaned_message:
            raise IntentClassificationError("Group message is empty")

        try:
            raw_intent = self._provider.classify(message=cleaned_message)
        except IntentClassificationError:
            raise
        except Exception as exc:
            raise IntentClassificationError("Intent provider failed") from exc

        normalized = raw_intent.strip().upper()
        if normalized not in {"A", "B", "C"}:
            raise IntentClassificationError(f"Unsupported intent value: {raw_intent}")
        return normalized  # type: ignore[return-value]


def build_group_intent_provider(*, api_key: str | None, model_name: str) -> GroupIntentProvider:
    if api_key:
        return ZhipuGroupIntentProvider(api_key=api_key, model_name=model_name)
    return RuleBasedGroupIntentProvider()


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
