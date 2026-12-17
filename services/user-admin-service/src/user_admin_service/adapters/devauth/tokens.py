"""Mint DevAuth demo JWTs (admin + viewer) for local learning only."""

from __future__ import annotations

import jwt

from user_admin_service.adapters.devauth.claims import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
    DEFAULT_DEV_JWT_SECRET,
)

ADMIN_SUB = "dev|admin"
VIEWER_SUB = "dev|viewer"


def mint_admin_token(
    secret: str = DEFAULT_DEV_JWT_SECRET,
    *,
    org_id: str = "org_local",
) -> str:
    payload = {
        "sub": ADMIN_SUB,
        "email": "dev-admin@local",
        CLAIM_ROLES: ["admin"],
        CLAIM_PERMISSIONS: [
            "admin:users",
            "admin:roles",
            "admin:apps",
            "host:apps",
            "media:submit",
        ],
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
