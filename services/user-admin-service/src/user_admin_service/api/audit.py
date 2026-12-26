"""Structured audit records for privileged operations. Never log secrets."""

from __future__ import annotations

import logging
import sys
from typing import Any

logger = logging.getLogger("user_admin_service.audit")

_AUDIT_HANDLER_FLAG = "_user_admin_service_audit_handler"


def configure_audit_logging() -> None:
    """Emit INFO audit lines on the process log without disabling pytest caplog.

    Uvicorn's default dictConfig leaves application loggers at WARNING and does
    not attach a handler, so privileged_operation records would otherwise be
    invisible on a live server. Keep propagate=True so pytest caplog still
    captures records from the root logger.
    """
    logger.setLevel(logging.INFO)
    logger.propagate = True
    if any(getattr(handler, _AUDIT_HANDLER_FLAG, False) for handler in logger.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(logging.INFO)
    handler.setFormatter(logging.Formatter("%(message)s"))
    setattr(handler, _AUDIT_HANDLER_FLAG, True)
    logger.addHandler(handler)


def record_audit(
    *,
    actor: str,
    target: str | None,
    scope: str,
    action: str,
    outcome: str,
    organization_id: str | None = None,
    target_scope: str | None = None,
) -> None:
    """Emit actor/target/scope/action/outcome. Omits emails, tokens, and bodies.

    ``target_scope`` names what changed (``directory``, ``personal``,
    ``membership``, or ``account``) so personal-grant and account-wide changes
    are distinguishable even though both have no ``organization_id``.
    """
    payload: dict[str, Any] = {
        "actor": actor,
        "target": target,
        "scope": scope,
        "organization_id": organization_id,
        "action": action,
        "outcome": outcome,
    }
    if target_scope is not None:
        payload["target_scope"] = target_scope
    logger.info("privileged_operation %s", payload)
