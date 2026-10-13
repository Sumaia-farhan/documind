import re
from pathlib import Path
from typing import BinaryIO

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import AppError, forbidden, not_found
from app.core.security import hash_token
from app.integrations import file_storage as storage
from app.modules.audit.service import record
from app.modules.documents.schemas import DocumentUpdate, PermissionsUpdate
from app.modules.permissions.service import (
    can_edit,
    can_manage_permissions,
    get_readable_document,
    readable_filter,
)
from app.shared import idempotency
from app.shared.utils import parse_oid, utcnow
from app.workers import jobs

MAX_DOCUMENTS = 100
DOC_FIELDS = ("_id", "title", "folderId", "tags", "visibility", "createdBy", "fileType", "status",
              "activeRevisionId", "pendingRevisionId", "revisionCounter", "createdAt", "updatedAt")
REV_FIELDS = ("_id", "documentId", "revisionNo", "originalName", "mimeType", "sizeBytes", "sha256",
              "uploadedBy", "status", "chunkCount", "errorCode", "embeddingModel", "createdAt", "readyAt")


def document_view(ctx: WorkspaceContext, doc: dict) -> dict:
    return {**{k: doc.get(k) for k in DOC_FIELDS}, "canEdit": can_edit(ctx, doc),
            "canManagePermissions": can_manage_permissions(ctx, doc)}


def revision_view(rev: dict) -> dict:
    return {k: rev.get(k) for k in REV_FIELDS}


def _resolve_folder(db: Database, ctx: WorkspaceContext, folder_id: str | None) -> ObjectId | None:
    if not folder_id:
        return None
    folder = db.folders.find_one(
        {"_id": parse_oid(folder_id, "Folder"), "workspaceId": ctx.workspace_id, "archivedAt": None}
    )
    if not folder:
        raise not_found("Folder not found")
    return folder["_id"]


def _queue_ingest(db: Database, ctx: WorkspaceContext, doc_id: ObjectId, rev_id: ObjectId) -> ObjectId:
    return jobs.enqueue_ingest(db, ctx.workspace_id, doc_id, rev_id, ctx.user_id)


def _new_revision(ctx: WorkspaceContext, doc_id: ObjectId, rev_id: ObjectId, revision_no: int,
                  staged: storage.StagedFile, object_key: str) -> dict:
    now = utcnow()
    return {
        "_id": rev_id,
        "workspaceId": ctx.workspace_id,
        "documentId": doc_id,
        "revisionNo": revision_no,
        "originalName": staged.original_name,
        "objectKey": object_key,
        "mimeType": staged.mime_type,
        "sizeBytes": staged.size,
        "sha256": staged.sha256,
        "uploadedBy": ctx.user_id,
        "status": "uploaded",
        "generationId": None,
        "chunkCount": 0,
        "errorCode": None,
        "parserVersion": None,
        "embeddingModel": None,
        "dimensions": None,
        "readyAt": None,
        "createdAt": now,
        "updatedAt": now,
    }


def _upload_result(db: Database, ctx: WorkspaceContext, doc_id: ObjectId) -> dict:
    doc = db.documents.find_one({"_id": doc_id})
    if not doc:
        raise not_found("Document not found")
    rev_id = doc.get("pendingRevisionId") or doc.get("activeRevisionId")
    rev = db.document_revisions.find_one({"_id": rev_id})
    job = db.jobs.find_one({"entityId": rev_id, "type": "ingest"}, {"_id": 1})
    return {
        "document": document_view(ctx, doc),
        "revision": revision_view(rev) if rev else None,
        "jobId": job["_id"] if job else None,
    }


