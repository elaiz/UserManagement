"""In-memory implementations of user-admin ports (pytest / offline path)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from user_admin_service.adapters.memory.store import InMemoryStore
from user_admin_service.application.ports import ConflictError
from user_admin_service.domain import (
    AppId,
    DirectoryEntry,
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
    membership_is_active,
    organization_name_key,
    project_user,
    slugify_organization_name,
    validate_organization_name,
)

_DEFAULT_CREATE_APPS: tuple[AppId, ...] = (AppId.USM,)


class MemoryOrganization:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, organization_id: str) -> Organization | None:
        return self._store.organizations.get(organization_id)

    def list(self) -> list[Organization]:
        return sorted(
            self._store.organizations.values(),
            key=lambda organization: (organization.name.casefold(), organization.id),
        )

    def create(
        self,
        name: str,
        allowed_apps: Sequence[AppId] | None = None,
        organization_id: str | None = None,
    ) -> Organization:
        display_name = validate_organization_name(name)
        self._reject_duplicate_name(display_name)
        org_id = (organization_id or "").strip() or f"org_{uuid.uuid4().hex}"
        if org_id in self._store.organizations:
            raise ConflictError(f"Organization already exists: {org_id}")
        apps = tuple(allowed_apps) if allowed_apps is not None else _DEFAULT_CREATE_APPS
        organization = Organization(
            id=org_id,
            name=display_name,
            active=True,
            allowed_apps=apps,
            slug=slugify_organization_name(display_name),
        )
        self._store.organizations[org_id] = organization
        return organization

    def rename(self, organization_id: str, name: str) -> Organization:
        organization = self._require(organization_id)
        display_name = validate_organization_name(name)
        self._reject_duplicate_name(display_name, exclude_id=organization_id)
        updated = Organization(
            id=organization.id,
            name=display_name,
            active=organization.active,
            allowed_apps=organization.allowed_apps,
            slug=slugify_organization_name(display_name),
        )
        self._store.organizations[organization_id] = updated
        return updated

    def set_active(self, organization_id: str, active: bool) -> Organization:
        organization = self._require(organization_id)
        if organization.active is active:
            return organization
        updated = Organization(
            id=organization.id,
            name=organization.name,
            active=active,
            allowed_apps=organization.allowed_apps,
            slug=organization.slug,
        )
        self._store.organizations[organization_id] = updated
        return updated

    def set_allowed_apps(
        self, organization_id: str, apps: Sequence[AppId]
    ) -> Organization:
        organization = self._require(organization_id)
        updated = Organization(
            id=organization.id,
            name=organization.name,
            active=organization.active,
            allowed_apps=tuple(apps),
            slug=organization.slug,
        )
        self._store.organizations[organization_id] = updated
        return updated

    def _require(self, organization_id: str) -> Organization:
        organization = self._store.organizations.get(organization_id)
        if organization is None:
            raise KeyError(f"Unknown organization: {organization_id}")
        return organization

    def _reject_duplicate_name(
        self, name: str, exclude_id: str | None = None
    ) -> None:
        key = organization_name_key(name)
        for existing in self._store.organizations.values():
            if exclude_id is not None and existing.id == exclude_id:
                continue
            if not existing.name.strip():
                continue
            try:
                existing_key = organization_name_key(existing.name)
            except ValueError:
                continue
            if existing_key == key:
                raise ConflictError(f"Organization name already exists: {name}")


class MemoryPlatformPrivilege:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def is_granted(self, subject: str) -> bool:
        return subject in self._store.platform_subjects

    def grant(self, subject: str) -> None:
        self._store.platform_subjects.add(subject)

    def revoke(self, subject: str) -> None:
        self._store.platform_subjects.discard(subject)


class MemoryUserDirectory:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, user_id: UserId) -> User | None:
        return self._store.unique_projection(user_id)

    def get_identity(self, user_id: UserId) -> Identity | None:
        return self._store.identities.get(user_id)

    def get_membership(
        self, user_id: UserId, organization_id: str | None
    ) -> User | None:
        return self._store.project(user_id, organization_id)

    def list(self) -> list[User]:
        rows: list[User] = []
        for identity in self._store.identities.values():
            memberships = self._store.memberships_for(identity.id)
            if not memberships:
                rows.append(project_user(identity, None))
                continue
            for membership in memberships:
                rows.append(project_user(identity, membership))
        return rows

    def list_by_organization(self, organization_id: str) -> list[User]:
        rows: list[User] = []
        for (identity_id, org_id), membership in self._store.memberships.items():
            if org_id != organization_id:
                continue
            identity = self._store.identities.get(identity_id)
            if identity is None:
                continue
            rows.append(project_user(identity, membership))
        return rows

    def list_independent(self) -> list[User]:
        return [
            project_user(identity, None)
            for identity in self._store.identities.values()
            if not self._store.memberships_for(identity.id)
        ]

    def set_roles(self, user_id: UserId, roles: Sequence[Role]) -> User:
        organization_id = self._unique_organization_id(user_id)
        return self.set_roles_in_organization(user_id, organization_id, roles)

    def set_apps(self, user_id: UserId, apps: Sequence[AppId]) -> User:
        organization_id = self._unique_organization_id(user_id)
        return self.set_apps_in_organization(user_id, organization_id, apps)

    def set_roles_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        roles: Sequence[Role],
    ) -> User:
        identity = self._require_identity(user_id)
        if organization_id is None:
            updated = Identity(
                id=identity.id,
                email=identity.email,
                account_status=identity.account_status,
                personal_roles=tuple(roles),
                personal_apps=identity.personal_apps,
                personal_status=identity.personal_status,
            )
            self._store.identities[user_id] = updated
            return self._require_projection(user_id, None)
        membership = self._require_membership(user_id, organization_id)
        updated_membership = Membership(
            identity_id=membership.identity_id,
            organization_id=membership.organization_id,
            status=membership.status,
            roles=tuple(roles),
            apps=membership.apps,
        )
        self._store.memberships[(user_id, organization_id)] = updated_membership
        return project_user(identity, updated_membership)

    def set_apps_in_organization(
        self,
        user_id: UserId,
        organization_id: str | None,
        apps: Sequence[AppId],
    ) -> User:
        identity = self._require_identity(user_id)
        if organization_id is None:
            updated = Identity(
                id=identity.id,
                email=identity.email,
                account_status=identity.account_status,
                personal_roles=identity.personal_roles,
                personal_apps=tuple(apps),
                personal_status=identity.personal_status,
            )
            self._store.identities[user_id] = updated
            return self._require_projection(user_id, None)
        membership = self._require_membership(user_id, organization_id)
        updated_membership = Membership(
            identity_id=membership.identity_id,
            organization_id=membership.organization_id,
            status=membership.status,
            roles=membership.roles,
            apps=tuple(apps),
        )
        self._store.memberships[(user_id, organization_id)] = updated_membership
        return project_user(identity, updated_membership)

    def set_blocked(self, user_id: UserId, blocked: bool) -> User:
        identity = self._require_identity(user_id)
        if not blocked and identity.account_status is not UserStatus.DISABLED:
            return self._require_account_projection(user_id)
        if blocked:
            if identity.account_status is not UserStatus.DISABLED:
                self._store.status_before_block[user_id] = identity.account_status
            account_status = UserStatus.DISABLED
        else:
            account_status = self._store.status_before_block.pop(
                user_id, UserStatus.ACTIVE
            )
            if account_status is UserStatus.DISABLED:
                account_status = UserStatus.ACTIVE
        updated = Identity(
            id=identity.id,
            email=identity.email,
            account_status=account_status,
            personal_roles=identity.personal_roles,
            personal_apps=identity.personal_apps,
            personal_status=identity.personal_status,
        )
        self._store.identities[user_id] = updated
        return self._require_account_projection(user_id)

    def suspend_membership(
        self, user_id: UserId, organization_id: str
    ) -> User:
        identity = self._require_identity(user_id)
        membership = self._require_membership(user_id, organization_id)
        key = (user_id, organization_id)
        if membership.status is not UserStatus.DISABLED:
            self._store.membership_status_before_suspend[key] = membership.status
        updated_membership = Membership(
            identity_id=membership.identity_id,
            organization_id=membership.organization_id,
            status=UserStatus.DISABLED,
            roles=membership.roles,
            apps=membership.apps,
        )
        self._store.memberships[key] = updated_membership
        return project_user(identity, updated_membership)

    def restore_membership(
        self, user_id: UserId, organization_id: str
    ) -> User:
        identity = self._require_identity(user_id)
        membership = self._require_membership(user_id, organization_id)
        if membership.status is not UserStatus.DISABLED:
            return project_user(identity, membership)
        key = (user_id, organization_id)
        restored_status = self._store.membership_status_before_suspend.pop(
            key, UserStatus.ACTIVE
        )
        if restored_status is UserStatus.DISABLED:
            restored_status = UserStatus.ACTIVE
        updated_membership = Membership(
            identity_id=membership.identity_id,
            organization_id=membership.organization_id,
            status=restored_status,
            roles=membership.roles,
            apps=membership.apps,
        )
        self._store.memberships[key] = updated_membership
        return project_user(identity, updated_membership)

    def active_membership(
        self, subject: str, organization_id: str
    ) -> Membership | None:
        user_id = UserId(subject)
        identity = self._store.identities.get(user_id)
        membership = self._store.memberships.get((user_id, organization_id))
        if identity is None or membership is None:
            return None
        if not membership_is_active(membership, identity):
            return None
        organization = self._store.organizations.get(organization_id)
        if organization is None or not organization.active:
            return None
        return membership

    def search_identities(
        self,
        *,
        scope: DirectoryScope,
        organization_id: str | None,
        query: str | None,
        offset: int,
        limit: int,
    ) -> DirectoryPage:
        needle = (query or "").strip().casefold()
        entries: list[DirectoryEntry] = []
        for identity in self._store.identities.values():
            memberships = self.memberships_of(identity.id)
            if scope is DirectoryScope.INDEPENDENT and memberships:
                continue
            if scope is DirectoryScope.ORGANIZATION and not any(
                membership.organization_id == organization_id
                for membership in memberships
            ):
                continue
            if needle and not (
                needle in str(identity.email).casefold()
                or needle in str(identity.id).casefold()
            ):
                continue
            entries.append(
                DirectoryEntry(identity=identity, memberships=tuple(memberships))
            )
        entries.sort(
            key=lambda entry: (
                str(entry.identity.email).casefold(),
                str(entry.identity.id),
            )
        )
        return DirectoryPage(
            entries=tuple(entries[offset : offset + limit]),
            total=len(entries),
            offset=offset,
            limit=limit,
        )

    def memberships_of(self, user_id: UserId) -> list[Membership]:
        return sorted(
            self._store.memberships_for(user_id),
            key=lambda membership: membership.organization_id,
        )

    def attach_membership(
        self,
        user_id: UserId,
        organization_id: str,
        *,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        status: UserStatus,
    ) -> Membership:
        self._require_identity(user_id)
        key = (user_id, organization_id)
        if key in self._store.memberships:
            raise ConflictError(
                "Identity is already a member of this organization"
            )
        membership = Membership(
            identity_id=user_id,
            organization_id=organization_id,
            status=status,
            roles=tuple(roles),
            apps=tuple(apps),
        )
        self._store.memberships[key] = membership
        return membership

    def remove_membership(self, user_id: UserId, organization_id: str) -> None:
        self._require_membership(user_id, organization_id)
        key = (user_id, organization_id)
        del self._store.memberships[key]
        self._store.membership_status_before_suspend.pop(key, None)

    def _unique_organization_id(self, user_id: UserId) -> str | None:
        memberships = self._store.memberships_for(user_id)
        if not memberships:
            if user_id not in self._store.identities:
                raise KeyError(f"Unknown user: {user_id}")
            return None
        if len(memberships) != 1:
            raise KeyError(f"Unknown user: {user_id}")
        return memberships[0].organization_id

    def _require_identity(self, user_id: UserId) -> Identity:
        identity = self._store.identities.get(user_id)
        if identity is None:
            raise KeyError(f"Unknown user: {user_id}")
        return identity

    def _require_membership(
        self, user_id: UserId, organization_id: str
    ) -> Membership:
        membership = self._store.memberships.get((user_id, organization_id))
        if membership is None:
            raise KeyError(f"Unknown user: {user_id}")
        return membership

    def _require_projection(
        self, user_id: UserId, organization_id: str | None
    ) -> User:
        user = self._store.project(user_id, organization_id)
        if user is None:
            raise KeyError(f"Unknown user: {user_id}")
        return user

    def _require_account_projection(self, user_id: UserId) -> User:
        """Project a block/unblock result without requiring a unique membership.

        Block is identity-scoped. Unique lookup is valid for zero or one
        memberships; extra memberships return the independent/personal
        projection of the updated identity instead of picking an organization.
        """
        identity = self._require_identity(user_id)
        unique = self._store.unique_projection(user_id)
        if unique is not None:
            return unique
        return project_user(identity, None)


class MemoryInvitation:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def invite(
        self,
        email: Email,
        organization_id: str | None,
        roles: Sequence[Role],
        apps: Sequence[AppId],
        *,
        subject: UserId | None = None,
    ) -> User:
        """Create a new identity. ``subject`` pins the Auth0 user id (USM-31).

        An existing email or subject is a conflict; never link by email.
        """
        email_key = str(email).lower()
        if self._store.emails.get(email_key) is not None:
            raise ConflictError(f"Email already exists: {email}")
        if subject is not None and subject in self._store.identities:
            raise ConflictError(f"Identity already exists: {subject}")

        user_id = subject if subject is not None else UserId(str(uuid.uuid4()))
        identity = Identity(
            id=user_id,
            email=email,
            account_status=UserStatus.ACTIVE,
            personal_roles=tuple(roles) if organization_id is None else (),
            personal_apps=tuple(apps) if organization_id is None else (),
            personal_status=UserStatus.INVITED,
        )
        self._store.identities[user_id] = identity
        self._store.emails[email_key] = user_id
        if organization_id is None:
            return project_user(identity, None)
        membership = Membership(
            identity_id=user_id,
            organization_id=organization_id,
            status=UserStatus.INVITED,
            roles=tuple(roles),
            apps=tuple(apps),
        )
        self._store.memberships[(user_id, organization_id)] = membership
        return project_user(identity, membership)


def seed_identity_membership(
    store: InMemoryStore,
    *,
    user_id: str,
    email: str,
    organization_id: str,
    roles: Sequence[Role],
    apps: Sequence[AppId],
    status: UserStatus = UserStatus.ACTIVE,
) -> User:
    """Insert an identity plus one active (or specified) membership.

    Reusing ``user_id`` adds another membership to the same identity so tests
    can seed a shared member without linking accounts by email.
    """
    identity_id = UserId(user_id)
    existing = store.identities.get(identity_id)
    if existing is not None and str(existing.email).lower() != email.lower():
        raise ConflictError(f"Identity already exists with a different email: {user_id}")
    email_owner = store.emails.get(email.lower())
    if email_owner is not None and email_owner != identity_id:
        raise ConflictError(f"Email already exists: {email}")
    identity = existing or Identity(
        id=identity_id,
        email=Email(email),
        account_status=UserStatus.ACTIVE,
    )
    membership = Membership(
        identity_id=identity_id,
        organization_id=organization_id,
        status=status,
        roles=tuple(roles),
        apps=tuple(apps),
    )
    store.identities[identity_id] = identity
    store.memberships[(identity_id, organization_id)] = membership
    store.emails[email.lower()] = identity_id
    return project_user(identity, membership)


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
