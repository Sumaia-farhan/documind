"""Ingest one revision: parse -> chunk -> (embed) -> publish a fenced generation -> promote."""

import logging
from pathlib import Path

from bson import ObjectId
from pymongo.database import Database

from app.ai.providers.base import ProviderUnavailable
from app.ai.retrieval.chunking import chunk_blocks
from app.ai.services.embedding_service import ai_ready, embed_texts
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.integrations import file_storage
from app.integrations.parsers import PARSER_VERSION, ParseError, parse
from app.shared.utils import utcnow
from app.workers import jobs

log = logging.getLogger("documind.ingest")
MAX_DOCUMENT_TOKENS = 80_000


class LostLease(Exception):
    """Another worker took over this job; this attempt must not publish."""


def _active_chunk_total(db: Database, workspace_id: ObjectId, exclude_doc: ObjectId) -> int:
    active = [d["activeRevisionId"] for d in db.documents.find(
        {"workspaceId": workspace_id, "archivedAt": None, "activeRevisionId": {"$ne": None}, "_id": {"$ne": exclude_doc}},
        {"activeRevisionId": 1},
    )]
    rows = db.document_revisions.aggregate([
        {"$match": {"_id": {"$in": active}}},
        {"$group": {"_id": None, "n": {"$sum": "$chunkCount"}}},
    ])
    return next(iter(rows), {"n": 0})["n"]


def _set_status(db: Database, rev: dict, status: str, **extra) -> None:
    db.document_revisions.update_one({"_id": rev["_id"]}, {"$set": {"status": status, "updatedAt": utcnow(), **extra}})
    # The document shows the state of its newest revision.
    db.documents.update_one(
        {"_id": rev["documentId"], "$or": [{"pendingRevisionId": rev["_id"]}, {"activeRevisionId": rev["_id"], "pendingRevisionId": None}]},
        {"$set": {"status": status, "updatedAt": utcnow()}},
    )


def process(db: Database, job: dict) -> None:
    rev = db.document_revisions.find_one({"_id": job["entityId"]})
    doc = db.documents.find_one({"_id": job["payload"]["documentId"], "archivedAt": None})
    ws = db.workspaces.find_one({"_id": job["workspaceId"]})
    if not rev or not doc or not ws:
        return  # archived or deleted meanwhile; nothing to do
    previous_generation = rev.get("generationId")
    generation = ObjectId()
    settings = get_settings()

    try:
        _set_status(db, rev, "parsing")
        file_type = Path(rev["objectKey"]).suffix.lstrip(".")
        blocks = parse(file_storage.path_for(rev["objectKey"]), file_type)
        chunks = chunk_blocks(blocks)
        total_tokens = sum(c.token_count for c in chunks)
        if total_tokens > MAX_DOCUMENT_TOKENS:
            raise ParseError("DOCUMENT_TOO_LONG", "The document has more text than the 80,000-token limit")
        if _active_chunk_total(db, ws["_id"], doc["_id"]) + len(chunks) > settings.max_active_chunks:
            raise ParseError("CHUNK_QUOTA", "The workspace has reached its indexed-text limit")

        _set_status(db, rev, "indexing")
        use_vectors = ai_ready(ws)
        vectors = embed_texts([c.text for c in chunks]) if use_vectors else [None] * len(chunks)

        if not jobs.holds_lease(db, job):
            raise LostLease()
        now = utcnow()
        db.document_chunks.insert_many([
            {
                "workspaceId": ws["_id"],
                "documentId": doc["_id"],
                "revisionId": rev["_id"],
                "generationId": generation,
                "ordinal": c.ordinal,
                "text": c.text,
                "heading": c.heading,
                "locator": c.locator,
                "embedding": v,
                "embeddingModel": settings.embedding_model if use_vectors else None,
                "tokenCount": c.token_count,
                "textHash": c.text_hash,
                "createdAt": now,
            }
            for c, v in zip(chunks, vectors, strict=True)
        ])
        if db.document_chunks.count_documents({"revisionId": rev["_id"], "generationId": generation}) != len(chunks):
            raise ProviderUnavailable("Chunk write verification failed")
        if not jobs.holds_lease(db, job):
            raise LostLease()

        # Fenced publish: only succeeds if no other attempt published since we started.
        published = db.document_revisions.update_one(
            {"_id": rev["_id"], "generationId": previous_generation},
            {"$set": {
                "status": "ready", "generationId": generation, "chunkCount": len(chunks), "errorCode": None,
                "parserVersion": PARSER_VERSION, "readyAt": now, "updatedAt": now,
                "embeddingModel": settings.embedding_model if use_vectors else None,
                "dimensions": settings.embedding_dimensions if use_vectors else None,
            }},
        )
        if published.modified_count != 1:
            raise LostLease()
        # Promote only if this is still the pending revision; the old active one stays searchable until now.
        db.documents.update_one(
            {"_id": doc["_id"], "pendingRevisionId": rev["_id"]},
            {"$set": {"activeRevisionId": rev["_id"], "pendingRevisionId": None, "status": "ready", "updatedAt": now}},
        )
        db.documents.update_one(
            {"_id": doc["_id"], "activeRevisionId": rev["_id"], "pendingRevisionId": None},
            {"$set": {"status": "ready", "updatedAt": now}},
        )
        jobs.finish(db, job)
    except LostLease:
        db.document_chunks.delete_many({"revisionId": rev["_id"], "generationId": generation})
        log.info("lost lease; discarded generation", extra={"jobId": str(job["_id"])})
    except (ParseError, AppError) as err:
        code = getattr(err, "code", "INGEST_FAILED")
        db.document_chunks.delete_many({"revisionId": rev["_id"], "generationId": generation})
        jobs.fail(db, job, code, retryable=False)
        _set_status(db, rev, "failed", errorCode=code)
    except Exception as err:  # provider outages, DB hiccups: retry with backoff
        db.document_chunks.delete_many({"revisionId": rev["_id"], "generationId": generation})
        code = "PROVIDER_UNAVAILABLE" if isinstance(err, ProviderUnavailable) else "INGEST_ERROR"
        log.warning("ingest attempt failed", extra={"jobId": str(job["_id"])}, exc_info=True)
        if jobs.fail(db, job, code, retryable=True) == "failed":
            _set_status(db, rev, "failed", errorCode=code)
        else:
            _set_status(db, rev, "uploaded")
