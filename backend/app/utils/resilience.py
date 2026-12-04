import email.utils
import json
import random
import re
import time
from typing import Any, Callable, TypeVar

T = TypeVar("T")


class AIServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502, error_code: str = "AI_ERROR"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


def _parse_retry_after(exc: Exception) -> float | None:
    retry_after = getattr(exc, "retry_after", None)
    if retry_after is not None:
        try:
            return max(0.0, float(retry_after))
        except (ValueError, TypeError):
            pass
    headers = getattr(exc, "headers", None) or {}
    val = headers.get("Retry-After") if isinstance(headers, dict) else None
    if not val:
        return None
    try:
        return max(0.0, float(val))
    except ValueError:
        try:
            dt = email.utils.parsedate_to_datetime(val)
            return max(0.0, dt.timestamp() - time.time())
        except Exception:
            return None


def classify_exception(exc: Exception) -> tuple[AIServiceError, bool, float | None]:
    """Classifies a provider exception into (AIServiceError, is_retryable, retry_after_seconds)."""
    if isinstance(exc, AIServiceError):
        return exc, False, None

    msg = str(exc)
    lower = msg.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)

    is_auth = status in (401, 403) or any(
        k in lower for k in ("401", "403", "unauthorized", "invalid api key", "permission denied")
    )
    if is_auth:
        return (
            AIServiceError(
                "Authentication or permission error with the configured AI provider. Check your API key.",
                status_code=401,
                error_code="PROVIDER_AUTH_ERROR",
            ),
            False,
            None,
        )

    is_rate_limit = status == 429 or any(
        k in lower for k in ("429", "rate limit", "resource_exhausted", "quota exceeded", "too many requests")
    )
    if is_rate_limit:
        return (
            AIServiceError(
                "AI provider rate limit reached. Please wait a moment and try again.",
                status_code=429,
                error_code="RATE_LIMITED",
            ),
            True,
            _parse_retry_after(exc),
        )

    is_timeout = any(k in lower for k in ("timeout", "timed out", "deadline exceeded"))
    if is_timeout:
        return (
            AIServiceError(
                "The AI request timed out. Try a shorter prompt or retry shortly.",
                status_code=504,
                error_code="TIMEOUT",
            ),
            True,
            None,
        )

    is_transient_5xx = status in (500, 502, 503, 504) or any(
        k in lower for k in ("500", "502", "503", "504", "overloaded", "temporarily unavailable", "connection")
    )
    if is_transient_5xx:
        return (
            AIServiceError(
                "AI provider is temporarily unavailable. Please retry in a moment.",
                status_code=503,
                error_code="PROVIDER_UNAVAILABLE",
            ),
            True,
            None,
        )

    return (
        AIServiceError(
            "AI request failed due to an unexpected provider error.",
            status_code=502,
            error_code="PROVIDER_ERROR",
        ),
        False,
        None,
    )


def classify_and_retry(
    fn: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 0.75,
) -> T:
    """Executes AI calls with bounded exponential backoff + jitter on transient errors only."""
    attempt = 0
    while True:
        try:
            return fn()
        except AIServiceError:
            raise
        except Exception as exc:
            err, retryable, retry_after = classify_exception(exc)
            if not retryable or attempt >= max_retries:
                raise err from exc
            if retry_after is not None:
                delay = retry_after + random.uniform(0.05, 0.35)
            else:
                cap = 15.0 if err.error_code == "RATE_LIMITED" else 10.0
                delay = min(cap, base_delay * (2**attempt)) + random.uniform(0.05, 0.25)
            time.sleep(delay)
            attempt += 1


def _sanitize_json_candidate(text: str) -> str:
    # Remove control characters except tab, LF, CR
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    # Escape backslashes that are not valid JSON escape sequences
    cleaned = re.sub(r'\\(?!(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))', r"\\\\", cleaned)
    # Remove trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return cleaned


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Safely parses JSON from LLM output, handling fences, LaTeX backslashes, and minor formatting issues."""
    if not raw_text:
        raise AIServiceError(
            "Model returned an empty response.",
            status_code=502,
            error_code="INVALID_MODEL_RESPONSE",
        )

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    candidate = cleaned[start : end + 1] if (start != -1 and end != -1 and end > start) else cleaned

    for attempt_text in (candidate, _sanitize_json_candidate(candidate)):
        try:
            parsed = json.loads(attempt_text, strict=False)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    raise AIServiceError(
        "Could not extract valid JSON from model output.",
        status_code=502,
        error_code="INVALID_MODEL_RESPONSE",
    )

def extract_text_content(content: Any) -> str:
    """Extracts plain text from string or structured content-block list responses."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif isinstance(item.get("text"), str):
                    parts.append(item["text"])
            else:
                txt = getattr(item, "text", None)
                if isinstance(txt, str):
                    parts.append(txt)
                elif isinstance(item, str):
                    parts.append(item)
        return "\n".join(p for p in parts if p.strip())
    return str(content)