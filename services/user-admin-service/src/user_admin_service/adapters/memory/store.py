"""Shared in-memory state for directory, invitation, and organization fakes."""

from __future__ import annotations

from user_admin_service.domain import Organization, User, UserId, UserStatus


class InMemoryStore:
    def __init__(self) -> None:
        self.users: dict[UserId, User] = {}
        self.organizations: dict[str, Organization] = {}
        # Preserved across block/unblock so INVITED (etc.) is restored.
        self.status_before_block: dict[UserId, UserStatus] = {}

    def seed_organization(self, organization: Organization) -> None:
        self.organizations[organization.id] = organization
