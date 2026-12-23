"""Domain-specific exception classes for consistent API error responses."""

from __future__ import annotations

from fastapi import HTTPException, status


class ReportGenieError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "BAD_REQUEST"

    def __init__(self, message: str, error_code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code
        if status_code:
            self.status_code = status_code


class NotFoundError(ReportGenieError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "NOT_FOUND"


class PermissionDeniedError(ReportGenieError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "PERMISSION_DENIED"


class ValidationFailureError(ReportGenieError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "VALIDATION_ERROR"


class ConnectorError(ReportGenieError):
    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "CONNECTOR_ERROR"


class SafeQueryViolationError(ReportGenieError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "UNSAFE_QUERY"


def raise_http_from_domain(exc: ReportGenieError) -> None:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.error_code, "message": exc.message},
    )
