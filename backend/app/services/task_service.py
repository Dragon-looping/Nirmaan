"""Blueprint-grounded task generation, editing, and dependency cycle validation."""

from __future__ import annotations

import json
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.models.enums import TaskPriority, TaskStatus
from app.models.planning import Task, TeamMember
from app.models.project import Project, ProjectSpecification
from app.schemas.phase5 import (
    DetailedTaskResponse,
    TaskCreate,
    TaskGenerateRequest,
    TaskUpdate,
)
from app.services import blueprint_orchestrator, role_allocation_service
from app.utils.exceptions import AppException, ConflictError, NotFoundError


class GeneratedTaskItem(BaseModel):
    """Single task produced by AI decomposition of blueprint artifacts."""

    task_key: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=1)
    related_component: str = Field(..., min_length=1, max_length=120)
    priority: TaskPriority = TaskPriority.MEDIUM
    estimated_hours: float = Field(default=2.0, ge=0.25, le=24.0)
    complexity: str = Field(default="medium", pattern="^(low|medium|high)$")
    dependencies: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    recommended_tools: list[str] = Field(default_factory=list)


class GeneratedTaskPlan(BaseModel):
    """Structured task list returned by the AI provider."""

    tasks: list[GeneratedTaskItem] = Field(default_factory=list)


def validate_task_dependencies(nodes: list[tuple[str, list[str]]]) -> None:
    """Validate that all task dependencies exist and contain no cycles."""
    key_set = {k for k, _ in nodes}
    adj: dict[str, list[str]] = {}

    for key, deps in nodes:
        for dep in deps:
            if dep == key:
                raise AppException(
                    f"Task '{key}' cannot depend on itself.",
                    code="TASK_DEPENDENCY_CYCLE",
                    status_code=422,
                )
            if dep not in key_set:
                raise AppException(
                    f"Task '{key}' depends on unknown task '{dep}'.",
                    code="INVALID_TASK_DEPENDENCY",
                    status_code=422,
                )
        adj[key] = list(deps)

    # 3-color DFS: 0=unvisited, 1=visiting, 2=visited
    state: dict[str, int] = {k: 0 for k in key_set}
    stack: list[str] = []

    def dfs(curr: str) -> None:
        state[curr] = 1
        stack.append(curr)
        for nxt in adj.get(curr, []):
            if state[nxt] == 1:
                cycle_start = stack.index(nxt)
                cycle = " -> ".join([*stack[cycle_start:], nxt])
                raise AppException(
                    f"Cyclic task dependency detected: {cycle}",
                    code="TASK_DEPENDENCY_CYCLE",
                    status_code=422,
                    details={"cycle": [*stack[cycle_start:], nxt]},
                )
            if state[nxt] == 0:
                dfs(nxt)
        stack.pop()
        state[curr] = 2

    for k in key_set:
        if state[k] == 0:
            dfs(k)


def _to_task_response(
    task: Task,
    member_names: dict[uuid.UUID, str],
) -> DetailedTaskResponse:
    return DetailedTaskResponse(
        id=task.id,
        project_id=task.project_id,
        assignee_id=task.assignee_id,
        assignee_name=member_names.get(task.assignee_id) if task.assignee_id else None,
        sprint_number=task.sprint_number,
        task_key=task.task_key,
        title=task.title,
        description=task.description,
        related_component=task.related_component,
        status=task.status,
        priority=task.priority,
        estimated_hours=float(task.estimated_hours or 2.0),
        complexity=task.complexity or "medium",
        dependencies=list(task.dependencies or []),
        recommended_tools=list(task.recommended_tools or []),
        start_hour=task.start_hour,
        end_hour=task.end_hour,
        is_critical=bool(task.is_critical),
        acceptance_criteria=list(task.acceptance_criteria or []),
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def list_tasks(db: Session, project: Project) -> list[DetailedTaskResponse]:
    """List all tasks for a project."""
    members = {
        m.id: m.name
        for m in db.scalars(
            select(TeamMember).where(TeamMember.project_id == project.id)
        ).all()
    }
    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.project_id == project.id)
            .order_by(Task.created_at.asc())
        ).all()
    )
    return [_to_task_response(t, members) for t in tasks]


