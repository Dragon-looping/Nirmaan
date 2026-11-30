"""Async generation job and export SQLAlchemy models."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime
from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ExportFormat, ExportStatus, JobStatus, JobType

if TYPE_CHECKING:
    from app.models.project import Project


class GenerationJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks asynchronous AI analysis and generation workflows."""

    __tablename__ = "generation_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_type: Mapped[JobType] = mapped_column(
        SAEnum(JobType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, native_enum=False, length=24),
        default=JobStatus.QUEUED,
        nullable=False,
        index=True,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_step: Mapped[str | None] = mapped_column(String(200), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["Project"] = relationship(back_populates="generation_jobs")


class Export(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Exported project bundle or document."""

    __tablename__ = "exports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    export_format: Mapped[ExportFormat] = mapped_column(
        SAEnum(ExportFormat, native_enum=False, length=24),
        nullable=False,
    )
    status: Mapped[ExportStatus] = mapped_column(
        SAEnum(ExportStatus, native_enum=False, length=24),
        default=ExportStatus.PENDING,
        nullable=False,
        index=True,
    )
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)

    project: Mapped["Project"] = relationship(back_populates="exports")
