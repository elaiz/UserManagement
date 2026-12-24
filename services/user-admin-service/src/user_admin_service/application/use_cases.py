"""Thin use cases that depend only on application ports."""

from __future__ import annotations

from collections.abc import Sequence

from user_admin_service.application.ports import (
    ConflictError,
    InvitationPort,
    OrganizationPort,
    UserDirectoryPort,
)
from user_admin_service.domain import AppId, Email, Role, User, UserId


def invite_user(
    invitation: InvitationPort,
    organizations: OrganizationPort,
    email: Email,
    organization_id: str | None,
    roles: Sequence[Role],
    apps: Sequence[AppId],
) -> User:
    if organization_id is not None:
        organization = organizations.get(organization_id)
        if organization is None:
            raise ValueError(f"Unknown organization: {organization_id}")
        if not organization.active:
            raise PermissionError("Organization is inactive")
    return invitation.invite(email, organization_id, roles, apps)


def list_users(directory: UserDirectoryPort) -> list[User]:
    return directory.list()


def list_users_in_organization(
    directory: UserDirectoryPort, organization_id: str
) -> list[User]:
    return directory.list_by_organization(organization_id)


def list_independent_users(directory: UserDirectoryPort) -> list[User]:
    return directory.list_independent()


def get_user(directory: UserDirectoryPort, user_id: UserId) -> User | None:
    return directory.get(user_id)


def get_user_in_organization(
    directory: UserDirectoryPort,
    user_id: UserId,
    organization_id: str | None,
) -> User | None:
    return directory.get_membership(user_id, organization_id)


def _require_user_in_organization(
    directory: UserDirectoryPort, user_id: UserId, organization_id: str | None
) -> None:
    user = directory.get_membership(user_id, organization_id)
    if user is None:
        raise KeyError(f"Unknown user: {user_id}")


def assign_roles(
    directory: UserDirectoryPort,
    user_id: UserId,
    roles: Sequence[Role],
) -> User:
    return directory.set_roles(user_id, roles)


def assign_roles_in_organization(
    directory: UserDirectoryPort,
    user_id: UserId,
    roles: Sequence[Role],
    organization_id: str | None,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    return directory.set_roles_in_organization(user_id, organization_id, roles)


def assign_apps(
    directory: UserDirectoryPort,
    user_id: UserId,
    apps: Sequence[AppId],
) -> User:
    return directory.set_apps(user_id, apps)


def assign_apps_in_organization(
    directory: UserDirectoryPort,
    user_id: UserId,
    apps: Sequence[AppId],
    organization_id: str | None,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    return directory.set_apps_in_organization(user_id, organization_id, apps)


def set_user_blocked(
    directory: UserDirectoryPort,
    user_id: UserId,
    blocked: bool,
) -> User:
    return directory.set_blocked(user_id, blocked)


__all__ = [
    "ConflictError",
    "assign_apps",
    "assign_apps_in_organization",
    "assign_roles",
    "assign_roles_in_organization",
    "get_user",
    "get_user_in_organization",
    "invite_user",
    "list_independent_users",
    "list_users",
    "list_users_in_organization",
    "set_user_blocked",
]
