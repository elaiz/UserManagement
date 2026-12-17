"""Domain types for user administration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import NewType

UserId = NewType("UserId", str)
Email = NewType("Email", str)


class Role(StrEnum):
    VIEWER = "viewer"
    EDITOR = "editor"
    ADMIN = "admin"


class AppId(StrEnum):
    USM = "usm"
    MUL = "mul"


class UserStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    DISABLED = "disabled"


@dataclass(frozen=True, slots=True)
class Organization:
    id: str
    name: str = ""


@dataclass(frozen=True, slots=True)
class User:
    id: UserId
    email: Email
    organization_id: str
    roles: tuple[Role, ...] = field(default_factory=tuple)
    apps: tuple[AppId, ...] = field(default_factory=tuple)
    status: UserStatus = UserStatus.INVITED
