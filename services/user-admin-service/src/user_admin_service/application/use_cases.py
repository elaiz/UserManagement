"""Thin use cases that depend only on application ports."""

from __future__ import annotations

from collections.abc import Sequence

from user_admin_service.application.ports import (
    ConflictError,
    InvitationPort,
    OrganizationPort,
    UserDirectoryPort,
)
from user_admin_service.domain import (
    AppId,
    DirectoryEntry,
    DirectoryPage,
    DirectoryScope,
    Email,
    Role,
    User,
    UserId,
    UserStatus,
    apps_within_ceiling,
    membership_is_active,
    validate_organization_name,
)
from user_admin_service.domain.types import Membership, Organization


def invite_user(
    invitation: InvitationPort,
    organizations: OrganizationPort,
    email: Email,
    organization_id: str | None,
    roles: Sequence[Role],
    apps: Sequence[AppId],
    *,
    require_active: bool = True,
) -> User:
    if organization_id is not None:
        organization = organizations.get(organization_id)
        if organization is None:
            raise ValueError(f"Unknown organization: {organization_id}")
        if require_active and not organization.active:
            raise PermissionError("Organization is inactive")
        require_apps_allowed(organization, apps)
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
    organizations: OrganizationPort | None = None,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    if organization_id is not None and organizations is not None:
        organization = organizations.get(organization_id)
        if organization is None:
            raise ValueError(f"Unknown organization: {organization_id}")
        require_apps_allowed(organization, apps)
    return directory.set_apps_in_organization(user_id, organization_id, apps)


def set_user_blocked(
    directory: UserDirectoryPort,
    user_id: UserId,
    blocked: bool,
) -> User:
    if directory.get_identity(user_id) is None:
        raise KeyError(f"Unknown user: {user_id}")
    return directory.set_blocked(user_id, blocked)


def disable_in_scope(
    directory: UserDirectoryPort,
    user_id: UserId,
    scope: str,
    organization_id: str | None,
    *,
    allow_last_admin: bool = True,
) -> User:
    """Disable one membership or block the whole identity.

    Membership disable never calls ``set_blocked``. Account disable overlays
    ``account_status`` without rewriting memberships.
    """
    if scope == "membership":
        if not organization_id:
            raise ValueError("organization_id is required for membership scope")
        return suspend_membership(
            directory,
            user_id,
            organization_id,
            allow_last_admin=allow_last_admin,
        )
    if scope == "account":
        return set_user_blocked(directory, user_id, True)
    raise ValueError(f"Invalid disable scope: {scope}")


def enable_in_scope(
    directory: UserDirectoryPort,
    user_id: UserId,
    scope: str,
    organization_id: str | None,
) -> User:
    """Restore one membership or unblock the whole identity.

    Account enable does not restore previously suspended memberships.
    Membership enable cannot undo a platform account block.
    """
    if scope == "membership":
        if not organization_id:
            raise ValueError("organization_id is required for membership scope")
        return restore_membership(directory, user_id, organization_id)
    if scope == "account":
        return set_user_blocked(directory, user_id, False)
    raise ValueError(f"Invalid disable scope: {scope}")


def require_apps_allowed(
    organization: Organization, apps: Sequence[AppId]
) -> None:
    if not apps_within_ceiling(apps, organization.allowed_apps):
        raise PermissionError(
            "Requested apps exceed the organization allowed apps"
        )


def require_organization(
    organizations: OrganizationPort, organization_id: str
) -> Organization:
    organization = organizations.get(organization_id)
    if organization is None:
        raise KeyError(f"Unknown organization: {organization_id}")
    return organization


def list_organizations(organizations: OrganizationPort) -> list[Organization]:
    return organizations.list()


def create_organization(
    organizations: OrganizationPort,
    name: str,
    allowed_apps: Sequence[AppId] | None = None,
) -> Organization:
    validate_organization_name(name)
    return organizations.create(name, allowed_apps)


def get_organization(
    organizations: OrganizationPort, organization_id: str
) -> Organization:
    return require_organization(organizations, organization_id)


def rename_organization(
    organizations: OrganizationPort, organization_id: str, name: str
) -> Organization:
    require_organization(organizations, organization_id)
    validate_organization_name(name)
    return organizations.rename(organization_id, name)


def set_organization_active(
    organizations: OrganizationPort, organization_id: str, active: bool
) -> Organization:
    require_organization(organizations, organization_id)
    return organizations.set_active(organization_id, active)


def set_organization_allowed_apps(
    organizations: OrganizationPort,
    organization_id: str,
    apps: Sequence[AppId],
) -> Organization:
    require_organization(organizations, organization_id)
    return organizations.set_allowed_apps(organization_id, apps)


