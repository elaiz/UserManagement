"""Super Administrator global identity directory and membership attach/remove."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from user_admin_service.api.access import PlatformAccess, require_platform_operation
from user_admin_service.api.audit import record_audit
from user_admin_service.api.auth import ForbiddenError
from user_admin_service.api.deps import get_directory, get_invitation, get_organizations
from user_admin_service.api.errors import ConflictError, NotFoundError, ValidationError
from user_admin_service.api.schemas import (
    AttachMembershipRequest,
    OnboardIdentityRequest,
    coerce_assignable_apps,
    coerce_directory_scope,
    coerce_membership_status,
    coerce_roles,
    coerce_subject,
    directory_entry_to_dict,
    directory_page_to_dict,
)
from user_admin_service.application import (
    attach_membership,
    get_directory_entry,
    onboard_identity,
    remove_membership,
    search_directory,
)
from user_admin_service.application.ports import (
    ConflictError as DirectoryConflictError,
)
from user_admin_service.application.ports import (
    InvitationPort,
    OrganizationPort,
    UserDirectoryPort,
)
from user_admin_service.domain import DirectoryScope, Email, UserId

QUERY_MAX = 254
LIMIT_DEFAULT = 50
LIMIT_MAX = 200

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
        "description": (
            "Missing platform privilege, a token carrying org_id, or a "
            "disabled caller account"
        ),
        "content": {
            "application/json": {
                "example": {"error": "forbidden", "message": "Forbidden"}
            }
        },
    },
}


def _response(description: str, error: str, message: str) -> dict[str, Any]:
    return {
        "description": description,
        "content": {
            "application/json": {"example": {"error": error, "message": message}}
        },
    }


_ENTRY_EXAMPLE: dict[str, Any] = {
    "id": "dev|shared",
    "email": "shared@example.com",
    "account_status": "active",
    "independent": False,
    "personal": {"status": "invited", "roles": [], "apps": []},
    "memberships": [
        {
            "organization_id": "org_a",
            "organization_name": "Org A",
            "organization_active": True,
            "status": "active",
            "roles": ["admin"],
            "apps": ["usm"],
            "effective_apps": ["usm"],
        }
    ],
}


def _entry_response(description: str) -> dict[str, Any]:
    return {
        "description": description,
        "content": {"application/json": {"example": _ENTRY_EXAMPLE}},
    }


_LIST_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "One page of identities",
        "content": {
            "application/json": {
                "example": {
                    "items": [_ENTRY_EXAMPLE],
                    "total": 1,
                    "offset": 0,
                    "limit": LIMIT_DEFAULT,
                }
            }
        },
    },
    **_AUTH_RESPONSES,
    404: _response("Unknown organization", "not_found", "Unknown organization"),
    422: _response(
        (
            "Missing or unknown scope, organization scope without "
            "organization_id, organization_id with another scope, or "
            "q/offset/limit out of range"
        ),
        "validation_error",
        "Invalid request",
    ),
}

_GET_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: _entry_response("One identity with every membership"),
    **_AUTH_RESPONSES,
    404: _response("Unknown identity", "not_found", "Unknown user"),
}

_ONBOARD_RESPONSES: dict[int | str, dict[str, Any]] = {
    201: _entry_response("Independent identity created"),
    **_AUTH_RESPONSES,
    403: _response(
        (
            "Missing platform privilege, a token carrying org_id, or a "
            "platform privilege name in roles"
        ),
        "forbidden",
        "Platform privilege cannot be assigned through role APIs",
    ),
    409: _response(
        "Email or subject already exists", "conflict", "Email already exists"
    ),
    422: _response(
        (
            "Unknown role or app, blank subject, or an unexpected field such "
            "as organization_id"
        ),
        "validation_error",
        "Invalid request",
    ),
}

_ATTACH_RESPONSES: dict[int | str, dict[str, Any]] = {
    201: _entry_response("Membership attached"),
    **_AUTH_RESPONSES,
    403: _response(
        (
            "Missing platform privilege, a token carrying org_id, a platform "
            "privilege name in roles, or apps beyond the organization allowed apps"
        ),
        "forbidden",
        "Requested apps exceed the organization allowed apps",
    ),
    404: _response("Unknown identity or organization", "not_found", "Unknown user"),
    409: _response(
        "Identity is already a member of this organization",
        "conflict",
        "Identity is already a member of this organization",
    ),
    422: _response(
        (
            "Missing organization_id, unknown role or app, status other than "
            "invited or active, or an unexpected field such as email"
        ),
        "validation_error",
        "Invalid request",
    ),
}

_REMOVE_RESPONSES: dict[int | str, dict[str, Any]] = {
    204: {"description": "Membership removed"},
    **_AUTH_RESPONSES,
    404: _response("Unknown identity or membership", "not_found", "Unknown membership"),
}

router = APIRouter(prefix="/v1/platform/identities", tags=["platform-identities"])


def _audit(
    access: PlatformAccess,
    *,
    action: str,
    outcome: str,
    target_scope: str,
    target: str | None = None,
    organization_id: str | None = None,
) -> None:
    record_audit(
        actor=access.principal.sub,
        target=target,
        scope="platform",
        organization_id=organization_id,
        action=action,
        outcome=outcome,
        target_scope=target_scope,
    )


@router.get(
    "",
    responses=_LIST_RESPONSES,
    summary="Search the global identity directory",
    description=(
        "Returns one item per identity, never one per membership, so total "
        "counts unique identities. scope is required: all lists every "
        "identity, independent lists identities with no membership, and "
        "organization lists members of organization_id (required for that "
        "scope and rejected for the others). q is a case-insensitive substring "
        "match on email and id. Results are sorted by email then id. Account "
        "status, personal status, and each membership status are reported "
        "separately and are never overlaid."
    ),
)
def list_directory(
    access: PlatformAccess = Depends(
        require_platform_operation(
            "admin:users", "list_directory", target_scope="directory"
        )
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
    scope: DirectoryScope = Query(
        description="Required: all, independent, or organization."
    ),
    organization_id: str | None = Query(
        default=None,
        description='Required when scope is "organization"; must be omitted otherwise.',
    ),
    q: str | None = Query(
        default=None,
        max_length=QUERY_MAX,
        description="Case-insensitive substring of email or id.",
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=LIMIT_DEFAULT, ge=1, le=LIMIT_MAX),
) -> dict[str, Any]:
    scope_value, scope_org = coerce_directory_scope(scope, organization_id)
    try:
        page = search_directory(
            directory,
            organizations,
            scope=scope_value,
            organization_id=scope_org,
            query=q,
            offset=offset,
            limit=limit,
        )
    except KeyError as exc:
        _audit(
            access,
            action="list_directory",
            outcome="not_found",
            target_scope="directory",
            organization_id=scope_org,
        )
        raise NotFoundError(
            exc.args[0] if exc.args else "Unknown organization"
        ) from exc
    except ValueError as exc:
        raise ValidationError("Invalid request") from exc
    _audit(
        access,
        action="list_directory",
        outcome="allowed",
        target_scope="directory",
        organization_id=scope_org,
    )
    return directory_page_to_dict(page, organizations.get)


@router.get(
    "/{user_id}",
    responses=_GET_RESPONSES,
    summary="Get one identity with every membership",
)
def get_identity(
    user_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation(
            "admin:users", "get_identity", target_scope="directory"
        )
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    try:
        entry = get_directory_entry(directory, UserId(user_id))
    except KeyError as exc:
        _audit(
            access,
            action="get_identity",
            outcome="not_found",
            target_scope="directory",
            target=user_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    _audit(
        access,
        action="get_identity",
        outcome="allowed",
        target_scope="directory",
        target=user_id,
    )
    return directory_entry_to_dict(entry, organizations.get)


@router.post(
    "",
    status_code=201,
    responses=_ONBOARD_RESPONSES,
    summary="Onboard an independent identity with personal grants",
    description=(
        "Creates an identity with no organization membership. Personal roles "
        "and apps are outside any organization allowed apps. Pass subject "
        "(for example google-oauth2|123) so a later Google sign-in resolves to "
        "this identity. An existing email or subject returns 409; identities "
        "are never linked or merged by email. Platform privilege is never "
        "granted through this endpoint."
    ),
)
def onboard(
    body: OnboardIdentityRequest,
    access: PlatformAccess = Depends(
        require_platform_operation(
            "admin:users", "onboard_identity", target_scope="personal"
        )
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    invitation: InvitationPort = Depends(get_invitation),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    email = body.email.strip()
    if not email:
        raise ValidationError("Invalid request")
    try:
        roles = list(dict.fromkeys(coerce_roles(body.roles)))
        subject = coerce_subject(body.subject)
        user = onboard_identity(
            invitation,
            Email(email),
            roles,
            coerce_assignable_apps(body.apps),
            subject=subject,
        )
    except ForbiddenError:
        _audit(
            access,
            action="onboard_identity",
            outcome="denied",
            target_scope="personal",
        )
        raise
    except DirectoryConflictError as exc:
        _audit(
            access,
            action="onboard_identity",
            outcome="conflict",
            target_scope="personal",
        )
        raise ConflictError(str(exc)) from exc
    _audit(
        access,
        action="onboard_identity",
        outcome="allowed",
        target_scope="personal",
        target=str(user.id),
    )
    entry = get_directory_entry(directory, user.id)
    return directory_entry_to_dict(entry, organizations.get)


@router.post(
    "/{user_id}/memberships",
    status_code=201,
    responses=_ATTACH_RESPONSES,
    summary="Attach an organization membership to an existing identity",
    description=(
        "Targets the identity by user_id; there is no email field and no "
        "email-based linking. Personal grants, account status, and other "
        "memberships are unchanged. status defaults to invited. Apps must be "
        "within the organization allowed apps. Inactive organizations are "
        "allowed for platform callers."
    ),
)
def attach(
    user_id: str,
    body: AttachMembershipRequest,
    access: PlatformAccess = Depends(
        require_platform_operation(
            "admin:users", "attach_membership", target_scope="membership"
        )
    ),
    directory: UserDirectoryPort = Depends(get_directory),
    organizations: OrganizationPort = Depends(get_organizations),
) -> dict[str, Any]:
    organization_id = body.organization_id.strip()
    if not organization_id:
        raise ValidationError("Invalid request")
    status = coerce_membership_status(body.status)

    def _record(outcome: str) -> None:
        _audit(
            access,
            action="attach_membership",
            outcome=outcome,
            target_scope="membership",
            target=user_id,
            organization_id=organization_id,
        )

    try:
        roles = list(dict.fromkeys(coerce_roles(body.roles)))
        attach_membership(
            directory,
            organizations,
            UserId(user_id),
            organization_id,
            roles,
            coerce_assignable_apps(body.apps),
            status,
        )
    except ForbiddenError:
        _record("denied")
        raise
    except PermissionError as exc:
        _record("denied")
        raise ForbiddenError(str(exc)) from exc
    except DirectoryConflictError as exc:
        _record("conflict")
        raise ConflictError(str(exc)) from exc
    except KeyError as exc:
        _record("not_found")
        raise NotFoundError(exc.args[0] if exc.args else "Unknown user") from exc
    _record("allowed")
    entry = get_directory_entry(directory, UserId(user_id))
    return directory_entry_to_dict(entry, organizations.get)


@router.delete(
    "/{user_id}/memberships/{organization_id}",
    status_code=204,
    response_class=Response,
    responses=_REMOVE_RESPONSES,
    summary="Remove one organization membership from an identity",
    description=(
        "Deletes the membership only. Personal grants, account status, and "
        "other memberships are unchanged, so removing the last membership "
        "leaves an independent identity with no inherited organization roles. "
        "The last administrator of an organization may be removed; recover "
        "with platform designation."
    ),
)
def remove(
    user_id: str,
    organization_id: str,
    access: PlatformAccess = Depends(
        require_platform_operation(
            "admin:users", "remove_membership", target_scope="membership"
        )
    ),
    directory: UserDirectoryPort = Depends(get_directory),
) -> Response:
    try:
        remove_membership(directory, UserId(user_id), organization_id)
    except KeyError as exc:
        _audit(
            access,
            action="remove_membership",
            outcome="not_found",
            target_scope="membership",
            target=user_id,
            organization_id=organization_id,
        )
        raise NotFoundError(exc.args[0] if exc.args else "Unknown membership") from exc
    _audit(
        access,
        action="remove_membership",
        outcome="allowed",
        target_scope="membership",
        target=user_id,
        organization_id=organization_id,
    )
    return Response(status_code=204)
