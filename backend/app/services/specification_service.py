"""Service layer for reading and updating project specifications."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import ProjectStatus
from app.models.project import Project, ProjectSpecification
from app.schemas.project import ProjectSpecificationUpsert
from app.utils.exceptions import NotFoundError


def get_latest_specification(db: Session, project: Project) -> ProjectSpecification:
    """Return the latest specification for a project or raise NotFoundError."""
    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )
    if spec is None:
        raise NotFoundError("ProjectSpecification", str(project.id))
    return spec


def upsert_specification(
    db: Session,
    project: Project,
    payload: ProjectSpecificationUpsert,
) -> ProjectSpecification:
    """Update the latest project specification or create version 1, marking it approved."""
    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )
    approved_payload = {**payload.spec_payload, "approved": True}

    if spec is None:
        spec = ProjectSpecification(
            project_id=project.id,
            version=1,
            title=payload.title,
            problem_statement=payload.problem_statement,
            functional_requirements=payload.functional_requirements,
            non_functional_requirements=payload.non_functional_requirements,
            constraints=payload.constraints,
            tech_stack=payload.tech_stack,
            spec_payload=approved_payload,
        )
    else:
        spec.title = payload.title
        spec.problem_statement = payload.problem_statement
        spec.functional_requirements = payload.functional_requirements
        spec.non_functional_requirements = payload.non_functional_requirements
        spec.constraints = payload.constraints
        spec.tech_stack = payload.tech_stack
        spec.spec_payload = approved_payload

    project.status = ProjectStatus.SPECIFIED
    db.add(spec)
    db.add(project)
    db.commit()
    db.refresh(spec)
    return spec