def list_organization_administrators(
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
    organization_id: str,
) -> list[User]:
    require_organization(organizations, organization_id)
    return [
        user
        for user in directory.list_by_organization(organization_id)
        if Role.ADMIN in user.roles
    ]


def _identity_or_membership_missing(
    directory: UserDirectoryPort, user_id: UserId, organization_id: str
) -> None:
    membership = directory.get_membership(user_id, organization_id)
    if membership is not None:
        return
    if directory.get_identity(user_id) is not None:
        raise ConflictError(
            "Identity is not a member of this organization; attach membership "
            "via POST /v1/platform/identities/{user_id}/memberships (USM-31)"
        )
    raise KeyError(f"Unknown user: {user_id}")


def designate_organization_admin(
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
    user_id: UserId,
    organization_id: str,
) -> User:
    organization = require_organization(organizations, organization_id)
    _identity_or_membership_missing(directory, user_id, organization_id)
    current = directory.get_membership(user_id, organization_id)
    if current is None:
        raise KeyError(f"Unknown user: {user_id}")
    roles = list(current.roles)
    if Role.ADMIN not in roles:
        roles.append(Role.ADMIN)
    apps = list(current.apps)
    if AppId.USM not in apps:
        if AppId.USM not in organization.allowed_apps:
            raise PermissionError(
                "Organization does not allow the usm application"
            )
        apps.append(AppId.USM)
    require_apps_allowed(organization, apps)
    directory.set_roles_in_organization(user_id, organization_id, roles)
    return directory.set_apps_in_organization(user_id, organization_id, apps)


def revoke_organization_admin(
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
    user_id: UserId,
    organization_id: str,
    *,
    allow_last_admin: bool = True,
) -> User:
    require_organization(organizations, organization_id)
    _identity_or_membership_missing(directory, user_id, organization_id)
    current = directory.get_membership(user_id, organization_id)
    if current is None:
        raise KeyError(f"Unknown user: {user_id}")
    if (
        not allow_last_admin
        and Role.ADMIN in current.roles
        and current.status is UserStatus.ACTIVE
        and count_active_administrators(directory, organization_id) <= 1
    ):
        raise ConflictError(
            "Cannot revoke the last active organization administrator"
        )
    roles = [role for role in current.roles if role is not Role.ADMIN]
    return directory.set_roles_in_organization(user_id, organization_id, roles)


def count_active_administrators(
    directory: UserDirectoryPort, organization_id: str
) -> int:
    count = 0
    for user in directory.list_by_organization(organization_id):
        if Role.ADMIN not in user.roles or AppId.USM not in user.apps:
            continue
        identity = directory.get_identity(user.id)
        if identity is None:
            continue
        membership = Membership(
            identity_id=user.id,
            organization_id=organization_id,
            status=user.status,
            roles=user.roles,
            apps=user.apps,
        )
        # project_user copies identity DISABLED onto the projection, so a
        # membership-disabled admin is already UserStatus.DISABLED here.
        if membership_is_active(membership, identity):
            count += 1
    return count


