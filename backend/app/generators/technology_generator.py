"""Technology stack recommendation generator."""

from __future__ import annotations

import json

from app.ai.base import AIProvider
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import ArchitectureGraph, TechnologyStackPlan
from app.utils.exceptions import AppException


def validate_technology_stack(
    plan: TechnologyStackPlan,
    architecture: ArchitectureGraph,
) -> TechnologyStackPlan:
    """Validate technology recommendations against architecture components."""
    if not plan.recommendations:
        raise AppException(
            "Generated technology stack contains no recommendations.",
            code="INVALID_TECHNOLOGY_STACK",
        )

    node_ids = {n.id for n in architecture.nodes}
    for rec in plan.recommendations:
        if rec.related_component_id not in node_ids:
            raise AppException(
                f"Technology '{rec.technology}' references unknown architecture component '{rec.related_component_id}'.",
                code="INVALID_TECHNOLOGY_STACK",
            )
    return plan


def generate_technology_stack(
    project: Project,
    spec: ProjectSpecification,
    architecture: ArchitectureGraph,
    provider: AIProvider,
) -> TechnologyStackPlan:
    """Generate justified technology recommendations aligned with constraints and architecture."""
    stack = spec.tech_stack or project.target_stack or {}
    prompt = (
        "You are a Principal Solutions Architect. Recommend technologies for each architecture "
        "component based on functional/non-functional requirements, team experience, duration, "
        "and constraints. Prefer simple, maintainable technologies over unnecessary complexity.\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "recommendations": [\n'
        "    {\n"
        '      "technology": "FastAPI",\n'
        '      "category": "Backend Framework",\n'
        '      "reason": "Typed async/sync Python APIs with automatic OpenAPI docs",\n'
        '      "alternatives": ["Django REST Framework", "Express.js"],\n'
        '      "trade_offs": "Smaller built-in admin ecosystem than Django",\n'
        '      "related_component_id": "existing_architecture_node_id"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Target Stack / Team Config: {json.dumps(stack, ensure_ascii=False)}\n"
        f"Architecture Nodes: {json.dumps([{'id': n.id, 'name': n.name, 'technology': n.technology} for n in architecture.nodes])}\n"
        f"Approved Specification:\n{json.dumps(spec.spec_payload or {}, ensure_ascii=False)}"
    )

    plan = provider.generate_structured_json(prompt, TechnologyStackPlan, max_retries=2)
    return validate_technology_stack(plan, architecture)
