"""Organization vs platform authorization contexts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Request

from user_admin_service.adapters.devauth import Principal
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError, get_current_principal
from user_admin_service.api.deps import (
    get_directory,
    get_organizations,
    get_platform_privileges,
)
from user_admin_service.application.ports import (
    OrganizationPort,
    PlatformPrivilegePort,
    UserDirectoryPort,
)
from user_admin_service.domain import (
    PLATFORM_ADMIN,
    AppId,
    Role,
    UserId,
    UserStatus,
    effective_apps,
    permissions_for_grants,
)


@dataclass(frozen=True, slots=True)
class OrganizationAccess:
    principal: Principal
    organization_id: str


@dataclass(frozen=True, slots=True)
class PlatformAccess:
    principal: Principal


def _path_user_id(request: Request) -> str | None:
    user_id = request.path_params.get("user_id")
    return str(user_id) if user_id is not None else None


def _audit_denied(
    *,
    principal: Principal,
    target: str | None,
    scope: str,
    action: str,
    organization_id: str | None,
    target_scope: str | None = None,
) -> None:
    record_audit(
        actor=principal.sub,
        target=target,
        scope=scope,
        organization_id=organization_id,
        action=action,
        outcome="denied",
        target_scope=target_scope,
    )


def require_active_identity(
    principal: Principal = Depends(get_current_principal),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Principal:
    """Identity routes skip permission checks but honor directory suspension.

    Subjects with no directory identity pass. A blocked account is denied for
    every token. A token with ``org_id`` is denied when that membership is
    suspended; ``invited`` memberships and personal tokens are unaffected.
    """
    user_id = UserId(principal.sub)
    identity = directory.get_identity(user_id)
    if identity is None:
        return principal
    if identity.account_status is UserStatus.DISABLED:
        raise ForbiddenError("Account is disabled")
    organization_id = principal.org_id.strip()
    if organization_id:
        membership = directory.get_membership(user_id, organization_id)
        if membership is not None and membership.status is UserStatus.DISABLED:
            raise ForbiddenError("Membership is suspended")
    return principal


def require_organization_operation(
    permission: str,
    action: str,
) -> Callable[..., OrganizationAccess]:
    """Live membership check for organization-scoped admin routes."""

    def _check(
        request: Request,
        principal: Principal = Depends(get_current_principal),
        directory: UserDirectoryPort = Depends(get_directory),
        organizations: OrganizationPort = Depends(get_organizations),
    ) -> OrganizationAccess:
        organization_id = principal.org_id.strip()
        target = _path_user_id(request)
        audit_org = organization_id or None

        def _deny(message: str) -> None:
            _audit_denied(
                principal=principal,
                target=target,
                scope="organization",
                action=action,
                organization_id=audit_org,
            )
            raise ForbiddenError(message)

        if permission not in principal.permissions:
            _deny(f"Missing permission: {permission}")

        if not organization_id:
            _deny("Authenticated principal has no organization")

        organization = organizations.get(organization_id)
        if organization is None or not organization.active:
            _deny("Organization is inactive or unknown")

        membership = directory.active_membership(principal.sub, organization_id)
        if membership is None:
            _deny("No active membership in this organization")

        granted_apps = effective_apps(membership.apps, organization.allowed_apps)
        if AppId.USM not in granted_apps:
            _deny("Missing application grant: usm")
        if Role.ADMIN not in membership.roles:
            _deny("Active membership is not an organization admin")

        derived = permissions_for_grants(membership.roles, granted_apps)
        if permission not in derived:
            _deny(f"Missing permission: {permission}")

        # Token claims are an upper bound; other memberships are never unioned.
        if "usm" not in principal.apps:
            _deny("Missing application grant: usm")
        if "admin" not in principal.roles:
            _deny("Missing admin role")

        return OrganizationAccess(
            principal=principal, organization_id=organization_id
        )

    return _check


def require_platform_operation(
    permission: str | None = None,
    action: str = "platform_operation",
    target_scope: str | None = None,
) -> Callable[..., PlatformAccess]:
    """Dual check: platform:admin claim plus a server-side assignment.

    A directory identity that is account-disabled is rejected even when the
    token and grant are otherwise valid. ``target_scope`` is recorded on
    guard denials when the route's target is known before the body is read.
    """

    def _check(
        request: Request,
        principal: Principal = Depends(get_current_principal),
        platform: PlatformPrivilegePort = Depends(get_platform_privileges),
        directory: UserDirectoryPort = Depends(get_directory),
    ) -> PlatformAccess:
        target = _path_user_id(request)
        # Body/query organization_id is not yet available in the guard.
        audit_org = principal.org_id.strip() or None

        def _deny(message: str) -> None:
            _audit_denied(
                principal=principal,
                target=target,
                scope="platform",
                action=action,
                organization_id=audit_org,
                target_scope=target_scope,
            )
            raise ForbiddenError(message)

        if principal.org_id.strip():
            _deny("Platform operations require a token without an organization")
        if PLATFORM_ADMIN not in principal.permissions:
            _deny("Missing permission: platform:admin")
        if not platform.is_granted(principal.sub):
            _deny("Platform privilege is not assigned")
        identity = directory.get_identity(UserId(principal.sub))
        if identity is not None and identity.account_status is UserStatus.DISABLED:
            _deny("Account is disabled")
        if permission and permission not in principal.permissions:
            _deny(f"Missing permission: {permission}")
        return PlatformAccess(principal=principal)

    return _check
