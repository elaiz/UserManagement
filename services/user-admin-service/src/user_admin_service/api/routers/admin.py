"""Protected admin routes (ping for DevAuth / Swagger practice)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.adapters.devauth import Principal
from user_admin_service.api.auth import get_current_principal

router = APIRouter(prefix="/v1/admin", tags=["admin"])


@router.get("/ping")
def admin_ping(
    principal: Principal = Depends(get_current_principal),
) -> dict[str, Any]:
    return {
        "ok": True,
        "sub": principal.sub,
        "roles": principal.roles,
    }
