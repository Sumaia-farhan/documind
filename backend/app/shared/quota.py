from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import AppError
from app.shared.utils import utcnow


def reserve_ai_request(db: Database, workspace: dict) -> None:
    """Atomically take one request from today's budget, or refuse with 429."""
    key = {"workspaceId": workspace["_id"], "dateKey": utcnow().strftime("%Y-%m-%d")}
    try:
        db.daily_usage.update_one(key, {"$setOnInsert": {"requests": 0, "reservedEmbeddingTokens": 0}}, upsert=True)
    except DuplicateKeyError:
        pass  # another request created today's row first
    taken = db.daily_usage.update_one(
        {**key, "requests": {"$lt": workspace.get("dailyAiLimit", 0)}}, {"$inc": {"requests": 1}}
    )
    if taken.modified_count == 0:
        raise AppError(429, "QUOTA_EXCEEDED", "This workspace has used today's AI request limit")
