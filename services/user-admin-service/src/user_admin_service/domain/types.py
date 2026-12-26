"""Domain types for user administration."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import NewType

UserId = NewType("UserId", str)
Email = NewType("Email", str)

ORGANIZATION_NAME_MAX = 100
_SLUG_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# Trusted Super Administrator permission. Not a Role and never assignable
# through invite or role APIs.
PLATFORM_ADMIN = "platform:admin"

# Permission catalog derived from USM-7 roles and apps.
PERM_ADMIN_USERS = "admin:users"
PERM_ADMIN_ROLES = "admin:roles"
PERM_ADMIN_APPS = "admin:apps"
PERM_HOST_APPS = "host:apps"
PERM_MEDIA_SUBMIT = "media:submit"

_PLATFORM_ROLE_NAMES = frozenset(
    {
        PLATFORM_ADMIN,
        "super administrator",
        "super_administrator",
        "super-administrator",
        "superadministrator",
    }
)


class Role(StrEnum):
    VIEWER = "viewer"
    EDITOR = "editor"
    ADMIN = "admin"


# Allow-list for app grants. Register a new id in docs/auth0-claims.md (App
# identifiers) before adding it here; MUL and the post-login Action share this list.
class AppId(StrEnum):
    USM = "usm"
    MUL = "mul"


class UserStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    DISABLED = "disabled"


@dataclass(frozen=True, slots=True)
class Organization:
    id: str
    name: str = ""
    active: bool = True
    # Seeded and constructed records default to both products so existing
    # single-organization fixtures keep MUL grants. API-created organizations
    # start with USM only unless the platform sets otherwise.
    allowed_apps: tuple[AppId, ...] = field(
        default_factory=lambda: (AppId.USM, AppId.MUL)
    )
    slug: str = ""


@dataclass(frozen=True, slots=True)
class Identity:
    id: UserId
    email: Email
    account_status: UserStatus = UserStatus.ACTIVE
    personal_roles: tuple[Role, ...] = field(default_factory=tuple)
    personal_apps: tuple[AppId, ...] = field(default_factory=tuple)
    personal_status: UserStatus = UserStatus.INVITED


@dataclass(frozen=True, slots=True)
class Membership:
    identity_id: UserId
    organization_id: str
    status: UserStatus = UserStatus.INVITED
    roles: tuple[Role, ...] = field(default_factory=tuple)
    apps: tuple[AppId, ...] = field(default_factory=tuple)


class DirectoryScope(StrEnum):
    """Explicit Super Administrator directory scope (USM-31)."""

    ALL = "all"
    INDEPENDENT = "independent"
    ORGANIZATION = "organization"


@dataclass(frozen=True, slots=True)
class DirectoryEntry:
    """One identity with every membership; never a per-organization projection."""

    identity: Identity
    memberships: tuple[Membership, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class DirectoryPage:
    entries: tuple[DirectoryEntry, ...]
    total: int
    offset: int
    limit: int


@dataclass(frozen=True, slots=True)
class User:
    """HTTP/legacy projection of an identity in one organization, or independent."""

    id: UserId
    email: Email
    organization_id: str | None
    roles: tuple[Role, ...] = field(default_factory=tuple)
    apps: tuple[AppId, ...] = field(default_factory=tuple)
    status: UserStatus = UserStatus.INVITED


def is_platform_privilege_name(value: object) -> bool:
    """True when a role string names platform Super Administrator authority."""
    return str(value).strip().lower() in _PLATFORM_ROLE_NAMES


def project_user(identity: Identity, membership: Membership | None) -> User:
    """Build a User-like record for one membership or independent access."""
    if identity.account_status is UserStatus.DISABLED:
        status = UserStatus.DISABLED
    elif membership is None:
        status = identity.personal_status
    else:
        status = membership.status

    if membership is None:
        return User(
            id=identity.id,
            email=identity.email,
            organization_id=None,
            roles=identity.personal_roles,
            apps=identity.personal_apps,
            status=status,
        )
    return User(
        id=identity.id,
        email=identity.email,
        organization_id=membership.organization_id,
        roles=membership.roles,
        apps=membership.apps,
        status=status,
    )


def permissions_for_grants(
    roles: tuple[Role, ...] | list[Role],
    apps: tuple[AppId, ...] | list[AppId],
) -> frozenset[str]:
    """Map one membership's roles and apps to USM-7 permissions.

    Never unions grants from another membership. ``platform:admin`` is not
    derived from organization roles.
    """
    role_set = set(roles)
    app_set = set(apps)
    permissions: set[str] = set()
    if Role.EDITOR in role_set or Role.ADMIN in role_set:
        permissions.add(PERM_MEDIA_SUBMIT)
        if AppId.MUL in app_set:
            permissions.add(PERM_HOST_APPS)
    elif AppId.MUL in app_set:
        permissions.add(PERM_HOST_APPS)
    if Role.ADMIN in role_set:
        permissions.update({PERM_ADMIN_USERS, PERM_ADMIN_ROLES, PERM_ADMIN_APPS})
    return frozenset(permissions)


def membership_is_active(membership: Membership, identity: Identity) -> bool:
    return (
        identity.account_status is not UserStatus.DISABLED
        and membership.status is UserStatus.ACTIVE
    )


def validate_organization_name(name: str) -> str:
    """Trim and validate a human-readable organization display name."""
    if not isinstance(name, str):
        raise ValueError("Invalid organization name")
    trimmed = name.strip()
    if not trimmed or len(trimmed) > ORGANIZATION_NAME_MAX:
        raise ValueError("Invalid organization name")
    if any(ord(char) < 32 or ord(char) == 127 for char in trimmed):
        raise ValueError("Invalid organization name")
    return trimmed


def organization_name_key(name: str) -> str:
    return validate_organization_name(name).casefold()


def slugify_organization_name(name: str) -> str:
    """Auth0-style slug derived from a display name (future Management API)."""
    trimmed = validate_organization_name(name).lower()
    slug = _SLUG_NON_ALNUM.sub("-", trimmed).strip("-")
    return slug or "organization"


def effective_apps(
    granted: tuple[AppId, ...] | list[AppId],
    allowed: tuple[AppId, ...] | list[AppId],
) -> tuple[AppId, ...]:
    """Intersect membership grants with the organization app catalog."""
    allowed_set = set(allowed)
    return tuple(app for app in granted if app in allowed_set)


def apps_within_ceiling(
    requested: tuple[AppId, ...] | list[AppId],
    allowed: tuple[AppId, ...] | list[AppId],
) -> bool:
    allowed_set = set(allowed)
    return all(app in allowed_set for app in requested)
