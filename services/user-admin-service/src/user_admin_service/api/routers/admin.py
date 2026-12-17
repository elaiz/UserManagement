"""Protected admin routes (ping for DevAuth / Swagger practice)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.adapters.devauth import Principal
from user_admin_service.api.auth import get_current_principal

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
}


@router.get(
    "/ping",
    responses=_AUTH_RESPONSES,
    summary="Auth identity ping (no permission check)",
)
def admin_ping(
    principal: Principal = Depends(get_current_principal),
) -> dict[str, Any]:
    return {
        "ok": True,
        "sub": principal.sub,
        "roles": principal.roles,
    }
