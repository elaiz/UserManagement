"""Auth0 Management API stubs — real wiring lands in USM-12+."""

from __future__ import annotations

from collections.abc import Sequence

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
        """Must write through ``replace_scoped_roles`` (USM-15).

        Only ``app_metadata.elaiz.organizations[organization_id].roles`` (or
        ``elaiz.personal.roles`` when ``organization_id`` is ``None``) changes.
        Flat ``app_metadata.roles`` must never be written.
        """
        raise NotImplementedError(_MSG)

    def set_apps_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        apps: Sequence[AppId],
    ) -> User:
        """Must write through ``replace_scoped_apps`` (USM-16).

        Only ``app_metadata.elaiz.organizations[organization_id].apps`` (or
        ``elaiz.personal.apps`` when ``organization_id`` is ``None``) changes.
        Flat ``app_metadata.apps`` must never be written.
        """
        raise NotImplementedError(_MSG)

    def set_blocked(self, user_id: UserId, blocked: bool) -> User:
        # A later Management API adapter would map this to Users.update blocked.
        raise NotImplementedError(_MSG)

    def suspend_membership(
        self, user_id: UserId, organization_id: str
    ) -> User:
        raise NotImplementedError(_MSG)

    def restore_membership(
        self, user_id: UserId, organization_id: str
    ) -> User:
        raise NotImplementedError(_MSG)

    def active_membership(
        self, subject: str, organization_id: str
    ) -> Membership | None:
        raise NotImplementedError(_MSG)

    def search_identities(
        self,
        *,
        scope: DirectoryScope,
        organization_id: str | None,
        query: str | None,
        offset: int,
        limit: int,
    ) -> DirectoryPage:
        """Read-only Users search; one entry per Auth0 user, not per membership."""
        raise NotImplementedError(_MSG)

    def memberships_of(self, user_id: UserId) -> list[Membership]:
        """Read ``app_metadata.elaiz.organizations`` for one Auth0 user."""
        raise NotImplementedError(_MSG)

    def attach_membership(
        self,
        user_id: UserId,
        organization_id: str,
        *,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        status: UserStatus,
    ) -> Membership:
        """Add ``app_metadata.elaiz.organizations[organization_id]`` (USM-31).

        Also adds the user as a member of the Auth0 Organization. Never touches
        ``elaiz.personal`` and never links accounts by email.
        """
        raise NotImplementedError(_MSG)

    def remove_membership(self, user_id: UserId, organization_id: str) -> None:
        """Delete ``app_metadata.elaiz.organizations[organization_id]`` (USM-31).

        Also removes the Auth0 Organization member. Never touches
        ``elaiz.personal`` or the account ``blocked`` flag, and never links
        accounts by email.
        """
        raise NotImplementedError(_MSG)


class Auth0Invitation:
    def invite(
        self,
        email: Email,
        organization_id: str | None,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        *,
        subject: UserId | None = None,
    ) -> User:
        """``subject`` pins an existing Auth0 user id such as ``google-oauth2|...``.

        Never searches or links accounts by email.
        """
        raise NotImplementedError(_MSG)


class Auth0Organization:
    def get(self, organization_id: str) -> Organization | None:
        raise NotImplementedError(_MSG)

    def list(self) -> list[Organization]:
        raise NotImplementedError(_MSG)

    def create(
        self,
        name: str,
        allowed_apps: Sequence[AppId] | None = None,
        organization_id: str | None = None,
    ) -> Organization:
        raise NotImplementedError(_MSG)

    def rename(self, organization_id: str, name: str) -> Organization:
        raise NotImplementedError(_MSG)

    def set_active(self, organization_id: str, active: bool) -> Organization:
        raise NotImplementedError(_MSG)

    def set_allowed_apps(
        self, organization_id: str, apps: Sequence[AppId]
    ) -> Organization:
        raise NotImplementedError(_MSG)


class Auth0PlatformPrivilege:
    def is_granted(self, subject: str) -> bool:
        raise NotImplementedError(_MSG)

    def grant(self, subject: str) -> None:
        raise NotImplementedError(_MSG)

    def revoke(self, subject: str) -> None:
        raise NotImplementedError(_MSG)
