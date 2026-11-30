"""Shared Pydantic schemas for health, pagination, and structured errors."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured error payload returned by global exception handlers."""

    code: str
    message: str
    details: Any = None
    timestamp: datetime
    path: str | None = None


class ErrorResponse(BaseModel):
    """Top-level error envelope."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., examples=["ok"])
    service: str
    version: str
    environment: str
    database: str = Field(..., examples=["connected"])
    timestamp: datetime


class PaginationMeta(BaseModel):
    """Pagination metadata for list endpoints."""

    total: int
    limit: int
    offset: int
