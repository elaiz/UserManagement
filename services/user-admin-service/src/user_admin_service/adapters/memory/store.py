"""Shared in-memory state for directory, invitation, and organization fakes."""

from __future__ import annotations

from user_admin_service.domain import (
    Identity,
    Membership,
    Organization,
    User,
    UserId,
    UserStatus,
    project_user,
    slugify_organization_name,
)


class RollbackError(Exception):
    """Raised when legacy single-organization rollback cannot proceed."""


class InMemoryStore:
    def __init__(self) -> None:
        self.identities: dict[UserId, Identity] = {}
        self.memberships: dict[tuple[UserId, str], Membership] = {}
        self.emails: dict[str, UserId] = {}
        self.organizations: dict[str, Organization] = {}
        self.platform_subjects: set[str] = set()
        # Preserved across block/unblock so INVITED (etc.) is restored.
        self.status_before_block: dict[UserId, UserStatus] = {}
        # Membership-scoped suspend; keyed by (user_id, organization_id).
        self.membership_status_before_suspend: dict[tuple[UserId, str], UserStatus] = {}

    def seed_organization(self, organization: Organization) -> None:
        slug = organization.slug
        if not slug and organization.name.strip():
            try:
                slug = slugify_organization_name(organization.name)
            except ValueError:
                slug = ""
        stored = Organization(
            id=organization.id,
            name=organization.name,
            active=organization.active,
            allowed_apps=tuple(organization.allowed_apps),
            slug=slug,
        )
        self.organizations[organization.id] = stored

    def memberships_for(self, user_id: UserId) -> list[Membership]:
        return [
            membership
            for (identity_id, _), membership in self.memberships.items()
            if identity_id == user_id
        ]

    def project(self, user_id: UserId, organization_id: str | None) -> User | None:
        """Project one explicit scope. ``None`` is personal access (USM-31).

        Personal grants coexist with memberships, so the personal projection
        exists for every identity. Organization routes never pass ``None``.
        """
        identity = self.identities.get(user_id)
        if identity is None:
            return None
        if organization_id is None:
            return project_user(identity, None)
        membership = self.memberships.get((user_id, organization_id))
        if membership is None:
            return None
        return project_user(identity, membership)

    def unique_projection(self, user_id: UserId) -> User | None:
        """Return a projection only when the identity has zero or one memberships.

        Multiple memberships are ambiguous without an organization id, so this
        returns None instead of silently selecting one organization.
        """
        identity = self.identities.get(user_id)
        if identity is None:
            return None
        memberships = self.memberships_for(user_id)
        if not memberships:
            return project_user(identity, None)
        if len(memberships) == 1:
            return project_user(identity, memberships[0])
        return None

    def import_legacy_users(self, users: dict[UserId, User]) -> None:
        """Forward migration: one current User row → one Identity + one Membership."""
        for user in users.values():
            if not user.organization_id:
                raise ValueError("Legacy users require organization_id")
            identity = Identity(
                id=user.id,
                email=user.email,
                account_status=(
                    UserStatus.DISABLED
                    if user.status is UserStatus.DISABLED
                    else UserStatus.ACTIVE
                ),
            )
            membership = Membership(
                identity_id=user.id,
                organization_id=user.organization_id,
                status=user.status,
                roles=user.roles,
                apps=user.apps,
            )
            self.identities[user.id] = identity
            self.memberships[(user.id, user.organization_id)] = membership
            self.emails[str(user.email).lower()] = user.id

    def rollback_to_legacy_users(self) -> dict[UserId, User]:
        """Restore dict[UserId, User] only while every identity has one membership."""
        legacy: dict[UserId, User] = {}
        for user_id, identity in self.identities.items():
            memberships = self.memberships_for(user_id)
            if len(memberships) != 1:
                raise RollbackError(
                    "Rollback requires every identity to have exactly one membership"
                )
            projected = project_user(identity, memberships[0])
            if projected.organization_id is None:
                raise RollbackError(
                    "Rollback requires a required organization_id on every user"
                )
            legacy[user_id] = projected
        return legacy
