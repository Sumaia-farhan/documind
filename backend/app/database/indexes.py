from pymongo import ASCENDING as A
from pymongo import DESCENDING as D
from pymongo import TEXT, IndexModel
from pymongo.database import Database

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("email", A)], unique=True)],
    "sessions": [
        IndexModel([("refreshTokenHash", A)], unique=True),
        IndexModel([("userId", A)]),
        IndexModel([("expiresAt", A)], expireAfterSeconds=0),
    ],
    "workspaces": [IndexModel([("members.userId", A)])],
    "invitations": [
        IndexModel([("tokenHash", A)], unique=True),
        IndexModel([("workspaceId", A), ("email", A)]),
        IndexModel([("expiresAt", A)], expireAfterSeconds=0),
    ],
    # Archived rows get a suffixed nameKey, so a plain unique index covers active names.
    "folders": [IndexModel([("workspaceId", A), ("parentId", A), ("nameKey", A)], unique=True)],
    "collections": [IndexModel([("workspaceId", A), ("nameKey", A)], unique=True)],
    "documents": [IndexModel([("workspaceId", A), ("folderId", A), ("archivedAt", A)])],
    "document_revisions": [
        IndexModel([("documentId", A), ("revisionNo", A)], unique=True),
        IndexModel([("objectKey", A)], unique=True),
        IndexModel([("workspaceId", A), ("documentId", A), ("revisionNo", A)]),
    ],
    "document_chunks": [
        IndexModel([("revisionId", A), ("generationId", A), ("ordinal", A)], unique=True),
        IndexModel([("workspaceId", A), ("documentId", A), ("revisionId", A), ("generationId", A)]),
        IndexModel([("workspaceId", A), ("text", TEXT)], default_language="none"),
    ],
    "jobs": [
        IndexModel([("idempotencyKey", A)], unique=True),
        IndexModel([("state", A), ("runAfter", A), ("leaseUntil", A)]),
    ],
    "conversations": [IndexModel([("workspaceId", A), ("userId", A)])],
    "messages": [
        IndexModel([("conversationId", A), ("requestId", A), ("role", A)], unique=True),
        IndexModel([("conversationId", A), ("createdAt", A)]),
    ],
    "ai_artifacts": [
        IndexModel([("workspaceId", A), ("createdBy", A), ("createdAt", D)]),
        IndexModel([("workspaceId", A), ("createdBy", A), ("requestId", A)], unique=True),
    ],
    "rate_limits": [
        IndexModel([("key", A), ("windowStart", A)], unique=True),
        IndexModel([("expiresAt", A)], expireAfterSeconds=0),
    ],
    "ai_runs": [IndexModel([("requestId", A)], unique=True)],
    "audit_logs": [IndexModel([("workspaceId", A), ("createdAt", D)])],
    "daily_usage": [IndexModel([("workspaceId", A), ("dateKey", A)], unique=True)],
    "idempotency_keys": [
        IndexModel([("workspaceId", A), ("userId", A), ("operation", A), ("key", A)], unique=True),
        IndexModel([("expiresAt", A)], expireAfterSeconds=0),
    ],
}


def create_indexes(db: Database) -> None:
    for collection, models in INDEXES.items():
        db[collection].create_indexes(models)
