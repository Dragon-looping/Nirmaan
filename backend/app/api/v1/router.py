"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.blueprint import router as blueprint_router
from app.api.v1.health import router as health_router
from app.api.v1.planning import router as planning_router
from app.api.v1.projects import router as projects_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(blueprint_router)
api_v1_router.include_router(planning_router)
