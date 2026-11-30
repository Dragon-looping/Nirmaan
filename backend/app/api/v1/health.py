"""Health check endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import AppSettings, DBSession
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def health_check(db: DBSession, settings: AppSettings) -> HealthResponse:
    """Verify application readiness and SQLite database connectivity."""
    db.execute(text("SELECT 1"))
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database="connected",
        timestamp=datetime.now(timezone.utc),
    )
