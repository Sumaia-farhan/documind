"""Document Assistant: grounded answers with server-validated citations.

Authenticate -> authorise -> reserve quota -> retrieve evidence -> tool loop (read-only, bounded)
-> validate citations and access -> persist answer, evidence and usage metadata (never raw prompts).
"""

import json
import time

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.ai.guardrails.citations import LABEL, validate_citations
from app.ai.prompts.system_prompts import (
    ASSISTANT_SYSTEM_PROMPT,
    INSUFFICIENT_EVIDENCE_ANSWER,
    PROMPT_VERSION,
    RESEARCH_ADDENDUM,
    evidence_block,
)
from app.ai.providers.base import ProviderUnavailable, get_provider
from app.ai.retrieval.fusion import select_evidence
from app.ai.retrieval.scope import resolve_scope
from app.ai.retrieval.service import embedding_model, retrieve
from app.ai.tools.registry import ToolContext, run_tool, tool_schemas
from app.core.config import get_settings
from app.core.dependencies import WorkspaceContext
from app.core.exceptions import AppError
from app.modules.conversations.service import get_own, visible_messages
from app.modules.permissions.service import readable_filter
from app.shared.quota import reserve_ai_request
from app.shared.utils import utcnow

EXCERPT_CHARS = 400
HISTORY_MESSAGES = 6


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversationId: str
    message: str = Field(min_length=1, max_length=4000)
    requestId: str = Field(min_length=1, max_length=100)


def _enrich(db: Database, ctx: WorkspaceContext, citations: list[dict]) -> list[dict]:
    """Attach titles and excerpts, dropping anything the caller can no longer read."""
    doc_ids = list({c["documentId"] for c in citations})
    titles = {d["_id"]: d["title"] for d in db.documents.find({**readable_filter(ctx), "_id": {"$in": doc_ids}},
                                                              {"title": 1})}
    texts = {c["_id"]: c["text"] for c in db.document_chunks.find(
        {"_id": {"$in": [c["chunkId"] for c in citations]}}, {"text": 1})}
    return [
        {**c, "title": titles[c["documentId"]], "excerpt": texts.get(c["chunkId"], "")[:EXCERPT_CHARS]}
        for c in citations if c["documentId"] in titles
    ]


def _response(db: Database, ctx: WorkspaceContext, msg: dict) -> dict:
    citations = _enrich(db, ctx, msg.get("citations", []))
    hidden = len(citations) != len(msg.get("citations", []))
    return {
        "messageId": msg["_id"],
        "answer": "This answer is hidden because one of its sources is no longer available to you." if hidden else msg["text"],
        "citations": [] if hidden else citations,
        "retrievalMode": msg.get("retrievalMode"),
        "insufficientEvidence": msg.get("insufficientEvidence", False),
    }


def _history(db: Database, ctx: WorkspaceContext, conv: dict) -> list[dict]:
    past = [m for m in visible_messages(db, ctx, conv) if not m["redacted"] and m["status"] == "complete"]
    # Old labels mean nothing in this turn, so strip them from replayed history.
    return [{"role": m["role"], "content": LABEL.sub("", m["text"])} for m in past[-HISTORY_MESSAGES:]]


