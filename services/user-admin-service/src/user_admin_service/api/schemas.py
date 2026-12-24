"""Request/response models for admin and platform user routes."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.errors import ValidationError
from user_admin_service.domain import AppId, Role, User, is_platform_privilege_name


class InviteUserRequest(BaseModel):
    email: str
    organization_id: str
    roles: list[str] = Field(default_factory=list)
    apps: list[AppId] = Field(default_factory=list)


class AssignRolesRequest(BaseModel):
    roles: list[str]


class AssignAppsRequest(BaseModel):
    apps: list[AppId]


class PlatformInviteUserRequest(BaseModel):
    email: str
    organization_id: str | None
    roles: list[str] = Field(default_factory=list)
    apps: list[AppId] = Field(default_factory=list)


class PlatformAssignRolesRequest(BaseModel):
    organization_id: str | None
    roles: list[str]


class PlatformAssignAppsRequest(BaseModel):
    organization_id: str | None
    apps: list[AppId]


def coerce_roles(raw_roles: list[str]) -> list[Role]:
    """Reject platform privilege names with 403, then parse organization roles."""
    for item in raw_roles:
        if is_platform_privilege_name(item):
            raise ForbiddenError(
                "Platform privilege cannot be assigned through role APIs"
            )
    parsed: list[Role] = []
    for item in raw_roles:
        try:
            parsed.append(Role(item))
        except ValueError as exc:
            raise ValidationError("Invalid request") from exc
    return parsed


def user_to_dict(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": str(user.email),
        "organization_id": user.organization_id,
        "roles": [role.value for role in user.roles],
        "apps": [app.value for app in user.apps],
        "status": user.status.value,
    }
