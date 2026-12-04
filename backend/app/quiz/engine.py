from flask import current_app
from langchain_core.messages import HumanMessage
from ..ai.providers.llm_provider import get_llm_provider
from ..ai.rag import get_vector_store_manager
from ..analytics.mastery_engine import update_mastery_from_attempt
from ..extensions import db
from ..models import Concept, Document, Question, Quiz, QuizAttempt, QuizResponse, utcnow
from ..utils.resilience import (
    AIServiceError,
    classify_and_retry,
    extract_json_object,
    extract_text_content,
)


def _get_or_create_concept(name: str, topic: str | None = None) -> Concept:
    clean_name = (name or "Core Concept").strip()[:180]
    existing = Concept.query.filter(db.func.lower(Concept.name) == clean_name.lower()).first()
    if existing:
        if topic and not existing.topic:
            existing.topic = topic[:180]
        return existing
    concept = Concept(name=clean_name, topic=(topic or clean_name)[:180], prerequisite_names_json=[])
    db.session.add(concept)
    db.session.flush()
    return concept


def _bind_json_response(model):
    try:
        return model.bind(response_mime_type="application/json")
    except Exception:
        return model


def generate_quiz_for_user(
    user_id: int,
    topic: str,
    quiz_type: str = "mcq",
    difficulty: str = "medium",
    num_questions: int = 5,
    document_id: int | None = None,
) -> Quiz:
    q_type = quiz_type.lower().strip()
    if q_type not in ("mcq", "theoretical", "mixed"):
        raise AIServiceError(
            "quiz_type must be 'mcq', 'theoretical', or 'mixed'.",
            status_code=400,
            error_code="VALIDATION_ERROR",
        )

    diff = difficulty.lower().strip()
    if diff not in ("easy", "medium", "hard"):
        raise AIServiceError(
            "difficulty must be 'easy', 'medium', or 'hard'.",
            status_code=400,
            error_code="VALIDATION_ERROR",
        )

    count = max(1, min(15, int(num_questions)))
    source_context = ""
    doc_obj = None

    if document_id is not None:
        doc_obj = Document.query.filter_by(id=document_id, user_id=user_id).first()
        if not doc_obj:
            raise AIServiceError("Document not found.", status_code=404, error_code="NOT_FOUND")
        if doc_obj.status != "ready":
            raise AIServiceError(
                f"Document '{doc_obj.filename}' is currently '{doc_obj.status}'. Wait until it is 'ready'.",
                status_code=409,
                error_code="DOCUMENT_NOT_READY",
            )
        rag_mgr = get_vector_store_manager()
        chunks = rag_mgr.search_user_documents(
            user_id=user_id,
            query=topic or doc_obj.filename,
            top_k=6,
            document_id=doc_obj.id,
        )
        source_context = "\n\n".join(
            f"[Page {c['page_number'] or 'N/A'} | {c['section'] or 'Section'}] {c['content']}" for c in chunks
        )

    llm_provider = get_llm_provider()
    model = _bind_json_response(llm_provider.get_chat_model(temperature=0.4, streaming=False))

    prompt = f"""Generate {count} quiz questions on topic "{topic or (doc_obj.filename if doc_obj else 'General Study')}"
at difficulty "{diff}" with format "{q_type}" ('mcq', 'theoretical', or 'mixed').

Formatting rules:
- Output ONLY a single valid JSON object with no markdown fences or extra text.
- Avoid raw unescaped backslashes or literal line breaks inside JSON string values; write math clearly using plain text (e.g., dL/dw, learning rate eta, sum).

Return ONLY valid JSON matching this schema:
{{
  "title": "Quiz title",
  "questions": [
    {{
      "question_type": "mcq" or "theoretical",
      "difficulty": "{diff}",
      "concept": "Specific concept name",
      "prompt": "Question text",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_answer": "Exact text of one of the 4 options (for mcq, or null for theoretical)",
      "expected_key_points": ["Key point 1", "Key point 2"],
      "rubric": "Grading rubric for theoretical answers",
      "explanation": "Clear explanation of the answer"
    }}
  ]
}}

Reference material (if provided):
{source_context[:6000] if source_context else "No specific document excerpts provided; use standard academic knowledge."}
"""

    raw = classify_and_retry(
        lambda: model.invoke([HumanMessage(content=prompt)]),
        max_retries=current_app.config.get("MAX_RETRIES", 3),
        base_delay=current_app.config.get("BASE_RETRY_DELAY", 0.75),
    )
    raw_text = extract_text_content(getattr(raw, "content", ""))
    data = extract_json_object(raw_text)

    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or len(raw_questions) == 0:
        raise AIServiceError(
            "Generated quiz contained no questions.",
            status_code=502,
            error_code="INVALID_QUIZ_SCHEMA",
        )

    quiz = Quiz(
        user_id=user_id,
        document_id=doc_obj.id if doc_obj else None,
        title=(data.get("title") or f"{topic or 'Study'} Quiz")[:255],
        topic=(topic or (doc_obj.filename if doc_obj else "General"))[:180],
        quiz_type=q_type,
        difficulty=diff,
    )
    db.session.add(quiz)
    db.session.flush()

    created_any = False
    for item in raw_questions[:count]:
        if not isinstance(item, dict):
            continue
        item_type = (item.get("question_type") or ("mcq" if q_type == "mcq" else "theoretical")).lower()
        if q_type == "mcq":
            item_type = "mcq"
        elif q_type == "theoretical":
            item_type = "theoretical"
        elif item_type not in ("mcq", "theoretical"):
            item_type = "mcq"

        prompt_txt = (item.get("prompt") or "").strip()
        if not prompt_txt:
            continue

        concept = _get_or_create_concept(item.get("concept") or topic or "Core Concept", topic=quiz.topic)
        options = None
        correct_ans = None
        key_points = None
        rubric = None

        if item_type == "mcq":
            opts = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
            if len(opts) < 4:
                continue
            options = opts[:4]
            cand_ans = str(item.get("correct_answer") or "").strip()
            matched_opt = None
            if cand_ans in options:
                matched_opt = cand_ans
            else:
                lower_map = {o.lower(): o for o in options}
                if cand_ans.lower() in lower_map:
                    matched_opt = lower_map[cand_ans.lower()]
                else:
                    norm_letter = cand_ans.rstrip(".)]:").strip().upper()
                    if norm_letter in ("A", "B", "C", "D"):
                        matched_opt = options["ABCD".index(norm_letter)]
            correct_ans = matched_opt or options[0]
        else:
            kp = [str(k).strip() for k in (item.get("expected_key_points") or []) if str(k).strip()]
            key_points = kp or ["Accurate core definition and supporting reasoning."]
            rubric = str(
                item.get("rubric") or "Award full credit for accurate core concepts, clarity, and completeness."
            ).strip()

        q_row = Question(
            quiz_id=quiz.id,
            concept_id=concept.id,
            question_type=item_type,
            difficulty=(item.get("difficulty") or diff).lower(),
            prompt=prompt_txt,
            options_json=options,
            correct_answer=correct_ans,
            expected_key_points_json=key_points,
            rubric_text=rubric,
            explanation=str(item.get("explanation") or "").strip(),
        )
        db.session.add(q_row)
        created_any = True

    if not created_any:
        db.session.rollback()
        raise AIServiceError(
            "Could not validate any generated quiz questions.",
            status_code=502,
            error_code="INVALID_QUIZ_SCHEMA",
        )

    db.session.commit()
    return quiz


