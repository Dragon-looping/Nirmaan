"""Team and sprint planning SQLAlchemy models."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum
from sqlalchemy import Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import TaskPriority, TaskStatus

if TYPE_CHECKING:
    from app.models.project import Project


class TeamMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Team member or role assigned to a project."""

    __tablename__ = "team_members"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    experience_level: Mapped[str] = mapped_column(
        String(32), default="intermediate", nullable=False
    )
    preferred_technologies: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    availability_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    capacity_hours_per_sprint: Mapped[int] = mapped_column(Integer, default=40, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="team_members")
    tasks: Mapped[list["Task"]] = relationship(back_populates="assignee")


class Task(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sprint or implementation task for a project."""

    __tablename__ = "tasks"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("team_members.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sprint_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True)
    task_key: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_component: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus, native_enum=False, length=24),
        default=TaskStatus.BACKLOG,
        nullable=False,
        index=True,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        SAEnum(TaskPriority, native_enum=False, length=24),
        default=TaskPriority.MEDIUM,
        nullable=False,
    )
    estimated_hours: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    complexity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    dependencies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    recommended_tools: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    start_hour: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_hour: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_critical: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    story_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    acceptance_criteria: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="tasks")
    assignee: Mapped["TeamMember | None"] = relationship(back_populates="tasks")
