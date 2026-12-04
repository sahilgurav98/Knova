# backend/app/routes/chat.py
import uuid
import json
from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context
from flask_jwt_extended import get_jwt_identity, jwt_required
from ..ai.agent import run_assistant_turn, stream_assistant_turn
from ..extensions import db
from ..models import Conversation, Message, User, utcnow
from ..utils.rate_limit import user_rate_limiter
from ..utils.resilience import AIServiceError

chat_bp = Blueprint("chat", __name__)


@chat_bp.post("/conversations")
@jwt_required()
def create_conversation():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "New Study Session").strip()[:255] or "New Study Session"

    conv = Conversation(user_id=user_id, thread_id=f"thread_{user_id}_{uuid.uuid4().hex}", title=title)
    db.session.add(conv)
    db.session.commit()
    return jsonify({"conversation": conv.to_dict(include_messages=True)}), 201


@chat_bp.get("/conversations")
@jwt_required()
def list_conversations():
    user_id = int(get_jwt_identity())
    convs = Conversation.query.filter_by(user_id=user_id).order_by(Conversation.updated_at.desc()).all()
    return jsonify({"conversations": [c.to_dict(include_messages=False) for c in convs]})


@chat_bp.get("/conversations/<int:conv_id>")
@jwt_required()
def get_conversation(conv_id: int):
    user_id = int(get_jwt_identity())
    conv = Conversation.query.filter_by(id=conv_id, user_id=user_id).first()
    if not conv:
        return jsonify({"error": "NOT_FOUND", "message": "Conversation not found."}), 404
    return jsonify({"conversation": conv.to_dict(include_messages=True)})


@chat_bp.patch("/conversations/<int:conv_id>")
@jwt_required()
def rename_conversation(conv_id: int):
    user_id = int(get_jwt_identity())
    conv = Conversation.query.filter_by(id=conv_id, user_id=user_id).first()
    if not conv:
        return jsonify({"error": "NOT_FOUND", "message": "Conversation not found."}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Title cannot be empty."}), 400
    conv.title = title[:255]
    db.session.commit()
    return jsonify({"conversation": conv.to_dict(include_messages=True)})


@chat_bp.delete("/conversations/<int:conv_id>")
@jwt_required()
def delete_conversation(conv_id: int):
    user_id = int(get_jwt_identity())
    conv = Conversation.query.filter_by(id=conv_id, user_id=user_id).first()
    if not conv:
        return jsonify({"error": "NOT_FOUND", "message": "Conversation not found."}), 404
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"deleted": True, "id": conv_id})


@chat_bp.post("/conversations/<int:conv_id>/messages")
@jwt_required()
def send_message(conv_id: int):
    user_id = int(get_jwt_identity())
    user_rate_limiter.max_requests = current_app.config.get("RATE_LIMIT_PER_MINUTE", 30)
    allowed, retry_after = user_rate_limiter.allow_request(user_id)
    if not allowed:
        return jsonify({
            "error": "RATE_LIMITED",
            "message": f"Too many requests. Try again in {retry_after}s.",
            "retry_after": retry_after,
        }), 429

    user = db.session.get(User, user_id)
    conv = Conversation.query.filter_by(id=conv_id, user_id=user_id).first()
    if not conv:
        return jsonify({"error": "NOT_FOUND", "message": "Conversation not found."}), 404

    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    regenerate = bool(data.get("regenerate", False))

    if not content and not regenerate:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Message content cannot be empty."}), 400

    current_user_msg_id = None
    if regenerate and not content:
        last_user_msg = next((m for m in reversed(conv.messages) if m.role == "user"), None)
        if not last_user_msg:
            return jsonify({"error": "VALIDATION_ERROR", "message": "No previous user message to regenerate."}), 400
        # Remove trailing assistant messages after the last user message so retries/regenerations stay clean
        for trailing in list(conv.messages):
            if trailing.id > last_user_msg.id and trailing.role == "assistant":
                db.session.delete(trailing)
        conv.updated_at = utcnow()
        db.session.commit()
        prompt_text = last_user_msg.content
        current_user_msg_id = last_user_msg.id
    else:
        user_msg = Message(conversation_id=conv.id, role="user", content=content, status="completed")
        db.session.add(user_msg)
        if conv.title == "New Study Session":
            conv.title = content[:60]
        conv.updated_at = utcnow()
        db.session.commit()
        prompt_text = content
        current_user_msg_id = user_msg.id

    if request.args.get("stream") == "1":
        def event_stream():
            try:
                final_event = None
                for event in stream_assistant_turn(
                    user=user,
                    conversation=conv,
                    user_message_text=prompt_text,
                    current_user_msg_id=current_user_msg_id,
                ):
                    if event["type"] == "done":
                        final_event = event
                        continue
                    yield f"data: {json.dumps(event)}\n\n"

                assistant_msg = Message(
                    conversation_id=conv.id,
                    role="assistant",
                    content=final_event["content"],
                    citations_json=final_event["citations"],
                    status="completed",
                )
                db.session.add(assistant_msg)
                conv.updated_at = utcnow()
                db.session.commit()
                yield (
                    f"data: {json.dumps({'type': 'done', 'conversation': conv.to_dict(include_messages=True), 'assistant_message': assistant_msg.to_dict(), 'created_quizzes': final_event.get('created_quizzes', [])})}\n\n"
                )
            except AIServiceError as exc:
                db.session.rollback()
                failed_msg = Message(
                    conversation_id=conv.id,
                    role="assistant",
                    content="",
                    status="failed",
                    error_detail=exc.message,
                )
                db.session.add(failed_msg)
                conv.updated_at = utcnow()
                db.session.commit()
                yield f"data: {json.dumps({'type': 'error', 'error': exc.error_code, 'message': exc.message})}\n\n"
            except Exception:
                db.session.rollback()
                err_msg = "An unexpected error occurred while generating the response."
                failed_msg = Message(
                    conversation_id=conv.id,
                    role="assistant",
                    content="",
                    status="failed",
                    error_detail=err_msg,
                )
                db.session.add(failed_msg)
                conv.updated_at = utcnow()
                db.session.commit()
                yield f"data: {json.dumps({'type': 'error', 'error': 'STREAM_ERROR', 'message': err_msg})}\n\n"

        return Response(
            stream_with_context(event_stream()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    try:
        ai_res = run_assistant_turn(
            user=user,
            conversation=conv,
            user_message_text=prompt_text,
            current_user_msg_id=current_user_msg_id,
        )
        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=ai_res["content"],
            citations_json=ai_res["citations"],
            status="completed",
        )
        db.session.add(assistant_msg)
        conv.updated_at = utcnow()
        db.session.commit()
        return jsonify({
            "conversation": conv.to_dict(include_messages=True),
            "assistant_message": assistant_msg.to_dict(),
            "created_quizzes": ai_res.get("created_quizzes", []),
        })
    except AIServiceError as exc:
        db.session.rollback()
        failed_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content="",
            status="failed",
            error_detail=exc.message,
        )
        db.session.add(failed_msg)
        conv.updated_at = utcnow()
        db.session.commit()
        return jsonify({
            "error": exc.error_code,
            "message": exc.message,
            "conversation": conv.to_dict(include_messages=True),
        }), exc.status_code
