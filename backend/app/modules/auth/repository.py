from datetime import datetime

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.shared.utils import utcnow


def find_user_by_email(db: Database, email: str) -> dict | None:
    return db.users.find_one({"email": email})


def find_active_user(db: Database, user_id: ObjectId) -> dict | None:
    return db.users.find_one({"_id": user_id, "status": "active"})


def insert_user(db: Database, doc: dict) -> dict:
    doc["_id"] = db.users.insert_one(doc).inserted_id
    return doc


def create_session(db: Database, user_id: ObjectId, token_hash: str, expires_at: datetime) -> ObjectId:
    now = utcnow()
    return db.sessions.insert_one(
        {
            "userId": user_id,
            "refreshTokenHash": token_hash,
            "expiresAt": expires_at,
            "revokedAt": None,
            "lastUsedAt": now,
            "rotation": 0,
            "createdAt": now,
            "updatedAt": now,
        }
    ).inserted_id


def rotate_session(db: Database, old_hash: str, new_hash: str) -> dict | None:
    # Compare-and-set: only the holder of the current token can rotate it, exactly once.
    now = utcnow()
    return db.sessions.find_one_and_update(
        {"refreshTokenHash": old_hash, "revokedAt": None, "expiresAt": {"$gt": now}},
        {"$set": {"refreshTokenHash": new_hash, "lastUsedAt": now, "updatedAt": now}, "$inc": {"rotation": 1}},
        return_document=ReturnDocument.AFTER,
    )


def revoke_session(db: Database, token_hash: str) -> None:
    now = utcnow()
    db.sessions.update_one(
        {"refreshTokenHash": token_hash, "revokedAt": None},
        {"$set": {"revokedAt": now, "updatedAt": now}},
    )
