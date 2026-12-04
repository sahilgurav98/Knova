from abc import ABC, abstractmethod
from flask import current_app
from google import genai
from google.genai import types
from ...utils.resilience import AIServiceError, classify_and_retry


class BaseEmbeddingProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def embed_documents(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    provider_name = "gemini"

    def __init__(self, model_name: str, api_key: str, max_retries: int = 3, base_delay: float = 0.75):
        self.model_name = model_name
        self.api_key = api_key
        self.max_retries = max_retries
        self.base_delay = base_delay

    def _client(self) -> genai.Client:
        if not self.api_key:
            raise AIServiceError(
                "GEMINI_API_KEY is required for Gemini embeddings.",
                status_code=400,
                error_code="MISSING_API_KEY",
            )
        return genai.Client(api_key=self.api_key)

    def embed_documents(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        if not texts:
            return []
        client = self._client()
        vectors: list[list[float]] = []

        for i in range(0, len(texts), max(1, batch_size)):
            batch = texts[i : i + batch_size]

            def _call(b=batch):
                return client.models.embed_content(
                    model=self.model_name,
                    contents=b,
                    config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
                )

            resp = classify_and_retry(_call, max_retries=self.max_retries, base_delay=self.base_delay)
            embeddings = getattr(resp, "embeddings", None) or []
            if len(embeddings) != len(batch):
                raise AIServiceError(
                    "Embedding provider returned an unexpected number of vectors.",
                    status_code=502,
                    error_code="EMBEDDING_COUNT_MISMATCH",
                )
            for emb in embeddings:
                vals = getattr(emb, "values", None)
                if not vals:
                    raise AIServiceError("Empty embedding vector returned.", status_code=502, error_code="EMBEDDING_EMPTY")
                vectors.append(list(vals))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        client = self._client()

        def _call():
            return client.models.embed_content(
                model=self.model_name,
                contents=text,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
            )

        resp = classify_and_retry(_call, max_retries=self.max_retries, base_delay=self.base_delay)
        embeddings = getattr(resp, "embeddings", None) or []
        if not embeddings or not getattr(embeddings[0], "values", None):
            raise AIServiceError("Failed to generate query embedding.", status_code=502, error_code="EMBEDDING_EMPTY")
        return list(embeddings[0].values)


def get_embedding_provider() -> BaseEmbeddingProvider:
    provider = current_app.config.get("EMBEDDING_PROVIDER", "gemini").lower()
    model = current_app.config.get("EMBEDDING_MODEL", "gemini-embedding-001")
    max_retries = current_app.config.get("MAX_RETRIES", 3)
    base_delay = current_app.config.get("BASE_RETRY_DELAY", 0.75)

    if provider == "gemini":
        return GeminiEmbeddingProvider(
            model_name=model,
            api_key=current_app.config.get("GEMINI_API_KEY", ""),
            max_retries=max_retries,
            base_delay=base_delay,
        )
    raise AIServiceError(
        f"Unsupported EMBEDDING_PROVIDER '{provider}'. Add a BaseEmbeddingProvider adapter to support additional providers.",
        status_code=400,
        error_code="UNSUPPORTED_EMBEDDING_PROVIDER",
    )