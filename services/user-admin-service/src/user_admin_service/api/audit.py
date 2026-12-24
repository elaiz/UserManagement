"""Structured audit records for privileged operations. Never log secrets."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("user_admin_service.audit")


def record_audit(
    *,
    actor: str,
    target: str | None,
    scope: str,
    action: str,
    outcome: str,
    organization_id: str | None = None,
) -> None:
    """Emit actor/target/scope/action/outcome. Omits emails, tokens, and bodies."""
    payload: dict[str, Any] = {
        "actor": actor,
        "target": target,
        "scope": scope,
        "organization_id": organization_id,
        "action": action,
        "outcome": outcome,
    }
    logger.info("privileged_operation %s", payload)