def generate_tasks_from_blueprint(
    db: Session,
    project: Project,
    payload: TaskGenerateRequest,
    provider: AIProvider,
) -> list[DetailedTaskResponse]:
    """Decompose persisted Phase 04 blueprint artifacts into traceable, acyclic tasks."""
    blueprint = blueprint_orchestrator.get_blueprint(db, project)
    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )

    prompt = (
        "You are an Engineering Lead. Decompose the persisted engineering blueprint below "
        "into concrete, traceable implementation tasks for a hackathon/development team.\n"
        "Every task MUST reference an actual architecture node, database table, API endpoint, "
        "or requirement. Avoid generic filler tasks. Ensure dependencies form a valid DAG "
        "(no cycles, no unknown keys).\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "tasks": [\n'
        "    {\n"
        '      "task_key": "T1",\n'
        '      "title": "Implement PostgreSQL schema and migrations",\n'
        '      "description": "Concrete implementation details",\n'
        '      "related_component": "postgres_db",\n'
        '      "priority": "critical|high|medium|low",\n'
        '      "estimated_hours": 2.5,\n'
        '      "complexity": "low|medium|high",\n'
        '      "dependencies": [],\n'
        '      "acceptance_criteria": ["Tables created", "FKs verified"],\n'
        '      "recommended_tools": ["SQLAlchemy", "PostgreSQL"]\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Architecture Nodes: {json.dumps([{'id': n.id, 'name': n.name, 'tech': n.technology} for n in blueprint.architecture.nodes])}\n"
        f"Database Tables: {json.dumps([t.name for t in blueprint.database_schema.tables])}\n"
        f"API Endpoints: {json.dumps([f'{e.method} {e.path}' for e in blueprint.api_contracts])}\n"
        f"Functional Requirements: {json.dumps(spec.functional_requirements if spec else [])}\n"
        f"Non-Functional Requirements: {json.dumps(spec.non_functional_requirements if spec else [])}"
    )

    plan = provider.generate_structured_json(prompt, GeneratedTaskPlan, max_retries=2)
    if not plan.tasks:
        raise AppException(
            "AI provider returned zero tasks.",
            code="INVALID_TASK_PLAN",
            status_code=422,
        )

    # Deduplicate check
    seen_keys: set[str] = set()
    seen_titles: set[str] = set()
    for item in plan.tasks:
        key_norm = item.task_key.strip()
        title_norm = item.title.strip().lower()
        if key_norm in seen_keys:
            raise AppException(
                f"Duplicate generated task key '{key_norm}'.",
                code="DUPLICATE_TASK",
                status_code=422,
            )
        if title_norm in seen_titles:
            raise AppException(
                f"Duplicate generated task title '{item.title}'.",
                code="DUPLICATE_TASK",
                status_code=422,
            )
        seen_keys.add(key_norm)
        seen_titles.add(title_norm)

    validate_task_dependencies([(t.task_key.strip(), t.dependencies) for t in plan.tasks])

    members = list(
        db.scalars(
            select(TeamMember)
            .where(TeamMember.project_id == project.id)
            .order_by(TeamMember.created_at.asc())
        ).all()
    )

    # Build component -> member map from advisory allocation if auto_assign is enabled
    comp_assignee: dict[str, uuid.UUID] = {}
    member_load: dict[uuid.UUID, float] = {m.id: 0.0 for m in members}
    if payload.auto_assign and members:
        alloc = role_allocation_service.allocate_roles(db, project)
        for rec in alloc.recommendations:
            for comp in rec.assigned_components:
                comp_assignee[comp.lower()] = rec.member_id
        node_id_to_name = {n.id.lower(): n.name.lower() for n in blueprint.architecture.nodes}
        for nid, nname in node_id_to_name.items():
            if nname in comp_assignee:
                comp_assignee[nid] = comp_assignee[nname]

    if payload.regenerate:
        db.execute(delete(Task).where(Task.project_id == project.id))

    created: list[Task] = []
    for item in plan.tasks:
        assignee_id: uuid.UUID | None = None
        if payload.auto_assign and members:
            comp_key = item.related_component.strip().lower()
            if comp_key in comp_assignee:
                assignee_id = comp_assignee[comp_key]
            else:
                # Pick least-loaded member relative to availability
                best = min(
                    members,
                    key=lambda m: member_load[m.id] / max(1, m.availability_hours),
                )
                assignee_id = best.id
            member_load[assignee_id] += item.estimated_hours

        task = Task(
            project_id=project.id,
            assignee_id=assignee_id,
            sprint_number=1,
            task_key=item.task_key.strip(),
            title=item.title.strip(),
            description=item.description.strip(),
            related_component=item.related_component.strip(),
            status=TaskStatus.READY if not item.dependencies else TaskStatus.BACKLOG,
            priority=item.priority,
            estimated_hours=item.estimated_hours,
            complexity=item.complexity,
            dependencies=list(item.dependencies),
            recommended_tools=list(item.recommended_tools),
            acceptance_criteria=list(item.acceptance_criteria),
        )
        db.add(task)
        created.append(task)

    db.commit()
    for t in created:
        db.refresh(t)

    member_names = {m.id: m.name for m in members}
    return [_to_task_response(t, member_names) for t in created]


