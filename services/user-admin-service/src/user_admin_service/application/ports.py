"""Application ports for user directory, invitations, and organizations."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from user_admin_service.domain import AppId, Email, Organization, Role, User, UserId


class UserDirectoryPort(Protocol):
    def get(self, user_id: UserId) -> User | None: ...

    def list(self) -> list[User]: ...

    def list_by_organization(self, organization_id: str) -> list[User]: ...

    def set_roles(self, user_id: UserId, roles: Sequence[Role]) -> User: ...

    def set_apps(self, user_id: UserId, apps: Sequence[AppId]) -> User: ...

    def set_blocked(self, user_id: UserId, blocked: bool) -> User: ...


class InvitationPort(Protocol):
    def invite(
        self,
        email: Email,
        organization_id: str,
        roles: Sequence[Role],
        apps: Sequence[AppId],
    ) -> User: ...


class OrganizationPort(Protocol):
    def get(self, organization_id: str) -> Organization | None: ...
