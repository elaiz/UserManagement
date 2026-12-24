"""Organization vs platform authorization contexts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends

from user_admin_service.adapters.devauth import Principal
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
    permissions_for_grants,
)


@dataclass(frozen=True, slots=True)
class OrganizationAccess:
    principal: Principal
    organization_id: str


@dataclass(frozen=True, slots=True)
class PlatformAccess:
    principal: Principal


def require_organization_operation(
    permission: str,
) -> Callable[..., OrganizationAccess]:
    """Live membership check for organization-scoped admin routes."""

    def _check(
        principal: Principal = Depends(get_current_principal),
        directory: UserDirectoryPort = Depends(get_directory),
        organizations: OrganizationPort = Depends(get_organizations),
    ) -> OrganizationAccess:
        if permission not in principal.permissions:
            raise ForbiddenError(f"Missing permission: {permission}")

        organization_id = principal.org_id.strip()
        if not organization_id:
            raise ForbiddenError("Authenticated principal has no organization")

        organization = organizations.get(organization_id)
        if organization is None or not organization.active:
            raise ForbiddenError("Organization is inactive or unknown")

        membership = directory.active_membership(principal.sub, organization_id)
        if membership is None:
            raise ForbiddenError("No active membership in this organization")

        if AppId.USM not in membership.apps:
            raise ForbiddenError("Missing application grant: usm")
        if Role.ADMIN not in membership.roles:
            raise ForbiddenError("Active membership is not an organization admin")

        derived = permissions_for_grants(membership.roles, membership.apps)
        if permission not in derived:
            raise ForbiddenError(f"Missing permission: {permission}")

        # Token claims are an upper bound; other memberships are never unioned.
        if "usm" not in principal.apps:
            raise ForbiddenError("Missing application grant: usm")
        if "admin" not in principal.roles:
            raise ForbiddenError("Missing admin role")

        return OrganizationAccess(
            principal=principal, organization_id=organization_id
        )

    return _check


def require_platform_operation(
    permission: str | None = None,
) -> Callable[..., PlatformAccess]:
    """Dual check: platform:admin claim plus a server-side assignment."""

    def _check(
        principal: Principal = Depends(get_current_principal),
        platform: PlatformPrivilegePort = Depends(get_platform_privileges),
    ) -> PlatformAccess:
        if principal.org_id.strip():
            raise ForbiddenError(
                "Platform operations require a token without an organization"
            )
        if PLATFORM_ADMIN not in principal.permissions:
            raise ForbiddenError("Missing permission: platform:admin")
        if not platform.is_granted(principal.sub):
            raise ForbiddenError("Platform privilege is not assigned")
        if permission and permission not in principal.permissions:
            raise ForbiddenError(f"Missing permission: {permission}")
        return PlatformAccess(principal=principal)

    return _check
