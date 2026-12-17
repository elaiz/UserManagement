"""In-memory implementations of user-admin ports (pytest / offline path)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from user_admin_service.adapters.memory.store import InMemoryStore
from user_admin_service.domain import (
    AppId,
    Email,
    Organization,
    Role,
    User,
    UserId,
    UserStatus,
)


class MemoryOrganization:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, organization_id: str) -> Organization | None:
        return self._store.organizations.get(organization_id)


class MemoryUserDirectory:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, user_id: UserId) -> User | None:
        return self._store.users.get(user_id)

    def list(self) -> list[User]:
        return list(self._store.users.values())

    def list_by_organization(self, organization_id: str) -> list[User]:
        return [
            user
            for user in self._store.users.values()
            if user.organization_id == organization_id
        ]

    def set_roles(self, user_id: UserId, roles: Sequence[Role]) -> User:
        user = self._require(user_id)
        updated = User(
            id=user.id,
            email=user.email,
            organization_id=user.organization_id,
            roles=tuple(roles),
            apps=user.apps,
            status=user.status,
        )
        self._store.users[user_id] = updated
        return updated

    def set_apps(self, user_id: UserId, apps: Sequence[AppId]) -> User:
        user = self._require(user_id)
        updated = User(
            id=user.id,
            email=user.email,
            organization_id=user.organization_id,
            roles=user.roles,
            apps=tuple(apps),
            status=user.status,
        )
        self._store.users[user_id] = updated
        return updated

    def set_blocked(self, user_id: UserId, blocked: bool) -> User:
        user = self._require(user_id)
        if not blocked and user.status is not UserStatus.DISABLED:
            return user
        if blocked:
            if user.status is not UserStatus.DISABLED:
                self._store.status_before_block[user_id] = user.status
            status = UserStatus.DISABLED
        else:
            status = self._store.status_before_block.pop(
                user_id, UserStatus.ACTIVE
            )
        updated = User(
            id=user.id,
            email=user.email,
            organization_id=user.organization_id,
            roles=user.roles,
            apps=user.apps,
            status=status,
        )
        self._store.users[user_id] = updated
        return updated

    def _require(self, user_id: UserId) -> User:
        user = self._store.users.get(user_id)
        if user is None:
            raise KeyError(f"Unknown user: {user_id}")
        return user


class MemoryInvitation:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def invite(
        self,
        email: Email,
        organization_id: str,
        roles: Sequence[Role],
        apps: Sequence[AppId],
    ) -> User:
        user = User(
            id=UserId(str(uuid.uuid4())),
            email=email,
            organization_id=organization_id,
            roles=tuple(roles),
            apps=tuple(apps),
            status=UserStatus.INVITED,
        )
        self._store.users[user.id] = user
        return user


def build_memory_ports(
    *,
    seed_organizations: Sequence[Organization] | None = None,
) -> tuple[MemoryUserDirectory, MemoryInvitation, MemoryOrganization, InMemoryStore]:
    """Wire directory, invitation, and organization fakes on one store."""
    store = InMemoryStore()
    for organization in seed_organizations or ():
        store.seed_organization(organization)
    organizations = MemoryOrganization(store)
    directory = MemoryUserDirectory(store)
    invitation = MemoryInvitation(store)
    return directory, invitation, organizations, store
