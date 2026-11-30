"""Project CRUD endpoints."""

import uuid

from fastapi import APIRouter, Query, Response, status

from app.api.deps import DBSession
from app.schemas.common import ErrorResponse
from app.schemas.project import (
    ProjectCreate,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorResponse}},
    summary="Create a new project",
)
def create_project(payload: ProjectCreate, db: DBSession) -> ProjectResponse:
    """Create a new NIRMAAN project."""
    project = project_service.create_project(db, payload)
    return ProjectResponse.model_validate(project)


@router.get(
    "",
    response_model=ProjectListResponse,
    summary="List projects",
)
def list_projects(
    db: DBSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ProjectListResponse:
    """List projects with pagination."""
    items, total = project_service.list_projects(db, limit=limit, offset=offset)
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get project by ID",
)
def get_project(project_id: uuid.UUID, db: DBSession) -> ProjectResponse:
    """Retrieve a single project by UUID."""
    project = project_service.get_project(db, project_id)
    return ProjectResponse.model_validate(project)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update a project",
)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    db: DBSession,
) -> ProjectResponse:
    """Update project metadata or status."""
    project = project_service.update_project(db, project_id, payload)
    return ProjectResponse.model_validate(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Delete a project",
)
def delete_project(project_id: uuid.UUID, db: DBSession) -> Response:
    """Delete a project and all associated records."""
    project_service.delete_project(db, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
