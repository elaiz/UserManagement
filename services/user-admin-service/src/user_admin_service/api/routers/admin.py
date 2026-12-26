"""Protected admin routes (ping and session for identity checks).

Neither route checks permissions, but both reject a suspended membership or a
blocked account (USM-13).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.adapters.devauth import Principal
from user_admin_service.api.access import require_active_identity

router = APIRouter(prefix="/v1/admin", tags=["admin"])

_AUTH_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {
        "description": "Missing or invalid bearer token",
        "content": {
            "application/json": {
                "example": {"error": "unauthorized", "message": "Unauthorized"}
            }
        },
    },
    403: {
        "description": "Membership is suspended or account is blocked",
        "content": {
            "application/json": {
                "example": {
                    "error": "forbidden",
                    "message": "Membership is suspended",
                }
            }
        },
    },
}


@router.get(
    "/ping",
    responses=_AUTH_RESPONSES,
    summary=(
        "Auth identity ping (no permission check; rejects suspended "
        "membership or blocked account)"
    ),
)
def admin_ping(
    principal: Principal = Depends(require_active_identity),
) -> dict[str, Any]:
    return {
        "ok": True,
        "sub": principal.sub,
        "roles": principal.roles,
    }


@router.get(
    "/session",
    responses=_AUTH_RESPONSES,
    summary=(
        "Authenticated session claims (no permission check; rejects "
        "suspended membership or blocked account)"
    ),
)
def admin_session(
    principal: Principal = Depends(require_active_identity),
) -> dict[str, Any]:
    return {
        "sub": principal.sub,
        "email": principal.email,
        "roles": principal.roles,
        "permissions": principal.permissions,
        "apps": principal.apps,
        "org_id": principal.org_id or None,
    }
