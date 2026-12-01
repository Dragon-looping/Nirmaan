"""Shared domain enumerations for database models and API schemas."""

from enum import Enum


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    ANALYZING = "analyzing"
    SPECIFIED = "specified"
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"
    ARCHIVED = "archived"


class InputType(str, Enum):
    TEXT = "text"
    PDF = "pdf"


class TaskStatus(str, Enum):
    BACKLOG = "backlog"
    READY = "ready"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    REVIEW = "review"
    COMPLETED = "completed"
    DONE = "done"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ArtifactType(str, Enum):
    BLUEPRINT = "blueprint"
    REPOSITORY = "repository"
    PROMPT = "prompt"
    DEPLOYMENT = "deployment"
    JUDGE_EVALUATION = "judge_evaluation"
    OTHER = "other"


class DiagramType(str, Enum):
    SYSTEM_ARCHITECTURE = "system_architecture"
    ERD = "erd"
    SEQUENCE = "sequence"
    DEPLOYMENT = "deployment"
    FLOWCHART = "flowchart"


class ValidationStatus(str, Enum):
    PENDING = "pending"
    PASSED = "passed"
    WARNINGS = "warnings"
    FAILED = "failed"


class JobType(str, Enum):
    ANALYZE = "analyze"
    SPECIFICATION = "specification"
    BLUEPRINT = "blueprint"
    VALIDATE = "validate"
    REPOSITORY = "repository"
    PROMPTS = "prompts"
    SPRINTS = "sprints"
    EVALUATE = "evaluate"
    DEPLOYMENT = "deployment"
    EXPORT = "export"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExportFormat(str, Enum):
    ZIP = "zip"
    MARKDOWN = "markdown"
    JSON = "json"
    PDF = "pdf"


class ExportStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
