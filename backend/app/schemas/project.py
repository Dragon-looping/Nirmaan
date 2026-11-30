"""Pydantic schemas for projects, inputs, and specifications."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import InputType, ProjectStatus


class ProjectCreate(BaseModel):
    """Payload to create a new project."""

    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    target_stack: dict[str, Any] | None = None


class ProjectUpdate(BaseModel):
    """Payload to update an existing project."""

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    status: ProjectStatus | None = None
    target_stack: dict[str, Any] | None = None


class ProjectResponse(BaseModel):
    """Project representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    status: ProjectStatus
    target_stack: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    """Paginated list of projects."""

    items: list[ProjectResponse]
    total: int
    limit: int
    offset: int


class ProjectInputTextCreate(BaseModel):
    """Payload to attach raw text input to a project."""

    source_name: str | None = Field(default="manual-input", max_length=255)
    raw_text: str = Field(..., min_length=10, max_length=100000)


class ProjectInputResponse(BaseModel):
    """Stored project input metadata and extracted content."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    input_type: InputType
    source_name: str | None
    raw_text: str | None
    file_path: str | None
    mime_type: str | None
    file_size_bytes: int | None
    extracted_text: str | None
    created_at: datetime
    updated_at: datetime


class ProjectSpecificationUpsert(BaseModel):
    """Payload to create or update a project specification."""

    title: str = Field(..., min_length=2, max_length=255)
    problem_statement: str | None = None
    functional_requirements: list[Any] = Field(default_factory=list)
    non_functional_requirements: list[Any] = Field(default_factory=list)
    constraints: list[Any] = Field(default_factory=list)
    tech_stack: dict[str, Any] = Field(default_factory=dict)
    spec_payload: dict[str, Any] = Field(default_factory=dict)


class ProjectSpecificationResponse(BaseModel):
    """Structured project specification."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    version: int
    title: str
    problem_statement: str | None
    functional_requirements: list[Any]
    non_functional_requirements: list[Any]
    constraints: list[Any]
    tech_stack: dict[str, Any]
    spec_payload: dict[str, Any]
    created_at: datetime
    updated_at: datetime
