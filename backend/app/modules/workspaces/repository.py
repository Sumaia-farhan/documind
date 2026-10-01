from bson import ObjectId
from pymongo.database import Database
from pymongo.results import UpdateResult

from app.shared.utils import utcnow


def list_for_member(db: Database, user_id: ObjectId) -> list[dict]:
    return list(db.workspaces.find({"members.userId": user_id}).sort("createdAt", 1))


def insert(db: Database, doc: dict) -> dict:
    doc["_id"] = db.workspaces.insert_one(doc).inserted_id
    return doc


def update_fields(db: Database, workspace_id: ObjectId, fields: dict) -> None:
    db.workspaces.update_one({"_id": workspace_id}, {"$set": {**fields, "updatedAt": utcnow()}})


def add_member(db: Database, workspace_id: ObjectId, user_id: ObjectId, role: str, max_members: int) -> UpdateResult:
    # Conditional push: skips existing members and enforces the member cap atomically.
    return db.workspaces.update_one(
        {
            "_id": workspace_id,
            "members.userId": {"$ne": user_id},
            f"members.{max_members - 1}": {"$exists": False},
        },
        {"$push": {"members": {"userId": user_id, "role": role}}, "$set": {"updatedAt": utcnow()}},
    )


def set_member_role(db: Database, workspace_id: ObjectId, user_id: ObjectId, role: str) -> UpdateResult:
    return db.workspaces.update_one(
        {"_id": workspace_id, "members": {"$elemMatch": {"userId": user_id, "role": {"$ne": "owner"}}}},
        {"$set": {"members.$.role": role, "updatedAt": utcnow()}},
    )


def remove_member(db: Database, workspace_id: ObjectId, user_id: ObjectId) -> UpdateResult:
    return db.workspaces.update_one(
        {"_id": workspace_id, "members": {"$elemMatch": {"userId": user_id, "role": {"$ne": "owner"}}}},
        {"$pull": {"members": {"userId": user_id}}, "$set": {"updatedAt": utcnow()}},
    )