def chat(db: Database, ctx: WorkspaceContext, body: ChatIn, agent: str = "assistant") -> dict:
    settings = get_settings()
    if not ctx.workspace.get("aiEnabled"):
        raise AppError(409, "AI_DISABLED", "The workspace owner has not turned on AI features")
    provider = get_provider()
    if not provider.available:
        raise AppError(503, "AI_UNAVAILABLE", "The AI provider is not configured")
    conv = get_own(db, ctx, body.conversationId)

    existing = db.messages.find_one({"conversationId": conv["_id"], "requestId": body.requestId, "role": "assistant"})
    if existing:
        return _response(db, ctx, existing)  # same request replayed: same answer, rechecked access

    history = _history(db, ctx, conv)
    reserve_ai_request(db, ctx.workspace)
    started = time.monotonic()
    try:
        db.messages.insert_one({
            "workspaceId": ctx.workspace_id, "conversationId": conv["_id"], "userId": ctx.user_id, "role": "user",
            "text": body.message, "requestId": body.requestId, "citations": [], "sourceRevisionIds": [],
            "status": "complete", "createdAt": utcnow(),
        })
    except DuplicateKeyError:
        pass

    scope = resolve_scope(db, ctx, document_ids=conv["scope"].get("documentIds"),
                          collection_id=conv["scope"].get("collectionId"), embedding_model=embedding_model())
    registry: dict[str, dict] = {}
    label_of: dict[ObjectId, str] = {}

    def register(chunk: dict) -> str:
        if chunk["_id"] not in label_of:
            label = f"S{len(registry) + 1}"
            registry[label] = chunk
            label_of[chunk["_id"]] = label
        return label_of[chunk["_id"]]

    initial = retrieve(db, ctx, scope, body.message, "hybrid", limit=12)
    # Research spreads evidence across more documents; the assistant stays focused.
    evidence = select_evidence(initial.chunks, per_document=2 if agent == "research" else 3)
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0}
    model = None
    answer = ""
    error_code = None

    if evidence:
        blocks = "\n\n".join(
            evidence_block(register(c), scope.titles.get(c["documentId"], "Document"), c["locator"], c["text"])
            for c in evidence
        )
        messages = [
            {"role": "system", "content": ASSISTANT_SYSTEM_PROMPT + ("\n\n" + RESEARCH_ADDENDUM if agent == "research" else "")},
            *history,
            {"role": "user", "content": f"{blocks}\n\nQuestion: {body.message}"},
        ]
        tc = ToolContext(db=db, ctx=ctx, scope=scope, register=register)
        calls_used = 0
        try:
            for step in range(settings.ai_max_agent_steps):
                last = step == settings.ai_max_agent_steps - 1 or calls_used >= settings.ai_max_tool_calls
                resp = provider.chat(messages, tools=tool_schemas(), tool_choice="none" if last else "auto")
                model = resp["model"]
                for k in ("prompt_tokens", "completion_tokens"):
                    usage[k] += int(resp["usage"].get(k, 0) or 0)
                usage["cost"] += float(resp["usage"].get("cost", 0) or 0)
                if resp["tool_calls"] and not last:
                    messages.append({"role": "assistant", "content": resp["content"] or "", "tool_calls": resp["tool_calls"]})
                    for call in resp["tool_calls"]:
                        calls_used += 1
                        fn = call.get("function") or {}
                        result = (run_tool(tc, fn.get("name", ""), fn.get("arguments") or "{}")
                                  if calls_used <= settings.ai_max_tool_calls else {"error": "tool call limit reached"})
                        messages.append({"role": "tool", "tool_call_id": call.get("id", ""),
                                         "content": json.dumps(result, default=str)})
                    continue
                answer = resp["content"] or ""
                break
        except ProviderUnavailable:
            error_code = "PROVIDER_UNAVAILABLE"

    _record_run(db, ctx, conv, body, model, usage, started, error_code, scope, agent)
    if error_code:
        raise AppError(503, "AI_UNAVAILABLE", "The AI provider is unavailable. Your search still works; try again later.")

    cleaned, labels = validate_citations(answer, set(registry))
    citations = [
        {"label": label, "documentId": registry[label]["documentId"], "revisionId": registry[label]["revisionId"],
         "chunkId": registry[label]["_id"], "locator": registry[label]["locator"]}
        for label in labels if scope.allows(registry[label])
    ]
    insufficient = not citations
    msg = {
        "workspaceId": ctx.workspace_id, "conversationId": conv["_id"], "userId": ctx.user_id, "role": "assistant",
        "text": INSUFFICIENT_EVIDENCE_ANSWER if insufficient else cleaned, "requestId": body.requestId,
        "citations": [] if insufficient else citations,
        "sourceRevisionIds": sorted({c["revisionId"] for c in citations}),
        "status": "complete", "insufficientEvidence": insufficient, "retrievalMode": initial.mode, "agent": agent,
        "createdAt": utcnow(),
    }
    try:
        msg["_id"] = db.messages.insert_one(msg).inserted_id
    except DuplicateKeyError:  # a concurrent identical request finished first
        msg = db.messages.find_one({"conversationId": conv["_id"], "requestId": body.requestId, "role": "assistant"})
    update: dict = {"updatedAt": utcnow()}
    if conv["title"] == "New conversation":
        update["title"] = body.message.strip()[:60]
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": update})
    return _response(db, ctx, msg)


def _record_run(db, ctx, conv, body, model, usage, started, error_code, scope, agent) -> None:
    try:
        db.ai_runs.insert_one({
            "workspaceId": ctx.workspace_id, "userId": ctx.user_id, "agent": agent,
            "requestId": f"{conv['_id']}:{body.requestId}", "status": "failed" if error_code else "succeeded",
            "model": model, "promptVersion": PROMPT_VERSION, "tokensIn": usage["prompt_tokens"],
            "tokensOut": usage["completion_tokens"], "cost": usage["cost"], "latencyMs": int((time.monotonic() - started) * 1000),
            "errorCode": error_code, "sourceRevisionIds": scope.revision_ids, "createdAt": utcnow(),
        })
    except DuplicateKeyError:
        pass
