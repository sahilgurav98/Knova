import os
from datetime import timedelta


def _env_int(name: str, default: int) -> int:
    val = os.getenv(name)
    if val is None or val.strip() == "":
        return default
    return int(val)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "mysql+pymysql://root:password@localhost:3306/adaptive_learning"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }

    LANGGRAPH_CHECKPOINT_DB = os.getenv(
        "LANGGRAPH_CHECKPOINT_DB", "./storage/langgraph_checkpoints.sqlite"
    )

    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "xai").strip().lower()
    LLM_MODEL = os.getenv("LLM_MODEL", "grok-4.7").strip()
    XAI_API_KEY = os.getenv("XAI_API_KEY", "").strip()
    XAI_BASE_URL = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1").strip()

    VISION_PROVIDER = os.getenv("VISION_PROVIDER", "gemini").strip().lower()
    VISION_MODEL = os.getenv("VISION_MODEL", "gemini-3.8-flash").strip()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

    EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "gemini").strip().lower()
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001").strip()
    CHROMA_PERSIST_DIRECTORY = os.getenv("CHROMA_PERSIST_DIRECTORY", "./chroma_data").strip()
    CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "learning_documents").strip()

    TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()

    MAX_UPLOAD_SIZE_MB = _env_int("MAX_UPLOAD_SIZE_MB", 25)
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    UPLOAD_STORAGE_DIR = os.getenv("UPLOAD_STORAGE_DIR", "./storage/uploads").strip()
    FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip()
    RATE_LIMIT_PER_MINUTE = _env_int("RATE_LIMIT_PER_MINUTE", 30)

    CONTEXT_WINDOW_MESSAGES = _env_int("CONTEXT_WINDOW_MESSAGES", 12)
    MAX_RETRIES = _env_int("MAX_RETRIES", 3)
    BASE_RETRY_DELAY = float(os.getenv("BASE_RETRY_DELAY", "0.75"))
    REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "45.0"))