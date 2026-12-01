"""Abstract AI provider interface and analysis context."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

from app.ai.schemas import AnalysisResult

TModel = TypeVar("TModel", bound=BaseModel)


@dataclass(frozen=True)
class AnalysisContext:
    """Input context passed to an AI provider for project analysis."""

    project_name: str
    project_description: str | None
    source_text: str
    target_stack: dict[str, Any] | None = None
    focus_areas: list[str] = field(default_factory=list)


class AIProvider(ABC):
    """Provider-agnostic interface for structured project analysis and generation."""

    @abstractmethod
    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        """Analyze project context and return a validated AnalysisResult."""

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        """Generate and validate a Pydantic-structured JSON response."""
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement generate_structured_json."
        )
