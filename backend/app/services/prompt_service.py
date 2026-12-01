"""Antigravity Prompt Studio service grounded in persisted blueprint artifacts."""

from __future__ import annotations

import json
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.models.blueprint import Artifact
from app.models.enums import ArtifactType
from app.models.planning import Task
from app.models.project import Project, ProjectSpecification
from app.schemas.phase5 import PromptItem, PromptStudioResponse, PromptUpdateRequest
from app.services import blueprint_orchestrator
from app.utils.exceptions import AppException, NotFoundError


class GeneratedPromptPack(BaseModel):
    """Structured prompt pack returned by the AI provider."""

    prompts: list[PromptItem] = Field(default_factory=list)


def list_prompts(db: Session, project: Project) -> PromptStudioResponse:
    """Return all persisted Antigravity prompts for a project."""
    rows = list(
        db.scalars(
            select(Artifact)
            .where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.PROMPT,
            )
            .order_by(Artifact.created_at.asc())
        ).all()
    )
    items: list[PromptItem] = []
    for row in rows:
        data = dict(row.structured_data or {})
        items.append(
            PromptItem(
                id=data.get("id") or row.name,
                category=data.get("category", "Implementation"),
                title=data.get("title", row.name),
                developer_role=data.get("developer_role", "Full-stack Developer"),
                related_components=list(data.get("related_components", [])),
                related_task_id=data.get("related_task_id"),
                expected_files=list(data.get("expected_files", [])),
                content=row.content or data.get("content", ""),
                updated_at=row.updated_at,
            )
        )
    return PromptStudioResponse(project_id=project.id, prompts=items)


def generate_prompts(
    db: Session,
    project: Project,
    provider: AIProvider,
    *,
    task_id: uuid.UUID | None = None,
) -> PromptStudioResponse:
    """Generate blueprint-grounded Antigravity prompts (all or for a single task)."""
    blueprint = blueprint_orchestrator.get_blueprint(db, project)
    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )
    tasks = list(
        db.scalars(
            select(Task).where(Task.project_id == project.id).order_by(Task.created_at.asc())
        ).all()
    )

    target_task: Task | None = None
    if task_id is not None:
        target_task = next((t for t in tasks if t.id == task_id), None)
        if target_task is None:
            raise NotFoundError("Task", str(task_id))

    task_context = (
        [
            {
                "id": str(target_task.id),
                "task_key": target_task.task_key,
                "title": target_task.title,
                "description": target_task.description,
                "related_component": target_task.related_component,
                "acceptance_criteria": target_task.acceptance_criteria,
            }
        ]
        if target_task
        else [
            {
                "id": str(t.id),
                "task_key": t.task_key,
                "title": t.title,
                "related_component": t.related_component,
                "acceptance_criteria": t.acceptance_criteria,
            }
            for t in tasks[:15]
        ]
    )

    scope_note = (
        f"Generate exactly 1 detailed Antigravity implementation prompt for task '{target_task.title}'."
        if target_task
        else "Generate 4-8 specific Antigravity implementation prompts covering project foundation, "
        "backend/API, database, frontend, and testing/deployment."
    )

    prompt = (
        "You are a Staff AI Engineering Lead writing directly executable Antigravity coding prompts.\n"
        f"{scope_note}\n"
        "Every prompt MUST include: project context, developer role, relevant architecture components, "
        "selected technology stack, API contracts, database requirements, dependencies, expected files, "
        "step-by-step implementation instructions, acceptance criteria, testing requirements, and "
        "explicit restrictions against overwriting unrelated existing code.\n\n"
        "Return ONLY a valid JSON object matching this schema:\n"
        "{\n"
        '  "prompts": [\n'
        "    {\n"
        '      "id": "prompt_backend_api",\n'
        '      "category": "Backend|Frontend|Database|API implementation|Testing|Deployment|Project foundation|AI/ML|Authentication|Integration and debugging",\n'
        '      "title": "Implement FastAPI Core Endpoints",\n'
        '      "developer_role": "Backend Developer",\n'
        '      "related_components": ["api_server"],\n'
        '      "related_task_id": null,\n'
        '      "expected_files": ["backend/app/main.py"],\n'
        '      "content": "Full markdown prompt ready to paste into Antigravity"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Problem Statement: {spec.problem_statement if spec else project.description}\n"
        f"Architecture Nodes: {json.dumps([{'id': n.id, 'name': n.name, 'tech': n.technology} for n in blueprint.architecture.nodes])}\n"
        f"Database Tables: {json.dumps([t.name for t in blueprint.database_schema.tables])}\n"
        f"API Endpoints: {json.dumps([f'{e.method} {e.path}' for e in blueprint.api_contracts])}\n"
        f"Repository Files: {json.dumps([e.path for e in blueprint.repository.entries[:20]])}\n"
        f"Tasks: {json.dumps(task_context)}"
    )

    pack = provider.generate_structured_json(prompt, GeneratedPromptPack, max_retries=2)
    if not pack.prompts:
        raise AppException(
            "AI provider returned zero prompts.",
            code="INVALID_PROMPT_PACK",
            status_code=422,
        )

    if target_task is not None:
        item = pack.prompts[0]
        item.related_task_id = str(target_task.id)
        if not item.id:
            item.id = f"prompt_task_{target_task.task_key or target_task.id}"
        db.execute(
            delete(Artifact).where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.PROMPT,
                Artifact.name == item.id,
            )
        )
        db.add(
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.PROMPT,
                name=item.id,
                format="markdown",
                content=item.content,
                structured_data=item.model_dump(mode="json"),
            )
        )
    else:
        db.execute(
            delete(Artifact).where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.PROMPT,
            )
        )
        for idx, item in enumerate(pack.prompts, start=1):
            pid = item.id.strip() or f"prompt_{idx}"
            item.id = pid
            db.add(
                Artifact(
                    project_id=project.id,
                    artifact_type=ArtifactType.PROMPT,
                    name=pid,
                    format="markdown",
                    content=item.content,
                    structured_data=item.model_dump(mode="json"),
                )
            )

    db.commit()
    return list_prompts(db, project)


