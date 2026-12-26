"""Admin user routes — invite, list, assign roles/apps (membership-gated)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from user_admin_service.api.access import (
    OrganizationAccess,
    require_organization_operation,
)
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.deps import get_directory, get_invitation, get_organizations
from user_admin_service.api.errors import ConflictError, NotFoundError, ValidationError
from user_admin_service.api.schemas import (
    AssignAppsRequest,
    AssignRolesRequest,
    InviteUserRequest,
    MembershipStatusRequest,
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
    list_users_in_organization,
    reject_org_admin_demotion,
    reject_org_admin_inactive_target,
    reject_org_admin_last_admin_demotion,
    reject_org_admin_promotion,
    reject_org_admin_usm_removal_from_admin,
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
from user_admin_service.domain import Email, Role, UserId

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


def _deny_org(
    access: OrganizationAccess, action: str, target: str | None = None
) -> None:
    record_audit(
        actor=access.principal.sub,
        target=target,
        scope="organization",
        organization_id=access.organization_id,
        action=action,
        outcome="denied",
    )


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
        _deny_org(access, "invite_user")
        raise ForbiddenError(
            "Organization does not match the authenticated principal"
        )
    try:
        roles = coerce_roles(body.roles)
        if Role.ADMIN in roles:
            raise ForbiddenError(
                "Organization administrators cannot designate other administrators"
            )
        user = invite_user(
            invitation,
            organizations,
            Email(body.email),
            organization_id,
            roles,
            body.apps,
        )
    except ForbiddenError:
        _deny_org(access, "invite_user")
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
        _deny_org(access, "invite_user")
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


_ROLE_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    403: {
        "description": (
            "Missing admin:roles, organization_id that is not the token org_id, "
            "adding or removing admin, or a platform privilege name"
        ),
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
    404: {
        "description": "Unknown membership in this organization",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    422: {
        "description": "Empty roles list or a role other than viewer, editor, admin",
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
    "Replaces the roles of the target's membership in the token org_id. "
    "The scope is always the token org_id; a body organization_id, when present, "
    "must match it. Only viewer, editor, and admin are valid and the list must be "
    "non-empty. Organization administrators cannot add or remove admin (USM-32). "
    "Other memberships, personal access, and app grants are unchanged. "
    "platform:admin is never assignable."
)


def _assign_org_roles(
    user_id: str,
    body: AssignRolesRequest,
    access: OrganizationAccess,
    directory: UserDirectoryPort,
) -> dict[str, Any]:
    if (
        "organization_id" in body.model_fields_set
        and body.organization_id != access.organization_id
    ):
        _deny_org(access, "assign_roles", user_id)
        raise ForbiddenError(
            "Organization does not match the authenticated principal"
        )
    try:
        roles = coerce_assignable_roles(body.roles)
        current = directory.get_membership(UserId(user_id), access.organization_id)
        if current is None:
            raise KeyError(f"Unknown user: {user_id}")
        reject_org_admin_promotion(current.roles, roles)
        reject_org_admin_demotion(current.roles, roles)
        reject_org_admin_last_admin_demotion(
            directory, UserId(user_id), access.organization_id, roles
        )
        user = assign_roles_in_organization(
            directory,
            UserId(user_id),
            roles,
            access.organization_id,
        )
    except ForbiddenError:
        _deny_org(access, "assign_roles", user_id)
        raise
    except PermissionError as exc:
        _deny_org(access, "assign_roles", user_id)
        raise ForbiddenError(str(exc)) from exc
    except DirectoryConflictError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="assign_roles",
            outcome="conflict",
        )
        raise ConflictError(str(exc)) from exc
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


@router.put(
    "/{user_id}/roles",
    responses=_ROLE_RESPONSES,
    summary="Replace roles in this organization membership",
    description=_ROLE_DESCRIPTION,
)
def put_roles(
    user_id: str,
    body: AssignRolesRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    return _assign_org_roles(user_id, body, access, directory)


@router.patch(
    "/{user_id}/roles",
    responses=_ROLE_RESPONSES,
    summary="Assign roles to a user (deprecated; use PUT)",
    description=_ROLE_DESCRIPTION,
    deprecated=True,
)
def patch_roles(
    user_id: str,
    body: AssignRolesRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:roles", "assign_roles")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> dict[str, Any]:
    return _assign_org_roles(user_id, body, access, directory)


_APP_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    403: {
        "description": (
            "Missing admin:apps, organization_id that is not the token org_id, "
            "a suspended or blocked target, removing usm from an administrator, "
            "or apps beyond the organization allowed apps"
        ),
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
    404: {
        "description": "Unknown membership in this organization",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    422: {
        "description": "Missing apps list or an app other than usm, mul",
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
    "Replaces the apps of the target's membership in the token org_id. "
    "The scope is always the token org_id; a body organization_id, when present, "
    "must match it. Only usm and mul (MultiProcessor) are valid. An empty list "
    "clears this membership's grants only. Requested apps must be within the "
    "organization allowed apps, and only active or invited members can be "
    "changed. Roles, status, other memberships, and personal access are "
    "unchanged. An app grant never confers administrator authority."
)


def _assign_org_apps(
    user_id: str,
    body: AssignAppsRequest,
    access: OrganizationAccess,
    directory: UserDirectoryPort,
    organizations: OrganizationPort,
) -> dict[str, Any]:
    if (
        "organization_id" in body.model_fields_set
        and body.organization_id != access.organization_id
    ):
        _deny_org(access, "assign_apps", user_id)
        raise ForbiddenError(
            "Organization does not match the authenticated principal"
        )
    try:
        apps = coerce_assignable_apps(body.apps)
        current = directory.get_membership(UserId(user_id), access.organization_id)
        if current is None:
            raise KeyError(f"Unknown user: {user_id}")
        reject_org_admin_inactive_target(current)
        reject_org_admin_usm_removal_from_admin(current.roles, apps)
        user = assign_apps_in_organization(
            directory,
            UserId(user_id),
            apps,
            access.organization_id,
            organizations,
        )
    except ForbiddenError:
        _deny_org(access, "assign_apps", user_id)
        raise
    except PermissionError as exc:
        _deny_org(access, "assign_apps", user_id)
        raise ForbiddenError(str(exc)) from exc
    except ValueError as exc:
        raise NotFoundError(str(exc)) from exc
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


@router.put(
    "/{user_id}/apps",
    responses=_APP_RESPONSES,
    summary="Replace app grants in this organization membership",
    description=_APP_DESCRIPTION,
)
def put_apps(
    user_id: str,
    body: AssignAppsRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:apps", "assign_apps")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    return _assign_org_apps(user_id, body, access, directory, organizations)


@router.patch(
    "/{user_id}/apps",
    responses=_APP_RESPONSES,
    summary="Assign apps to a user (deprecated; use PUT)",
    description=_APP_DESCRIPTION,
    deprecated=True,
)
def patch_apps(
    user_id: str,
    body: AssignAppsRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:apps", "assign_apps")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    return _assign_org_apps(user_id, body, access, directory, organizations)


@router.patch(
    "/{user_id}/status",
    responses={
        **_AUTH_RESPONSES,
        404: {
            "description": "Unknown membership in this organization",
            "content": {
                "application/json": {
                    "example": {"error": "not_found", "message": "Unknown user"}
                }
            },
        },
        409: {
            "description": "Last active administrator cannot be suspended",
            "content": {
                "application/json": {
                    "example": {
                        "error": "conflict",
                        "message": "Cannot suspend the last active organization administrator",
                    }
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
    summary="Suspend or restore a membership in this organization",
)
def patch_status(
    user_id: str,
    body: MembershipStatusRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:users", "suspend_membership")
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
                access.organization_id,
                allow_last_admin=False,
            )
            audit_action = "suspend_membership"
        else:
            user = restore_membership(
                directory, UserId(user_id), access.organization_id
            )
            audit_action = "restore_membership"
    except DirectoryConflictError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="suspend_membership",
            outcome="conflict",
        )
        raise ConflictError(str(exc)) from exc
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="suspend_membership",
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="organization",
        organization_id=access.organization_id,
        action=audit_action,
        outcome="allowed",
    )
    return user_to_dict(user)


_DISABLE_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_AUTH_RESPONSES,
    204: {"description": "Membership disabled or enabled"},
    404: {
        "description": "Unknown membership in this organization",
        "content": {
            "application/json": {
                "example": {"error": "not_found", "message": "Unknown user"}
            }
        },
    },
    409: {
        "description": "Last active administrator cannot be suspended",
        "content": {
            "application/json": {
                "example": {
                    "error": "conflict",
                    "message": "Cannot suspend the last active organization administrator",
                }
            }
        },
    },
    422: {
        "description": "Missing or invalid scope, or membership scope without organization_id",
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


def _apply_org_scoped_access_change(
    *,
    user_id: str,
    body: ScopedDisableRequest,
    access: OrganizationAccess,
    directory: UserDirectoryPort,
    disabling: bool,
) -> Response:
    scope, organization_id = coerce_disable_scope(
        body.scope, body.organization_id
    )
    action = "disable_user" if disabling else "enable_user"
    if scope == "account":
        _deny_org(access, action, user_id)
        raise ForbiddenError(
            "Organization administrators cannot disable or enable an account"
        )
    if organization_id != access.organization_id:
        _deny_org(access, action, user_id)
        raise ForbiddenError(
            "Organization does not match the authenticated principal"
        )
    audit_action = "suspend_membership" if disabling else "restore_membership"
    try:
        if disabling:
            disable_in_scope(
                directory,
                UserId(user_id),
                "membership",
                access.organization_id,
                allow_last_admin=False,
            )
        else:
            enable_in_scope(
                directory,
                UserId(user_id),
                "membership",
                access.organization_id,
            )
    except DirectoryConflictError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action="suspend_membership",
            outcome="conflict",
        )
        raise ConflictError(str(exc)) from exc
    except KeyError as exc:
        record_audit(
            actor=access.principal.sub,
            target=user_id,
            scope="organization",
            organization_id=access.organization_id,
            action=audit_action,
            outcome="not_found",
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    record_audit(
        actor=access.principal.sub,
        target=user_id,
        scope="organization",
        organization_id=access.organization_id,
        action=audit_action,
        outcome="allowed",
    )
    return Response(status_code=204)


@router.post(
    "/{user_id}/disable",
    status_code=204,
    response_class=Response,
    responses=_DISABLE_RESPONSES,
    summary="Disable a membership in this organization",
    description=(
        "Suspends the membership in the caller's organization. "
        'Requires scope "membership" and a matching organization_id. '
        "Does not block the identity account."
    ),
)
def disable_user(
    user_id: str,
    body: ScopedDisableRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:users", "disable_user")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Response:
    return _apply_org_scoped_access_change(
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
    summary="Enable a membership in this organization",
    description=(
        "Restores the membership in the caller's organization. "
        "A platform account block stays in place; the projection remains disabled. "
        'Requires scope "membership" and a matching organization_id.'
    ),
)
def enable_user(
    user_id: str,
    body: ScopedDisableRequest,
    access: OrganizationAccess = Depends(
        require_organization_operation("admin:users", "enable_user")
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Response:
    return _apply_org_scoped_access_change(
        user_id=user_id,
        body=body,
        access=access,
        directory=directory,
        disabling=False,
    )
