"""Shared utilities for request metadata and audit serialization."""
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def serialize_for_audit(value):
    """Recursively convert Python/Django types into JSON-safe audit values."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): serialize_for_audit(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_for_audit(v) for v in value]
    return value
