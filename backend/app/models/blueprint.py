"""Generated blueprint, diagram, API contract, and validation SQLAlchemy models."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Enum as SAEnum
from sqlalchemy import Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ArtifactType, DiagramType, ValidationStatus

if TYPE_CHECKING:
    from app.models.project import Project


class Artifact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Generated output artifact (blueprint, repo scaffold, prompts, deployment, etc.)."""

    __tablename__ = "artifacts"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    artifact_type: Mapped[ArtifactType] = mapped_column(
        SAEnum(ArtifactType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    format: Mapped[str] = mapped_column(String(50), default="markdown", nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="artifacts")


class Diagram(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Architecture or system diagram (e.g., Mermaid) for a project."""

    __tablename__ = "diagrams"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    diagram_type: Mapped[DiagramType] = mapped_column(
        SAEnum(DiagramType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    notation: Mapped[str] = mapped_column(String(50), default="mermaid", nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    project: Mapped["Project"] = relationship(back_populates="diagrams")


class APIContract(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Generated API endpoint contract belonging to a project blueprint."""

    __tablename__ = "api_contracts"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    request_schema: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    response_schema: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status_codes: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="api_contracts")


class ValidationReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Architecture validation or judge evaluation report for a project."""

    __tablename__ = "validation_reports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_type: Mapped[str] = mapped_column(String(50), default="architecture", nullable=False)
    status: Mapped[ValidationStatus] = mapped_column(
        SAEnum(ValidationStatus, native_enum=False, length=24),
        default=ValidationStatus.PENDING,
        nullable=False,
        index=True,
    )
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="validation_reports")
