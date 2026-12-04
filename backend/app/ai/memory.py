# backend/app/ai/memory.py
from threading import Thread
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from ..extensions import db
from ..models import Conversation


def build_bounded_history(
    conversation: Conversation,
    window_size: int = 12,
    exclude_message_ids: set[int] | None = None,
) -> list[BaseMessage]:
    """Returns older-message summary (if present) plus the most recent N messages."""
    msgs: list[BaseMessage] = []
    if conversation.summary_memory:
        msgs.append(SystemMessage(content=f"Earlier conversation summary:\n{conversation.summary_memory}"))

    excluded = exclude_message_ids or set()
    filtered = [
        m for m in (conversation.messages or [])
        if m.id not in excluded and not (m.status == "failed" and not (m.content or "").strip())
    ]
    recent = filtered[-max(2, window_size) :]
    for m in recent:
        if m.role == "user":
            msgs.append(HumanMessage(content=m.content))
        elif m.role == "assistant" and (m.content or "").strip():
            msgs.append(AIMessage(content=m.content))
    return msgs


def maybe_update_summary(conversation: Conversation, llm_model, window_size: int = 12) -> None:
    """Compresses messages older than the sliding window into summary_memory."""
    all_msgs = [m for m in (conversation.messages or []) if m.status == "completed" and (m.content or "").strip()]
    if len(all_msgs) <= window_size:
        return
    if conversation.summary_memory and len(all_msgs) % 4 != 0:
        return

    older = all_msgs[:-window_size]
    transcript = "\n".join(f"{m.role.upper()}: {m.content[:500]}" for m in older[-16:])
    prompt = (
        "Summarize key concepts, questions, and explanations from these earlier turns concisely "
        "in up to 6 bullet points so context is preserved without bloating token usage:\n\n"
        f"{transcript}"
    )
    try:
        res = llm_model.invoke([HumanMessage(content=prompt)])
        summary_text = (getattr(res, "content", "") or "").strip()
        if summary_text:
            conversation.summary_memory = summary_text[:2000]
    except Exception:
        pass


def schedule_summary_update(app, conversation_id: int, window_size: int = 12) -> None:
    """Runs summary memory compression asynchronously so chat turns return without delay."""
    def _worker():
        with app.app_context():
            try:
                conv = db.session.get(Conversation, conversation_id)
                if not conv:
                    return
                all_msgs = [m for m in (conv.messages or []) if m.status == "completed" and (m.content or "").strip()]
                if len(all_msgs) <= window_size:
                    return
                if conv.summary_memory and len(all_msgs) % 4 != 0:
                    return
                from .providers.llm_provider import get_llm_provider
                llm_model = get_llm_provider().get_chat_model(temperature=0.2, streaming=False)
                maybe_update_summary(conv, llm_model, window_size=window_size)
                db.session.commit()
            except Exception:
                db.session.rollback()

    Thread(target=_worker, daemon=True).start()