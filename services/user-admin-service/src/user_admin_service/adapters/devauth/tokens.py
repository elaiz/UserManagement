"""Mint DevAuth demo JWTs (admin, viewer, platform) for local learning only."""

from __future__ import annotations

from collections.abc import Sequence

import jwt

from user_admin_service.adapters.claim_keys import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
)
from user_admin_service.adapters.devauth.claims import DEFAULT_DEV_JWT_SECRET
from user_admin_service.domain import PLATFORM_ADMIN

ADMIN_SUB = "dev|admin"
VIEWER_SUB = "dev|viewer"
PLATFORM_SUB = "dev|platform"

ADMIN_PERMISSIONS = [
    "admin:users",
    "admin:roles",
    "admin:apps",
    "host:apps",
    "media:submit",
]


def mint_token(
    *,
    sub: str,
    email: str,
    roles: Sequence[str],
    permissions: Sequence[str],
    apps: Sequence[str],
    org_id: str | None = None,
    secret: str = DEFAULT_DEV_JWT_SECRET,
) -> str:
    payload: dict[str, object] = {
        "sub": sub,
        "email": email,
        CLAIM_ROLES: list(roles),
        CLAIM_PERMISSIONS: list(permissions),
        CLAIM_APPS: list(apps),
    }
    if org_id is not None:
        payload[CLAIM_ORG_ID] = org_id
    payload["aud"] = AUDIENCE
    return jwt.encode(payload, secret, algorithm="HS256")


def mint_admin_token(
    secret: str = DEFAULT_DEV_JWT_SECRET,
    *,
    org_id: str = "org_local",
    sub: str = ADMIN_SUB,
    email: str = "dev-admin@local",
) -> str:
    payload = {
        "sub": sub,
        "email": email,
        CLAIM_ROLES: ["admin"],
        CLAIM_PERMISSIONS: list(ADMIN_PERMISSIONS),
        CLAIM_APPS: ["usm", "mul"],
        CLAIM_ORG_ID: org_id,
        "aud": AUDIENCE,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def mint_viewer_token(secret: str = DEFAULT_DEV_JWT_SECRET) -> str:
    payload = {
        "sub": VIEWER_SUB,
        "email": "dev-viewer@local",
        CLAIM_ROLES: ["viewer"],
        CLAIM_PERMISSIONS: [],
        CLAIM_APPS: ["usm"],
        CLAIM_ORG_ID: "org_local",
        "aud": AUDIENCE,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def mint_platform_token(secret: str = DEFAULT_DEV_JWT_SECRET) -> str:
    """Platform Super Administrator fixture. No organization claim."""
    payload = {
        "sub": PLATFORM_SUB,
        "email": "dev-platform@local",
        CLAIM_ROLES: ["admin"],
        CLAIM_PERMISSIONS: [PLATFORM_ADMIN, *ADMIN_PERMISSIONS],
        CLAIM_APPS: ["usm"],
        "aud": AUDIENCE,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def mint_independent_token(
    secret: str = DEFAULT_DEV_JWT_SECRET,
    *,
    sub: str = "dev|independent",
) -> str:
    """Ordinary personal identity with no organization and no platform grant."""
    payload = {
        "sub": sub,
        "email": "dev-independent@local",
        CLAIM_ROLES: ["viewer"],
        CLAIM_PERMISSIONS: [],
        CLAIM_APPS: ["usm"],
        "aud": AUDIENCE,
    }
    return jwt.encode(payload, secret, algorithm="HS256")
