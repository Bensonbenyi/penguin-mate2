from __future__ import annotations

from typing import Literal, Protocol

PrivateIntent = Literal["SUPPLEMENT", "ANSWER", "OTHER"]


class IntentClassificationError(RuntimeError):
    pass


class PrivateIntentProvider(Protocol):
    def classify(self, *, message: str, has_file: bool) -> str:
        ...


class RuleBasedPrivateIntentProvider:
    """Fallback private-intent classifier for local/offline development."""

    _SUPPLEMENT_KEYWORDS = (
        "补充",
        "更新",
        "新增",
        "添加",
        "上传",
        "入库",
        "知识库",
        "资料",
        "文档",
    )
    _OTHER_KEYWORDS = (
        "你好",
        "在吗",
        "谢谢",
        "辛苦",
        "哈哈",
        "天气",
        "吃饭",
        "早上好",
        "晚上好",
        "ok",
        "hello",
        "hi",
    )

    def classify(self, *, message: str, has_file: bool) -> str:
        if has_file:
            return "SUPPLEMENT"

        text = message.strip().lower()
        if not text:
            return "OTHER"

        if any(keyword in text for keyword in self._SUPPLEMENT_KEYWORDS):
            return "SUPPLEMENT"
        if any(keyword in text for keyword in self._OTHER_KEYWORDS):
            return "OTHER"
        return "ANSWER"


class ZhipuPrivateIntentProvider:
    def __init__(self, *, api_key: str, model_name: str) -> None:
        try:
            from zhipuai import ZhipuAI
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency issue
            raise IntentClassificationError("zhipuai is not installed") from exc

        self._client = ZhipuAI(api_key=api_key)
        self._model_name = model_name

    def classify(self, *, message: str, has_file: bool) -> str:
        prompt = (
            "你是小Q，需要判断管理员发来的这条私信属于哪种类型。\n\n"
            f"消息内容：{message}\n"
            f"是否含附件：{'是' if has_file else '否'}\n\n"
            "类型：\n"
            "SUPPLEMENT = 管理员想补充/更新知识库信息（包含“补充”“更新”“添加信息”等意图，或发送了文件）\n"
            "ANSWER     = 管理员在回答某个待确认问题（语气像在直接回答某件事，没有明确说补充知识库）\n"
            "OTHER      = 其他内容\n\n"
            "只回复 SUPPLEMENT、ANSWER 或 OTHER。"
        )
        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                temperature=0.0,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:  # pragma: no cover - external provider behavior
            raise IntentClassificationError("GLM private intent classification request failed") from exc

        content = _extract_chat_content(response).strip().upper()
        for intent in ("SUPPLEMENT", "ANSWER", "OTHER"):
            if intent in content:
                return intent
        raise IntentClassificationError(f"Unexpected GLM private intent output: {content}")


class PrivateIntentService:
    def __init__(self, *, provider: PrivateIntentProvider) -> None:
        self._provider = provider

    def classify_admin_private_message(self, *, message: str, has_file: bool) -> PrivateIntent:
        cleaned_message = message.strip()
        try:
            raw_intent = self._provider.classify(message=cleaned_message, has_file=has_file)
        except IntentClassificationError:
            raise
        except Exception as exc:
            raise IntentClassificationError("Private intent provider failed") from exc

        normalized = raw_intent.strip().upper()
        if normalized not in {"SUPPLEMENT", "ANSWER", "OTHER"}:
            raise IntentClassificationError(f"Unsupported private intent value: {raw_intent}")
        return normalized  # type: ignore[return-value]


def build_private_intent_provider(*, api_key: str | None, model_name: str) -> PrivateIntentProvider:
    if api_key:
        return ZhipuPrivateIntentProvider(api_key=api_key, model_name=model_name)
    return RuleBasedPrivateIntentProvider()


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
