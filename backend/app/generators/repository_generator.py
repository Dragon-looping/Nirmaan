"""Stack-aware repository structure generator."""

from __future__ import annotations

import json

from app.ai.base import AIProvider
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import (
    ArchitectureGraph,
    DatabaseSchemaDesign,
    RepositoryStructure,
)
from app.utils.exceptions import AppException


def validate_repository_structure(repo: RepositoryStructure) -> RepositoryStructure:
    """Validate repository entries for non-emptiness and unique paths."""
    if not repo.entries:
        raise AppException(
            "Generated repository structure contains no files or directories.",
            code="INVALID_REPOSITORY_STRUCTURE",
        )

    seen_paths: set[str] = set()
    for entry in repo.entries:
        normalized = entry.path.strip().lstrip("/")
        if normalized in seen_paths:
            raise AppException(
                f"Duplicate repository path '{normalized}'.",
                code="INVALID_REPOSITORY_STRUCTURE",
            )
        seen_paths.add(normalized)
        entry.path = normalized
    return repo


def generate_repository_structure(
    project: Project,
    spec: ProjectSpecification,
    architecture: ArchitectureGraph,
    database_schema: DatabaseSchemaDesign,
    provider: AIProvider,
) -> RepositoryStructure:
    """Generate a practical, stack-specific repository structure."""
    stack = spec.tech_stack or project.target_stack or {}
    prompt = (
        "You are a Staff Full-Stack Engineer. Generate a practical, implementation-ready "
        "repository structure tailored to the selected technology stack and architecture.\n"
        "Include 10-25 meaningful directories and files (not hundreds of boilerplate files). "
        "For key starter files (e.g., README.md, schema.sql, main entrypoint, config), include "
        "concise starter content in 'content'.\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "stack_summary": "e.g. React + TypeScript + FastAPI + PostgreSQL",\n'
        '  "entries": [\n'
        "    {\n"
        '      "name": "main.py",\n'
        '      "path": "backend/app/main.py",\n'
        '      "entry_type": "file|directory",\n'
        '      "description": "FastAPI application entry point",\n'
        '      "related_module": "backend_api",\n'
        '      "responsibility": "Configure routers, CORS, and lifespan hooks",\n'
        '      "content": "optional starter code or null"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Target Stack / Team Config: {json.dumps(stack, ensure_ascii=False)}\n"
        f"Architecture Nodes: {json.dumps([{'id': n.id, 'name': n.name, 'technology': n.technology} for n in architecture.nodes])}\n"
        f"Database Tables: {json.dumps([t.name for t in database_schema.tables])}\n"
        f"Approved Specification:\n{json.dumps(spec.spec_payload or {}, ensure_ascii=False)}"
    )

    repo = provider.generate_structured_json(prompt, RepositoryStructure, max_retries=2)
    return validate_repository_structure(repo)
