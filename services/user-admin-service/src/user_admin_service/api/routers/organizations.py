"""Platform organization lifecycle and administrator delegation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.api.access import PlatformAccess, require_platform_operation
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.deps import get_directory, get_organizations
from user_admin_service.api.errors import ConflictError, NotFoundError, ValidationError
from user_admin_service.api.schemas import (
    CreateOrganizationRequest,
    DesignateAdministratorRequest,
    RenameOrganizationRequest,
    SetAllowedAppsRequest,
    organization_to_dict,
    user_to_dict,
)
from user_admin_service.application import (
    create_organization,
    designate_organization_admin,
    get_organization,
    list_organization_administrators,
    list_organizations,
    rename_organization,
    revoke_organization_admin,
    set_organization_active,
    set_organization_allowed_apps,
)
from user_admin_service.application.ports import (
    ConflictError as DirectoryConflictError,
)
from user_admin_service.application.ports import OrganizationPort, UserDirectoryPort
from user_admin_service.domain import UserId

_AUTH_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {
        "description": "Missing or invalid bearer token",
        "content": {
            "application/json": {
                "example": {"error": "unauthorized", "message": "Unauthorized"}
            }
        },
    },
    403: {
        "description": "Authenticated but missing platform privilege",
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
    404: {
        "description": "Unknown organization or member",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown organization"}
            }
        },
    },
    409: {
        "description": "Name or membership conflict",
        "content": {
            "application/json": {
                "example": {
                    "error": "conflict",
                    "message": "Organization name already exists",
                }
            }
        },
    },
    422: {
        "description": "Invalid organization name or request",
        "content": {
            "application/json": {
                "example": {
                    "error": "validation_error",
                    "message": "Invalid organization name",
                }
            }
        },
    },
}

router = APIRouter(
    prefix="/v1/platform/organizations", tags=["platform-organizations"]
)


def _audit(
    access: PlatformAccess,
    *,
    action: str,
    outcome: str,
    organization_id: str | None = None,
    target: str | None = None,
) -> None:
    record_audit(
        actor=access.principal.sub,
        target=target,
        scope="platform",
        organization_id=organization_id,
        action=action,
        outcome=outcome,
    )


@router.get(
    "",
    responses=_AUTH_RESPONSES,
    summary="List organizations, including inactive",
)
def list_all(
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "list_organizations")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> list[dict[str, Any]]:
    rows = [organization_to_dict(item) for item in list_organizations(organizations)]
    _audit(access, action="list_organizations", outcome="allowed")
    return rows


@router.post(
    "",
    status_code=201,
    responses=_AUTH_RESPONSES,
    summary="Create an organization",
)
def create(
    body: CreateOrganizationRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "create_organization")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = create_organization(
            organizations, body.name, body.allowed_apps
        )
    except DirectoryConflictError as exc:
        _audit(access, action="create_organization", outcome="conflict")
        raise ConflictError(str(exc)) from exc
    except ValueError as exc:
        _audit(access, action="create_organization", outcome="denied")
        raise ValidationError(str(exc)) from exc
    _audit(
        access,
        action="create_organization",
        outcome="allowed",
        organization_id=organization.id,
        target=organization.id,
    )
    return organization_to_dict(organization)


@router.get(
    "/{organization_id}",
    responses=_AUTH_RESPONSES,
    summary="Retrieve an organization, including inactive",
)
def retrieve(
    organization_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "get_organization")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = get_organization(organizations, organization_id)
    except KeyError as exc:
        _audit(
            access,
            action="get_organization",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="get_organization",
        outcome="allowed",
        organization_id=organization_id,
        target=organization_id,
    )
    return organization_to_dict(organization)


@router.patch(
    "/{organization_id}",
    responses=_AUTH_RESPONSES,
    summary="Rename an organization",
)
def rename(
    organization_id: str,
    body: RenameOrganizationRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "rename_organization")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = rename_organization(organizations, organization_id, body.name)
    except DirectoryConflictError as exc:
        _audit(
            access,
            action="rename_organization",
            outcome="conflict",
            organization_id=organization_id,
        )
        raise ConflictError(str(exc)) from exc
    except ValueError as exc:
        _audit(
            access,
            action="rename_organization",
            outcome="denied",
            organization_id=organization_id,
        )
        raise ValidationError(str(exc)) from exc
    except KeyError as exc:
        _audit(
            access,
            action="rename_organization",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="rename_organization",
        outcome="allowed",
        organization_id=organization_id,
        target=organization_id,
    )
    return organization_to_dict(organization)


@router.post(
    "/{organization_id}/deactivate",
    responses=_AUTH_RESPONSES,
    summary="Deactivate an organization without deleting memberships",
)
def deactivate(
    organization_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "deactivate_organization")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = set_organization_active(organizations, organization_id, False)
    except KeyError as exc:
        _audit(
            access,
            action="deactivate_organization",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="deactivate_organization",
        outcome="allowed",
        organization_id=organization_id,
        target=organization_id,
    )
    return organization_to_dict(organization)


@router.post(
    "/{organization_id}/reactivate",
    responses=_AUTH_RESPONSES,
    summary="Reactivate an organization",
)
def reactivate(
    organization_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "reactivate_organization")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = set_organization_active(organizations, organization_id, True)
    except KeyError as exc:
        _audit(
            access,
            action="reactivate_organization",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="reactivate_organization",
        outcome="allowed",
        organization_id=organization_id,
        target=organization_id,
    )
    return organization_to_dict(organization)


@router.patch(
    "/{organization_id}/allowed-apps",
    responses=_AUTH_RESPONSES,
    summary="Set apps a delegated administrator may grant",
)
def patch_allowed_apps(
    organization_id: str,
    body: SetAllowedAppsRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:apps", "set_allowed_apps")
    ),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        organization = set_organization_allowed_apps(
            organizations, organization_id, body.allowed_apps
        )
    except KeyError as exc:
        _audit(
            access,
            action="set_allowed_apps",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="set_allowed_apps",
        outcome="allowed",
        organization_id=organization_id,
        target=organization_id,
    )
    return organization_to_dict(organization)


@router.get(
    "/{organization_id}/administrators",
    responses=_AUTH_RESPONSES,
    summary="List organization administrators",
)
def list_admins(
    organization_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "list_organization_admins")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> list[dict[str, Any]]:
    try:
        users = list_organization_administrators(
            directory, organizations, organization_id
        )
    except KeyError as exc:
        _audit(
            access,
            action="list_organization_admins",
            outcome="not_found",
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown organization") from exc
    _audit(
        access,
        action="list_organization_admins",
        outcome="allowed",
        organization_id=organization_id,
    )
    return [user_to_dict(user) for user in users]


@router.post(
    "/{organization_id}/administrators",
    status_code=201,
    responses=_AUTH_RESPONSES,
    summary="Designate an existing member as organization administrator",
)
def designate(
    organization_id: str,
    body: DesignateAdministratorRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:roles", "designate_organization_admin")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        user = designate_organization_admin(
            directory, organizations, UserId(body.user_id), organization_id
        )
    except DirectoryConflictError as exc:
        _audit(
            access,
            action="designate_organization_admin",
            outcome="conflict",
            organization_id=organization_id,
            target=body.user_id,
        )
        raise ConflictError(str(exc)) from exc
    except PermissionError as exc:
        _audit(
            access,
            action="designate_organization_admin",
            outcome="denied",
            organization_id=organization_id,
            target=body.user_id,
        )
        raise ForbiddenError(str(exc)) from exc
    except KeyError as exc:
        _audit(
            access,
            action="designate_organization_admin",
            outcome="not_found",
            organization_id=organization_id,
            target=body.user_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    _audit(
        access,
        action="designate_organization_admin",
        outcome="allowed",
        organization_id=organization_id,
        target=body.user_id,
    )
    return user_to_dict(user)


@router.delete(
    "/{organization_id}/administrators/{user_id}",
    responses=_AUTH_RESPONSES,
    summary="Revoke organization administrator while keeping membership",
)
def revoke(
    organization_id: str,
    user_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:roles", "revoke_organization_admin")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        user = revoke_organization_admin(
            directory,
            organizations,
            UserId(user_id),
            organization_id,
            allow_last_admin=True,
        )
    except DirectoryConflictError as exc:
        _audit(
            access,
            action="revoke_organization_admin",
            outcome="conflict",
            organization_id=organization_id,
            target=user_id,
        )
        raise ConflictError(str(exc)) from exc
    except KeyError as exc:
        _audit(
            access,
            action="revoke_organization_admin",
            outcome="not_found",
            organization_id=organization_id,
            target=user_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    _audit(
        access,
        action="revoke_organization_admin",
        outcome="allowed",
        organization_id=organization_id,
        target=user_id,
    )
    return user_to_dict(user)
