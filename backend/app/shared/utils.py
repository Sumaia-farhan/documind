from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from app.core.exceptions import not_found


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_oid(value: str | None, what: str = "Resource") -> ObjectId:
    # Malformed ids are treated as "not found" so they leak nothing about scope.
    if not value or not ObjectId.is_valid(value):
        raise not_found(f"{what} not found")
    return ObjectId(value)


def name_key(name: str) -> str:
    return " ".join(name.split()).casefold()


def serialize(value: Any) -> Any:
    if isinstance(value, dict):
        return {("id" if k == "_id" else k): serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [serialize(v) for v in value]
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value
