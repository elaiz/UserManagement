"""DevAuth adapter — verify local HS256 JWTs and return a principal."""

from __future__ import annotations

from dataclasses import dataclass

import jwt

from user_admin_service.adapters.devauth.claims import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
    DEFAULT_DEV_JWT_SECRET,
)


@dataclass(frozen=True, slots=True)
class Principal:
    sub: str
    email: str
    roles: list[str]
    permissions: list[str]
    apps: list[str]
    org_id: str


class DevAuthError(Exception):
    """Raised when a DevAuth bearer token is missing or invalid."""


class DevAuthAdapter:
    def __init__(
        self,
        secret: str | None = None,
        audience: str = AUDIENCE,
    ) -> None:
        self._secret = secret or DEFAULT_DEV_JWT_SECRET
        self._audience = audience

    def authenticate(self, token: str) -> Principal:
        if not token or not token.strip():
            raise DevAuthError("Missing bearer token")
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                audience=self._audience,
                options={"require": ["sub", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise DevAuthError(f"Invalid DevAuth token: {exc}") from exc

        roles = payload.get(CLAIM_ROLES) or []
        permissions = payload.get(CLAIM_PERMISSIONS) or []
        apps = payload.get(CLAIM_APPS) or []
        if not isinstance(roles, list):
            raise DevAuthError("Invalid roles claim")
        if not isinstance(permissions, list):
            raise DevAuthError("Invalid permissions claim")
        if not isinstance(apps, list):
            raise DevAuthError("Invalid apps claim")

        return Principal(
            sub=str(payload["sub"]),
            email=str(payload.get("email") or ""),
            roles=[str(r) for r in roles],
            permissions=[str(p) for p in permissions],
            apps=[str(a) for a in apps],
            org_id=str(payload.get(CLAIM_ORG_ID) or ""),
        )
