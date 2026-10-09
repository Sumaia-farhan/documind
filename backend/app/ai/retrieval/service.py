from dataclasses import dataclass

from pymongo.database import Database

from app.ai.providers.base import ProviderUnavailable
from app.ai.retrieval.fusion import reciprocal_rank_fusion
from app.ai.retrieval.keyword import keyword_search
from app.ai.retrieval.scope import Scope
from app.ai.retrieval.semantic import semantic_search
from app.ai.services.embedding_service import ai_ready, embed_texts
from app.core.config import get_settings
from app.core.dependencies import WorkspaceContext

MAX_QUERY_CHARS = 1000
MAX_RESULTS = 20


@dataclass
class RetrievalResult:
    chunks: list[dict]
    mode: str  # the mode actually used
    notice: str | None = None


def retrieve(db: Database, ctx: WorkspaceContext, scope: Scope, query: str, mode: str,
             limit: int = MAX_RESULTS) -> RetrievalResult:
    query = query.strip()[:MAX_QUERY_CHARS]
    limit = min(limit, MAX_RESULTS)
    if not query or not scope.pairs:
        return RetrievalResult([], mode)

    want_vectors = mode in ("semantic", "hybrid")
    notice = None
    semantic: list[dict] = []
    if want_vectors:
        if not ai_ready(ctx.workspace):
            notice = "AI is off for this workspace, so results use keyword search only."
        elif not scope.vector_revisions:
            notice = "No documents have semantic vectors yet, so results use keyword search only."
        else:
            try:
                vector = embed_texts([query])[0]
                semantic = semantic_search(db, ctx.workspace_id, scope, vector, limit)
            except ProviderUnavailable:
                notice = "The AI provider is unavailable, so results use keyword search only."

    keyword = [] if mode == "semantic" and semantic else keyword_search(db, ctx.workspace_id, scope, query, limit)
    if semantic and mode == "semantic":
        return RetrievalResult(semantic[:limit], "semantic")
    if semantic:
        return RetrievalResult(reciprocal_rank_fusion(keyword, semantic)[:limit], "hybrid")
    return RetrievalResult(keyword, "keyword", notice)


def embedding_model() -> str:
    return get_settings().embedding_model
