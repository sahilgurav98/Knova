from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash
from ..extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    profile = db.relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    documents = db.relationship("Document", back_populates="user", cascade="all, delete-orphan")
    conversations = db.relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    quizzes = db.relationship("Quiz", back_populates="user", cascade="all, delete-orphan")
    attempts = db.relationship("QuizAttempt", back_populates="user", cascade="all, delete-orphan")
    masteries = db.relationship("Mastery", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class UserProfile(db.Model):
    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    education_level = db.Column(db.String(120), default="")
    subjects = db.Column(db.Text, default="")
    learning_goals = db.Column(db.Text, default="")
    explanation_style = db.Column(db.String(120), default="Clear, step-by-step with intuition and examples")
    extra_notes = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="profile")

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "education_level": self.education_level or "",
            "subjects": self.subjects or "",
            "learning_goals": self.learning_goals or "",
            "explanation_style": self.explanation_style or "",
            "extra_notes": self.extra_notes or "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Document(db.Model):
    __tablename__ = "documents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    file_type = db.Column(db.String(32), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(32), default="uploaded", nullable=False, index=True)  # uploaded, processing, ready, failed
    error_message = db.Column(db.Text, nullable=True)
    chunk_count = db.Column(db.Integer, default=0, nullable=False)
    embedding_provider = db.Column(db.String(64), nullable=True)
    embedding_model = db.Column(db.String(128), nullable=True)
    extracted_summary = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="documents")
    quizzes = db.relationship("Quiz", back_populates="document", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "filename": self.filename,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "status": self.status,
            "error_message": self.error_message,
            "chunk_count": self.chunk_count,
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    thread_id = db.Column(db.String(128), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), default="New Study Session", nullable=False)
    summary_memory = db.Column(db.Text, default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="conversations")
    messages = db.relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at.asc(), Message.id.asc()"
    )

    def to_dict(self, include_messages=False):
        data = {
            "id": self.id,
            "thread_id": self.thread_id,
            "title": self.title,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_messages:
            data["messages"] = [m.to_dict() for m in self.messages]
        return data


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = db.Column(db.String(32), nullable=False)  # user | assistant
    content = db.Column(db.Text, nullable=False)
    citations_json = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(32), default="completed", nullable=False)  # completed | partial | failed
    error_detail = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    conversation = db.relationship("Conversation", back_populates="messages")

    def to_dict(self):
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "citations": self.citations_json or [],
            "status": self.status,
            "error_detail": self.error_detail,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Concept(db.Model):
    __tablename__ = "concepts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), unique=True, nullable=False, index=True)
    topic = db.Column(db.String(180), nullable=True, index=True)
    prerequisite_names_json = db.Column(db.JSON, default=list)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    questions = db.relationship("Question", back_populates="concept")
    masteries = db.relationship("Mastery", back_populates="concept", cascade="all, delete-orphan")


