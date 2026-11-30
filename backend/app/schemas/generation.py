"""Pydantic schemas for AI generation, validation, planning, and export contracts."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    ArtifactType,
    DiagramType,
    ExportFormat,
    ExportStatus,
    JobStatus,
    JobType,
    TaskPriority,
    TaskStatus,
    ValidationStatus,
)


class GenerationJobResponse(BaseModel):
    """Asynchronous generation job state."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    job_type: JobType
    status: JobStatus
    progress_percent: int = Field(..., ge=0, le=100)
    current_step: str | None
    error_message: str | None
    result_payload: dict[str, Any] | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AnalyzeProjectRequest(BaseModel):
    """Request to analyze project inputs into a structured specification."""

    input_ids: list[uuid.UUID] | None = None
    focus_areas: list[str] = Field(default_factory=list)
    override_stack: dict[str, Any] | None = None


class BlueprintGenerateRequest(BaseModel):
    """Request to generate architecture blueprint, diagrams, and API contracts."""

    specification_id: uuid.UUID | None = None
    include_diagrams: list[DiagramType] = Field(
        default_factory=lambda: [DiagramType.SYSTEM_ARCHITECTURE, DiagramType.ERD]
    )
    include_api_contracts: bool = True


class ArtifactResponse(BaseModel):
    """Generated artifact record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    artifact_type: ArtifactType
    name: str
    format: str
    content: str | None
    structured_data: dict[str, Any] | None
    version: int
    created_at: datetime
    updated_at: datetime


class DiagramResponse(BaseModel):
    """Generated diagram record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    diagram_type: DiagramType
    title: str
    notation: str
    source: str
    metadata_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class APIContractResponse(BaseModel):
    """Generated API contract record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    method: str
    path: str
    summary: str | None
    request_schema: dict[str, Any] | None
    response_schema: dict[str, Any] | None
    status_codes: list[int]
    created_at: datetime
    updated_at: datetime


class ArtifactBundleResponse(BaseModel):
    """Combined artifacts, diagrams, and API contracts for a project."""

    project_id: uuid.UUID
    artifacts: list[ArtifactResponse]
    diagrams: list[DiagramResponse]
    api_contracts: list[APIContractResponse]


class ValidationRequest(BaseModel):
    """Request to validate project architecture and contracts."""

    strict_mode: bool = False
    checks: list[str] = Field(default_factory=list)


class ValidationFinding(BaseModel):
    """Single validation or evaluation finding."""

    severity: str = Field(..., examples=["info", "warning", "error"])
    category: str
    message: str
    recommendation: str | None = None


class ValidationReportResponse(BaseModel):
    """Architecture validation report."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    report_type: str
    status: ValidationStatus
    score: float | None
    summary: str | None
    findings: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


class RepositoryGenerateRequest(BaseModel):
    """Request to generate repository scaffold structure and starter files."""

    include_tests: bool = True
    include_docker: bool = True
    package_manager: str | None = Field(default=None, max_length=50)


class PromptGenerateRequest(BaseModel):
    """Request to generate implementation prompts for coding agents."""

    target_tool: str = Field(default="codex", max_length=50)
    granularity: str = Field(default="module", max_length=50)


class TeamMemberInput(BaseModel):
    """Team member definition for sprint planning."""

    name: str = Field(..., min_length=1, max_length=150)
    role: str = Field(..., min_length=1, max_length=100)
    email: str | None = None
    skills: list[str] = Field(default_factory=list)
    capacity_hours_per_sprint: int = Field(default=40, ge=1, le=200)


class SprintPlanRequest(BaseModel):
    """Request to generate sprint plan and tasks."""

    sprint_count: int = Field(default=2, ge=1, le=24)
    sprint_duration_days: int = Field(default=14, ge=1, le=60)
    team_members: list[TeamMemberInput] = Field(default_factory=list)


class TaskResponse(BaseModel):
    """Planned task record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    assignee_id: uuid.UUID | None
    sprint_number: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    story_points: int | None
    acceptance_criteria: list[str]
    created_at: datetime
    updated_at: datetime


class SprintPlanResponse(BaseModel):
    """Sprint plan summary and tasks."""

    project_id: uuid.UUID
    tasks: list[TaskResponse]


class JudgeEvaluateRequest(BaseModel):
    """Request to run hackathon/judge rubric evaluation on a project."""

    rubric_name: str = Field(default="standard-hackathon", max_length=100)
    criteria: list[str] = Field(default_factory=list)


class JudgeEvaluationResponse(BaseModel):
    """Judge evaluation output."""

    project_id: uuid.UUID
    report: ValidationReportResponse


class DeploymentBlueprintRequest(BaseModel):
    """Request to generate deployment topology and IaC/CI recommendations."""

    target_platform: str = Field(default="docker-compose", max_length=100)
    environment: str = Field(default="production", max_length=50)


class DeploymentBlueprintResponse(BaseModel):
    """Deployment blueprint artifact response."""

    project_id: uuid.UUID
    artifact: ArtifactResponse


class ExportRequest(BaseModel):
    """Request to export project blueprint bundle."""

    export_format: ExportFormat = ExportFormat.ZIP
    include_diagrams: bool = True
    include_prompts: bool = True


class ExportResponse(BaseModel):
    """Export record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    export_format: ExportFormat
    status: ExportStatus
    file_path: str | None
    file_size_bytes: int | None
    checksum: str | None
    created_at: datetime
    updated_at: datetime
