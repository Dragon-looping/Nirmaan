"""Centralized application exceptions and FastAPI exception handlers."""

from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Base domain exception for NIRMAAN."""

    def __init__(
        self,
        message: str,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundError(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            message=f"{resource} '{identifier}' not found.",
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "identifier": identifier},
        )


class ConflictError(AppException):
    """Raised when an operation conflicts with existing resource state."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(
            message=message,
            code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class NotImplementedFeatureError(AppException):
    """Raised for endpoints whose AI/generator logic is scheduled for a later phase."""

    def __init__(self, feature: str) -> None:
        super().__init__(
            message=f"{feature} is not implemented in the foundation phase.",
            code="NOT_IMPLEMENTED",
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            details={"feature": feature},
        )


class InvalidUploadError(AppException):
    """Raised when an uploaded file fails validation (extension, MIME, empty)."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(
            message=message,
            code="INVALID_UPLOAD",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class PayloadTooLargeError(AppException):
    """Raised when an uploaded file exceeds the configured size limit."""

    def __init__(self, max_size_mb: int) -> None:
        super().__init__(
            message=f"Uploaded file exceeds the {max_size_mb} MB size limit.",
            code="PAYLOAD_TOO_LARGE",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            details={"max_upload_size_mb": max_size_mb},
        )


class UnprocessablePDFError(AppException):
    """Raised when a PDF cannot be parsed or contains no extractable text."""

    def __init__(self, message: str, code: str = "UNPROCESSABLE_PDF", details: Any = None) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class AIConfigurationError(AppException):
    """Raised when AI provider credentials or configuration are missing."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(
            message=message,
            code="AI_CONFIGURATION_ERROR",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class AIProviderError(AppException):
    """Raised when the upstream AI provider fails, times out, or returns invalid data."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            code="AI_PROVIDER_ERROR",
            status_code=status_code,
            details=details,
        )


def _error_payload(
    code: str,
    message: str,
    details: Any = None,
    path: str | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "path": path,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                path=request.url.path,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                code="VALIDATION_ERROR",
                message="Request validation failed.",
                details=exc.errors(),
                path=request.url.path,
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
                details=None,
                path=request.url.path,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal server error occurred.",
                details=None,
                path=request.url.path,
            ),
        )
