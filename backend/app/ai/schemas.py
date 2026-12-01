"""Structured output schemas for the AI analysis engine."""

from typing import Any

from pydantic import BaseModel, Field


class AnalysisResult(BaseModel):
    """Validated structured analysis produced by an AI provider."""

    problem_statement: str = Field(..., min_length=1)
    target_users: list[str] = Field(default_factory=list)
    user_needs: list[str] = Field(default_factory=list)
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    core_features: list[str] = Field(default_factory=list)
    optional_features: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    proposed_solution: str = Field(..., min_length=1)

    def to_spec_payload(self) -> dict[str, Any]:
        """Serialize into the frontend Brief-compatible spec_payload dictionary."""
        return {
            "problem": self.problem_statement,
            "solution": self.proposed_solution,
            "users": self.target_users,
            "user_needs": self.user_needs,
            "requirements": self.functional_requirements,
            "non_functional_requirements": self.non_functional_requirements,
            "features": self.core_features,
            "optional": self.optional_features,
            "constraints": self.constraints,
            "risks": self.risks,
            "assumptions": self.assumptions,
        }
