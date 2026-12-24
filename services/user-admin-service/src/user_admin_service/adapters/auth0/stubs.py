"""Auth0 Management API stubs — real wiring lands in USM-12+."""

from __future__ import annotations

from collections.abc import Sequence

from user_admin_service.domain import (
    AppId,
    Email,
    Identity,
    Membership,
    Organization,
    Role,
    User,
    UserId,
)

_MSG = "Auth0 Management API wiring lands in USM-12+"


class Auth0UserDirectory:
    def get(self, user_id: UserId) -> User | None:
        raise NotImplementedError(_MSG)

    def get_identity(self, user_id: UserId) -> Identity | None:
        raise NotImplementedError(_MSG)

    def get_membership(
        self, user_id: UserId, organization_id: str | None
    ) -> User | None:
        raise NotImplementedError(_MSG)

    def list(self) -> list[User]:
        raise NotImplementedError(_MSG)

    def list_by_organization(self, organization_id: str) -> list[User]:
        raise NotImplementedError(_MSG)

    def list_independent(self) -> list[User]:
        raise NotImplementedError(_MSG)

    def set_roles(self, user_id: UserId, roles: Sequence[Role]) -> User:
        raise NotImplementedError(_MSG)

    def set_apps(self, user_id: UserId, apps: Sequence[AppId]) -> User:
        raise NotImplementedError(_MSG)

    def set_roles_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        roles: Sequence[Role],
    ) -> User:
        raise NotImplementedError(_MSG)

    def set_apps_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        apps: Sequence[AppId],
    ) -> User:
        raise NotImplementedError(_MSG)

    def set_blocked(self, user_id: UserId, blocked: bool) -> User:
        raise NotImplementedError(_MSG)

    def active_membership(
        self, subject: str, organization_id: str
    ) -> Membership | None:
        raise NotImplementedError(_MSG)


class Auth0Invitation:
    def invite(
        self,
        email: Email,
        organization_id: str | None,
        roles: Sequence[Role],
        apps: Sequence[AppId],
    ) -> User:
        raise NotImplementedError(_MSG)


class Auth0Organization:
    def get(self, organization_id: str) -> Organization | None:
        raise NotImplementedError(_MSG)


class Auth0PlatformPrivilege:
    def is_granted(self, subject: str) -> bool:
        raise NotImplementedError(_MSG)

    def grant(self, subject: str) -> None:
        raise NotImplementedError(_MSG)

    def revoke(self, subject: str) -> None:
        raise NotImplementedError(_MSG)
