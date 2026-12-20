"""Application error types mapped to HTTP responses."""

from typing import Any


class AppError(Exception):
    """Base application error."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "app_error",
        status_code: int = 400,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", *, details: Any = None) -> None:
        super().__init__(
            message,
            code="not_found",
            status_code=404,
            details=details,
        )


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict", *, details: Any = None) -> None:
        super().__init__(
            message,
            code="conflict",
            status_code=409,
            details=details,
        )


class ValidationAppError(AppError):
    def __init__(self, message: str = "Validation failed", *, details: Any = None) -> None:
        super().__init__(
            message,
            code="validation_error",
            status_code=422,
            details=details,
        )


class UnauthorizedError(AppError):
    """Missing or invalid administrative credentials (generic; do not leak why)."""

    def __init__(self, message: str = "Administrative authorization required") -> None:
        super().__init__(
            message,
            code="unauthorized",
            status_code=401,
        )
