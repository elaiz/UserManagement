"""Admin user routes — invite, list, assign roles/apps (membership-gated)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.api.access import (
    OrganizationAccess,
    require_organization_operation,
)
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.deps import get_directory, get_invitation, get_organizations
from user_admin_service.api.errors import ConflictError, NotFoundError
from user_admin_service.api.schemas import (
    AssignAppsRequest,
    AssignRolesRequest,
    InviteUserRequest,
    coerce_roles,
    user_to_dict,
)
from user_admin_service.application import (
    assign_apps_in_organization,
    assign_roles_in_organization,
    invite_user,
    list_users_in_organization,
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
        "description": "Authenticated but missing required permission",
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
}

router = APIRouter(prefix="/v1/admin/users", tags=["admin-users"])


@router.post(
    "",
    status_code=201,
    responses=_AUTH_RESPONSES,
    summary="Invite a user",
)
def invite(
    body: InviteUserRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:users", "invite_user")
    ),
    invitation: InvitationPort = Depends(get_invitation),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    organization_id = access.organization_id
    if body.organization_id != organization_id:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="organization",
            organization_id=organization_id,
            action="invite_user",
            outcome="denied",
        )
        raise ForbiddenError(
            "Organization does not match the authenticated principal"
        )
    try:
        roles = coerce_roles(body.roles)
        user = invite_user(
            invitation,
            organizations,
            Email(body.email),
            organization_id,
            roles,
            body.apps,
        )
    except ForbiddenError:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="organization",
            organization_id=organization_id,
            action="invite_user",
            outcome="denied",
        )
        raise
    except DirectoryConflictError as exc:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="organization",
            organization_id=organization_id,
            action="invite_user",
            outcome="conflict",
        )
        raise ConflictError(str(exc)) from exc
    except PermissionError as exc:
        record_audit(
            actor=access.principal.sub,
            target=None,
            scope="organization",
            organization_id=organization_id,
            action="invite_user",
            outcome="denied",
        )
        raise ForbiddenError(str(exc)) from exc
    except ValueError as exc:
        raise NotFoundError(str(exc)) from exc
    record_audit(
        actor=access.principal.sub,
        target=str(user.id),
        scope="organization",
        organization_id=organization_id,
        action="invite_user",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.get(
    "",
    responses=_AUTH_RESPONSES,
    summary="List users",
)
def list_all(
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:users", "list_users")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> list[dict[str, Any]]:
    organization_id = access.organization_id
    users = [
        user_to_dict(user)
        for user in list_users_in_organization(directory, organization_id)
    ]
    record_audit(
        actor=access.principal.sub,
        target=None,
        scope="organization",
        organization_id=organization_id,
        action="list_users",
        outcome="allowed",
    )
    return users


@router.patch(
    "/{user_id}/roles",
    responses=_AUTH_RESPONSES,
    summary="Assign roles to a user",
)
def patch_roles(
    user_id: str,
    body: AssignRolesRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        roles = coerce_roles(body.roles)
        user = assign_roles_in_organization(
            directory,
            UserId(user_id),
            roles,
            access.organization_id,
        )
    except ForbiddenError:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="assign_roles",
            outcome="denied",
        )
        raise
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="assign_roles",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="organization",
        organization_id=access.organization_id,
        action="assign_roles",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.patch(
    "/{user_id}/apps",
    responses=_AUTH_RESPONSES,
    summary="Assign apps to a user",
)
def patch_apps(
    user_id: str,
    body: AssignAppsRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:apps", "assign_apps")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        user = assign_apps_in_organization(
            directory,
            UserId(user_id),
            body.apps,
            access.organization_id,
        )
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="assign_apps",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="organization",
        organization_id=access.organization_id,
        action="assign_apps",
        outcome="allowed",
    )
    return user_to_dict(user)
