"""Application ports for user directory, invitations, and organizations."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from user_admin_service.domain import (
    AppId,
    DirectoryPage,
    DirectoryScope,
    Email,
    Identity,
    Membership,
    Organization,
    Role,
    User,
    UserId,
    UserStatus,
)


class ConflictError(Exception):
    """Raised when a membership or email already exists in the target scope."""


class UserDirectoryPort(Protocol):
    def get(self, user_id: UserId) -> User | None: ...

    def get_identity(self, user_id: UserId) -> Identity | None: ...

    def get_membership(
        self, user_id: UserId, organization_id: str | None
    ) -> User | None: ...

    def list(self) -> list[User]: ...

    def list_by_organization(self, organization_id: str) -> list[User]: ...

    def list_independent(self) -> list[User]: ...

    def set_roles(self, user_id: UserId, roles: Sequence[Role]) -> User: ...

    def set_apps(self, user_id: UserId, apps: Sequence[AppId]) -> User: ...

    def set_roles_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        roles: Sequence[Role],
    ) -> User: ...

    def set_apps_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        apps: Sequence[AppId],
    ) -> User: ...

    def set_blocked(self, user_id: UserId, blocked: bool) -> User: ...

    def suspend_membership(
        self, user_id: UserId, organization_id: str
    ) -> User: ...

    def restore_membership(
        self, user_id: UserId, organization_id: str
    ) -> User: ...

    def active_membership(
        self, subject: str, organization_id: str
    ) -> Membership | None: ...

    def search_identities(
        self,
        *,
        scope: DirectoryScope,
        organization_id: str | None,
        query: str | None,
        offset: int,
        limit: int,
    ) -> DirectoryPage: ...

    def memberships_of(self, user_id: UserId) -> list[Membership]: ...

    def attach_membership(
        self,
        user_id: UserId,
        organization_id: str,
        *,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        status: UserStatus,
    ) -> Membership: ...

    def remove_membership(self, user_id: UserId, organization_id: str) -> None: ...


class InvitationPort(Protocol):
    def invite(
        self,
        email: Email,
        organization_id: str | None,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        *,
        subject: UserId | None = None,
    ) -> User: ...


class OrganizationPort(Protocol):
    def get(self, organization_id: str) -> Organization | None: ...

    def list(self) -> list[Organization]: ...

    def create(
        self,
        name: str,
        allowed_apps: Sequence[AppId] | None = None,
        organization_id: str | None = None,
    ) -> Organization: ...

    def rename(self, organization_id: str, name: str) -> Organization: ...

    def set_active(self, organization_id: str, active: bool) -> Organization: ...

    def set_allowed_apps(
        self, organization_id: str, apps: Sequence[AppId]
    ) -> Organization: ...


class PlatformPrivilegePort(Protocol):
    def is_granted(self, subject: str) -> bool: ...

    def grant(self, subject: str) -> None: ...

    def revoke(self, subject: str) -> None: ...
