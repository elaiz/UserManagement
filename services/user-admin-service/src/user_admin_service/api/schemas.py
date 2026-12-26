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
    roles: list[str] = Field(
        description=(
            "Replacement role list for this membership. Must be non-empty; "
            "each value is one of viewer, editor, admin."
        ),
    )
    organization_id: str | None = Field(
        default=None,
        description=(
            "Optional. When present it must equal the token org_id. Any other "
            "value, including null, returns 403."
        ),
    )


_APPS_FIELD_DESCRIPTION = (
    "Replacement app list for the selected scope. An empty list clears it; "
    "each value is usm or mul (mul is MultiProcessor)."
)


class AssignAppsRequest(BaseModel):
    apps: list[AppId] = Field(description=_APPS_FIELD_DESCRIPTION)
    organization_id: str | None = Field(
        default=None,
        description=(
            "Optional. When present it must equal the token org_id. Any other "
            "value, including null, returns 403."
        ),
    )


class PlatformInviteUserRequest(BaseModel):
    email: str
    organization_id: str | None
    roles: list[str] = Field(default_factory=list)
    apps: list[AppId] = Field(default_factory=list)


class PlatformAssignRolesRequest(BaseModel):
    organization_id: str | None = Field(
        description=(
            "Required scope. A string selects that organization membership; "
            "null selects personal access. A missing key returns 422."
        ),
    )
    roles: list[str] = Field(
        description=(
            "Replacement role list for the selected scope. Must be non-empty; "
            "each value is one of viewer, editor, admin."
        ),
    )


class PlatformAssignAppsRequest(BaseModel):
    organization_id: str | None = Field(
        description=(
            "Required scope. A string selects that organization membership; "
            "null selects personal access. A missing key returns 422."
        ),
    )
    apps: list[AppId] = Field(description=_APPS_FIELD_DESCRIPTION)


class MembershipStatusRequest(BaseModel):
    status: str


class PlatformMembershipStatusRequest(BaseModel):
    organization_id: str
    status: str


class ScopedDisableRequest(BaseModel):
    """Explicit membership vs account scope for disable and enable."""

    scope: str = Field(
        description='Disable scope: "membership" or "account". Missing or unknown values return 422.',
    )
    organization_id: str | None = Field(
        default=None,
        description='Required when scope is "membership". Must be omitted when scope is "account".',
    )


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


def coerce_assignable_roles(raw_roles: list[str]) -> list[Role]:
    """Parse a non-empty replacement role list, removing duplicates in order."""
    if not raw_roles:
        raise ValidationError("Invalid request")
    return list(dict.fromkeys(coerce_roles(raw_roles)))


def coerce_assignable_apps(apps: list[AppId]) -> list[AppId]:
    """Replacement app list for one scope; empty clears, duplicates removed in order."""
    return list(dict.fromkeys(apps))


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


def coerce_disable_scope(
    scope: str, organization_id: str | None
) -> tuple[str, str | None]:
    """Require an explicit membership or account scope.

    ``membership`` must include ``organization_id``. ``account`` must omit it.
    A missing organization must never default to account-wide blocking.
    """
    value = scope.strip().lower()
    if value not in {"membership", "account"}:
        raise ValidationError("Invalid request")
    org = (organization_id or "").strip() or None
    if value == "membership":
        if org is None:
            raise ValidationError("Invalid request")
        return value, org
    if org is not None:
        raise ValidationError("Invalid request")
    return value, None