def evaluate_quiz_attempt(
    user_id: int,
    quiz_id: int,
    answers: dict,
    submission_token: str | None = None,
) -> QuizAttempt:
    if submission_token:
        existing = QuizAttempt.query.filter_by(user_id=user_id, submission_token=submission_token).first()
        if existing:
            return existing

    quiz = Quiz.query.filter_by(id=quiz_id, user_id=user_id).first()
    if not quiz:
        raise AIServiceError("Quiz not found.", status_code=404, error_code="NOT_FOUND")
    if not quiz.questions:
        raise AIServiceError("Quiz has no questions to evaluate.", status_code=400, error_code="EMPTY_QUIZ")

    if not isinstance(answers, dict):
        answers = {}

    llm_provider = None
    model = None

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user_id,
        submission_token=submission_token,
        score_percentage=0.0,
        earned_points=0.0,
        max_points=float(len(quiz.questions)),
        submitted_at=utcnow(),
    )
    db.session.add(attempt)
    db.session.flush()

    earned = 0.0
    concept_stats: dict[str, dict] = {}
    missing_points_all: list[str] = []

    theoretical_questions = [q for q in quiz.questions if q.question_type != "mcq"]
    batch_grades: dict[str, dict] = {}
    if len(theoretical_questions) > 1:
        llm_provider = get_llm_provider()
        model = _bind_json_response(llm_provider.get_chat_model(temperature=0.1, streaming=False))
        items_block = []
        for q in theoretical_questions:
            raw_ans = str(answers.get(str(q.id), answers.get(q.id, "")) or "").strip()
            items_block.append(
                f"- question_id: {q.id}\n"
                f"  Question: {q.prompt}\n"
                f"  Expected Key Points: {q.expected_key_points_json or []}\n"
                f"  Rubric: {q.rubric_text or 'Evaluate accuracy and completeness.'}\n"
                f"  Student Answer: {raw_ans or '(No answer provided)'}"
            )
        batch_prompt = (
            "Grade each student's theoretical answer objectively using its rubric and expected key points.\n"
            "Return ONLY valid JSON matching:\n"
            '{"grades": {"<question_id>": {"score_ratio": 0.0_to_1.0_float, "is_correct": true_or_false_for_score_ge_0_6, "feedback": "Concise explanation", "missing_key_points": ["Missing point"]}}}\n\n'
            + "\n\n".join(items_block)
        )
        try:
            raw_batch = classify_and_retry(
                lambda p=batch_prompt: model.invoke([HumanMessage(content=p)]),
                max_retries=current_app.config.get("MAX_RETRIES", 3),
                base_delay=current_app.config.get("BASE_RETRY_DELAY", 0.75),
            )
            parsed_batch = extract_json_object(extract_text_content(getattr(raw_batch, "content", "")))
            if isinstance(parsed_batch.get("grades"), dict):
                batch_grades = {str(k): v for k, v in parsed_batch["grades"].items() if isinstance(v, dict)}
        except Exception:
            batch_grades = {}

    for q in quiz.questions:
        raw_ans = str(answers.get(str(q.id), answers.get(q.id, "")) or "").strip()
        concept_name = q.concept.name if q.concept else (quiz.topic or "General")

        if q.question_type == "mcq":
            is_correct = raw_ans.lower() == (q.correct_answer or "").strip().lower()
            ratio = 1.0 if is_correct else 0.0
            feedback = (
                "Correct choice."
                if is_correct
                else f"Expected '{q.correct_answer}'. {q.explanation or ''}".strip()
            )
            missing_pts = [] if is_correct else [q.correct_answer or "Correct option"]
        else:
            parsed_eval = batch_grades.get(str(q.id))
            if not parsed_eval:
                if llm_provider is None:
                    llm_provider = get_llm_provider()
                    model = _bind_json_response(llm_provider.get_chat_model(temperature=0.1, streaming=False))

                eval_prompt = f"""Grade this student's theoretical answer objectively using the rubric and expected key points.
Return ONLY valid JSON:
{{
  "score_ratio": 0.0_to_1.0_float,
  "is_correct": true_or_false_for_score_ge_0_6,
  "feedback": "Concise explanation of score",
  "missing_key_points": ["Missing point 1"]
}}

Question: {q.prompt}
Expected Key Points: {q.expected_key_points_json or []}
Rubric: {q.rubric_text or "Evaluate accuracy and completeness."}
Student Answer: {raw_ans or "(No answer provided)"}
"""
                raw_eval = classify_and_retry(
                    lambda p=eval_prompt: model.invoke([HumanMessage(content=p)]),
                    max_retries=current_app.config.get("MAX_RETRIES", 3),
                    base_delay=current_app.config.get("BASE_RETRY_DELAY", 0.75),
                )
                parsed_eval = extract_json_object(extract_text_content(getattr(raw_eval, "content", "")))

            ratio = max(0.0, min(1.0, float(parsed_eval.get("score_ratio", 0.0))))
            is_correct = bool(parsed_eval.get("is_correct", ratio >= 0.6))
            feedback = str(parsed_eval.get("feedback") or "").strip()
            missing_pts = [str(m).strip() for m in (parsed_eval.get("missing_key_points") or []) if str(m).strip()]

        earned += ratio
        resp_row = QuizResponse(
            attempt_id=attempt.id,
            question_id=q.id,
            user_answer=raw_ans,
            is_correct=is_correct,
            score_ratio=ratio,
            feedback=feedback,
            missing_key_points_json=missing_pts,
        )
        db.session.add(resp_row)

        if q.concept_id:
            update_mastery_from_attempt(
                user_id=user_id,
                concept_id=q.concept_id,
                score_ratio=ratio,
                difficulty=q.difficulty,
            )

        c_bucket = concept_stats.setdefault(concept_name, {"correct": 0, "total": 0})
        c_bucket["total"] += 1
        if is_correct:
            c_bucket["correct"] += 1
        missing_points_all.extend(missing_pts)

    max_pts = float(len(quiz.questions))
    attempt.earned_points = earned
    attempt.max_points = max_pts
    attempt.score_percentage = (earned / max_pts) * 100.0 if max_pts > 0 else 0.0
    attempt.feedback_summary_json = {
        "concept_breakdown": {
            k: round((v["correct"] / v["total"]) * 100.0, 1) if v["total"] else 0.0
            for k, v in concept_stats.items()
        },
        "missing_key_points": missing_points_all[:8],
    }

    db.session.commit()
    return attempt