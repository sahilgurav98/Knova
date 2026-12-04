# backend/app/ai/tools.py
from flask import current_app
from langchain_core.tools import tool
from tavily import TavilyClient
from ..analytics.mastery_engine import get_analytics_overview, get_concept_mastery, get_recommendations
from ..models import Quiz
from ..quiz.engine import evaluate_quiz_attempt, generate_quiz_for_user
from .rag import get_vector_store_manager


def build_agent_tools(user_id: int, on_citations_collected=None, on_quiz_created=None):
    @tool
    def search_user_documents(query: str, document_id: int | None = None) -> str:
        """Search the authenticated student's processed uploaded documents for relevant passages."""
        mgr = get_vector_store_manager()
        chunks = mgr.search_user_documents(user_id=user_id, query=query, top_k=5, document_id=document_id)
        if not chunks:
            return (
                "No relevant passages were found in the student's processed ('ready') documents for this query. "
                "Do not invent document citations."
            )
        if on_citations_collected:
            on_citations_collected([
                {
                    "type": "document",
                    "document_id": c["document_id"],
                    "document_name": c["document_name"],
                    "page_number": c["page_number"],
                    "section": c["section"],
                }
                for c in chunks
            ])
        formatted = []
        for i, c in enumerate(chunks, start=1):
            page_str = f"Page {c['page_number']}" if c.get("page_number") else "Page N/A"
            sec_str = f"Section: {c['section']}" if c.get("section") else ""
            formatted.append(
                f"[{i}] Document: {c['document_name']} | {page_str} | {sec_str}\nContent:\n{c['content']}"
            )
        return "\n\n---\n\n".join(formatted)

    @tool
    def generate_quiz(
        topic: str,
        quiz_type: str = "mcq",
        difficulty: str = "medium",
        num_questions: int = 5,
        document_id: int | None = None,
    ) -> str:
        """Generate a practice quiz (mcq, theoretical, or mixed) from a topic or uploaded document."""
        quiz = generate_quiz_for_user(
            user_id=user_id,
            topic=topic,
            quiz_type=quiz_type,
            difficulty=difficulty,
            num_questions=num_questions,
            document_id=document_id,
        )
        if on_quiz_created:
            on_quiz_created(quiz.to_dict(include_questions=False))
        return f"Created quiz #{quiz.id}: '{quiz.title}' with {len(quiz.questions)} questions ({quiz.quiz_type}, {quiz.difficulty})."

    @tool
    def evaluate_quiz(quiz_id: int, answers_json: dict) -> str:
        """Evaluate submitted answers for one of the student's quizzes and update mastery."""
        attempt = evaluate_quiz_attempt(user_id=user_id, quiz_id=quiz_id, answers=answers_json)
        return (
            f"Evaluated quiz #{quiz_id}: Score {attempt.score_percentage:.1f}% "
            f"({attempt.earned_points:.1f}/{attempt.max_points:.1f})."
        )

    @tool
    def analyze_knowledge_gaps() -> str:
        """Analyze the student's concept mastery, weak concepts, repeated mistakes, and prerequisites."""
        mastery_data = get_concept_mastery(user_id=user_id)
        overview = get_analytics_overview(user_id=user_id)
        weak = [m for m in mastery_data if m["mastery_score"] < 60.0 or m["mistake_count"] >= 2]
        return (
            f"Overview: {overview}\n"
            f"Concept mastery records: {mastery_data}\n"
            f"Weak/mistake-prone concepts: {weak}"
        )

    @tool
    def generate_learning_recommendations() -> str:
        """Generate personalized revision topics, explanations, practice prompts, and reassessment suggestions."""
        recs = get_recommendations(user_id=user_id)
        return str(recs)

    tools_list = [
        search_user_documents,
        generate_quiz,
        evaluate_quiz,
        analyze_knowledge_gaps,
        generate_learning_recommendations,
    ]

    tavily_key = current_app.config.get("TAVILY_API_KEY", "")
    if tavily_key:
        @tool
        def web_search(query: str) -> str:
            """Search the web for external educational resources or recent information."""
            client = TavilyClient(api_key=tavily_key)
            res = client.search(query=query, max_results=4)
            results = res.get("results") or []
            if not results:
                return "No external web results returned."
            if on_citations_collected:
                on_citations_collected([
                    {
                        "type": "web",
                        "title": r.get("title") or "Web Result",
                        "site": r.get("url", "").split("/")[2] if "://" in (r.get("url") or "") else "Web",
                        "url": r.get("url") or "",
                    }
                    for r in results
                    if r.get("url")
                ])
            lines = []
            for r in results:
                lines.append(
                    f"- Title: {r.get('title')} | URL: {r.get('url')}\n  Snippet: {(r.get('content') or '')[:350]}"
                )
            return "\n".join(lines)

        tools_list.append(web_search)

    return tools_list