def update_prompt(
    db: Session,
    project: Project,
    prompt_id: str,
    payload: PromptUpdateRequest,
) -> PromptItem:
    """Edit and persist a specific Antigravity prompt."""
    rows = list(
        db.scalars(
            select(Artifact).where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.PROMPT,
            )
        ).all()
    )
    target = next(
        (r for r in rows if r.name == prompt_id or (r.structured_data or {}).get("id") == prompt_id),
        None,
    )
    if target is None:
        raise NotFoundError("Prompt", prompt_id)

    data = dict(target.structured_data or {})
    if payload.title is not None:
        data["title"] = payload.title.strip()
    data["content"] = payload.content
    target.content = payload.content
    target.structured_data = data

    db.add(target)
    db.commit()
    db.refresh(target)

    return PromptItem(
        id=data.get("id") or target.name,
        category=data.get("category", "Implementation"),
        title=data.get("title", target.name),
        developer_role=data.get("developer_role", "Full-stack Developer"),
        related_components=list(data.get("related_components", [])),
        related_task_id=data.get("related_task_id"),
        expected_files=list(data.get("expected_files", [])),
        content=target.content or "",
        updated_at=target.updated_at,
    )


def export_prompts_markdown(db: Session, project: Project) -> str:
    """Export all project prompts as a single Markdown document."""
    studio = list_prompts(db, project)
    if not studio.prompts:
        raise NotFoundError("Prompts", str(project.id))

    sections = [f"# {project.name} — Antigravity Prompt Pack\n"]
    for p in studio.prompts:
        sections.append(
            f"## {p.title} ({p.category})\n"
            f"- **Role:** {p.developer_role}\n"
            f"- **Components:** {', '.join(p.related_components) or 'General'}\n"
            f"- **Expected Files:** {', '.join(p.expected_files) or 'TBD'}\n\n"
            f"{p.content}\n"
        )
    return "\n---\n\n".join(sections)
