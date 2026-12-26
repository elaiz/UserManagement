"""HTTP auth dependency — DevAuth when AUTH_MODE=dev; Auth0 JWKS otherwise."""

from __future__ import annotations

import os
from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from user_admin_service.adapters.auth0.jwt_adapter import Auth0JwtAdapter, Auth0JwtError
from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    DevAuthAdapter,
    Principal,
)
from user_admin_service.adapters.devauth.adapter import DevAuthError

bearer_scheme = HTTPBearer(auto_error=False)


class UnauthorizedError(Exception):
    """Mapped to 401 ``{ "error": "unauthorized", "message": "..." }``."""

    def __init__(self, message: str = "Unauthorized") -> None:
        self.message = message
        super().__init__(message)


class ForbiddenError(Exception):
    """Mapped to 403 ``{ "error": "forbidden", "message": "..." }``."""

    def __init__(self, message: str = "Forbidden") -> None:
        self.message = message
        super().__init__(message)


def _auth_mode() -> str:
    return os.getenv("AUTH_MODE", "auth0").strip().lower()


def _dev_secret() -> str:
    secret = (os.getenv("DEV_JWT_SECRET") or "").strip()
    return secret or DEFAULT_DEV_JWT_SECRET


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing or invalid Authorization bearer token")

    token = credentials.credentials
    mode = _auth_mode()

    if mode == "auth0":
        adapter = Auth0JwtAdapter()
        try:
            return adapter.authenticate(token)
        except Auth0JwtError as exc:
            raise UnauthorizedError(str(exc)) from exc

    if mode != "dev":
        raise UnauthorizedError(f"Unsupported AUTH_MODE: {mode}")

    adapter = DevAuthAdapter(secret=_dev_secret())
    try:
        return adapter.authenticate(token)
    except DevAuthError as exc:
        raise UnauthorizedError(str(exc)) from exc


def require_permission(permission: str) -> Callable[..., Principal]:
    """Dependency factory: authenticated principal must include ``permission``."""

    def _check(
        principal: Principal = Depends(get_current_principal),
    ) -> Principal:
        if permission not in principal.permissions:
            raise ForbiddenError(f"Missing permission: {permission}")
        return principal

    return _check
