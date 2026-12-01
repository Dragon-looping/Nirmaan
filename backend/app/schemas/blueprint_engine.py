"""Structured Pydantic v2 schemas for the Phase 04 Blueprint Generation Engine."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ValidationStatus


class ArchitectureComponentType(str, Enum):
    FRONTEND = "frontend"
    BACKEND = "backend"
    API_GATEWAY = "api_gateway"
    AUTHENTICATION = "authentication"
    DATABASE = "database"
    AI_ML_SERVICE = "ai_ml_service"
    EXTERNAL_INTEGRATION = "external_integration"
    STORAGE = "storage"
    QUEUE = "queue"
    MONITORING = "monitoring"


class CanvasKind(str, Enum):
    CLIENT = "client"
    SERVICE = "service"
    STORAGE = "storage"
    WORKER = "worker"


def map_component_to_canvas_kind(component_type: ArchitectureComponentType) -> CanvasKind:
    """Map detailed architecture component type to React Flow canvas kind."""
    if component_type == ArchitectureComponentType.FRONTEND:
        return CanvasKind.CLIENT
    if component_type in {
        ArchitectureComponentType.DATABASE,
        ArchitectureComponentType.STORAGE,
    }:
        return CanvasKind.STORAGE
    if component_type in {
        ArchitectureComponentType.QUEUE,
        ArchitectureComponentType.AI_ML_SERVICE,
        ArchitectureComponentType.MONITORING,
    }:
        return CanvasKind.WORKER
    return CanvasKind.SERVICE


class ArchitectureNode(BaseModel):
    """Canonical architecture service/component node."""

    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    component_type: ArchitectureComponentType
    kind: CanvasKind | None = None
    description: str = Field(..., min_length=1)
    technology: str = Field(..., min_length=1, max_length=120)
    responsibilities: list[str] = Field(default_factory=list)
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    x: float = 0.0
    y: float = 0.0


class ArchitectureConnection(BaseModel):
    """Directed connection between two architecture nodes."""

    id: str = Field(..., min_length=1, max_length=80)
    source: str = Field(..., min_length=1, max_length=64)
    target: str = Field(..., min_length=1, max_length=64)
    relationship_type: str = Field(..., min_length=1, max_length=64)
    description: str = Field(..., min_length=1)


class ArchitectureGraph(BaseModel):
    """Canonical architecture graph shared by canvas, previews, and Mermaid export."""

    nodes: list[ArchitectureNode] = Field(default_factory=list)
    connections: list[ArchitectureConnection] = Field(default_factory=list)
    rationale: str | None = None


class DatabaseColumn(BaseModel):
    """Column definition within a generated database table."""

    name: str = Field(..., min_length=1, max_length=80)
    data_type: str = Field(..., min_length=1, max_length=80)
    primary_key: bool = False
    nullable: bool = True
    unique: bool = False
    default: str | None = None
    description: str | None = None


class DatabaseForeignKey(BaseModel):
    """Foreign key constraint referencing another table column."""

    column: str = Field(..., min_length=1, max_length=80)
    references_table: str = Field(..., min_length=1, max_length=80)
    references_column: str = Field(..., min_length=1, max_length=80)
    on_delete: str = "CASCADE"


class DatabaseRelationship(BaseModel):
    """Entity relationship between two tables."""

    source_table: str = Field(..., min_length=1, max_length=80)
    source_column: str = Field(..., min_length=1, max_length=80)
    target_table: str = Field(..., min_length=1, max_length=80)
    target_column: str = Field(..., min_length=1, max_length=80)
    cardinality: str = Field(..., min_length=1, max_length=32)


class DatabaseTable(BaseModel):
    """Generated database table definition."""

    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(..., min_length=1)
    columns: list[DatabaseColumn] = Field(default_factory=list)
    foreign_keys: list[DatabaseForeignKey] = Field(default_factory=list)
    indexes: list[str] = Field(default_factory=list)


class DatabaseSchemaDesign(BaseModel):
    """Complete generated database schema and relationships."""

    dialect: str = "PostgreSQL"
    tables: list[DatabaseTable] = Field(default_factory=list)
    relationships: list[DatabaseRelationship] = Field(default_factory=list)


class GeneratedAPIEndpoint(BaseModel):
    """Implementation-ready REST API contract."""

    id: str = Field(..., min_length=1, max_length=80)
    method: str = Field(..., min_length=3, max_length=10)
    path: str = Field(..., min_length=1, max_length=255)
    summary: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    auth_required: bool = True
    path_params: list[dict[str, Any]] = Field(default_factory=list)
    query_params: list[dict[str, Any]] = Field(default_factory=list)
    request_schema: dict[str, Any] | None = None
    response_schema: dict[str, Any] = Field(default_factory=dict)
    success_status: int = 200
    error_responses: list[dict[str, Any]] = Field(default_factory=list)
    related_service_id: str = Field(..., min_length=1, max_length=64)


class APIContractSet(BaseModel):
    """Collection of generated API contracts."""

    endpoints: list[GeneratedAPIEndpoint] = Field(default_factory=list)


class RepositoryEntry(BaseModel):
    """File or directory in the generated repository plan."""

    name: str = Field(..., min_length=1, max_length=120)
    path: str = Field(..., min_length=1, max_length=300)
    entry_type: str = Field(..., pattern="^(file|directory)$")
    description: str = Field(..., min_length=1)
    related_module: str = Field(..., min_length=1, max_length=120)
    responsibility: str = Field(..., min_length=1)
    content: str | None = None


class RepositoryStructure(BaseModel):
    """Generated repository structure tailored to the selected stack."""

    stack_summary: str = Field(..., min_length=1)
    entries: list[RepositoryEntry] = Field(default_factory=list)


class TechnologyRecommendation(BaseModel):
    """Justified technology selection for an architecture component."""

    technology: str = Field(..., min_length=1, max_length=120)
    category: str = Field(..., min_length=1, max_length=80)
    reason: str = Field(..., min_length=1)
    alternatives: list[str] = Field(default_factory=list)
    trade_offs: str = Field(..., min_length=1)
    related_component_id: str = Field(..., min_length=1, max_length=64)


class TechnologyStackPlan(BaseModel):
    """Complete technology recommendations for the blueprint."""

    recommendations: list[TechnologyRecommendation] = Field(default_factory=list)


class CrossArtifactFinding(BaseModel):
    """Single cross-artifact validation finding."""

    severity: str = Field(..., pattern="^(error|warning|suggestion)$")
    category: str
    message: str
    affected_artifact: str
    suggested_correction: str | None = None


class CrossArtifactValidationReport(BaseModel):
    """Cross-artifact consistency validation report."""

    status: ValidationStatus
    score: float = Field(..., ge=0.0, le=100.0)
    summary: str
    errors: list[CrossArtifactFinding] = Field(default_factory=list)
    warnings: list[CrossArtifactFinding] = Field(default_factory=list)
    suggestions: list[CrossArtifactFinding] = Field(default_factory=list)
    affected_artifacts: list[str] = Field(default_factory=list)


class ArchitectureUpdateRequest(BaseModel):
    """Request to persist edited architecture nodes/connections from the canvas."""

    nodes: list[ArchitectureNode] = Field(default_factory=list)
    connections: list[ArchitectureConnection] = Field(default_factory=list)


class BlueprintResponse(BaseModel):
    """Complete persisted blueprint retrieved for a project."""

    project_id: uuid.UUID
    specification_id: uuid.UUID | None = None
    architecture: ArchitectureGraph
    database_schema: DatabaseSchemaDesign
    api_contracts: list[GeneratedAPIEndpoint] = Field(default_factory=list)
    repository: RepositoryStructure
    technology_stack: TechnologyStackPlan
    validation: CrossArtifactValidationReport | None = None
    mermaid_architecture: str = ""
    mermaid_erd: str = ""
    updated_at: datetime | None = None
