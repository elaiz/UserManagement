"""Platform Super Administrator user routes with explicit organization scope."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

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
    ScopedDisableRequest,
    coerce_assignable_apps,
    coerce_assignable_roles,
    coerce_disable_scope,
    coerce_membership_action,
    coerce_roles,
    user_to_dict,
)
from user_admin_service.application import (
    assign_apps_in_organization,
    assign_roles_in_organization,
    disable_in_scope,
    enable_in_scope,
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


def _target_scope(organization_id: str | None) -> str:
    return "personal" if organization_id is None else "membership"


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
            target_scope=_target_scope(body.organization_id),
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
            target_scope=_target_scope(body.organization_id),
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
            target_scope=_target_scope(body.organization_id),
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
        target_scope=_target_scope(body.organization_id),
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
        require_platform_operation(
            "admin:users", "list_users", target_scope="directory"
        )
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
        target_scope="directory",
        action="list_users",
        outcome="allowed",
    )
    return [user_to_dict(user) for user in users]


_ROLE_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    403: {
        "description": (
            "Missing platform privilege or admin:roles, or a platform privilege name"
        ),
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
    404: {
        "description": "Unknown identity or no membership in the selected scope",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    422: {
        "description": (
            "Missing organization_id key, empty roles list, or a role other than "
            "viewer, editor, admin"
        ),
        "content": {
            "application/json": {
                "example": {
                    "error": "validation_error",
                    "message": "Invalid request",
                }
            }
        },
    },
}

_ROLE_DESCRIPTION = (
    "Replaces the roles in one explicit scope. organization_id is required: a "
    "string selects that organization membership and null selects the personal "
    "grants of any identity, including one that also has memberships (USM-31). "
    "Only viewer, editor, and admin are valid and the list must be "
    "non-empty. Platform callers may confer or revoke admin in any organization, "
    "including inactive ones. Other memberships and app grants are unchanged. "
    "Platform authority is never granted through this endpoint."
)


def _assign_platform_roles(
    user_id: str,
    body: PlatformAssignRolesRequest,
    access: PlatformAccess,
    directory: UserDirectoryPort,
) -> dict[str, Any]:
    try:
        roles = coerce_assignable_roles(body.roles)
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
            target_scope=_target_scope(body.organization_id),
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
            target_scope=_target_scope(body.organization_id),
            action="assign_roles",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        target_scope=_target_scope(body.organization_id),
        action="assign_roles",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.put(
    "/{user_id}/roles",
    responses=_ROLE_RESPONSES,
    summary="Replace roles in an explicit organization or personal scope",
    description=_ROLE_DESCRIPTION,
)
def put_roles(
    user_id: str,
    body: PlatformAssignRolesRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    return _assign_platform_roles(user_id, body, access, directory)


@router.patch(
    "/{user_id}/roles",
    responses=_ROLE_RESPONSES,
    summary="Assign roles in an explicit scope (deprecated; use PUT)",
    description=_ROLE_DESCRIPTION,
    deprecated=True,
)
def patch_roles(
    user_id: str,
    body: PlatformAssignRolesRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    return _assign_platform_roles(user_id, body, access, directory)


_APP_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    403: {
        "description": (
            "Missing platform privilege or admin:apps, or apps beyond the "
            "organization allowed apps"
        ),
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
    404: {
        "description": "Unknown identity or no membership in the selected scope",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    422: {
        "description": (
            "Missing organization_id key, missing apps list, or an app other "
            "than usm, mul"
        ),
        "content": {
            "application/json": {
                "example": {
                    "error": "validation_error",
                    "message": "Invalid request",
                }
            }
        },
    },
}

_APP_DESCRIPTION = (
    "Replaces the apps in one explicit scope. organization_id is required: a "
    "string selects that organization membership and null selects the personal "
    "grants of any identity, including one that also has memberships (USM-31). "
    "Only usm and mul (MultiProcessor) are valid. An empty list clears "
    "the selected scope only. The organization allowed apps limit applies to "
    "organization scope; personal grants are outside it. Platform callers may "
    "target inactive organizations and suspended members. Roles, status, and "
    "other memberships are unchanged. An app grant never confers administrator "
    "authority."
)


def _assign_platform_apps(
    user_id: str,
    body: PlatformAssignAppsRequest,
    access: PlatformAccess,
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
) -> dict[str, Any]:
    try:
        apps = coerce_assignable_apps(body.apps)
        user = assign_apps_in_organization(
            directory,
            UserId(user_id),
            apps,
            body.organization_id,
            organizations,
        )
    except PermissionError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=body.organization_id,
            target_scope=_target_scope(body.organization_id),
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
            target_scope=_target_scope(body.organization_id),
            action="assign_apps",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        target_scope=_target_scope(body.organization_id),
        action="assign_apps",
        outcome="allowed",
    )
    return user_to_dict(user)


@router.put(
    "/{user_id}/apps",
    responses=_APP_RESPONSES,
    summary="Replace app grants in an explicit organization or personal scope",
    description=_APP_DESCRIPTION,
)
def put_apps(
    user_id: str,
    body: PlatformAssignAppsRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:apps", "assign_apps")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    return _assign_platform_apps(user_id, body, access, directory, organizations)


@router.patch(
    "/{user_id}/apps",
    responses=_APP_RESPONSES,
    summary="Assign apps in an explicit scope (deprecated; use PUT)",
    description=_APP_DESCRIPTION,
    deprecated=True,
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
    return _assign_platform_apps(user_id, body, access, directory, organizations)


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
        require_platform_operation(
            "admin:users", "suspend_membership", target_scope="membership"
        )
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
            target_scope=_target_scope(body.organization_id),
            action="suspend_membership",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=body.organization_id,
        target_scope=_target_scope(body.organization_id),
        action=audit_action,
        outcome="allowed",
    )
    return user_to_dict(user)


_DISABLE_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    204: {"description": "Membership or account disabled or enabled"},
    404: {
        "description": "Unknown identity or membership",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    422: {
        "description": "Missing or invalid scope, membership without organization_id, or account with organization_id",
        "content": {
            "application/json": {
                "example": {
                    "error": "validation_error",
                    "message": "Invalid request",
                }
            }
        },
    },
}


def _apply_platform_scoped_access_change(
    *,
    user_id: str,
    body: ScopedDisableRequest,
    access: PlatformAccess,
    directory: UserDirectoryPort,
    disabling: bool,
) -> Response:
    scope, organization_id = coerce_disable_scope(
        body.scope, body.organization_id
    )
    if disabling:
        audit_action = (
            "suspend_membership" if scope == "membership" else "disable_account"
        )
    else:
        audit_action = (
            "restore_membership" if scope == "membership" else "enable_account"
        )
    try:
        if disabling:
            disable_in_scope(
                directory,
                UserId(user_id),
                scope,
                organization_id,
                allow_last_admin=True,
            )
        else:
            enable_in_scope(
                directory, UserId(user_id), scope, organization_id
            )
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="platform",
            organization_id=organization_id,
            target_scope=scope,
            action=audit_action,
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    except ValueError as exc:
        raise ValidationError("Invalid request") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="platform",
        organization_id=organization_id,
        target_scope=scope,
        action=audit_action,
        outcome="allowed",
    )
    return Response(status_code=204)


@router.post(
    "/{user_id}/disable",
    status_code=204,
    response_class=Response,
    responses=_DISABLE_RESPONSES,
    summary="Disable a membership or the whole account",
    description=(
        'scope "membership" suspends one organization membership and requires '
        'organization_id. scope "account" blocks the identity across every '
        "projection and must omit organization_id."
    ),
)
def disable_user(
    user_id: str,
    body: ScopedDisableRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "disable_user")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Response:
    return _apply_platform_scoped_access_change(
        user_id=user_id,
        body=body,
        access=access,
        directory=directory,
        disabling=True,
    )


@router.post(
    "/{user_id}/enable",
    status_code=204,
    response_class=Response,
    responses=_DISABLE_RESPONSES,
    summary="Enable a membership or the whole account",
    description=(
        'scope "membership" restores one organization membership. '
        'scope "account" unblocks the identity without restoring previously '
        "suspended memberships."
    ),
)
def enable_user(
    user_id: str,
    body: ScopedDisableRequest,
    access: PlatformAccess = Depends(
        require_platform_operation("admin:users", "enable_user")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Response:
    return _apply_platform_scoped_access_change(
        user_id=user_id,
        body=body,
        access=access,
        directory=directory,
        disabling=False,
    )
