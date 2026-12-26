"""Platform Super Administrator user routes with explicit organization scope."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from user_admin_service.api.access import PlatformAccess, require_platform_operation
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.deps import get_directory, get_invitation, get_organizations
from user_admin_service.api.errors import ConflictError, NotFoundError, ValidationError
from user_admin_service.api.schemas import (
    PlatformAssignAppsRequest,
    PlatformAssignRolesRequest,
    PlatformInviteUserRequest,
    PlatformMembershipStatusRequest,
    coerce_membership_action,
    coerce_roles,
    user_to_dict,
)
from user_admin_service.application import (
    assign_apps_in_organization,
    assign_roles_in_organization,
    invite_user,
    list_independent_users,
    list_users,
    list_users_in_organization,
    restore_membership,
    suspend_membership,
)
from user_admin_service.application.ports import (
    ConflictError as DirectoryConflictError,
)
from user_admin_service.application.ports import (
    InvitationPort,
    OrganizationPort,
    UserDirectoryPort,
)
from user_admin_service.domain import Email, UserId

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
}

router = APIRouter(prefix="/v1/platform/users", tags=["platform-users"])


@router.post(
    "",
    status_code=201,
    responses=_AUTH_RESPONSES,
    summary="Invite a user into an organization or as independent",
)
def invite(
    body: PlatformInviteUserRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "invite_user")
    ),
    invitation: InvitationPort = Depends(get_invitation),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        roles = coerce_roles(body.roles)
        user = invite_user(
            invitation,
            organizations,
            Email(body.email),
            body.organization_id,
            roles,
            body.apps,
            require_active=False,
        )
    except ForbiddenError:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="platform",
            organization_id=body.organization_id,
            action="invite_user",
            outcome="denied",
        )
        raise
    except DirectoryConflictError as exc:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="platform",
            organization_id=body.organization_id,
            action="invite_user",
            outcome="conflict",
        )
        raise ConflictError(str(exc)) from exc
    except PermissionError as exc:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="platform",
            organization_id=body.organization_id,
            action="invite_user",
            outcome="denied",
        )
        raise ForbiddenError(str(exc)) from exc
    except ValueError as exc:
        raise NotFoundError(str(exc)) from exc
    record_audit(
        actor=access.principal.sub,
        target=str(user.id),
        scope="platform",
        organization_id=body.organization_id,
        action="invite_user",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.get(
    "",
    responses=_AUTH_RESPONSES,
    summary="List users in an organization, independent users, or all projections",
)
def list_all(
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "list_users")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organization_id: str | None = Query(default=None),
    independent: bool = Query(default=False),
) -> list[dict[str, Any]]:
    if independent:
        users = list_independent_users(directory)
        scope_org = None
    elif organization_id:
        users = list_users_in_organization(directory, organization_id)
        scope_org = organization_id
    else:
        users = list_users(directory)
        scope_org = None
    record_audit(
        actor=access.principal.sub,
        target=None,
        scope="platform",
        organization_id=scope_org,
        action="list_users",
        outcome="allowed",
    )
    return [user_to_dict(user) for user in users]


@router.patch(
    "/{user_id}/roles",
    responses=_AUTH_RESPONSES,
    summary="Assign roles in an explicit organization or personal scope",
)
def patch_roles(
    user_id: str,
    body: PlatformAssignRolesRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        roles = coerce_roles(body.roles)
        user = assign_roles_in_organization(
            directory,
            UserId(user_id),
            roles,
            body.organization_id,
        )
    except ForbiddenError:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            action="assign_roles",
            outcome="denied",
        )
        raise
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            action="assign_roles",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        action="assign_roles",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.patch(
    "/{user_id}/apps",
    responses=_AUTH_RESPONSES,
    summary="Assign apps in an explicit organization or personal scope",
)
def patch_apps(
    user_id: str,
    body: PlatformAssignAppsRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:apps", "assign_apps")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        user = assign_apps_in_organization(
            directory,
            UserId(user_id),
            body.apps,
            body.organization_id,
            organizations,
        )
    except PermissionError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            action="assign_apps",
            outcome="denied",
        )
        raise ForbiddenError(str(exc)) from exc
    except ValueError as exc:
        raise NotFoundError(str(exc)) from exc
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            action="assign_apps",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        action="assign_apps",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.patch(
    "/{user_id}/status",
    responses={
        **_AUTH_RESPONSES,
        404: {
            "description": "Unknown membership",
            "content": {
                "application/json": {
                    "example": {"error": "not_found", "message": "Unknown user"}
                }
            },
        },
        422: {
            "description": "Invalid status payload",
            "content": {
                "application/json": {
                    "example": {
                        "error": "validation_error",
                        "message": "Invalid request",
                    }
                }
            },
        },
    },
    summary="Suspend or restore a membership in an explicit organization",
)
def patch_status(
    user_id: str,
    body: PlatformMembershipStatusRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "suspend_membership")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        action = coerce_membership_action(body.status)
    except ValidationError:
        raise
    try:
        if action == "suspend":
            user = suspend_membership(
                directory,
                UserId(user_id),
                body.organization_id,
                allow_last_admin=True,
            )
            audit_action = "suspend_membership"
        else:
            user = restore_membership(
                directory, UserId(user_id), body.organization_id
            )
            audit_action = "restore_membership"
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            action="suspend_membership",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        action=audit_action,
        outcome="allowed",
    )
    return user_to_dict(user)