def create_task(
    db: Session,
    project: Project,
    payload: TaskCreate,
) -> DetailedTaskResponse:
    """Create a custom task with duplicate and dependency validation."""
    existing = list(
        db.scalars(select(Task).where(Task.project_id == project.id)).all()
    )
    title_norm = payload.title.strip().lower()
    if any(t.title.strip().lower() == title_norm for t in existing):
        raise ConflictError(f"A task titled '{payload.title}' already exists.")

    if payload.assignee_id is not None:
        member = db.scalar(
            select(TeamMember).where(
                TeamMember.id == payload.assignee_id,
                TeamMember.project_id == project.id,
            )
        )
        if member is None:
            raise NotFoundError("TeamMember", str(payload.assignee_id))

    existing_keys = {t.task_key for t in existing if t.task_key}
    idx = len(existing) + 1
    while f"T{idx}" in existing_keys:
        idx += 1
    new_key = f"T{idx}"

    nodes = [(t.task_key or str(t.id), list(t.dependencies or [])) for t in existing]
    nodes.append((new_key, list(payload.dependencies)))
    validate_task_dependencies(nodes)

    task = Task(
        project_id=project.id,
        assignee_id=payload.assignee_id,
        sprint_number=1,
        task_key=new_key,
        title=payload.title.strip(),
        description=payload.description,
        related_component=payload.related_component,
        status=payload.status,
        priority=payload.priority,
        estimated_hours=payload.estimated_hours,
        complexity=payload.complexity,
        dependencies=list(payload.dependencies),
        recommended_tools=list(payload.recommended_tools),
        acceptance_criteria=list(payload.acceptance_criteria),
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    members = {
        m.id: m.name
        for m in db.scalars(select(TeamMember).where(TeamMember.project_id == project.id)).all()
    }
    return _to_task_response(task, members)


def update_task(
    db: Session,
    project: Project,
    task_id: uuid.UUID,
    payload: TaskUpdate,
) -> DetailedTaskResponse:
    """Update a task's fields, assignment, status, or dependencies."""
    existing = list(
        db.scalars(select(Task).where(Task.project_id == project.id)).all()
    )
    target = next((t for t in existing if t.id == task_id), None)
    if target is None:
        raise NotFoundError("Task", str(task_id))

    data = payload.model_dump(exclude_unset=True)
    if data.get("clear_assignee"):
        target.assignee_id = None
    elif "assignee_id" in data and data["assignee_id"] is not None:
        member = db.scalar(
            select(TeamMember).where(
                TeamMember.id == data["assignee_id"],
                TeamMember.project_id == project.id,
            )
        )
        if member is None:
            raise NotFoundError("TeamMember", str(data["assignee_id"]))
        target.assignee_id = data["assignee_id"]

    if "title" in data and data["title"] is not None:
        norm = data["title"].strip().lower()
        if any(t.id != task_id and t.title.strip().lower() == norm for t in existing):
            raise ConflictError(f"Another task titled '{data['title']}' already exists.")
        target.title = data["title"].strip()

    for field in (
        "description",
        "related_component",
        "priority",
        "status",
        "estimated_hours",
        "complexity",
        "acceptance_criteria",
        "recommended_tools",
    ):
        if field in data and data[field] is not None:
            setattr(target, field, data[field])

    if "dependencies" in data and data["dependencies"] is not None:
        target.dependencies = list(data["dependencies"])
        nodes = [
            (
                t.task_key or str(t.id),
                target.dependencies if t.id == task_id else list(t.dependencies or []),
            )
            for t in existing
        ]
        validate_task_dependencies(nodes)

    db.add(target)
    db.commit()
    db.refresh(target)

    members = {
        m.id: m.name
        for m in db.scalars(select(TeamMember).where(TeamMember.project_id == project.id)).all()
    }
    return _to_task_response(target, members)


def delete_task(db: Session, project: Project, task_id: uuid.UUID) -> None:
    """Delete a task and remove references to its key from other tasks."""
    target = db.scalar(
        select(Task).where(Task.id == task_id, Task.project_id == project.id)
    )
    if target is None:
        raise NotFoundError("Task", str(task_id))

    removed_key = target.task_key
    db.delete(target)
    if removed_key:
        others = list(
            db.scalars(select(Task).where(Task.project_id == project.id)).all()
        )
        for t in others:
            if t.id != task_id and removed_key in (t.dependencies or []):
                t.dependencies = [d for d in t.dependencies if d != removed_key]
                db.add(t)
    db.commit()