class Mastery(db.Model):
    __tablename__ = "masteries"
    __table_args__ = (db.UniqueConstraint("user_id", "concept_id", name="uq_user_concept_mastery"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_id = db.Column(db.Integer, db.ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False, index=True)
    mastery_score = db.Column(db.Float, default=50.0, nullable=False)  # 0 to 100
    attempts_count = db.Column(db.Integer, default=0, nullable=False)
    correct_count = db.Column(db.Integer, default=0, nullable=False)
    mistake_count = db.Column(db.Integer, default=0, nullable=False)
    last_assessed_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="masteries")
    concept = db.relationship("Concept", back_populates="masteries")

    def to_dict(self):
        return {
            "concept_id": self.concept_id,
            "concept_name": self.concept.name if self.concept else "",
            "topic": self.concept.topic if self.concept else "",
            "prerequisites": (self.concept.prerequisite_names_json if self.concept else []) or [],
            "mastery_score": round(self.mastery_score, 1),
            "attempts_count": self.attempts_count,
            "mistake_count": self.mistake_count,
            "last_assessed_at": self.last_assessed_at.isoformat() if self.last_assessed_at else None,
        }


class Quiz(db.Model):
    __tablename__ = "quizzes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(255), nullable=False)
    topic = db.Column(db.String(180), nullable=True)
    quiz_type = db.Column(db.String(32), default="mixed", nullable=False)  # mcq | theoretical | mixed
    difficulty = db.Column(db.String(32), default="medium", nullable=False)  # easy | medium | hard
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="quizzes")
    document = db.relationship("Document", back_populates="quizzes")
    questions = db.relationship("Question", back_populates="quiz", cascade="all, delete-orphan", order_by="Question.id.asc()")
    attempts = db.relationship("QuizAttempt", back_populates="quiz", cascade="all, delete-orphan", order_by="QuizAttempt.submitted_at.desc()")

    def to_dict(self, include_questions=False, include_answers=False):
        latest = self.attempts[0] if self.attempts else None
        payload = {
            "id": self.id,
            "document_id": self.document_id,
            "document_name": self.document.filename if self.document else None,
            "title": self.title,
            "topic": self.topic,
            "quiz_type": self.quiz_type,
            "difficulty": self.difficulty,
            "question_count": len(self.questions),
            "attempt_count": len(self.attempts),
            "latest_score": round(latest.score_percentage, 1) if latest else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_questions:
            payload["questions"] = [q.to_dict(include_answer=include_answers) for q in self.questions]
        return payload


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_id = db.Column(db.Integer, db.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True, index=True)
    question_type = db.Column(db.String(32), nullable=False)  # mcq | theoretical
    difficulty = db.Column(db.String(32), default="medium", nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.JSON, nullable=True)  # list of 4 strings for MCQ
    correct_answer = db.Column(db.Text, nullable=True)  # exact option string or letter for MCQ
    expected_key_points_json = db.Column(db.JSON, nullable=True)  # list of strings for theoretical
    rubric_text = db.Column(db.Text, nullable=True)
    explanation = db.Column(db.Text, nullable=True)

    quiz = db.relationship("Quiz", back_populates="questions")
    concept = db.relationship("Concept", back_populates="questions")
    responses = db.relationship("QuizResponse", back_populates="question", cascade="all, delete-orphan")

    def to_dict(self, include_answer=False):
        data = {
            "id": self.id,
            "question_type": self.question_type,
            "difficulty": self.difficulty,
            "prompt": self.prompt,
            "options": self.options_json or [],
            "concept_name": self.concept.name if self.concept else "General",
        }
        if include_answer:
            data.update({
                "correct_answer": self.correct_answer,
                "expected_key_points": self.expected_key_points_json or [],
                "rubric": self.rubric_text,
                "explanation": self.explanation,
            })
        return data


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    submission_token = db.Column(db.String(128), unique=True, nullable=True, index=True)
    score_percentage = db.Column(db.Float, nullable=False)
    earned_points = db.Column(db.Float, nullable=False)
    max_points = db.Column(db.Float, nullable=False)
    ai_grading_disclaimer = db.Column(
        db.String(255),
        default="Theoretical scores are AI-generated estimates and not an official academic grade.",
        nullable=False,
    )
    feedback_summary_json = db.Column(db.JSON, nullable=True)
    submitted_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    quiz = db.relationship("Quiz", back_populates="attempts")
    user = db.relationship("User", back_populates="attempts")
    responses = db.relationship("QuizResponse", back_populates="attempt", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz.title if self.quiz else "",
            "topic": self.quiz.topic if self.quiz else "",
            "score_percentage": round(self.score_percentage, 1),
            "earned_points": round(self.earned_points, 2),
            "max_points": round(self.max_points, 2),
            "ai_grading_disclaimer": self.ai_grading_disclaimer,
            "feedback_summary": self.feedback_summary_json or {},
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "responses": [r.to_dict() for r in self.responses],
        }


class QuizResponse(db.Model):
    __tablename__ = "quiz_responses"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_answer = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    score_ratio = db.Column(db.Float, default=0.0, nullable=False)  # 0.0 to 1.0
    feedback = db.Column(db.Text, nullable=True)
    missing_key_points_json = db.Column(db.JSON, nullable=True)

    attempt = db.relationship("QuizAttempt", back_populates="responses")
    question = db.relationship("Question", back_populates="responses")

    def to_dict(self):
        return {
            "id": self.id,
            "question_id": self.question_id,
            "prompt": self.question.prompt if self.question else "",
            "question_type": self.question.question_type if self.question else "",
            "concept_name": self.question.concept.name if (self.question and self.question.concept) else "General",
            "user_answer": self.user_answer,
            "correct_answer": self.question.correct_answer if self.question else None,
            "explanation": self.question.explanation if self.question else None,
            "is_correct": self.is_correct,
            "score_ratio": round(self.score_ratio, 2),
            "feedback": self.feedback,
            "missing_key_points": self.missing_key_points_json or [],
        }