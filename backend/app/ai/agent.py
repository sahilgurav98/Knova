# backend/app/ai/agent.py
import os
import random
import sqlite3
import time
from threading import Lock
from flask import current_app
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from ..models import Conversation, User
from ..utils.resilience import AIServiceError, classify_and_retry, classify_exception
from .memory import build_bounded_history, schedule_summary_update
from .prompts import build_system_prompt
from .providers.llm_provider import get_llm_provider
from .tools import build_agent_tools

_CHECKPOINTER_LOCK = Lock()
_CHECKPOINTER_CONN = None
_CHECKPOINTER = None

_TOOL_STATUS_LABELS = {
    "search_user_documents": "Searching your study materials...",
    "web_search": "Searching the web for references...",
    "generate_quiz": "Generating your practice quiz...",
    "evaluate_quiz": "Evaluating your quiz answers...",
    "analyze_knowledge_gaps": "Analyzing your knowledge gaps...",
    "generate_learning_recommendations": "Preparing personalized study recommendations...",
}


class _ModelInvocationAdapter:
    """Allow simple test doubles to be used by LangGraph's configurable runtime."""

    def __init__(self, model):
        self._model = model

    def bind_tools(self, tools, **kwargs):
        try:
            return _ModelInvocationAdapter(self._model.bind_tools(tools, **kwargs))
        except TypeError:
            return _ModelInvocationAdapter(self._model.bind_tools(tools))

    def invoke(self, messages, config=None, **kwargs):
        result = self._model.invoke(messages)
        if getattr(result, "type", None) == "ai" and not isinstance(result, AIMessage):
            return AIMessage(
                content=getattr(result, "content", ""),
                tool_calls=getattr(result, "tool_calls", None) or [],
            )
        return result

    def stream(self, messages, config=None, **kwargs):
        if hasattr(self._model, "stream"):
            for result in self._model.stream(messages):
                yield result
        else:
            yield self.invoke(messages, config=config, **kwargs)


def _get_checkpointer() -> SqliteSaver:
    global _CHECKPOINTER_CONN, _CHECKPOINTER
    db_path = current_app.config.get("LANGGRAPH_CHECKPOINT_DB", "./storage/langgraph_checkpoints.sqlite")
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with _CHECKPOINTER_LOCK:
        if _CHECKPOINTER is None:
            _CHECKPOINTER_CONN = sqlite3.connect(db_path, check_same_thread=False)
            _CHECKPOINTER = SqliteSaver(_CHECKPOINTER_CONN)
            _CHECKPOINTER.setup()
        return _CHECKPOINTER


def _extract_ai_text(content) -> str:
    if not content:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") == "thinking" or part.get("thought") is True:
                    continue
                if "text" in part and isinstance(part["text"], str):
                    parts.append(part["text"])
            else:
                txt = getattr(part, "text", None)
                if isinstance(txt, str) and not getattr(part, "thought", False):
                    parts.append(txt)
                elif isinstance(part, str):
                    parts.append(part)
        return "".join(parts)
    return str(content)


def _is_ai_message(message) -> bool:
    if isinstance(message, AIMessage):
        return True
    role = getattr(message, "type", None) or (message.get("role") if isinstance(message, dict) else None)
    return role in ("ai", "assistant", "AIMessageChunk")


def _prepare_history(conversation: Conversation, user_message_text: str, window_size: int, current_user_msg_id: int | None):
    exclude_ids = {current_user_msg_id} if current_user_msg_id else None
    history_messages = build_bounded_history(conversation, window_size=window_size, exclude_message_ids=exclude_ids)
    if (
        not current_user_msg_id
        and history_messages
        and isinstance(history_messages[-1], HumanMessage)
        and history_messages[-1].content == user_message_text
    ):
        history_messages = history_messages[:-1]
    return history_messages + [{"role": "user", "content": user_message_text}]


