"""Request/response models for admin user routes."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from user_admin_service.domain import AppId, Role, User


class InviteUserRequest(BaseModel):
    email: str
    organization_id: str
    roles: list[Role] = Field(default_factory=list)
    apps: list[AppId] = Field(default_factory=list)


class AssignRolesRequest(BaseModel):
    roles: list[Role]


class AssignAppsRequest(BaseModel):
    apps: list[AppId]


def user_to_dict(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": str(user.email),
        "organization_id": user.organization_id,
        "roles": [role.value for role in user.roles],
        "apps": [app.value for app in user.apps],
        "status": user.status.value,
    }