def upload(db: Database, ctx: WorkspaceContext, fileobj: BinaryIO, filename: str | None, title: str | None,
           folder_id: str | None, visibility: str, idem_key: str) -> dict:
    staged = storage.stage_upload(fileobj, filename)
    try:
        folder_oid = _resolve_folder(db, ctx, folder_id)
        title = " ".join((title or Path(staged.original_name).stem).split())[:200] or staged.original_name
        request_hash = hash_token(f"{staged.sha256}|{title}|{folder_id or ''}|{visibility}")
        existing = idempotency.lookup(db, ctx, "upload", idem_key, request_hash)
        if existing:
            storage.discard(staged)
            return _upload_result(db, ctx, existing)
        if db.documents.count_documents({"workspaceId": ctx.workspace_id, "archivedAt": None}) >= MAX_DOCUMENTS:
            raise AppError(429, "QUOTA_EXCEEDED", f"A workspace can hold at most {MAX_DOCUMENTS} documents")
        object_key = storage.commit(staged, ctx.workspace_id)
    except BaseException:
        storage.discard(staged)
        raise

    now = utcnow()
    doc_id, rev_id = ObjectId(), ObjectId()
    try:
        db.document_revisions.insert_one(_new_revision(ctx, doc_id, rev_id, 1, staged, object_key))
        db.documents.insert_one(
            {
                "_id": doc_id,
                "workspaceId": ctx.workspace_id,
                "folderId": folder_oid,
                "title": title,
                "tags": [],
                "createdBy": ctx.user_id,
                "visibility": visibility,
                "grants": [],
                "activeRevisionId": None,
                "pendingRevisionId": rev_id,
                "archivedAt": None,
                "revisionCounter": 1,
                "fileType": staged.file_type,
                "status": "uploaded",
                "schemaVersion": 1,
                "createdAt": now,
                "updatedAt": now,
            }
        )
        _queue_ingest(db, ctx, doc_id, rev_id)
    except Exception:
        # No cross-collection transactions: undo what was written so nothing is half-created.
        db.documents.delete_one({"_id": doc_id})
        db.document_revisions.delete_one({"_id": rev_id})
        storage.remove(object_key)
        raise
    idempotency.save(db, ctx, "upload", idem_key, request_hash, doc_id)
    record(db, ctx.workspace_id, ctx.user_id, "document.uploaded", "document", doc_id)
    return _upload_result(db, ctx, doc_id)


