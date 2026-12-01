"""Concrete AI provider implementations and provider factory."""

import json
import logging
import re
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.ai.base import AIProvider, AnalysisContext
from app.ai.schemas import AnalysisResult
from app.config import Settings
from app.utils.exceptions import AIConfigurationError, AIProviderError

logger = logging.getLogger(__name__)
TModel = TypeVar("TModel", bound=BaseModel)

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)


def build_analysis_prompt(context: AnalysisContext) -> str:
    """Build a deterministic system/user prompt requesting strict JSON output."""
    stack_info = json.dumps(context.target_stack or {}, ensure_ascii=False)
    focus_info = ", ".join(context.focus_areas) if context.focus_areas else "General"
    return (
        "You are a Senior Software Architect. Analyze the following project brief and "
        "return ONLY a valid JSON object with these exact keys:\n"
        "- problem_statement (string)\n"
        "- target_users (array of strings)\n"
        "- user_needs (array of strings)\n"
        "- functional_requirements (array of strings)\n"
        "- non_functional_requirements (array of strings)\n"
        "- core_features (array of strings)\n"
        "- optional_features (array of strings)\n"
        "- constraints (array of strings)\n"
        "- risks (array of strings)\n"
        "- assumptions (array of strings)\n"
        "- proposed_solution (string)\n\n"
        f"Project Name: {context.project_name}\n"
        f"Target Stack / Config: {stack_info}\n"
        f"Focus Areas: {focus_info}\n\n"
        f"Project Input:\n{context.source_text}"
    )


def parse_structured_json(raw_text: str, schema_cls: type[TModel]) -> TModel:
    """Parse and validate JSON returned by an AI provider against a Pydantic schema."""
    cleaned = _JSON_FENCE_RE.sub("", raw_text.strip()).strip()
    if not cleaned:
        raise AIProviderError("AI provider returned an empty response.")

    try:
        data: Any = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIProviderError(
            f"AI provider returned malformed JSON: {exc.msg}",
            details={"position": exc.pos},
        ) from exc

    if not isinstance(data, dict):
        raise AIProviderError("AI provider response must be a JSON object.")

    try:
        return schema_cls.model_validate(data)
    except ValidationError as exc:
        raise AIProviderError(
            "AI provider response failed structured schema validation.",
            details=exc.errors(),
        ) from exc


def parse_analysis_json(raw_text: str) -> AnalysisResult:
    """Parse and validate JSON returned by an AI provider for project analysis."""
    return parse_structured_json(raw_text, AnalysisResult)


class GeminiProvider(AIProvider):
    """Google Gemini REST API provider."""

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 30.0) -> None:
        self.api_key = api_key
        self.model = model or "gemini-2.5-flash"
        self.timeout_seconds = timeout_seconds

    def _request_json_text(self, prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2,
            },
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(
                    url,
                    headers={"x-goog-api-key": self.api_key},
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                "AI request timed out.",
                status_code=504,
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.warning("Gemini API HTTP error status=%s", exc.response.status_code)
            raise AIProviderError(
                f"Gemini API returned HTTP {exc.response.status_code}.",
                details={"body": exc.response.text[:500]},
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Gemini API connection error: %s", exc.__class__.__name__)
            raise AIProviderError(
                f"Failed to connect to Gemini API: {exc}",
            ) from exc

        body = response.json()
        try:
            return body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "Unexpected response structure from Gemini API.",
                details={"body": body},
            ) from exc

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        last_exc: AIProviderError | None = None
        for attempt in range(max(1, max_retries)):
            try:
                raw_text = self._request_json_text(prompt)
                return parse_structured_json(raw_text, schema_cls)
            except AIProviderError as exc:
                last_exc = exc
                logger.warning(
                    "Gemini structured generation attempt %d/%d failed: %s",
                    attempt + 1,
                    max_retries,
                    exc.message,
                )
        assert last_exc is not None
        raise last_exc

    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        return self.generate_structured_json(
            build_analysis_prompt(context), AnalysisResult, max_retries=2
        )


class OpenAICompatibleProvider(AIProvider):
    """OpenAI-compatible Chat Completions provider."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "",
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key
        self.model = model or "gpt-4o-mini"
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.timeout_seconds = timeout_seconds

    def _request_json_text(self, prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": "You output only valid JSON matching the requested schema.",
                },
                {"role": "user", "content": prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(
                    url,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                "AI request timed out.",
                status_code=504,
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.warning("OpenAI-compatible API HTTP error status=%s", exc.response.status_code)
            raise AIProviderError(
                f"AI provider returned HTTP {exc.response.status_code}.",
                details={"body": exc.response.text[:500]},
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("OpenAI-compatible API connection error: %s", exc.__class__.__name__)
            raise AIProviderError(
                f"Failed to connect to AI provider: {exc}",
            ) from exc

        body = response.json()
        try:
            return body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "Unexpected response structure from AI provider.",
                details={"body": body},
            ) from exc

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        last_exc: AIProviderError | None = None
        for attempt in range(max(1, max_retries)):
            try:
                raw_text = self._request_json_text(prompt)
                return parse_structured_json(raw_text, schema_cls)
            except AIProviderError as exc:
                last_exc = exc
                logger.warning(
                    "OpenAI-compatible structured generation attempt %d/%d failed: %s",
                    attempt + 1,
                    max_retries,
                    exc.message,
                )
        assert last_exc is not None
        raise last_exc

    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        return self.generate_structured_json(
            build_analysis_prompt(context), AnalysisResult, max_retries=2
        )


def get_ai_provider(settings: Settings) -> AIProvider:
    """Instantiate the configured AI provider or raise AIConfigurationError."""
    provider_name = (settings.AI_PROVIDER or "").strip().lower()
    api_key = (settings.AI_API_KEY or "").strip()

    if not provider_name or provider_name == "none":
        raise AIConfigurationError(
            "AI provider is not configured. Set AI_PROVIDER and AI_API_KEY in backend/.env."
        )

    if not api_key:
        raise AIConfigurationError(
            f"Missing AI_API_KEY for provider '{provider_name}'. Configure credentials in backend/.env."
        )

    if provider_name == "gemini":
        return GeminiProvider(
            api_key=api_key,
            model=settings.AI_MODEL,
            timeout_seconds=settings.AI_TIMEOUT_SECONDS,
        )

    if provider_name in {"openai", "openai_compatible"}:
        return OpenAICompatibleProvider(
            api_key=api_key,
            model=settings.AI_MODEL,
            base_url=settings.AI_BASE_URL,
            timeout_seconds=settings.AI_TIMEOUT_SECONDS,
        )

    raise AIConfigurationError(
        f"Unsupported AI_PROVIDER '{settings.AI_PROVIDER}'. Supported values: 'gemini', 'openai'."
    )
