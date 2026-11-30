"""FastAPI dependency injection helpers."""

import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.models.project import Project
from app.services import project_service

DBSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_project_or_404(project_id: uuid.UUID, db: DBSession) -> Project:
    """Resolve a project by UUID or raise NotFoundError."""
    return project_service.get_project(db, project_id)


CurrentProject = Annotated[Project, Depends(get_project_or_404)]
