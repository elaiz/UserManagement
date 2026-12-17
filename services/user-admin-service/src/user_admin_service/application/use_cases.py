"""Thin use cases that depend only on application ports."""

from __future__ import annotations

from collections.abc import Sequence

from user_admin_service.application.ports import (
    InvitationPort,
    OrganizationPort,
    UserDirectoryPort,
)
from user_admin_service.domain import AppId, Email, Role, User, UserId


def invite_user(
    invitation: InvitationPort,
    organizations: OrganizationPort,
    email: Email,
    organization_id: str,
    roles: Sequence[Role],
    apps: Sequence[AppId],
) -> User:
    if organizations.get(organization_id) is None:
        raise ValueError(f"Unknown organization: {organization_id}")
    return invitation.invite(email, organization_id, roles, apps)


def list_users(directory: UserDirectoryPort) -> list[User]:
    return directory.list()


def list_users_in_organization(
    directory: UserDirectoryPort, organization_id: str
) -> list[User]:
    return directory.list_by_organization(organization_id)


def get_user(directory: UserDirectoryPort, user_id: UserId) -> User | None:
    return directory.get(user_id)


def _require_user_in_organization(
    directory: UserDirectoryPort, user_id: UserId, organization_id: str
) -> None:
    user = directory.get(user_id)
    if user is None or user.organization_id != organization_id:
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
    organization_id: str,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    return assign_roles(directory, user_id, roles)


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
    organization_id: str,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    return assign_apps(directory, user_id, apps)


def set_user_blocked(
    directory: UserDirectoryPort,
    user_id: UserId,
    blocked: bool,
) -> User:
    return directory.set_blocked(user_id, blocked)
