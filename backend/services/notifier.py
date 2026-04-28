from __future__ import annotations


def build_pending_notify_to_admin(*, username: str, question: str, pending_id: str | None = None) -> str:
    id_line = f"待确认编号：{pending_id}\n\n" if pending_id else ""
    return (
        "🐧 有个问题需要您确认一下～\n\n"
        f"{id_line}"
        f"参赛者「{username}」问：\n"
        f"「{question}」\n\n"
        "我在现有文档里没找到相关信息，\n"
        "请问您能补充一下吗？直接回复我就好啦！"
    )


def build_group_answer_notification(*, username: str, question: str, answer: str) -> str:
    return f"@{username} 关于「{question}」，主办方已确认：{answer}"
