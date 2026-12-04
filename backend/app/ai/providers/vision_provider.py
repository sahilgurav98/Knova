from abc import ABC, abstractmethod
from io import BytesIO
from flask import current_app
from google import genai
from google.genai import types
from PIL import Image
from ...utils.resilience import AIServiceError, classify_and_retry

VISION_EXTRACTION_PROMPT = """You are a multimodal academic document parser.
Extract structured content accurately from this image/page:
- Preserve headings, section titles, lists, tables (as clean Markdown tables), and mathematical equations (in LaTeX where helpful).
- Transcribe handwritten notes and textbook text carefully.
- If a diagram contains readable labels/flows, summarize its structure clearly.
- If any part or diagram is blurry or illegible, state that it is unclear rather than guessing or inventing content.
Do not add commentary outside the extracted content."""


class BaseVisionProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def extract_from_image(self, image: Image.Image, page_label: str = "") -> str:
        raise NotImplementedError


class GeminiVisionProvider(BaseVisionProvider):
    provider_name = "gemini"

    def __init__(self, model_name: str, api_key: str, max_retries: int = 3, base_delay: float = 0.75):
        self.model_name = model_name
        self.api_key = api_key
        self.max_retries = max_retries
        self.base_delay = base_delay

    def extract_from_image(self, image: Image.Image, page_label: str = "") -> str:
        if not self.api_key:
            raise AIServiceError(
                "GEMINI_API_KEY is required for Gemini multimodal document/image extraction.",
                status_code=400,
                error_code="MISSING_API_KEY",
            )
        buf = BytesIO()
        rgb_image = image.convert("RGB")
        rgb_image.save(buf, format="JPEG", quality=88)
        jpeg_bytes = buf.getvalue()

        prompt = VISION_EXTRACTION_PROMPT
        if page_label:
            prompt += f"\nSource context: {page_label}"

        client = genai.Client(api_key=self.api_key)

        def _call():
            return client.models.generate_content(
                model=self.model_name,
                contents=[
                    types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                    prompt,
                ],
            )

        resp = classify_and_retry(_call, max_retries=self.max_retries, base_delay=self.base_delay)
        return (getattr(resp, "text", None) or "").strip()


def get_vision_provider() -> BaseVisionProvider:
    provider = current_app.config.get("VISION_PROVIDER", "gemini").lower()
    model = current_app.config.get("VISION_MODEL", "gemini-3.8-flash")
    max_retries = current_app.config.get("MAX_RETRIES", 3)
    base_delay = current_app.config.get("BASE_RETRY_DELAY", 0.75)

    if provider == "gemini":
        return GeminiVisionProvider(
            model_name=model,
            api_key=current_app.config.get("GEMINI_API_KEY", ""),
            max_retries=max_retries,
            base_delay=base_delay,
        )
    raise AIServiceError(
        f"Unsupported VISION_PROVIDER '{provider}'. Supported providers: gemini.",
        status_code=400,
        error_code="UNSUPPORTED_VISION_PROVIDER",
    )