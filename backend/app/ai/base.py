"""Abstract AI provider interface and analysis context."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.ai.schemas import AnalysisResult


@dataclass(frozen=True)
class AnalysisContext:
    """Input context passed to an AI provider for project analysis."""

    project_name: str
    project_description: str | None
    source_text: str
    target_stack: dict[str, Any] | None = None
    focus_areas: list[str] = field(default_factory=list)


class AIProvider(ABC):
    """Provider-agnostic interface for structured project analysis."""

    @abstractmethod
    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        """Analyze project context and return a validated AnalysisResult."""
