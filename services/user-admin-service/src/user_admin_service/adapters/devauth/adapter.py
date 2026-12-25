"""DevAuth adapter — verify local HS256 JWTs and return a principal."""

from __future__ import annotations

import jwt

from user_admin_service.adapters.claim_keys import AUDIENCE
from user_admin_service.adapters.claims import ClaimMappingError, principal_from_claims
from user_admin_service.adapters.devauth.claims import DEFAULT_DEV_JWT_SECRET
from user_admin_service.adapters.principal import Principal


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

        try:
            return principal_from_claims(payload)
        except ClaimMappingError as exc:
            raise DevAuthError(str(exc)) from exc
