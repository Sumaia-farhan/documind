from pymongo.database import Database

from app.ai.retrieval.scope import Scope


def keyword_search(db: Database, workspace_id, scope: Scope, query: str, limit: int = 20) -> list[dict]:
    if not scope.pairs:
        return []
    cursor = db.document_chunks.find(
        {"workspaceId": workspace_id, "$text": {"$search": query}, "revisionId": {"$in": scope.revision_ids}},
        {"score": {"$meta": "textScore"}, "embedding": 0},
    ).sort([("score", {"$meta": "textScore"})]).limit(limit * 3)
    return [c for c in cursor if scope.allows(c)][:limit]
