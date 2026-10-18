"""Fixed-window rate limiting stored in MongoDB (works across processes; windows expire via a TTL index)."""

from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import AppError
from app.shared.utils import utcnow


def hit(db: Database, key: str, limit: int, window_seconds: int) -> None:
    now = utcnow()
    start = int(now.timestamp()) // window_seconds * window_seconds
    query = {"key": key, "windowStart": start}
    try:
        row = db.rate_limits.find_one_and_update(
            query,
            {"$inc": {"count": 1}, "$setOnInsert": {"expiresAt": now + timedelta(seconds=window_seconds * 2)}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:  # two first hits raced on the upsert
        row = db.rate_limits.find_one_and_update(query, {"$inc": {"count": 1}}, return_document=ReturnDocument.AFTER)
    if row["count"] > limit:
        raise AppError(429, "RATE_LIMITED", "Too many attempts. Please wait a few minutes and try again.")
