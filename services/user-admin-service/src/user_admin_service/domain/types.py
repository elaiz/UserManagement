"""Domain types for user administration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import NewType

UserId = NewType("UserId", str)
Email = NewType("Email", str)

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
