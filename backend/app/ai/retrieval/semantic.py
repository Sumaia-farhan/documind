"""Exact cosine similarity over authorised vectors only (no ANN index, no training)."""

import heapq
import math

from pymongo.database import Database

from app.ai.retrieval.scope import Scope

BATCH = 500
# Below this, a chunk shares essentially nothing with the query; better no evidence than noise.
MIN_SIMILARITY = 0.05


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def semantic_search(db: Database, workspace_id, scope: Scope, query_vector: list[float], limit: int = 20) -> list[dict]:
    if not scope.vector_revisions:
        return []
    heap: list[tuple[float, int, dict]] = []
    cursor = db.document_chunks.find(
        {"workspaceId": workspace_id, "revisionId": {"$in": list(scope.vector_revisions)}, "embedding": {"$ne": None}},
        batch_size=BATCH,
    )
    for i, chunk in enumerate(cursor):
        if not scope.allows(chunk) or len(chunk["embedding"]) != len(query_vector):
            continue
        score = cosine(query_vector, chunk.pop("embedding"))
        if score <= MIN_SIMILARITY:
            continue
        item = (score, i, {**chunk, "score": score})
        if len(heap) < limit:
            heapq.heappush(heap, item)
        elif score > heap[0][0]:
            heapq.heapreplace(heap, item)
    return [c for _, _, c in sorted(heap, key=lambda t: (-t[0], t[1]))]
