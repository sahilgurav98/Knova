from abc import ABC, abstractmethod
from flask import current_app
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from ...utils.resilience import AIServiceError


class BaseLLMProvider(ABC):
    provider_name: str
    model_name: str
    supports_tool_calling: bool = True

    @abstractmethod
    def get_chat_model(self, temperature: float = 0.3, streaming: bool = False):
        raise NotImplementedError

    def validate_tool_calling(self) -> None:
        if not self.supports_tool_calling:
            raise AIServiceError(
                f"LLM provider '{self.provider_name}' with model '{self.model_name}' does not support tool calling.",
                status_code=400,
                error_code="TOOL_CALLING_UNSUPPORTED",
            )


class XAILLMProvider(BaseLLMProvider):
    provider_name = "xai"
    supports_tool_calling = True

    def __init__(self, model_name: str, api_key: str, base_url: str, timeout: float = 45.0):
        self.model_name = model_name
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

    def get_chat_model(self, temperature: float = 0.3, streaming: bool = False):
        if not self.api_key:
            raise AIServiceError(
                "XAI_API_KEY is not configured. Add it to backend/.env or switch LLM_PROVIDER to 'gemini'.",
                status_code=400,
                error_code="MISSING_API_KEY",
            )
        return ChatOpenAI(
            model=self.model_name,
            api_key=self.api_key,
            base_url=self.base_url,
            temperature=temperature,
            timeout=self.timeout,
            streaming=streaming,
            max_retries=1,
        )


class GeminiLLMProvider(BaseLLMProvider):
    provider_name = "gemini"
    supports_tool_calling = True

    def __init__(self, model_name: str, api_key: str, timeout: float = 45.0):
        self.model_name = model_name
        self.api_key = api_key
        self.timeout = timeout

    def get_chat_model(self, temperature: float = 0.3, streaming: bool = False):
        if not self.api_key:
            raise AIServiceError(
                "GEMINI_API_KEY is not configured. Add it to backend/.env.",
                status_code=400,
                error_code="MISSING_API_KEY",
            )
        return ChatGoogleGenerativeAI(
            model=self.model_name,
            google_api_key=self.api_key,
            temperature=temperature,
            timeout=self.timeout,
            streaming=streaming,
            max_retries=1,
        )


def get_llm_provider() -> BaseLLMProvider:
    provider = current_app.config.get("LLM_PROVIDER", "xai").lower()
    model = current_app.config.get("LLM_MODEL", "grok-4.7")
    timeout = current_app.config.get("REQUEST_TIMEOUT_SECONDS", 45.0)

    if provider == "xai":
        return XAILLMProvider(
            model_name=model,
            api_key=current_app.config.get("XAI_API_KEY", ""),
            base_url=current_app.config.get("XAI_BASE_URL", "https://api.x.ai/v1"),
            timeout=timeout,
        )
    if provider == "gemini":
        return GeminiLLMProvider(
            model_name=model,
            api_key=current_app.config.get("GEMINI_API_KEY", ""),
            timeout=timeout,
        )
    raise AIServiceError(
        f"Unsupported LLM_PROVIDER '{provider}'. Supported providers: xai, gemini.",
        status_code=400,
        error_code="UNSUPPORTED_LLM_PROVIDER",
    )