def add_revision(db: Database, ctx: WorkspaceContext, document_id: str, fileobj: BinaryIO,
                 filename: str | None, idem_key: str) -> dict:
    doc = get_readable_document(db, ctx, document_id)
    if not can_edit(ctx, doc):
        raise forbidden()
    staged = storage.stage_upload(fileobj, filename)
    try:
        operation = f"revision:{doc['_id']}"
        request_hash = hash_token(staged.sha256)
        if idempotency.lookup(db, ctx, operation, idem_key, request_hash):
            storage.discard(staged)
            return _upload_result(db, ctx, doc["_id"])
        object_key = storage.commit(staged, ctx.workspace_id)
    except BaseException:
        storage.discard(staged)
        raise

    counter = db.documents.find_one_and_update(
        {"_id": doc["_id"], "archivedAt": None},
        {"$inc": {"revisionCounter": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if not counter:
        storage.remove(object_key)
        raise not_found("Document not found")
    rev_id = ObjectId()
    try:
        db.document_revisions.insert_one(
            _new_revision(ctx, doc["_id"], rev_id, counter["revisionCounter"], staged, object_key)
        )
        # The active revision stays searchable until the new one is indexed and promoted (Phase 2).
        db.documents.update_one(
            {"_id": doc["_id"]},
            {"$set": {"pendingRevisionId": rev_id, "status": "uploaded", "fileType": staged.file_type,
                      "updatedAt": utcnow()}},
        )
        _queue_ingest(db, ctx, doc["_id"], rev_id)
    except Exception:
        db.document_revisions.delete_one({"_id": rev_id})
        storage.remove(object_key)
        raise
    idempotency.save(db, ctx, operation, idem_key, request_hash, doc["_id"])
    record(db, ctx.workspace_id, ctx.user_id, "document.revision_added", "document", doc["_id"],
           {"revisionNo": counter["revisionCounter"]})
    return _upload_result(db, ctx, doc["_id"])


def list_documents(db: Database, ctx: WorkspaceContext, *, folder_id: str | None, collection_id: str | None,
                   file_type: str | None, status: str | None, q: str | None, page: int, limit: int):
    query = readable_filter(ctx)
    if folder_id:
        query["folderId"] = parse_oid(folder_id, "Folder")
    if collection_id:
        coll = db.collections.find_one(
            {"_id": parse_oid(collection_id, "Collection"), "workspaceId": ctx.workspace_id, "archivedAt": None}
        )
        if not coll:
            raise not_found("Collection not found")
        query["_id"] = {"$in": coll["documentIds"]}
    if file_type:
        query["fileType"] = file_type
    if status:
        query["status"] = status
    if q:
        query["title"] = {"$regex": re.escape(q), "$options": "i"}
    total = db.documents.count_documents(query)
    cursor = db.documents.find(query).sort([("updatedAt", -1), ("_id", -1)]).skip((page - 1) * limit).limit(limit)
    return [document_view(ctx, d) for d in cursor], {"page": page, "limit": limit, "total": total}


def get_document(db: Database, ctx: WorkspaceContext, document_id: str) -> dict:
    doc = get_readable_document(db, ctx, document_id)
    revs = {
        r["_id"]: revision_view(r)
        for r in db.document_revisions.find(
            {"_id": {"$in": [i for i in (doc.get("activeRevisionId"), doc.get("pendingRevisionId")) if i]}}
        )
    }
    return {
        **document_view(ctx, doc),
        "activeRevision": revs.get(doc.get("activeRevisionId")),
        "pendingRevision": revs.get(doc.get("pendingRevisionId")),
    }


def update_document(db: Database, ctx: WorkspaceContext, document_id: str, data: DocumentUpdate) -> dict:
    doc = get_readable_document(db, ctx, document_id)
    if not can_edit(ctx, doc):
        raise forbidden()
    changes: dict = {}
    if data.title is not None:
        changes["title"] = " ".join(data.title.split())
    if data.tags is not None:
        changes["tags"] = data.tags
    if "folderId" in data.model_fields_set:
        changes["folderId"] = _resolve_folder(db, ctx, data.folderId)
    if changes:
        changes["updatedAt"] = utcnow()
        db.documents.update_one({"_id": doc["_id"]}, {"$set": changes})
        record(db, ctx.workspace_id, ctx.user_id, "document.updated", "document", doc["_id"],
               {"fields": sorted(k for k in changes if k != "updatedAt")})
    return document_view(ctx, {**doc, **changes})


def archive_document(db: Database, ctx: WorkspaceContext, document_id: str) -> None:
    doc = get_readable_document(db, ctx, document_id)
    if not can_edit(ctx, doc):
        raise forbidden()
    now = utcnow()
    # Archiving hides the document immediately; file purge is a later resumable job.
    db.documents.update_one({"_id": doc["_id"], "archivedAt": None}, {"$set": {"archivedAt": now, "updatedAt": now}})
    record(db, ctx.workspace_id, ctx.user_id, "document.archived", "document", doc["_id"])


def list_revisions(db: Database, ctx: WorkspaceContext, document_id: str) -> list[dict]:
    doc = get_readable_document(db, ctx, document_id)
    return [revision_view(r) for r in db.document_revisions.find({"documentId": doc["_id"]}).sort("revisionNo", -1)]


def get_revision_file(db: Database, ctx: WorkspaceContext, document_id: str, revision_id: str) -> tuple[dict, Path]:
    doc = get_readable_document(db, ctx, document_id)
    rev = db.document_revisions.find_one({"_id": parse_oid(revision_id, "Revision"), "documentId": doc["_id"]})
    if not rev:
        raise not_found("Revision not found")
    return rev, storage.path_for(rev["objectKey"])


def _permissions_view(db: Database, doc: dict) -> dict:
    ids = [g["userId"] for g in doc.get("grants", [])]
    users = {u["_id"]: u for u in db.users.find({"_id": {"$in": ids}}, {"email": 1, "fullName": 1})}
    return {
        "visibility": doc["visibility"],
        "grants": [
            {"userId": g["userId"], "permission": g["permission"],
             "email": users.get(g["userId"], {}).get("email"), "fullName": users.get(g["userId"], {}).get("fullName")}
            for g in doc.get("grants", [])
        ],
    }


def get_permissions(db: Database, ctx: WorkspaceContext, document_id: str) -> dict:
    doc = get_readable_document(db, ctx, document_id)
    if not can_manage_permissions(ctx, doc):
        raise forbidden()
    return _permissions_view(db, doc)


def set_permissions(db: Database, ctx: WorkspaceContext, document_id: str, data: PermissionsUpdate) -> dict:
    doc = get_readable_document(db, ctx, document_id)
    if not can_manage_permissions(ctx, doc):
        raise forbidden()
    roles = {m["userId"]: m["role"] for m in ctx.workspace["members"]}
    grants: dict[ObjectId, dict] = {}
    for g in data.grants:
        uid = ObjectId(g.userId) if ObjectId.is_valid(g.userId) else None
        role = roles.get(uid)
        if role is None:
            raise AppError(422, "INVALID_GRANT", "Grants can only be given to active workspace members")
        if role == "owner":
            continue  # the owner always has full access
        if g.permission == "edit" and role != "editor":
            raise AppError(422, "INVALID_GRANT", "Only editors can be given edit access")
        grants[uid] = {"userId": uid, "permission": g.permission}
    changes = {"visibility": data.visibility, "grants": list(grants.values()), "updatedAt": utcnow()}
    db.documents.update_one({"_id": doc["_id"]}, {"$set": changes})
    record(db, ctx.workspace_id, ctx.user_id, "document.permissions_changed", "document", doc["_id"],
           {"visibility": data.visibility, "grantCount": len(grants)})
    return _permissions_view(db, {**doc, **changes})


def retry_revision(db: Database, ctx: WorkspaceContext, document_id: str, revision_id: str) -> dict:
    """Requeue a failed revision, or reindex an active keyword-only one now that AI is on."""
    doc = get_readable_document(db, ctx, document_id)
    if not can_edit(ctx, doc):
        raise forbidden()
    rev = db.document_revisions.find_one({"_id": parse_oid(revision_id, "Revision"), "documentId": doc["_id"]})
    if not rev:
        raise not_found("Revision not found")
    failed = rev["status"] == "failed"
    keyword_only = rev["status"] == "ready" and rev.get("embeddingModel") is None and ctx.workspace.get("aiEnabled")
    if not (failed or keyword_only):
        raise AppError(409, "NOT_RETRYABLE", "Only failed or keyword-only revisions can be reprocessed")
    if db.jobs.find_one({"entityId": rev["_id"], "state": {"$in": ["queued", "running"]}}, {"_id": 1}):
        raise AppError(409, "ALREADY_QUEUED", "This revision is already being processed")
    job_id = jobs.enqueue_ingest(db, ctx.workspace_id, doc["_id"], rev["_id"], ctx.user_id,
                                 key_suffix=f":retry:{ObjectId()}")
    if failed:
        db.document_revisions.update_one({"_id": rev["_id"]}, {"$set": {"status": "uploaded", "errorCode": None}})
    record(db, ctx.workspace_id, ctx.user_id, "document.reprocess_requested", "document", doc["_id"])
    return {"jobId": job_id, "revisionId": rev["_id"]}


def list_chunks(db: Database, ctx: WorkspaceContext, document_id: str, revision_id: str,
                ordinal_start: int, limit: int) -> tuple[list[dict], dict]:
    doc = get_readable_document(db, ctx, document_id)
    rev = db.document_revisions.find_one({"_id": parse_oid(revision_id, "Revision"), "documentId": doc["_id"]})
    if not rev:
        raise not_found("Revision not found")
    query = {"revisionId": rev["_id"], "generationId": rev.get("generationId"), "ordinal": {"$gte": ordinal_start}}
    if rev.get("generationId") is None:
        return [], {"total": 0, "ordinalStart": ordinal_start, "limit": limit}
    # Never expose raw embeddings.
    rows = db.document_chunks.find(query, {"embedding": 0}).sort("ordinal", 1).limit(limit)
    items = [{k: c.get(k) for k in ("_id", "ordinal", "text", "heading", "locator", "tokenCount")} for c in rows]
    total = db.document_chunks.count_documents({"revisionId": rev["_id"], "generationId": rev["generationId"]})
    return items, {"total": total, "ordinalStart": ordinal_start, "limit": limit}
