from bson import ObjectId
from pymongo.database import Database

ACTIVE = {"archivedAt": None}


def list_active(db: Database, workspace_id: ObjectId) -> list[dict]:
    return list(db.folders.find({"workspaceId": workspace_id, **ACTIVE}).sort("nameKey", 1))


def get_active(db: Database, workspace_id: ObjectId, folder_id: ObjectId) -> dict | None:
    return db.folders.find_one({"_id": folder_id, "workspaceId": workspace_id, **ACTIVE})


def has_children(db: Database, workspace_id: ObjectId, folder_id: ObjectId) -> bool:
    child = db.folders.find_one({"workspaceId": workspace_id, "parentId": folder_id, **ACTIVE}, {"_id": 1})
    doc = db.documents.find_one({"workspaceId": workspace_id, "folderId": folder_id, **ACTIVE}, {"_id": 1})
    return bool(child or doc)
