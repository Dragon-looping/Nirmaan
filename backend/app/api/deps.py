"""FastAPI dependency injection helpers."""

import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.ai.providers import get_ai_provider
from app.config import Settings, get_settings
from app.database.session import get_db
from app.models.project import Project
from app.services import project_service

DBSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_ai_provider_dep(settings: AppSettings) -> AIProvider:
    """Resolve the configured AI provider for dependency injection."""
    return get_ai_provider(settings)


def get_project_or_404(project_id: uuid.UUID, db: DBSession) -> Project:
    """Resolve a project by UUID or raise NotFoundError."""
    return project_service.get_project(db, project_id)


CurrentProject = Annotated[Project, Depends(get_project_or_404)]
ConfiguredAIProvider = Annotated[AIProvider, Depends(get_ai_provider_dep)]
