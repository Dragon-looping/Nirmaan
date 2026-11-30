"""Core project, input, and specification SQLAlchemy models."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import InputType, ProjectStatus

if TYPE_CHECKING:
    from app.models.blueprint import APIContract, Artifact, Diagram, ValidationReport
    from app.models.execution import Export, GenerationJob
    from app.models.planning import Task, TeamMember


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level NIRMAAN project entity."""

    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(220), nullable=False, unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(ProjectStatus, native_enum=False, length=32),
        default=ProjectStatus.DRAFT,
        nullable=False,
        index=True,
    )
    target_stack: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    inputs: Mapped[list["ProjectInput"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    specifications: Mapped[list["ProjectSpecification"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    team_members: Mapped[list["TeamMember"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    artifacts: Mapped[list["Artifact"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    diagrams: Mapped[list["Diagram"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    api_contracts: Mapped[list["APIContract"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    validation_reports: Mapped[list["ValidationReport"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    generation_jobs: Mapped[list["GenerationJob"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    exports: Mapped[list["Export"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ProjectInput(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Raw text or PDF input attached to a project."""

    __tablename__ = "project_inputs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    input_type: Mapped[InputType] = mapped_column(
        SAEnum(InputType, native_enum=False, length=16),
        nullable=False,
    )
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped["Project"] = relationship(back_populates="inputs")


class ProjectSpecification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured specification derived from project inputs."""

    __tablename__ = "project_specifications"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_statement: Mapped[str | None] = mapped_column(Text, nullable=True)
    functional_requirements: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    non_functional_requirements: Mapped[list[Any]] = mapped_column(
        JSON, default=list, nullable=False
    )
    constraints: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    tech_stack: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    spec_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="specifications")
