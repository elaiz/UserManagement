"""Request/response models for admin and platform user routes."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.errors import ValidationError
from user_admin_service.domain import (
    AppId,
    Organization,
    Role,
    User,
    UserStatus,
    is_platform_privilege_name,
)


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


class MembershipStatusRequest(BaseModel):
    status: str


class PlatformMembershipStatusRequest(BaseModel):
    organization_id: str
    status: str


class CreateOrganizationRequest(BaseModel):
    name: str
    allowed_apps: list[AppId] | None = None


class RenameOrganizationRequest(BaseModel):
    name: str


class SetAllowedAppsRequest(BaseModel):
    allowed_apps: list[AppId]


class DesignateAdministratorRequest(BaseModel):
    user_id: str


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


def organization_to_dict(organization: Organization) -> dict[str, Any]:
    return {
        "id": organization.id,
        "name": organization.name,
        "slug": organization.slug,
        "active": organization.active,
        "allowed_apps": [app.value for app in organization.allowed_apps],
    }


def coerce_membership_action(raw_status: str) -> str:
    """Map status payloads to suspend or restore."""
    value = raw_status.strip().lower()
    if value == UserStatus.DISABLED.value:
        return "suspend"
    if value in {UserStatus.ACTIVE.value, UserStatus.INVITED.value, "restore"}:
        return "restore"
    raise ValidationError("Invalid request")
