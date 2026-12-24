"""API-layer errors mapped to HTTP JSON responses."""

from __future__ import annotations


class NotFoundError(Exception):
    """Mapped to 404 ``{ "error": "not_found", "message": "..." }``."""

    def __init__(self, message: str = "Not found") -> None:
        self.message = message
        super().__init__(message)


class ConflictError(Exception):
    """Mapped to 409 ``{ "error": "conflict", "message": "..." }``."""

    def __init__(self, message: str = "Conflict") -> None:
        self.message = message
        super().__init__(message)


class ValidationError(Exception):
    """Mapped to 422 ``{ "error": "validation_error", "message": "..." }``."""

    def __init__(self, message: str = "Invalid request") -> None:
        self.message = message
        super().__init__(message)
