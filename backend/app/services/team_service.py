"""Service layer for TeamMember CRUD and workload computation."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.planning import Task, TeamMember
from app.models.project import Project
from app.schemas.phase5 import TeamMemberCreate, TeamMemberResponse, TeamMemberUpdate
from app.utils.exceptions import NotFoundError


def _to_member_response(db: Session, member: TeamMember) -> TeamMemberResponse:
    tasks = list(
        db.scalars(
            select(Task).where(
                Task.project_id == member.project_id,
                Task.assignee_id == member.id,
            )
        ).all()
    )
    workload = round(sum(float(t.estimated_hours or 0.0) for t in tasks), 2)
    return TeamMemberResponse(
        id=member.id,
        project_id=member.project_id,
        name=member.name,
        role=member.role,
        email=member.email,
        skills=list(member.skills or []),
        experience_level=member.experience_level,
        preferred_technologies=list(member.preferred_technologies or []),
        availability_hours=member.availability_hours,
        capacity_hours_per_sprint=member.capacity_hours_per_sprint,
        assigned_task_count=len(tasks),
        workload_hours=workload,
        created_at=member.created_at,
        updated_at=member.updated_at,
    )


def list_team_members(db: Session, project: Project) -> list[TeamMemberResponse]:
    """List all team members for a project with computed workload."""
    members = list(
        db.scalars(
            select(TeamMember)
            .where(TeamMember.project_id == project.id)
            .order_by(TeamMember.created_at.asc())
        ).all()
    )
    return [_to_member_response(db, m) for m in members]


def create_team_member(
    db: Session,
    project: Project,
    payload: TeamMemberCreate,
) -> TeamMemberResponse:
    """Create and persist a new TeamMember."""
    member = TeamMember(
        project_id=project.id,
        name=payload.name.strip(),
        role=payload.role.strip(),
        email=payload.email,
        skills=[s.strip() for s in payload.skills if s.strip()],
        experience_level=payload.experience_level.strip().lower(),
        preferred_technologies=[
            t.strip() for t in payload.preferred_technologies if t.strip()
        ],
        availability_hours=payload.availability_hours,
        capacity_hours_per_sprint=payload.capacity_hours_per_sprint,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return _to_member_response(db, member)


def update_team_member(
    db: Session,
    project: Project,
    member_id: uuid.UUID,
    payload: TeamMemberUpdate,
) -> TeamMemberResponse:
    """Update an existing TeamMember."""
    member = db.scalar(
        select(TeamMember).where(
            TeamMember.id == member_id,
            TeamMember.project_id == project.id,
        )
    )
    if member is None:
        raise NotFoundError("TeamMember", str(member_id))

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field in {"skills", "preferred_technologies"} and isinstance(value, list):
            value = [str(v).strip() for v in value if str(v).strip()]
        setattr(member, field, value)

    db.add(member)
    db.commit()
    db.refresh(member)
    return _to_member_response(db, member)


def delete_team_member(
    db: Session,
    project: Project,
    member_id: uuid.UUID,
) -> None:
    """Delete a TeamMember (tasks remain unassigned via SET NULL)."""
    member = db.scalar(
        select(TeamMember).where(
            TeamMember.id == member_id,
            TeamMember.project_id == project.id,
        )
    )
    if member is None:
        raise NotFoundError("TeamMember", str(member_id))

    db.delete(member)
    db.commit()