def run_assistant_turn(
    user: User,
    conversation: Conversation,
    user_message_text: str,
    current_user_msg_id: int | None = None,
) -> dict:
    llm_provider = get_llm_provider()
    llm_provider.validate_tool_calling()

    chat_model = llm_provider.get_chat_model(temperature=0.35, streaming=False)
    if not hasattr(chat_model, "with_config"):
        chat_model = _ModelInvocationAdapter(chat_model)
    profile_dict = user.profile.to_dict() if user.profile else None
    web_enabled = bool(current_app.config.get("TAVILY_API_KEY"))
    system_prompt = build_system_prompt(profile_dict=profile_dict, web_search_enabled=web_enabled)

    collected_citations: list[dict] = []
    created_quizzes: list[dict] = []

    def _record_citations(items: list[dict]):
        seen = {(x.get("type"), x.get("document_id"), x.get("page_number"), x.get("url")) for x in collected_citations}
        for item in items:
            key = (item.get("type"), item.get("document_id"), item.get("page_number"), item.get("url"))
            if key not in seen:
                seen.add(key)
                collected_citations.append(item)

    def _record_quiz(quiz_summary: dict):
        created_quizzes.append(quiz_summary)

    tools = build_agent_tools(
        user_id=user.id,
        on_citations_collected=_record_citations,
        on_quiz_created=_record_quiz,
    )
    agent = create_agent(model=chat_model, tools=tools, system_prompt=system_prompt, checkpointer=None)

    window_size = current_app.config.get("CONTEXT_WINDOW_MESSAGES", 12)
    input_payload = {"messages": _prepare_history(conversation, user_message_text, window_size, current_user_msg_id)}
    run_config = {"configurable": {"thread_id": conversation.thread_id}}

    max_retries = current_app.config.get("MAX_RETRIES", 3)
    base_delay = current_app.config.get("BASE_RETRY_DELAY", 0.75)

    def _invoke():
        return agent.invoke(input_payload, config=run_config)

    result = classify_and_retry(_invoke, max_retries=max_retries, base_delay=base_delay)
    out_messages = result.get("messages") or []

    final_text = ""
    for msg in reversed(out_messages):
        if _is_ai_message(msg):
            content = getattr(msg, "content", None) if not isinstance(msg, dict) else msg.get("content")
            candidate = _extract_ai_text(content).strip()
            if candidate:
                final_text = candidate
                break

    if not final_text:
        raise AIServiceError("Assistant returned an empty response.", status_code=502, error_code="EMPTY_RESPONSE")

    schedule_summary_update(current_app._get_current_object(), conversation.id, window_size=window_size)

    return {
        "content": final_text,
        "citations": collected_citations,
        "created_quizzes": created_quizzes,
    }


def stream_assistant_turn(
    user: User,
    conversation: Conversation,
    user_message_text: str,
    current_user_msg_id: int | None = None,
):
    """Yield assistant text deltas and status updates while using bounded DB memory."""
    llm_provider = get_llm_provider()
    llm_provider.validate_tool_calling()
    chat_model = llm_provider.get_chat_model(temperature=0.35, streaming=True)
    if not hasattr(chat_model, "with_config"):
        chat_model = _ModelInvocationAdapter(chat_model)

    profile_dict = user.profile.to_dict() if user.profile else None
    system_prompt = build_system_prompt(
        profile_dict=profile_dict,
        web_search_enabled=bool(current_app.config.get("TAVILY_API_KEY")),
    )
    collected_citations: list[dict] = []
    created_quizzes: list[dict] = []

    def _record_citations(items: list[dict]):
        seen = {(x.get("type"), x.get("document_id"), x.get("page_number"), x.get("url")) for x in collected_citations}
        for item in items:
            key = (item.get("type"), item.get("document_id"), item.get("page_number"), item.get("url"))
            if key not in seen:
                seen.add(key)
                collected_citations.append(item)

    def _record_quiz(quiz_summary: dict):
        created_quizzes.append(quiz_summary)

    tools = build_agent_tools(
        user_id=user.id,
        on_citations_collected=_record_citations,
        on_quiz_created=_record_quiz,
    )
    agent = create_agent(
        model=chat_model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=None,
    )

    window_size = current_app.config.get("CONTEXT_WINDOW_MESSAGES", 12)
    input_payload = {"messages": _prepare_history(conversation, user_message_text, window_size, current_user_msg_id)}
    run_config = {"configurable": {"thread_id": conversation.thread_id}}

    max_retries = current_app.config.get("MAX_RETRIES", 3)
    base_delay = current_app.config.get("BASE_RETRY_DELAY", 0.75)

    full_text: list[str] = []
    emitted_statuses: set[str] = set()
    attempt = 0

    while True:
        try:
            for chunk in agent.stream(input_payload, config=run_config, stream_mode="messages"):
                message = chunk[0] if isinstance(chunk, tuple) else chunk
                if not _is_ai_message(message):
                    continue

                tool_chunks = getattr(message, "tool_call_chunks", None) or getattr(message, "tool_calls", None) or []
                for tc in tool_chunks:
                    t_name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                    if t_name and t_name not in emitted_statuses:
                        emitted_statuses.add(t_name)
                        yield {"type": "status", "status": _TOOL_STATUS_LABELS.get(t_name, "Consulting study tools...")}

                content = getattr(message, "content", "") if not isinstance(message, dict) else message.get("content", "")
                text = _extract_ai_text(content)
                if text:
                    full_text.append(text)
                    yield {"type": "token", "content": text}
            break
        except AIServiceError:
            raise
        except Exception as exc:
            err, retryable, retry_after = classify_exception(exc)
            # Only retry if no tokens have been streamed yet
            if full_text or not retryable or attempt >= max_retries:
                raise err from exc
            delay = (
                retry_after + random.uniform(0.05, 0.35)
                if retry_after is not None
                else min(10.0, base_delay * (2**attempt)) + random.uniform(0.05, 0.25)
            )
            time.sleep(delay)
            attempt += 1

    final_text = "".join(full_text).strip()
    if not final_text:
        raise AIServiceError("Assistant returned an empty response.", status_code=502, error_code="EMPTY_RESPONSE")

    schedule_summary_update(current_app._get_current_object(), conversation.id, window_size=window_size)
    yield {
        "type": "done",
        "content": final_text,
        "citations": collected_citations,
        "created_quizzes": created_quizzes,
    }
