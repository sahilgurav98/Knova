# backend/app/analytics/mastery_engine.py
from sqlalchemy.orm import joinedload
from ..extensions import db
from ..models import Concept, Mastery, Quiz, QuizAttempt, utcnow

DIFFICULTY_WEIGHTS = {
    "easy": 0.85,
    "medium": 1.0,
    "hard": 1.2,
}


def update_mastery_from_attempt(user_id: int, concept_id: int, score_ratio: float, difficulty: str = "medium") -> Mastery:
    mastery = Mastery.query.filter_by(user_id=user_id, concept_id=concept_id).first()
    if not mastery:
        mastery = Mastery(
            user_id=user_id,
            concept_id=concept_id,
            mastery_score=50.0,
            attempts_count=0,
            correct_count=0,
            mistake_count=0,
        )
        db.session.add(mastery)
        db.session.flush()

    weight = DIFFICULTY_WEIGHTS.get((difficulty or "medium").lower(), 1.0)
    target_score = max(0.0, min(100.0, score_ratio * 100.0 * weight))

    # Prior attempts reduce jumpiness slightly while keeping recent performance responsive
    prior_dampening = min(0.45, 0.15 + 0.05 * mastery.attempts_count)
    learning_rate = 0.55 - prior_dampening
    mastery.mastery_score = max(0.0, min(100.0, (1.0 - learning_rate) * mastery.mastery_score + learning_rate * target_score))

    mastery.attempts_count += 1
    if score_ratio >= 0.6:
        mastery.correct_count += 1
    else:
        mastery.mistake_count += 1
    mastery.last_assessed_at = utcnow()
    return mastery


def get_concept_mastery(user_id: int) -> list[dict]:
    records = (
        Mastery.query.options(joinedload(Mastery.concept))
        .filter_by(user_id=user_id)
        .order_by(Mastery.mastery_score.asc())
        .all()
    )
    return [r.to_dict() for r in records]


def get_analytics_overview(user_id: int) -> dict:
    attempts = QuizAttempt.query.filter_by(user_id=user_id).order_by(QuizAttempt.submitted_at.asc()).all()
    total_quizzes = Quiz.query.filter_by(user_id=user_id).count()
    total_attempts = len(attempts)
    if total_attempts == 0:
        return {
            "total_quizzes": total_quizzes,
            "total_attempts": 0,
            "average_score": 0.0,
            "highest_score": 0.0,
            "recent_score": 0.0,
        }
    scores = [a.score_percentage for a in attempts]
    return {
        "total_quizzes": total_quizzes,
        "total_attempts": total_attempts,
        "average_score": round(sum(scores) / len(scores), 1),
        "highest_score": round(max(scores), 1),
        "recent_score": round(scores[-1], 1),
    }


def get_score_series(user_id: int) -> list[dict]:
    attempts = (
        QuizAttempt.query.options(joinedload(QuizAttempt.quiz))
        .filter_by(user_id=user_id)
        .order_by(QuizAttempt.submitted_at.asc())
        .all()
    )
    return [
        {
            "attempt_id": a.id,
            "quiz_id": a.quiz_id,
            "quiz_title": a.quiz.title if a.quiz else f"Quiz #{a.quiz_id}",
            "score": round(a.score_percentage, 1),
            "submitted_at": a.submitted_at.strftime("%Y-%m-%d %H:%M") if a.submitted_at else "",
        }
        for a in attempts
    ]


def get_recommendations(user_id: int) -> list[dict]:
    masteries = (
        Mastery.query.options(joinedload(Mastery.concept))
        .filter_by(user_id=user_id)
        .order_by(Mastery.mastery_score.asc())
        .all()
    )
    all_concepts = {c.name.lower(): c for c in Concept.query.all()}
    recs: list[dict] = []

    for m in masteries:
        if m.mastery_score >= 75.0 and m.mistake_count < 2:
            continue
        concept_name = m.concept.name if m.concept else "Topic"
        topic_name = (m.concept.topic if m.concept and m.concept.topic else concept_name)
        prereqs = [
            p for p in ((m.concept.prerequisite_names_json if m.concept else []) or [])
            if p.lower() in all_concepts
        ]
        next_step = (
            f"Review prerequisite '{prereqs[0]}' first, then practice '{concept_name}'."
            if prereqs
            else f"Revisit core definitions and worked examples for '{concept_name}'."
        )
        recs.append({
            "concept_id": m.concept_id,
            "concept": concept_name,
            "topic": topic_name,
            "mastery_score": round(m.mastery_score, 1),
            "mistake_count": m.mistake_count,
            "prerequisites_from_material": prereqs,
            "recommended_action": next_step,
            "practice_prompt": f"Generate a { 'easy' if m.mastery_score < 45 else 'medium' } practice quiz on {concept_name}",
        })

    return recs[:6]