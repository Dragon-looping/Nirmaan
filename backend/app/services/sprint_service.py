"""Deterministic 24-hour hackathon sprint scheduler and critical-path analyzer."""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.blueprint import Artifact
from app.models.enums import ArtifactType, TaskPriority
from app.models.planning import Task, TeamMember
from app.models.project import Project
from app.schemas.phase5 import (
    SprintMilestone,
    SprintScheduleConfig,
    SprintScheduleResponse,
    SprintScheduleUpdateRequest,
    SprintSlot,
)
from app.services.task_service import validate_task_dependencies
from app.utils.exceptions import AppException, InvalidUploadError, NotFoundError

_PRIORITY_RANK = {
    TaskPriority.CRITICAL: 0,
    TaskPriority.HIGH: 1,
    TaskPriority.MEDIUM: 2,
    TaskPriority.LOW: 3,
}


def _default_milestones(duration_hours: float, include_checkpoints: bool) -> list[SprintMilestone]:
    scale = duration_hours / 24.0
    phases = [
        SprintMilestone(
            name="Problem & Architecture",
            start_hour=round(0 * scale, 1),
            end_hour=round(2 * scale, 1),
            kind="phase",
            description="Align on problem statement, architecture graph, and schema.",
        ),
        SprintMilestone(
            name="Setup & Foundation",
            start_hour=round(2 * scale, 1),
            end_hour=round(5 * scale, 1),
            kind="phase",
            description="Initialize repository, database models, and API skeleton.",
        ),
        SprintMilestone(
            name="Core Implementation",
            start_hour=round(5 * scale, 1),
            end_hour=round(12 * scale, 1),
            kind="phase",
            description="Build core backend services, endpoints, and frontend views.",
        ),
        SprintMilestone(
            name="Integration & Supporting Features",
            start_hour=round(12 * scale, 1),
            end_hour=round(17 * scale, 1),
            kind="phase",
            description="Connect frontend to live APIs and complete secondary flows.",
        ),
        SprintMilestone(
            name="Testing & Bug Fixing",
            start_hour=round(17 * scale, 1),
            end_hour=round(20 * scale, 1),
            kind="phase",
            description="Run automated tests, fix regressions, and verify edge cases.",
        ),
        SprintMilestone(
            name="Deployment & Demo Prep",
            start_hour=round(20 * scale, 1),
            end_hour=round(22 * scale, 1),
            kind="phase",
            description="Deploy demo environment and rehearse walkthrough.",
        ),
        SprintMilestone(
            name="Final Validation & Presentation",
            start_hour=round(22 * scale, 1),
            end_hour=round(24 * scale, 1),
            kind="phase",
            description="Freeze code, verify export bundle, and present.",
        ),
    ]
    if include_checkpoints:
        phases.extend(
            [
                SprintMilestone(
                    name="Checkpoint: Foundation Complete",
                    start_hour=round(5 * scale, 1),
                    end_hour=round(5 * scale, 1),
                    kind="checkpoint",
                    description="Verify DB migrations and health endpoint.",
                ),
                SprintMilestone(
                    name="Checkpoint: End-to-End Integration",
                    start_hour=round(15 * scale, 1),
                    end_hour=round(15 * scale, 1),
                    kind="checkpoint",
                    description="Verify frontend-to-backend primary user flow.",
                ),
            ]
        )
    return sorted(phases, key=lambda m: (m.start_hour, m.kind))


def _compute_critical_path(
    tasks_by_key: dict[str, Task],
    slots_by_key: dict[str, SprintSlot],
) -> tuple[list[str], float]:
    """Identify the critical path chain via longest-finish backtracking."""
    if not slots_by_key:
        return [], 0.0

    # Pure dependency longest path (earliest-finish DAG)
    memo_len: dict[str, float] = {}
    prev_key: dict[str, str | None] = {}

    def longest_to(key: str) -> float:
        if key in memo_len:
            return memo_len[key]
        t = tasks_by_key[key]
        dur = float(t.estimated_hours or 2.0)
        best_prev: str | None = None
        best_dep_len = 0.0
        for dep in t.dependencies or []:
            if dep in tasks_by_key:
                cand = longest_to(dep)
                if cand > best_dep_len:
                    best_dep_len = cand
                    best_prev = dep
        memo_len[key] = best_dep_len + dur
        prev_key[key] = best_prev
        return memo_len[key]

    end_key = max(tasks_by_key.keys(), key=longest_to)
    critical_hours = round(memo_len[end_key], 2)

    chain: list[str] = []
    curr: str | None = end_key
    while curr is not None:
        chain.append(curr)
        curr = prev_key.get(curr)
    chain.reverse()
    return chain, critical_hours


