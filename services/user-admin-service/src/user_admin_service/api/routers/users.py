"""Admin user routes — invite, list, assign roles/apps (permission-gated)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from user_admin_service.adapters.devauth import Principal
from user_admin_service.api.auth import require_permission
from user_admin_service.api.deps import get_directory, get_invitation, get_organizations
from user_admin_service.api.errors import NotFoundError
from user_admin_service.api.schemas import (
    AssignAppsRequest,
    AssignRolesRequest,
    InviteUserRequest,
    user_to_dict,
)
from user_admin_service.application import (
    assign_apps,
    assign_roles,
    invite_user,
    list_users,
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
    _principal: Principal = Depends(require_permission("admin:users")),
    invitation: InvitationPort = Depends(get_invitation),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        user = invite_user(
            invitation,
            organizations,
            Email(body.email),
            body.organization_id,
            body.roles,
            body.apps,
        )
    except ValueError as exc:
        raise NotFoundError(str(exc)) from exc
    return user_to_dict(user)


@router.get(
    "",
    responses=_AUTH_RESPONSES,
    summary="List users",
)
def list_all(
    _principal: Principal = Depends(require_permission("admin:users")),
    directory: UserDirectoryPort = Depends(get_directory),
) -> list[dict[str, Any]]:
    return [user_to_dict(user) for user in list_users(directory)]


@router.patch(
    "/{user_id}/roles",
    responses=_AUTH_RESPONSES,
    summary="Assign roles to a user",
)
def patch_roles(
    user_id: str,
    body: AssignRolesRequest,
    _principal: Principal = Depends(require_permission("admin:roles")),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        user = assign_roles(directory, UserId(user_id), body.roles)
    except KeyError as exc:
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    return user_to_dict(user)


@router.patch(
    "/{user_id}/apps",
    responses=_AUTH_RESPONSES,
    summary="Assign apps to a user",
)
def patch_apps(
    user_id: str,
    body: AssignAppsRequest,
    _principal: Principal = Depends(require_permission("admin:apps")),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    try:
        user = assign_apps(directory, UserId(user_id), body.apps)
    except KeyError as exc:
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    return user_to_dict(user)
