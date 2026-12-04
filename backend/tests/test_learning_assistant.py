import io
import json
import pytest
from app import create_app
from app.extensions import db
from app.models import Document, User


@pytest.fixture()
def client(tmp_path, monkeypatch):
    sqlite_url = f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": sqlite_url,
        "LANGGRAPH_CHECKPOINT_DB": str(tmp_path / "ckpt.sqlite"),
        "CHROMA_PERSIST_DIRECTORY": str(tmp_path / "chroma"),
        "UPLOAD_STORAGE_DIR": str(tmp_path / "uploads"),
        "XAI_API_KEY": "test-xai-key",
        "GEMINI_API_KEY": "test-gemini-key",
    })
    with app.app_context():
        db.create_all()
        yield app.test_client(), app
        db.session.remove()
        db.drop_all()


def _auth_header(client, email="alice@example.com"):
    res = client.post("/api/auth/register", json={
        "name": "Alice",
        "email": email,
        "password": "Password123!",
    })
    assert res.status_code == 201
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_and_protected_routes(client):
    test_client, _ = client
    unauth = test_client.get("/api/profile")
    assert unauth.status_code == 401

    headers = _auth_header(test_client)
    me = test_client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "alice@example.com"


def test_upload_validation_and_user_isolation(client, monkeypatch):
    test_client, app = client
    headers_a = _auth_header(test_client, "a@example.com")
    headers_b = _auth_header(test_client, "b@example.com")

    bad_res = test_client.post(
        "/api/documents/upload",
        data={"file": (io.BytesIO(b"executable"), "malware.exe")},
        headers=headers_a,
        content_type="multipart/form-data",
    )
    assert bad_res.status_code == 400

    monkeypatch.setattr("app.document_processing.pipeline.enqueue_document_processing", lambda doc_id: None)
    ok_res = test_client.post(
        "/api/documents/upload",
        data={"file": (io.BytesIO(b"Gradient descent minimizes loss."), "notes.txt")},
        headers=headers_a,
        content_type="multipart/form-data",
    )
    assert ok_res.status_code == 201
    doc_id = ok_res.get_json()["document"]["id"]

    # User B cannot access or delete User A's document
    assert test_client.get(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404
    assert test_client.delete(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404


def test_end_to_end_upload_rag_chat_and_cleanup(client, monkeypatch):
    test_client, app = client
    headers = _auth_header(test_client, "student@example.com")

    # Mock embeddings to deterministic fixed-length vectors
    class DummyEmb:
        def embed_documents(self, texts, batch_size=32):
            return [[0.1 + i * 0.01, 0.2, 0.3, 0.4] for i, _ in enumerate(texts)]

        def embed_query(self, text):
            return [0.1, 0.2, 0.3, 0.4]

    monkeypatch.setattr("app.ai.rag.get_embedding_provider", lambda: DummyEmb())

    # Run ingestion synchronously in test
    def _sync_ingest(doc_id):
        from app.document_processing.pipeline import process_document_job
        process_document_job(app, doc_id)

    monkeypatch.setattr("app.document_processing.pipeline.enqueue_document_processing", _sync_ingest)

    up = test_client.post(
        "/api/documents/upload",
        data={"file": (io.BytesIO(b"Gradient descent updates parameters opposite to the gradient."), "ml_guide.txt")},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    doc_id = up.get_json()["document"]["id"]
    with app.app_context():
        assert Document.query.get(doc_id).status == "ready"

    # Mock LLM provider so agent calls search_user_documents and returns grounded answer
    class DummyLLM:
        def __init__(self, tool_mode=False):
            self.tool_mode = tool_mode

        def bind_tools(self, tools):
            return DummyLLM(tool_mode=True)

        def invoke(self, messages):
            class Msg:
                def __init__(self, content, tool_calls=None):
                    self.type = "ai"
                    self.content = content
                    self.tool_calls = tool_calls or []

            has_tool_msg = any(getattr(m, "type", None) == "tool" for m in messages)
            if self.tool_mode and not has_tool_msg:
                return Msg(
                    "",
                    tool_calls=[{"name": "search_user_documents", "args": {"query": "gradient descent"}, "id": "tc_1"}],
                )
            return Msg("Gradient descent updates weights opposite to the gradient according to ml_guide.txt.")

    class DummyProvider:
        provider_name = "xai"
        model_name = "grok-4.7"
        supports_tool_calling = True

        def validate_tool_calling(self):
            return None

        def get_chat_model(self, temperature=0.35, streaming=False):
            return DummyLLM()

    monkeypatch.setattr("app.ai.agent.get_llm_provider", lambda: DummyProvider())

    conv = test_client.post("/api/chat/conversations", json={"title": "ML Session"}, headers=headers).get_json()["conversation"]
    msg_res = test_client.post(
        f"/api/chat/conversations/{conv['id']}/messages",
        json={"content": "What does ml_guide.txt say about gradient descent?"},
        headers=headers,
    )
    assert msg_res.status_code == 200
    body = msg_res.get_json()
    assert "gradient" in body["assistant_message"]["content"].lower()
    assert len(body["assistant_message"]["citations"]) >= 1
    assert body["assistant_message"]["citations"][0]["document_name"] == "ml_guide.txt"

    # Delete document and verify cleanup
    del_res = test_client.delete(f"/api/documents/{doc_id}", headers=headers)
    assert del_res.status_code == 200


def test_quiz_generation_submission_and_mastery(client, monkeypatch):
    test_client, _ = client
    headers = _auth_header(test_client, "quizzer@example.com")

    quiz_json = json.dumps({
        "title": "Optimization Basics",
        "questions": [
            {
                "question_type": "mcq",
                "difficulty": "medium",
                "concept": "Gradient Descent",
                "prompt": "Which direction does gradient descent move parameters?",
                "options": ["Opposite to gradient", "Along gradient", "Randomly", "Zero step"],
                "correct_answer": "Opposite to gradient",
                "explanation": "Negative gradient points toward steepest descent."
            }
        ]
    })

    class QuizLLM:
        def invoke(self, messages):
            class R:
                content = quiz_json
            return R()

    class QuizProvider:
        def get_chat_model(self, temperature=0.4, streaming=False):
            return QuizLLM()

    monkeypatch.setattr("app.quiz.engine.get_llm_provider", lambda: QuizProvider())

    gen = test_client.post(
        "/api/quizzes/generate",
        json={"topic": "Gradient Descent", "quiz_type": "mcq", "difficulty": "medium", "num_questions": 1},
        headers=headers,
    )
    assert gen.status_code == 201
    quiz = gen.get_json()["quiz"]
    q_id = quiz["questions"][0]["id"]

    sub = test_client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        json={"answers": {str(q_id): "Opposite to gradient"}, "submission_token": "tok-1"},
        headers=headers,
    )
    assert sub.status_code == 200
    assert sub.get_json()["attempt"]["score_percentage"] == 100.0

    # Duplicate submission with same token returns same attempt without duplicating
    sub_dup = test_client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        json={"answers": {str(q_id): "Opposite to gradient"}, "submission_token": "tok-1"},
        headers=headers,
    )
    assert sub_dup.status_code == 200
    assert sub_dup.get_json()["attempt"]["id"] == sub.get_json()["attempt"]["id"]

    mastery = test_client.get("/api/analytics/mastery", headers=headers)
    assert mastery.status_code == 200
    assert len(mastery.get_json()["concepts"]) == 1


def test_streaming_aimessagechunk_no_duplicate_and_regenerate(client, monkeypatch):
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    test_client, _ = client
    headers = _auth_header(test_client, "streamer@example.com")
    seen_human_counts = []

    class RecordingFakeChatModel(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            human_msgs = [m for m in messages if getattr(m, "type", None) == "human"]
            seen_human_counts.append(len(human_msgs))
            return super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)

    responses = iter([AIMessage(content="Hello student!"), AIMessage(content="Regenerated answer!")])

    class StreamingProvider:
        provider_name = "gemini"
        model_name = "gemini-test"
        supports_tool_calling = True

        def validate_tool_calling(self):
            return None

        def get_chat_model(self, temperature=0.35, streaming=False):
            return RecordingFakeChatModel(messages=responses)

    monkeypatch.setattr("app.ai.agent.get_llm_provider", lambda: StreamingProvider())

    conv = test_client.post("/api/chat/conversations", json={"title": "Stream Test"}, headers=headers).get_json()["conversation"]
    res = test_client.post(
        f"/api/chat/conversations/{conv['id']}/messages?stream=1",
        json={"content": "Explain attention"},
        headers=headers,
    )
    assert res.status_code == 200
    raw = res.get_data(as_text=True)
    assert '"type": "token"' in raw
    assert '"type": "done"' in raw
    assert "Hello student!" in raw
    # User message must appear exactly once in history passed to LLM
    assert seen_human_counts == [1]

    # Regenerate replaces trailing assistant message without duplicating user message
    regen = test_client.post(
        f"/api/chat/conversations/{conv['id']}/messages?stream=1",
        json={"content": "", "regenerate": True},
        headers=headers,
    )
    assert regen.status_code == 200
    regen_raw = regen.get_data(as_text=True)
    assert "Regenerated answer!" in regen_raw
    assert seen_human_counts == [1, 1]

    conv_detail = test_client.get(f"/api/chat/conversations/{conv['id']}", headers=headers).get_json()["conversation"]
    roles = [m["role"] for m in conv_detail["messages"]]
    assert roles == ["user", "assistant"]
    assert conv_detail["messages"][1]["content"] == "Regenerated answer!"


def test_batch_theoretical_quiz_evaluation(client, monkeypatch):
    test_client, _ = client
    headers = _auth_header(test_client, "theory@example.com")

    quiz_json = json.dumps({
        "title": "Neural Nets Theory",
        "questions": [
            {
                "question_type": "theoretical",
                "difficulty": "medium",
                "concept": "Backpropagation",
                "prompt": "What rule does backpropagation use?",
                "expected_key_points": ["Chain rule", "Gradient computation"],
                "rubric": "Mention chain rule.",
                "explanation": "Uses chain rule."
            },
            {
                "question_type": "theoretical",
                "difficulty": "medium",
                "concept": "Activation Functions",
                "prompt": "Why do we need non-linear activations?",
                "expected_key_points": ["Non-linearity", "Expressiveness"],
                "rubric": "Mention non-linearity.",
                "explanation": "Allows learning non-linear boundaries."
            },
        ],
    })

    call_count = {"gen": 0, "grade": 0}

    class TheoryLLM:
        def invoke(self, messages):
            text = str(messages[0].content)
            class R:
                pass
            r = R()
            if "Generate 2 quiz questions" in text:
                call_count["gen"] += 1
                r.content = quiz_json
            else:
                call_count["grade"] += 1
                # Extract question IDs from prompt lines "- question_id: X"
                import re
                q_ids = re.findall(r"question_id:\s*(\d+)", text)
                r.content = json.dumps({
                    "grades": {
                        qid: {
                            "score_ratio": 0.9,
                            "is_correct": True,
                            "feedback": "Well explained.",
                            "missing_key_points": [],
                        }
                        for qid in q_ids
                    }
                })
            return r

    class TheoryProvider:
        def get_chat_model(self, temperature=0.4, streaming=False):
            return TheoryLLM()

    monkeypatch.setattr("app.quiz.engine.get_llm_provider", lambda: TheoryProvider())

    gen = test_client.post(
        "/api/quizzes/generate",
        json={"topic": "Neural Nets", "quiz_type": "theoretical", "difficulty": "medium", "num_questions": 2},
        headers=headers,
    )
    assert gen.status_code == 201
    quiz = gen.get_json()["quiz"]
    answers = {str(q["id"]): "Detailed accurate explanation." for q in quiz["questions"]}

    sub = test_client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        json={"answers": answers, "submission_token": "batch-tok-1"},
        headers=headers,
    )
    assert sub.status_code == 200
    assert sub.get_json()["attempt"]["score_percentage"] == 90.0
    # Batch grading should evaluate both theoretical questions in a single LLM call
    assert call_count["grade"] == 1