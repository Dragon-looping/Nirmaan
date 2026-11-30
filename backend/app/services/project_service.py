"""Service layer for Project CRUD operations."""

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.utils.exceptions import NotFoundError


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def _unique_slug(db: Session, base_slug: str) -> str:
    candidate = base_slug
    counter = 1
    while db.scalar(select(Project.id).where(Project.slug == candidate)) is not None:
        counter += 1
        candidate = f"{base_slug}-{counter}"
    return candidate


def create_project(db: Session, payload: ProjectCreate) -> Project:
    """Create and persist a new Project record."""
    slug = _unique_slug(db, _slugify(payload.name))
    project = Project(
        name=payload.name,
        slug=slug,
        description=payload.description,
        target_stack=payload.target_stack,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def list_projects(db: Session, limit: int = 20, offset: int = 0) -> tuple[list[Project], int]:
    """Return a paginated list of projects and total count."""
    total = db.scalar(select(func.count()).select_from(Project)) or 0
    items = list(
        db.scalars(
            select(Project)
            .order_by(Project.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def get_project(db: Session, project_id: uuid.UUID) -> Project:
    """Fetch a project by UUID or raise NotFoundError."""
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project", str(project_id))
    return project


def update_project(db: Session, project_id: uuid.UUID, payload: ProjectUpdate) -> Project:
    """Partially update an existing project."""
    project = get_project(db, project_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project_id: uuid.UUID) -> None:
    """Delete a project and its cascaded child records."""
    project = get_project(db, project_id)
    db.delete(project)
    db.commit()
