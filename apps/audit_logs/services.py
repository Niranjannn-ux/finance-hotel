"""Service layer for writing tenant-scoped immutable audit log entries."""
from typing import Any
from apps.core.utils import serialize_for_audit
from .models import AuditLog


def record_audit_log(
    *,
    model_name: str,
    object_id: Any,
    action: str,
    user=None,
    business=None,
    previous_data: dict | None = None,
    new_data: dict | None = None,
    reason: str = "",
    ip_address: str | None = None,
) -> AuditLog:
    """Create an AuditLog record scoped to the actor's business with safely serialized snapshots."""
    username_snapshot = ""
    actor = user if (user is not None and getattr(user, "is_authenticated", False)) else None
    if actor is not None:
        username_snapshot = actor.username
        if business is None:
            business = getattr(actor, "business", None)

    return AuditLog.objects.create(
        business=business,
        model_name=model_name,
        object_id=str(object_id),
        action=action,
        user=actor,
        username_snapshot=username_snapshot,
        previous_data=serialize_for_audit(previous_data) if previous_data is not None else None,
        new_data=serialize_for_audit(new_data) if new_data is not None else None,
        reason=(reason or "")[:255],
        ip_address=ip_address,
    )