def suspend_membership(
    directory: UserDirectoryPort,
    user_id: UserId,
    organization_id: str,
    *,
    allow_last_admin: bool = True,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    current = directory.get_membership(user_id, organization_id)
    if current is None:
        raise KeyError(f"Unknown user: {user_id}")
    if (
        not allow_last_admin
        and Role.ADMIN in current.roles
        and current.status is UserStatus.ACTIVE
        and count_active_administrators(directory, organization_id) <= 1
    ):
        raise ConflictError(
            "Cannot suspend the last active organization administrator"
        )
    return directory.suspend_membership(user_id, organization_id)


def restore_membership(
    directory: UserDirectoryPort,
    user_id: UserId,
    organization_id: str,
) -> User:
    _require_user_in_organization(directory, user_id, organization_id)
    return directory.restore_membership(user_id, organization_id)


def search_directory(
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
    *,
    scope: DirectoryScope,
    organization_id: str | None,
    query: str | None,
    offset: int,
    limit: int,
) -> DirectoryPage:
    """One row per identity; ``total`` counts identities, not memberships."""
    if scope is DirectoryScope.ORGANIZATION:
        if not organization_id:
            raise ValueError("organization_id is required for organization scope")
        require_organization(organizations, organization_id)
    elif organization_id is not None:
        raise ValueError("organization_id is only valid for organization scope")
    return directory.search_identities(
        scope=scope,
        organization_id=organization_id,
        query=query,
        offset=offset,
        limit=limit,
    )


def get_directory_entry(
    directory: UserDirectoryPort, user_id: UserId
) -> DirectoryEntry:
    identity = directory.get_identity(user_id)
    if identity is None:
        raise KeyError(f"Unknown user: {user_id}")
    return DirectoryEntry(
        identity=identity,
        memberships=tuple(directory.memberships_of(user_id)),
    )


def onboard_identity(
    invitation: InvitationPort,
    email: Email,
    roles: Sequence[Role],
    apps: Sequence[AppId],
    *,
    subject: UserId | None = None,
) -> User:
    """Create an independent identity with personal grants only.

    Personal grants sit outside any organization app ceiling. An existing
    email or subject is a conflict; identities are never linked by email.
    """
    return invitation.invite(email, None, roles, apps, subject=subject)


def attach_membership(
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
    user_id: UserId,
    organization_id: str,
    roles: Sequence[Role],
    apps: Sequence[AppId],
    status: UserStatus = UserStatus.INVITED,
) -> Membership:
    """Add one organization membership to an existing identity.

    Personal grants, account status, and other memberships are unchanged.
    """
    if directory.get_identity(user_id) is None:
        raise KeyError(f"Unknown user: {user_id}")
    organization = require_organization(organizations, organization_id)
    require_apps_allowed(organization, apps)
    if directory.get_membership(user_id, organization_id) is not None:
        raise ConflictError(
            "Identity is already a member of this organization"
        )
    return directory.attach_membership(
        user_id,
        organization_id,
        roles=roles,
        apps=apps,
        status=status,
    )


def remove_membership(
    directory: UserDirectoryPort,
    user_id: UserId,
    organization_id: str,
) -> None:
    """Delete one membership; personal grants and account status are unchanged."""
    if directory.get_identity(user_id) is None:
        raise KeyError(f"Unknown user: {user_id}")
    if directory.get_membership(user_id, organization_id) is None:
        raise KeyError(f"Unknown membership: {user_id} in {organization_id}")
    directory.remove_membership(user_id, organization_id)


def reject_org_admin_promotion(
    current_roles: Sequence[Role], requested_roles: Sequence[Role]
) -> None:
    if Role.ADMIN in requested_roles and Role.ADMIN not in current_roles:
        raise PermissionError(
            "Organization administrators cannot designate other administrators"
        )


def reject_org_admin_demotion(
    current_roles: Sequence[Role], requested_roles: Sequence[Role]
) -> None:
    if Role.ADMIN in current_roles and Role.ADMIN not in requested_roles:
        raise PermissionError(
            "Organization administrators cannot revoke administrator authority"
        )


def reject_org_admin_usm_removal_from_admin(
    current_roles: Sequence[Role], requested_apps: Sequence[AppId]
) -> None:
    if Role.ADMIN in current_roles and AppId.USM not in requested_apps:
        raise PermissionError(
            "Organization administrators cannot remove USM from an administrator"
        )


def reject_org_admin_inactive_target(current: User) -> None:
    # A suspended membership and an account block both project as DISABLED.
    if current.status is UserStatus.DISABLED:
        raise PermissionError(
            "Organization administrators can manage only active members"
        )


def reject_org_admin_last_admin_demotion(
    directory: UserDirectoryPort,
    user_id: UserId,
    organization_id: str,
    requested_roles: Sequence[Role],
) -> None:
    current = directory.get_membership(user_id, organization_id)
    if current is None:
        raise KeyError(f"Unknown user: {user_id}")
    if Role.ADMIN not in current.roles or Role.ADMIN in requested_roles:
        return
    if current.status is not UserStatus.ACTIVE:
        return
    if count_active_administrators(directory, organization_id) <= 1:
        raise ConflictError(
            "Cannot remove the last active organization administrator"
        )


__all__ = [
    "ConflictError",
    "assign_apps",
    "assign_apps_in_organization",
    "assign_roles",
    "assign_roles_in_organization",
    "attach_membership",
    "count_active_administrators",
    "create_organization",
    "designate_organization_admin",
    "disable_in_scope",
    "enable_in_scope",
    "get_directory_entry",
    "get_organization",
    "get_user",
    "get_user_in_organization",
    "invite_user",
    "list_independent_users",
    "list_organization_administrators",
    "list_organizations",
    "list_users",
    "list_users_in_organization",
    "onboard_identity",
    "reject_org_admin_demotion",
    "reject_org_admin_inactive_target",
    "reject_org_admin_last_admin_demotion",
    "reject_org_admin_promotion",
    "reject_org_admin_usm_removal_from_admin",
    "remove_membership",
    "rename_organization",
    "require_apps_allowed",
    "require_organization",
    "restore_membership",
    "revoke_organization_admin",
    "search_directory",
    "set_organization_active",
    "set_organization_allowed_apps",
    "set_user_blocked",
    "suspend_membership",
]
