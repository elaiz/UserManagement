"""Validate Auth0 RS256 access tokens against the tenant JWKS."""

from __future__ import annotations

import os
from functools import lru_cache

import jwt
from jwt import PyJWKClient

from user_admin_service.adapters.claim_keys import AUDIENCE
from user_admin_service.adapters.claims import ClaimMappingError, principal_from_claims
from user_admin_service.adapters.principal import Principal


class Auth0JwtError(Exception):
    """Raised when an Auth0 bearer token is missing or invalid."""


def _normalize_domain(raw: str) -> str:
    domain = raw.strip()
    if domain.lower().startswith("https://"):
        domain = domain[8:]
    elif domain.lower().startswith("http://"):
        domain = domain[7:]
    return domain.strip().strip("/")


def auth0_domain() -> str:
    return _normalize_domain(os.getenv("AUTH0_DOMAIN") or "")


def auth0_audience() -> str:
    audience = (os.getenv("AUTH0_AUDIENCE") or "").strip()
    return audience or AUDIENCE


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


class Auth0JwtAdapter:
    def __init__(
        self,
        domain: str | None = None,
        audience: str | None = None,
    ) -> None:
        self._domain = _normalize_domain(domain if domain is not None else auth0_domain())
        self._audience = (audience if audience is not None else auth0_audience()).strip()

    def authenticate(self, token: str) -> Principal:
        if not token or not token.strip():
            raise Auth0JwtError("Missing bearer token")
        if not self._domain:
            raise Auth0JwtError("Auth0 authentication is not configured")
        if not self._audience:
            raise Auth0JwtError("Auth0 authentication is not configured")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise Auth0JwtError("Invalid Auth0 token") from exc

        algorithm = str(header.get("alg") or "")
        if algorithm != "RS256":
            raise Auth0JwtError("Invalid Auth0 token")

        issuer = f"https://{self._domain}/"
        jwks_url = f"https://{self._domain}/.well-known/jwks.json"
        try:
            signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._audience,
                issuer=issuer,
                options={"require": ["sub", "aud", "iss", "exp"]},
            )
        except jwt.PyJWTError as exc:
            raise Auth0JwtError("Invalid Auth0 token") from exc

        if not isinstance(payload, dict) or "sub" not in payload:
            raise Auth0JwtError("Invalid Auth0 token")

        try:
            return principal_from_claims(payload)
        except ClaimMappingError as exc:
            raise Auth0JwtError(str(exc)) from exc