def generate_sprint_schedule(
    db: Session,
    project: Project,
    config: SprintScheduleConfig,
) -> SprintScheduleResponse:
    """Compute a constraint-valid, parallelized sprint schedule with critical path."""
    tasks = list(
        db.scalars(
            select(Task).where(Task.project_id == project.id).order_by(Task.created_at.asc())
        ).all()
    )
    if not tasks:
        raise InvalidUploadError(
            "Generate or add project tasks before creating a sprint schedule."
        )

    members = {
        m.id: m
        for m in db.scalars(
            select(TeamMember).where(TeamMember.project_id == project.id)
        ).all()
    }

    # Normalize task keys
    tasks_by_key: dict[str, Task] = {}
    for idx, t in enumerate(tasks, start=1):
        key = t.task_key or f"T{idx}"
        t.task_key = key
        tasks_by_key[key] = t

    validate_task_dependencies(
        [(key, list(t.dependencies or [])) for key, t in tasks_by_key.items()]
    )

    # Topological sort (Kahn's algorithm) ordered by priority
    in_degree: dict[str, int] = {k: len(t.dependencies or []) for k, t in tasks_by_key.items()}
    dependents: dict[str, list[str]] = defaultdict(list)
    for k, t in tasks_by_key.items():
        for dep in t.dependencies or []:
            dependents[dep].append(k)

    ready = sorted(
        [k for k, deg in in_degree.items() if deg == 0],
        key=lambda k: (_PRIORITY_RANK.get(tasks_by_key[k].priority, 2), -len(dependents[k]), k),
    )

    member_free_hour: dict[uuid.UUID, float] = defaultdict(float)
    slots_by_key: dict[str, SprintSlot] = {}
    ordered_slots: list[SprintSlot] = []

    while ready:
        key = ready.pop(0)
        task = tasks_by_key[key]
        dur = float(task.estimated_hours or 2.0)

        dep_end = max(
            (slots_by_key[d].end_hour for d in (task.dependencies or []) if d in slots_by_key),
            default=0.0,
        )
        member_free = member_free_hour[task.assignee_id] if task.assignee_id else 0.0
        start = round(max(dep_end, member_free), 2)
        end = round(start + dur, 2)

        if task.assignee_id:
            member_free_hour[task.assignee_id] = end

        task.start_hour = start
        task.end_hour = end

        assignee_name = members[task.assignee_id].name if task.assignee_id in members else "Unassigned"
        slot = SprintSlot(
            task_id=task.id,
            task_key=key,
            title=task.title,
            assignee_id=task.assignee_id,
            assignee_name=assignee_name,
            related_component=task.related_component,
            start_hour=start,
            end_hour=end,
            duration_hours=dur,
            dependencies=list(task.dependencies or []),
            is_critical=False,
            status=task.status,
        )
        slots_by_key[key] = slot
        ordered_slots.append(slot)

        for nxt in dependents.get(key, []):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                ready.append(nxt)
        ready.sort(
            key=lambda k: (_PRIORITY_RANK.get(tasks_by_key[k].priority, 2), -len(dependents[k]), k)
        )

    critical_keys, critical_hours = _compute_critical_path(tasks_by_key, slots_by_key)
    critical_set = set(critical_keys)
    for key, task in tasks_by_key.items():
        task.is_critical = key in critical_set
        slots_by_key[key].is_critical = key in critical_set
        db.add(task)

    buffer_hours = round(config.duration_hours * (config.buffer_percent / 100.0), 2)
    usable_hours = round(config.duration_hours - buffer_hours, 2)
    total_scheduled = round(max((s.end_hour for s in ordered_slots), default=0.0), 2)

    risks: list[str] = []
    if total_scheduled > usable_hours:
        risks.append(
            f"Scheduled completion ({total_scheduled}h) exceeds usable window ({usable_hours}h after {buffer_hours}h buffer)."
        )
    for mid, used in member_free_hour.items():
        m = members.get(mid)
        if m and used > m.availability_hours:
            risks.append(
                f"{m.name} is scheduled for {used}h, exceeding their {m.availability_hours}h availability."
            )
    unassigned_count = sum(1 for t in tasks if t.assignee_id is None)
    if unassigned_count:
        risks.append(f"{unassigned_count} task(s) are currently unassigned and run without owner serialization.")

    bottlenecks = [
        f"{k} ({tasks_by_key[k].title}) blocks {len(dependents[k])} downstream task(s)."
        for k in tasks_by_key
        if len(dependents[k]) >= 2
    ]

    schedule = SprintScheduleResponse(
        project_id=project.id,
        duration_hours=config.duration_hours,
        start_time=config.start_time,
        buffer_hours=buffer_hours,
        total_scheduled_hours=total_scheduled,
        critical_path_hours=critical_hours,
        critical_path_task_keys=critical_keys,
        slots=sorted(ordered_slots, key=lambda s: (s.start_hour, s.task_key)),
        milestones=_default_milestones(config.duration_hours, config.include_checkpoints),
        risks=risks,
        bottlenecks=bottlenecks,
    )

    db.execute(
        delete(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "sprint_schedule.json",
        )
    )
    db.add(
        Artifact(
            project_id=project.id,
            artifact_type=ArtifactType.BLUEPRINT,
            name="sprint_schedule.json",
            format="json",
            structured_data=schedule.model_dump(mode="json"),
        )
    )
    db.commit()
    return schedule


