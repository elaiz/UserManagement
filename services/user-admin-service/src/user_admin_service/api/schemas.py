"""Request/response models for admin and platform user routes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.errors import ValidationError
from user_admin_service.domain import (
    AppId,
    DirectoryEntry,
    DirectoryPage,
    DirectoryScope,
    Organization,
    Role,
    User,
    UserId,
    UserStatus,
    effective_apps,
    is_platform_privilege_name,
)

SUBJECT_MAX = 255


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


class OnboardIdentityRequest(BaseModel):
    """Independent identity with personal grants only. No organization field."""

    model_config = ConfigDict(extra="forbid")

    email: str
    subject: str | None = Field(
        default=None,
        description=(
            "Optional Auth0 user id to pin, for example google-oauth2|123 for a "
            "person who signs in with Google. Omit to mint a new id. An existing "
            "subject or email returns 409; identities are never linked by email."
        ),
    )
    roles: list[str] = Field(
        default_factory=list,
        description="Personal roles: viewer, editor, admin.",
    )
    apps: list[AppId] = Field(
        default_factory=list,
        description=(
            "Personal apps: usm, mul. Personal grants are outside any "
            "organization allowed apps."
        ),
    )


class AttachMembershipRequest(BaseModel):
    """Attach one organization membership to an existing identity by user_id."""

    model_config = ConfigDict(extra="forbid")

    organization_id: str
    roles: list[str] = Field(
        default_factory=list,
        description="Membership roles: viewer, editor, admin.",
    )
    apps: list[AppId] = Field(
        default_factory=list,
        description="Membership apps within the organization allowed apps.",
    )
    status: str | None = Field(
        default=None,
        description='Initial membership status: "invited" (default) or "active".',
    )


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


def coerce_directory_scope(
    scope: str | None, organization_id: str | None
) -> tuple[DirectoryScope, str | None]:
    """Require an explicit directory scope.

    ``organization`` must include ``organization_id``; ``all`` and
    ``independent`` must omit it. A missing scope never means global access.
    """
    try:
        value = DirectoryScope((scope or "").strip().lower())
    except ValueError as exc:
        raise ValidationError("Invalid request") from exc
    org = (organization_id or "").strip() or None
    if value is DirectoryScope.ORGANIZATION:
        if org is None:
            raise ValidationError("Invalid request")
        return value, org
    if org is not None:
        raise ValidationError("Invalid request")
    return value, None


def coerce_membership_status(raw_status: str | None) -> UserStatus:
    """Initial status for an attached membership: invited (default) or active."""
    if raw_status is None:
        return UserStatus.INVITED
    value = raw_status.strip().lower()
    if value == UserStatus.INVITED.value:
        return UserStatus.INVITED
    if value == UserStatus.ACTIVE.value:
        return UserStatus.ACTIVE
    raise ValidationError("Invalid request")


def coerce_subject(raw_subject: str | None) -> UserId | None:
    """Optional explicit Auth0 subject; blank or control characters return 422."""
    if raw_subject is None:
        return None
    value = raw_subject.strip()
    if not value or len(value) > SUBJECT_MAX:
        raise ValidationError("Invalid request")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValidationError("Invalid request")
    return UserId(value)


def directory_entry_to_dict(
    entry: DirectoryEntry,
    get_organization: Callable[[str], Organization | None],
) -> dict[str, Any]:
    """Identity-level row. Account, personal, and membership statuses are raw."""
    identity = entry.identity
    memberships: list[dict[str, Any]] = []
    for membership in entry.memberships:
        organization = get_organization(membership.organization_id)
        allowed = organization.allowed_apps if organization is not None else ()
        memberships.append(
            {
                "organization_id": membership.organization_id,
                "organization_name": (
                    organization.name if organization is not None else None
                ),
                "organization_active": (
                    organization.active if organization is not None else False
                ),
                "status": membership.status.value,
                "roles": [role.value for role in membership.roles],
                "apps": [app.value for app in membership.apps],
                "effective_apps": [
                    app.value for app in effective_apps(membership.apps, allowed)
                ],
            }
        )
    return {
        "id": str(identity.id),
        "email": str(identity.email),
        "account_status": identity.account_status.value,
        "independent": not entry.memberships,
        "personal": {
            "status": identity.personal_status.value,
            "roles": [role.value for role in identity.personal_roles],
            "apps": [app.value for app in identity.personal_apps],
        },
        "memberships": memberships,
    }


def directory_page_to_dict(
    page: DirectoryPage,
    get_organization: Callable[[str], Organization | None],
) -> dict[str, Any]:
    return {
        "items": [
            directory_entry_to_dict(entry, get_organization)
            for entry in page.entries
        ],
        "total": page.total,
        "offset": page.offset,
        "limit": page.limit,
    }
