"""MongoDB-backed job queue with leases. A worker only publishes while it still holds the lease."""

import uuid
from datetime import timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.shared.utils import utcnow

LEASE = timedelta(minutes=5)
MAX_ATTEMPTS = 3
BASE_BACKOFF_SECONDS = 30


def enqueue(db: Database, workspace_id: ObjectId, job_type: str, entity_id: ObjectId, requested_by: ObjectId,
            payload: dict, idempotency_key: str) -> ObjectId:
    now = utcnow()
    return db.jobs.insert_one({
        "workspaceId": workspace_id,
        "type": job_type,
        "entityId": entity_id,
        "requestedBy": requested_by,
        "state": "queued",
        "attempts": 0,
        "runAfter": now,
        "leaseUntil": None,
        "leaseToken": None,
        "errorCode": None,
        "idempotencyKey": idempotency_key,
        "payload": payload,
        "createdAt": now,
        "updatedAt": now,
    }).inserted_id


def enqueue_ingest(db: Database, workspace_id: ObjectId, document_id: ObjectId, revision_id: ObjectId,
                   requested_by: ObjectId, key_suffix: str = "") -> ObjectId:
    return enqueue(db, workspace_id, "ingest", revision_id, requested_by, {"documentId": document_id},
                   f"ingest:{revision_id}{key_suffix}")


def claim(db: Database) -> dict | None:
    now = utcnow()
    return db.jobs.find_one_and_update(
        {
            "$or": [
                {"state": "queued", "runAfter": {"$lte": now}},
                # A crashed worker's job becomes claimable again once its lease expires.
                {"state": "running", "leaseUntil": {"$lt": now}, "attempts": {"$lt": MAX_ATTEMPTS}},
            ]
        },
        {
            "$set": {"state": "running", "leaseToken": uuid.uuid4().hex, "leaseUntil": now + LEASE, "updatedAt": now},
            "$inc": {"attempts": 1},
        },
        sort=[("runAfter", 1)],
        return_document=ReturnDocument.AFTER,
    )


def holds_lease(db: Database, job: dict) -> bool:
    return db.jobs.count_documents(
        {"_id": job["_id"], "state": "running", "leaseToken": job["leaseToken"], "leaseUntil": {"$gt": utcnow()}}
    ) == 1


def finish(db: Database, job: dict) -> bool:
    res = db.jobs.update_one(
        {"_id": job["_id"], "leaseToken": job["leaseToken"]},
        {"$set": {"state": "succeeded", "leaseUntil": None, "updatedAt": utcnow()}},
    )
    return res.modified_count == 1


def fail(db: Database, job: dict, code: str, retryable: bool) -> str:
    """Requeue with backoff while attempts remain; otherwise mark failed. Returns the new state."""
    now = utcnow()
    if retryable and job["attempts"] < MAX_ATTEMPTS:
        state = "queued"
        extra = {"runAfter": now + timedelta(seconds=BASE_BACKOFF_SECONDS * 2 ** (job["attempts"] - 1))}
    else:
        state, extra = "failed", {}
    db.jobs.update_one(
        {"_id": job["_id"], "leaseToken": job["leaseToken"]},
        {"$set": {"state": state, "errorCode": code, "leaseUntil": None, "updatedAt": now, **extra}},
    )
    return state
