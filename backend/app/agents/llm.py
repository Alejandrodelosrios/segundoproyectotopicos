"""Cliente de Gemini con soporte para llamadas a herramientas."""
from dataclasses import dataclass
from typing import Any, Protocol

from google import genai
from google.genai import types

from app.agents import settings


class MissingAPIKeyError(RuntimeError):
    """No hay GEMINI_API_KEY configurada."""


@dataclass
class LLMResponse:
    text: str
    function_calls: list[dict[str, Any]]
    parts: list[types.Part]
    stop_reason: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient(Protocol):
    def create_message(self, system: str, messages: list[dict],
                       tools: list[types.Tool]) -> LLMResponse: ...


class GeminiClient:
    def __init__(self, api_key: str | None = None, model: str | None = None,
                 client: genai.Client | None = None):
        key = api_key or settings.get_api_key()
        if not key:
            raise MissingAPIKeyError(
                "Falta GEMINI_API_KEY. Defínela en el entorno o en el archivo .env.")
        self.model_name = model or settings.get_model()
        self._client = client or genai.Client(
            api_key=key,
            http_options=types.HttpOptions(timeout=int(settings.LLM_TIMEOUT_SECONDS * 1000)))

    def create_message(self, system: str, messages: list[dict],
                       tools: list[types.Tool]) -> LLMResponse:
        config_kwargs: dict[str, Any] = {
            "system_instruction": system,
            "max_output_tokens": settings.LLM_MAX_TOKENS,
            "tools": tools or None,
        }
        temperature = settings.get_temperature()
        if temperature is not None:
            config_kwargs["temperature"] = temperature
        response = self._client.models.generate_content(
            model=self.model_name,
            contents=[_as_content(message) for message in messages],
            config=types.GenerateContentConfig(**config_kwargs),
        )
        candidate = response.candidates[0] if response.candidates else None
        parts = candidate.content.parts if candidate and candidate.content else []
        usage = response.usage_metadata
        return LLMResponse(
            text=response.text or "",
            function_calls=[
                {"name": call.name, "args": call.args or {}, "id": call.id}
                for call in (response.function_calls or [])
            ],
            parts=parts or [],
            stop_reason=str(candidate.finish_reason) if candidate else "",
            input_tokens=usage.prompt_token_count if usage else 0,
            output_tokens=usage.candidates_token_count if usage else 0,
        )


def _as_content(message: dict) -> types.Content:
    role = "model" if message["role"] in ("assistant", "model") else "user"
    parts = message.get("parts")
    if parts is None:
        content = message.get("content", "")
        parts = [types.Part(text=content)] if isinstance(content, str) else content
    return types.Content(role=role, parts=parts)


def get_llm_client() -> LLMClient:
    """Dependencia para FastAPI mas adelante. Lanza MissingAPIKeyError si no hay clave."""
    return GeminiClient()
