"""FastAPI dependencies for application ports (in-memory until Auth0 adapters)."""

from __future__ import annotations

from fastapi import Request

from user_admin_service.application.ports import (
    InvitationPort,
    OrganizationPort,
    PlatformPrivilegePort,
    UserDirectoryPort,
)


def get_directory(request: Request) -> UserDirectoryPort:
    return request.app.state.directory


def get_invitation(request: Request) -> InvitationPort:
    return request.app.state.invitation


def get_organizations(request: Request) -> OrganizationPort:
    return request.app.state.organizations


def get_platform_privileges(request: Request) -> PlatformPrivilegePort:
    return request.app.state.platform_privileges