def get_saved_sprint_schedule(db: Session, project: Project) -> SprintScheduleResponse:
    """Return the persisted sprint schedule or raise NotFoundError."""
    art = db.scalar(
        select(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "sprint_schedule.json",
        )
    )
    if art is None or not art.structured_data:
        raise NotFoundError("SprintSchedule", str(project.id))
    return SprintScheduleResponse.model_validate(art.structured_data)


def update_sprint_schedule(
    db: Session,
    project: Project,
    payload: SprintScheduleUpdateRequest,
) -> SprintScheduleResponse:
    """Validate and persist manual adjustments to the sprint schedule."""
    schedule = get_saved_sprint_schedule(db, project)
    tasks = {
        t.id: t
        for t in db.scalars(select(Task).where(Task.project_id == project.id)).all()
    }
    members = {
        m.id: m.name
        for m in db.scalars(select(TeamMember).where(TeamMember.project_id == project.id)).all()
    }

    override_map = {s.task_id: s for s in payload.slots}
    updated_slots: list[SprintSlot] = []
    by_key: dict[str, SprintSlot] = {}

    for slot in schedule.slots:
        ov = override_map.get(slot.task_id)
        if ov:
            if ov.end_hour <= ov.start_hour:
                raise AppException(
                    f"Task '{slot.task_key}' end_hour must be greater than start_hour.",
                    code="INVALID_SCHEDULE_SLOT",
                    status_code=422,
                )
            slot.start_hour = round(ov.start_hour, 2)
            slot.end_hour = round(ov.end_hour, 2)
            slot.duration_hours = round(ov.end_hour - ov.start_hour, 2)
            if ov.assignee_id is not None:
                if ov.assignee_id not in members:
                    raise NotFoundError("TeamMember", str(ov.assignee_id))
                slot.assignee_id = ov.assignee_id
                slot.assignee_name = members[ov.assignee_id]
        updated_slots.append(slot)
        by_key[slot.task_key] = slot

    # Validate dependency ordering
    for slot in updated_slots:
        for dep in slot.dependencies:
            if dep in by_key and slot.start_hour < by_key[dep].end_hour:
                raise AppException(
                    f"Task '{slot.task_key}' (starts {slot.start_hour}h) cannot start before prerequisite '{dep}' (ends {by_key[dep].end_hour}h).",
                    code="SCHEDULE_DEPENDENCY_VIOLATION",
                    status_code=422,
                )

    # Validate no overlap per assignee
    by_member: dict[uuid.UUID, list[SprintSlot]] = defaultdict(list)
    for slot in updated_slots:
        if slot.assignee_id is not None:
            by_member[slot.assignee_id].append(slot)
    for mid, mslots in by_member.items():
        mslots.sort(key=lambda s: (s.start_hour, s.end_hour))
        for i in range(len(mslots) - 1):
            if mslots[i].end_hour > mslots[i + 1].start_hour:
                raise AppException(
                    f"Schedule overlap for {members.get(mid, str(mid))}: '{mslots[i].task_key}' ({mslots[i].start_hour}-{mslots[i].end_hour}h) overlaps '{mslots[i + 1].task_key}' ({mslots[i + 1].start_hour}-{mslots[i + 1].end_hour}h).",
                    code="SCHEDULE_OVERLAP",
                    status_code=422,
                )

    for slot in updated_slots:
        if slot.task_id in tasks:
            t = tasks[slot.task_id]
            t.start_hour = slot.start_hour
            t.end_hour = slot.end_hour
            t.assignee_id = slot.assignee_id
            db.add(t)

    schedule.slots = sorted(updated_slots, key=lambda s: (s.start_hour, s.task_key))
    schedule.total_scheduled_hours = round(max((s.end_hour for s in updated_slots), default=0.0), 2)

    art = db.scalar(
        select(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "sprint_schedule.json",
        )
    )
    if art is not None:
        art.structured_data = schedule.model_dump(mode="json")
        db.add(art)

    db.commit()
    return schedule
