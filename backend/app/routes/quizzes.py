# backend/app/routes/quizzes.py
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy.orm import selectinload
from ..extensions import db
from ..models import Quiz, QuizAttempt, QuizResponse
from ..quiz.engine import evaluate_quiz_attempt, generate_quiz_for_user

quiz_bp = Blueprint("quizzes", __name__)


@quiz_bp.post("/generate")
@jwt_required()
def create_quiz():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    try:
        num_questions = int(data.get("num_questions") or 5)
    except (TypeError, ValueError):
        num_questions = 5
    quiz = generate_quiz_for_user(
        user_id=user_id,
        topic=(data.get("topic") or "").strip(),
        quiz_type=(data.get("quiz_type") or "mcq").strip(),
        difficulty=(data.get("difficulty") or "medium").strip(),
        num_questions=num_questions,
        document_id=data.get("document_id"),
    )
    return jsonify({"quiz": quiz.to_dict(include_questions=True, include_answers=False)}), 201


@quiz_bp.get("")
@jwt_required()
def list_quizzes():
    user_id = int(get_jwt_identity())
    quizzes = (
        Quiz.query.options(
            selectinload(Quiz.questions),
            selectinload(Quiz.attempts),
            selectinload(Quiz.document),
        )
        .filter_by(user_id=user_id)
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return jsonify({"quizzes": [q.to_dict(include_questions=False) for q in quizzes]})


@quiz_bp.get("/<int:quiz_id>")
@jwt_required()
def get_quiz(quiz_id: int):
    user_id = int(get_jwt_identity())
    quiz = (
        Quiz.query.options(
            selectinload(Quiz.questions),
            selectinload(Quiz.attempts).selectinload(QuizAttempt.responses).selectinload(QuizResponse.question),
            selectinload(Quiz.document),
        )
        .filter_by(id=quiz_id, user_id=user_id)
        .first()
    )
    if not quiz:
        return jsonify({"error": "NOT_FOUND", "message": "Quiz not found."}), 404
    has_attempt = len(quiz.attempts) > 0
    return jsonify({
        "quiz": quiz.to_dict(include_questions=True, include_answers=has_attempt),
        "attempts": [a.to_dict() for a in quiz.attempts],
    })


@quiz_bp.post("/<int:quiz_id>/submit")
@jwt_required()
def submit_quiz(quiz_id: int):
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    answers = data.get("answers") or {}
    submission_token = data.get("submission_token")
    attempt = evaluate_quiz_attempt(
        user_id=user_id,
        quiz_id=quiz_id,
        answers=answers,
        submission_token=submission_token,
    )
    quiz = Quiz.query.filter_by(id=quiz_id, user_id=user_id).first()
    return jsonify({
        "attempt": attempt.to_dict(),
        "quiz": quiz.to_dict(include_questions=True, include_answers=True) if quiz else None,
    })


@quiz_bp.patch("/<int:quiz_id>")
@jwt_required()
def rename_quiz(quiz_id: int):
    user_id = int(get_jwt_identity())
    quiz = Quiz.query.filter_by(id=quiz_id, user_id=user_id).first()
    if not quiz:
        return jsonify({"error": "NOT_FOUND", "message": "Quiz not found."}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Quiz title cannot be empty."}), 400
    quiz.title = title[:255]
    db.session.commit()
    return jsonify({"quiz": quiz.to_dict(include_questions=False)})


@quiz_bp.delete("/<int:quiz_id>")
@jwt_required()
def delete_quiz(quiz_id: int):
    user_id = int(get_jwt_identity())
    quiz = Quiz.query.filter_by(id=quiz_id, user_id=user_id).first()
    if not quiz:
        return jsonify({"error": "NOT_FOUND", "message": "Quiz not found."}), 404
    db.session.delete(quiz)
    db.session.commit()
    return jsonify({"deleted": True, "id": quiz_id})