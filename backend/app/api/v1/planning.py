"""Phase 05 API routes: Team, Role Allocation, Tasks, Sprint Planner, Prompt Studio, and Repo Scaffold."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, Response, status

from app.api.deps import ConfiguredAIProvider, CurrentProject, DBSession
from app.schemas.common import ErrorResponse
from app.schemas.phase5 import (
    DetailedTaskResponse,
    PromptItem,
    PromptStudioResponse,
    PromptUpdateRequest,
    RoleAllocationResponse,
    RoleReassignRequest,
    ScaffoldGenerateResponse,
    SprintScheduleConfig,
    SprintScheduleResponse,
    SprintScheduleUpdateRequest,
    TaskCreate,
    TaskGenerateRequest,
    TaskUpdate,
    TeamMemberCreate,
    TeamMemberResponse,
    TeamMemberUpdate,
)
from app.services import (
    prompt_service,
    role_allocation_service,
    scaffold_service,
    sprint_service,
    task_service,
    team_service,
)
from app.utils.exceptions import NotFoundError

router = APIRouter(tags=["Team & Development Intelligence"])


# --- Team Management ---


@router.get(
    "/projects/{project_id}/team",
    response_model=list[TeamMemberResponse],
    summary="List project team members",
)
def list_team(project: CurrentProject, db: DBSession) -> list[TeamMemberResponse]:
    return team_service.list_team_members(db, project)


@router.post(
    "/projects/{project_id}/team",
    response_model=TeamMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a team member",
)
def add_team_member(
    project: CurrentProject,
    payload: TeamMemberCreate,
    db: DBSession,
) -> TeamMemberResponse:
    return team_service.create_team_member(db, project, payload)


@router.patch(
    "/projects/{project_id}/team/{member_id}",
    response_model=TeamMemberResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Update a team member",
)
def update_team_member(
    project: CurrentProject,
    member_id: uuid.UUID,
    payload: TeamMemberUpdate,
    db: DBSession,
) -> TeamMemberResponse:
    return team_service.update_team_member(db, project, member_id, payload)


@router.delete(
    "/projects/{project_id}/team/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Remove a team member",
)
def delete_team_member(
    project: CurrentProject,
    member_id: uuid.UUID,
    db: DBSession,
) -> Response:
    team_service.delete_team_member(db, project, member_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/projects/{project_id}/team/allocate",
    response_model=RoleAllocationResponse,
    summary="Run skill-based role allocation",
)
def allocate_team_roles(
    project: CurrentProject,
    db: DBSession,
) -> RoleAllocationResponse:
    return role_allocation_service.allocate_roles(db, project)


@router.get(
    "/projects/{project_id}/team/allocation",
    response_model=RoleAllocationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get saved role allocation",
)
def get_team_allocation(
    project: CurrentProject,
    db: DBSession,
) -> RoleAllocationResponse:
    saved = role_allocation_service.get_saved_allocation(db, project)
    if saved is None:
        raise NotFoundError("RoleAllocation", str(project.id))
    return saved


@router.put(
    "/projects/{project_id}/team/assign",
    response_model=TeamMemberResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Manually reassign a team member's role",
)
def reassign_team_role(
    project: CurrentProject,
    payload: RoleReassignRequest,
    db: DBSession,
) -> TeamMemberResponse:
    role_allocation_service.reassign_member_role(db, project, payload.member_id, payload.role)
    members = team_service.list_team_members(db, project)
    match = next((m for m in members if m.id == payload.member_id), None)
    if match is None:
        raise NotFoundError("TeamMember", str(payload.member_id))
    return match


# --- Task Planner ---


@router.get(
    "/projects/{project_id}/tasks",
    response_model=list[DetailedTaskResponse],
    summary="List project tasks",
)
def list_tasks(project: CurrentProject, db: DBSession) -> list[DetailedTaskResponse]:
    return task_service.list_tasks(db, project)


@router.post(
    "/projects/{project_id}/tasks/generate",
    response_model=list[DetailedTaskResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Generate traceable tasks from blueprint",
)
def generate_tasks(
    project: CurrentProject,
    payload: TaskGenerateRequest,
    db: DBSession,
    provider: ConfiguredAIProvider,
) -> list[DetailedTaskResponse]:
    return task_service.generate_tasks_from_blueprint(db, project, payload, provider)


@router.post(
    "/projects/{project_id}/tasks",
    response_model=DetailedTaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom task",
)
def create_task(
    project: CurrentProject,
    payload: TaskCreate,
    db: DBSession,
) -> DetailedTaskResponse:
    return task_service.create_task(db, project, payload)


@router.patch(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=DetailedTaskResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update a task",
)
def update_task(
    project: CurrentProject,
    task_id: uuid.UUID,
    payload: TaskUpdate,
    db: DBSession,
) -> DetailedTaskResponse:
    return task_service.update_task(db, project, task_id, payload)


@router.delete(
    "/projects/{project_id}/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Delete a task",
)
def delete_task(
    project: CurrentProject,
    task_id: uuid.UUID,
    db: DBSession,
) -> Response:
    task_service.delete_task(db, project, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 24-Hour Sprint Planner ---


@router.get(
    "/projects/{project_id}/sprints",
    response_model=SprintScheduleResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get saved sprint schedule",
)
def get_sprint_schedule(
    project: CurrentProject,
    db: DBSession,
) -> SprintScheduleResponse:
    return sprint_service.get_saved_sprint_schedule(db, project)


@router.post(
    "/projects/{project_id}/sprints",
    response_model=SprintScheduleResponse,
    summary="Generate deterministic 24-hour sprint schedule",
)
def plan_sprints(
    project: CurrentProject,
    payload: SprintScheduleConfig,
    db: DBSession,
) -> SprintScheduleResponse:
    return sprint_service.generate_sprint_schedule(db, project, payload)


@router.put(
    "/projects/{project_id}/sprints",
    response_model=SprintScheduleResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Save manual sprint schedule adjustments",
)
def update_sprints(
    project: CurrentProject,
    payload: SprintScheduleUpdateRequest,
    db: DBSession,
) -> SprintScheduleResponse:
    return sprint_service.update_sprint_schedule(db, project, payload)


# --- Antigravity Prompt Studio ---


@router.get(
    "/projects/{project_id}/prompts",
    response_model=PromptStudioResponse,
    summary="List generated Antigravity prompts",
)
def list_prompts(
    project: CurrentProject,
    db: DBSession,
) -> PromptStudioResponse:
    return prompt_service.list_prompts(db, project)


@router.post(
    "/projects/{project_id}/prompts",
    response_model=PromptStudioResponse,
    summary="Generate blueprint-grounded Antigravity prompts",
)
def generate_prompts(
    project: CurrentProject,
    db: DBSession,
    provider: ConfiguredAIProvider,
    task_id: uuid.UUID | None = Query(default=None),
) -> PromptStudioResponse:
    return prompt_service.generate_prompts(db, project, provider, task_id=task_id)


@router.put(
    "/projects/{project_id}/prompts/{prompt_id}",
    response_model=PromptItem,
    responses={404: {"model": ErrorResponse}},
    summary="Edit a generated prompt",
)
def update_prompt(
    project: CurrentProject,
    prompt_id: str,
    payload: PromptUpdateRequest,
    db: DBSession,
) -> PromptItem:
    return prompt_service.update_prompt(db, project, prompt_id, payload)


@router.get(
    "/projects/{project_id}/prompts/export",
    summary="Export all prompts as Markdown",
)
def export_prompts_markdown(
    project: CurrentProject,
    db: DBSession,
) -> Response:
    md = prompt_service.export_prompts_markdown(db, project)
    filename = f"{project.slug or 'blueprint'}-prompts.md"
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- Repository Scaffold & ZIP Export ---


@router.post(
    "/projects/{project_id}/repository",
    response_model=ScaffoldGenerateResponse,
    summary="Generate repository starter files from blueprint",
)
def generate_repository_scaffold(
    project: CurrentProject,
    db: DBSession,
) -> ScaffoldGenerateResponse:
    return scaffold_service.generate_scaffold(db, project)


@router.get(
    "/projects/{project_id}/repository/zip",
    summary="Download generated repository scaffold as ZIP",
)
def download_repository_zip(
    project: CurrentProject,
    db: DBSession,
) -> Response:
    zip_bytes, filename = scaffold_service.build_scaffold_zip(db, project)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/projects/{project_id}/export",
    summary="Export project repository scaffold ZIP",
)
def export_project_zip(
    project: CurrentProject,
    db: DBSession,
) -> Response:
    zip_bytes, filename = scaffold_service.build_scaffold_zip(db, project)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
