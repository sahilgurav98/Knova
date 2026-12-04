# backend/app/routes/__init__.py
from .auth import auth_bp
from .profile import profile_bp
from .documents import docs_bp
from .chat import chat_bp
from .quizzes import quiz_bp
from .analytics import analytics_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(profile_bp, url_prefix="/api/profile")
    app.register_blueprint(docs_bp, url_prefix="/api/documents")
    app.register_blueprint(chat_bp, url_prefix="/api/chat")
    app.register_blueprint(quiz_bp, url_prefix="/api/quizzes")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")