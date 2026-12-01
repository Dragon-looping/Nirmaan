"""Pydantic v2 schemas for Phase 05: Team, Tasks, Sprint Planner, Prompts, and Scaffold."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TaskPriority, TaskStatus

SUPPORTED_ROLES = [
    "Frontend Developer",
    "Backend Developer",
    "AI/ML Engineer",
    "Database Engineer",
    "UI/UX Designer",
    "DevOps Engineer",
    "Full-stack Developer",
    "Project Lead",
]


class TeamMemberCreate(BaseModel):
    """Payload to add a team member to a project."""

    name: str = Field(..., min_length=1, max_length=150)
    role: str = Field(..., min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    skills: list[str] = Field(default_factory=list)
    experience_level: str = Field(default="intermediate", max_length=32)
    preferred_technologies: list[str] = Field(default_factory=list)
    availability_hours: int = Field(default=24, ge=1, le=200)
    capacity_hours_per_sprint: int = Field(default=40, ge=1, le=200)


class TeamMemberUpdate(BaseModel):
    """Payload to update an existing team member."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    role: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    skills: list[str] | None = None
    experience_level: str | None = Field(default=None, max_length=32)
    preferred_technologies: list[str] | None = None
    availability_hours: int | None = Field(default=None, ge=1, le=200)
    capacity_hours_per_sprint: int | None = Field(default=None, ge=1, le=200)


class TeamMemberResponse(BaseModel):
    """Team member with live workload summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    role: str
    email: str | None
    skills: list[str]
    experience_level: str
    preferred_technologies: list[str]
    availability_hours: int
    capacity_hours_per_sprint: int
    assigned_task_count: int = 0
    workload_hours: float = 0.0
    created_at: datetime
    updated_at: datetime


class RoleRecommendation(BaseModel):
    """Advisory role and component allocation for one team member."""

    member_id: uuid.UUID
    member_name: str
    recommended_role: str
    matched_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    assigned_components: list[str] = Field(default_factory=list)
    expected_workload_hours: float = 0.0
    skill_gaps: list[str] = Field(default_factory=list)
    why_selected: str


class RoleAllocationResponse(BaseModel):
    """Complete advisory role allocation for a project team."""

    project_id: uuid.UUID
    recommendations: list[RoleRecommendation] = Field(default_factory=list)
    unassigned_components: list[str] = Field(default_factory=list)
    summary: str = ""


class RoleReassignRequest(BaseModel):
    """Manual role override for a team member."""

    member_id: uuid.UUID
    role: str = Field(..., min_length=1, max_length=100)


class TaskCreate(BaseModel):
    """Payload to create a custom task."""

    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = None
    assignee_id: uuid.UUID | None = None
    related_component: str | None = Field(default=None, max_length=120)
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.BACKLOG
    estimated_hours: float = Field(default=2.0, ge=0.25, le=100.0)
    complexity: str = Field(default="medium", max_length=24)
    dependencies: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    recommended_tools: list[str] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    """Payload to edit a task, reassign, or change status/dependencies."""

    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    assignee_id: uuid.UUID | None = None
    clear_assignee: bool = False
    related_component: str | None = Field(default=None, max_length=120)
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    estimated_hours: float | None = Field(default=None, ge=0.25, le=100.0)
    complexity: str | None = Field(default=None, max_length=24)
    dependencies: list[str] | None = None
    acceptance_criteria: list[str] | None = None
    recommended_tools: list[str] | None = None


class DetailedTaskResponse(BaseModel):
    """Full task representation for Task Planner and Sprint Planner."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    assignee_id: uuid.UUID | None
    assignee_name: str | None = None
    sprint_number: int
    task_key: str | None
    title: str
    description: str | None
    related_component: str | None
    status: TaskStatus
    priority: TaskPriority
    estimated_hours: float
    complexity: str
    dependencies: list[str]
    recommended_tools: list[str]
    start_hour: float | None
    end_hour: float | None
    is_critical: bool
    acceptance_criteria: list[str]
    created_at: datetime
    updated_at: datetime


class TaskGenerateRequest(BaseModel):
    """Request to decompose blueprint artifacts into traceable tasks."""

    regenerate: bool = True
    auto_assign: bool = True


class SprintScheduleConfig(BaseModel):
    """Configurable parameters for 24-hour hackathon sprint scheduling."""

    duration_hours: float = Field(default=24.0, ge=4.0, le=168.0)
    start_time: str = Field(default="09:00", max_length=32)
    buffer_percent: float = Field(default=10.0, ge=0.0, le=40.0)
    include_checkpoints: bool = True


class SprintSlot(BaseModel):
    """Scheduled task slot in the sprint timeline."""

    task_id: uuid.UUID
    task_key: str
    title: str
    assignee_id: uuid.UUID | None = None
    assignee_name: str = "Unassigned"
    related_component: str | None = None
    start_hour: float
    end_hour: float
    duration_hours: float
    dependencies: list[str] = Field(default_factory=list)
    is_critical: bool = False
    status: TaskStatus = TaskStatus.BACKLOG


class SprintMilestone(BaseModel):
    """Hackathon phase milestone or integration checkpoint."""

    name: str
    start_hour: float
    end_hour: float
    kind: str = "phase"
    description: str


class SprintScheduleResponse(BaseModel):
    """Complete deterministic 24-hour sprint schedule."""

    project_id: uuid.UUID
    duration_hours: float
    start_time: str
    buffer_hours: float
    total_scheduled_hours: float
    critical_path_hours: float
    critical_path_task_keys: list[str] = Field(default_factory=list)
    slots: list[SprintSlot] = Field(default_factory=list)
    milestones: list[SprintMilestone] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    bottlenecks: list[str] = Field(default_factory=list)


class SprintSlotOverride(BaseModel):
    """Manual adjustment to a task's scheduled window."""

    task_id: uuid.UUID
    start_hour: float = Field(..., ge=0.0)
    end_hour: float = Field(..., gt=0.0)
    assignee_id: uuid.UUID | None = None


class SprintScheduleUpdateRequest(BaseModel):
    """Request to persist manual sprint schedule adjustments."""

    slots: list[SprintSlotOverride] = Field(default_factory=list)


class PromptItem(BaseModel):
    """Structured Antigravity prompt grounded in project blueprint data."""

    id: str
    category: str
    title: str
    developer_role: str
    related_components: list[str] = Field(default_factory=list)
    related_task_id: str | None = None
    expected_files: list[str] = Field(default_factory=list)
    content: str
    updated_at: datetime | None = None


class PromptStudioResponse(BaseModel):
    """All generated prompts for a project."""

    project_id: uuid.UUID
    prompts: list[PromptItem] = Field(default_factory=list)


class PromptUpdateRequest(BaseModel):
    """Request to edit a generated prompt."""

    title: str | None = None
    content: str = Field(..., min_length=10)


class ScaffoldFile(BaseModel):
    """Generated starter file in the repository scaffold."""

    path: str
    language: str = "text"
    description: str
    related_module: str
    size_bytes: int
    content: str


class ScaffoldGenerateResponse(BaseModel):
    """Generated repository starter files ready for preview and ZIP download."""

    project_id: uuid.UUID
    stack_summary: str
    file_count: int
    total_bytes: int
    files: list[ScaffoldFile] = Field(default_factory=list)
