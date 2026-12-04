import os
from flask import Flask, jsonify
from sqlalchemy.exc import SQLAlchemyError
from .config import Config
from .extensions import cors, db, jwt, migrate
from . import models  # noqa: F401
from .routes import register_blueprints
from .utils.resilience import AIServiceError


def create_app(config_override: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_override:
        app.config.update(config_override)

    os.makedirs(app.config["UPLOAD_STORAGE_DIR"], exist_ok=True)
    os.makedirs(app.config["CHROMA_PERSIST_DIRECTORY"], exist_ok=True)
    checkpoint_dir = os.path.dirname(os.path.abspath(app.config["LANGGRAPH_CHECKPOINT_DB"]))
    if checkpoint_dir:
        os.makedirs(checkpoint_dir, exist_ok=True)

    raw_origins = [o.strip() for o in str(app.config.get("FRONTEND_ORIGIN", "http://localhost:5173")).split(",") if o.strip()]
    allowed_origins = set(raw_origins)
    for origin in list(raw_origins):
        if "localhost" in origin:
            allowed_origins.add(origin.replace("localhost", "127.0.0.1"))
        if "127.0.0.1" in origin:
            allowed_origins.add(origin.replace("127.0.0.1", "localhost"))

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": list(allowed_origins)}}, supports_credentials=True)

    register_blueprints(app)

    @app.errorhandler(AIServiceError)
    def handle_ai_error(err: AIServiceError):
        return jsonify({"error": err.error_code, "message": err.message}), err.status_code

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(err: SQLAlchemyError):
        db.session.rollback()
        return jsonify({"error": "DATABASE_ERROR", "message": "A database error occurred."}), 500

    @app.errorhandler(413)
    def handle_large_file(err):
        max_mb = app.config.get("MAX_UPLOAD_SIZE_MB", 25)
        return jsonify({"error": "FILE_TOO_LARGE", "message": f"File exceeds the {max_mb} MB limit."}), 413

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    return app