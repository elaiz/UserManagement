"""Authenticated caller identity mapped from DevAuth or Auth0 claims."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Principal:
    sub: str
    email: str
    roles: list[str]
    permissions: list[str]
    apps: list[str]
    org_id: str
