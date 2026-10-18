import json
from datetime import timedelta

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.ai.services.embedding_service import ai_ready
from app.core.dependencies import WorkspaceContext
from app.core.exceptions import AppError, not_found
from app.modules.audit.service import record
from app.modules.permissions.service import get_readable_document, readable_filter
from app.shared.quota import reserve_ai_request
from app.shared.utils import parse_oid, utcnow
from app.workers import jobs

EXCERPT_CHARS = 300
PRESET_TITLES = {"contacts": "Contacts", "key_dates": "Key dates", "action_items": "Action items"}


def resolve_source(db: Database, ctx: WorkspaceContext, document_id: str, revision_id: str | None) -> tuple[dict, dict]:
    doc = get_readable_document(db, ctx, document_id)
    rid = parse_oid(revision_id, "Revision") if revision_id else doc.get("activeRevisionId")
    rev = db.document_revisions.find_one({"_id": rid, "documentId": doc["_id"]}) if rid else None
    if not rev:
        raise not_found("Revision not found")
    if rev["status"] != "ready" or rev.get("generationId") is None:
        raise AppError(409, "NOT_READY", "This version has not finished processing")
    return doc, rev


def create(db: Database, ctx: WorkspaceContext, kind: str, sources: list[tuple[dict, dict]], options: dict,
           request_id: str, title: str) -> dict:
    if not ctx.workspace.get("aiEnabled"):
        raise AppError(409, "AI_DISABLED", "The workspace owner has not turned on AI features")
    if not ai_ready(ctx.workspace):
        raise AppError(503, "AI_UNAVAILABLE", "The AI provider is not configured")
    key = {"workspaceId": ctx.workspace_id, "createdBy": ctx.user_id, "requestId": request_id}
    if existing := db.ai_artifacts.find_one(key):
        return {"artifactId": existing["_id"], "jobId": existing.get("jobId")}
    reserve_ai_request(db, ctx.workspace)
    now = utcnow()
    art = {
        **key, "type": kind, "title": title[:200], "options": options, "state": "pending",
        "sourceDocumentIds": [d["_id"] for d, _ in sources], "sourceRevisionIds": [r["_id"] for _, r in sources],
        "output": None, "citations": [], "model": None, "promptVersion": None, "errorCode": None,
        "archivedAt": None, "createdAt": now, "updatedAt": now,
    }
    try:
        art_id = db.ai_artifacts.insert_one(art).inserted_id
    except DuplicateKeyError:  # concurrent duplicate request
        existing = db.ai_artifacts.find_one(key)
        return {"artifactId": existing["_id"], "jobId": existing.get("jobId")}
    job_id = jobs.enqueue(db, ctx.workspace_id, kind, art_id, ctx.user_id, {}, f"artifact:{art_id}")
    db.ai_artifacts.update_one({"_id": art_id}, {"$set": {"jobId": job_id}})
    record(db, ctx.workspace_id, ctx.user_id, f"ai.{kind}_requested", "ai_artifact", art_id)
    return {"artifactId": art_id, "jobId": job_id}


def _readable_ids(db: Database, ctx: WorkspaceContext, doc_ids: list[ObjectId]) -> dict[ObjectId, dict]:
    return {d["_id"]: d for d in db.documents.find({**readable_filter(ctx), "_id": {"$in": doc_ids}},
                                                   {"title": 1, "activeRevisionId": 1})}


def _accessible(db: Database, ctx: WorkspaceContext, art: dict) -> dict[ObjectId, dict] | None:
    """Every source must still be readable now; otherwise the artifact is hidden (and cannot be exported)."""
    docs = _readable_ids(db, ctx, art["sourceDocumentIds"])
    return docs if len(docs) == len(set(art["sourceDocumentIds"])) else None


def _summary_view(art: dict, docs: dict) -> dict:
    return {
        "id": art["_id"], "type": art["type"], "title": art["title"], "state": art["state"],
        "errorCode": art.get("errorCode"), "options": art["options"], "createdAt": art["createdAt"],
        "sourceDocumentIds": art["sourceDocumentIds"], "sourceRevisionIds": art["sourceRevisionIds"],
        # A newer version of a source exists: the output may no longer match the document.
        "outdated": any(docs[d].get("activeRevisionId") != r for d, r in zip(art["sourceDocumentIds"], art["sourceRevisionIds"], strict=True)),
    }


def list_artifacts(db: Database, ctx: WorkspaceContext, kind: str | None) -> list[dict]:
    query = {"workspaceId": ctx.workspace_id, "createdBy": ctx.user_id, "archivedAt": None}
    if kind:
        query["type"] = kind
    out = []
    for art in db.ai_artifacts.find(query, {"output": 0, "citations": 0}).sort("createdAt", -1).limit(100):
        if (docs := _accessible(db, ctx, art)) is not None:
            out.append(_summary_view(art, docs))
    return out


def _get_own(db: Database, ctx: WorkspaceContext, artifact_id: str) -> tuple[dict, dict]:
    art = db.ai_artifacts.find_one({"_id": parse_oid(artifact_id, "Artifact"), "workspaceId": ctx.workspace_id,
                                    "createdBy": ctx.user_id, "archivedAt": None})
    docs = _accessible(db, ctx, art) if art else None
    if not art or docs is None:
        raise not_found("Artifact not found")
    return art, docs


def get(db: Database, ctx: WorkspaceContext, artifact_id: str) -> dict:
    art, docs = _get_own(db, ctx, artifact_id)
    texts = {c["_id"]: c["text"] for c in db.document_chunks.find(
        {"_id": {"$in": [c["chunkId"] for c in art["citations"]]}}, {"text": 1})}
    citations = [{**c, "title": docs[c["documentId"]]["title"], "excerpt": texts.get(c["chunkId"], "")[:EXCERPT_CHARS]}
                 for c in art["citations"]]
    return {**_summary_view(art, docs), "output": art["output"], "citations": citations, "model": art.get("model")}


def archive(db: Database, ctx: WorkspaceContext, artifact_id: str) -> None:
    art = db.ai_artifacts.find_one({"_id": parse_oid(artifact_id, "Artifact"), "workspaceId": ctx.workspace_id,
                                    "createdBy": ctx.user_id, "archivedAt": None})
    if not art:
        raise not_found("Artifact not found")
    db.ai_artifacts.update_one({"_id": art["_id"]}, {"$set": {"archivedAt": utcnow()}})


def _where(c: dict) -> str:
    loc = c["locator"]
    kind = {"page": "p.", "paragraph": "block", "line": "line"}[loc["kind"]]
    return f"{kind} {loc['start']}" + (f"–{loc['end']}" if loc["end"] != loc["start"] else "")


def export(db: Database, ctx: WorkspaceContext, artifact_id: str) -> tuple[str, str, str]:
    """Returns (filename, media type, body). Access is rechecked at download time."""
    view = get(db, ctx, artifact_id)
    if view["state"] != "ready":
        raise AppError(409, "NOT_READY", "This output is not ready yet")
    out, cites = view["output"], view["citations"]
    sources = "\n".join(f"- [{c['label']}] {c['title']}, {_where(c)}" for c in cites)
    name = f"documind-{view['type']}-{view['id']}"
    if view["type"] == "extraction":
        body = {"title": view["title"], "preset": out["preset"], "coverage": out["coverage"], "items": out["items"],
                "sources": [{"label": c["label"], "document": c["title"], "locator": c["locator"]} for c in cites]}
        return f"{name}.json", "application/json", json.dumps(body, indent=2, default=str)
    lines = [f"# {view['title']}", ""]
    if view["type"] == "summary":
        lines += [f"_{out['label']}_", "", out["overview"], "", "## Key points", ""]
        lines += [f"- {p['text']} {' '.join(f'[{c}]' for c in p['citations'])}" for p in out["keyPoints"]]
    else:
        lines += [out["overview"], ""]
        for t in out["topics"]:
            lines += [f"## {t['topic']} ({t['relation'].replace('_', ' ')})", ""]
            for side in ("left", "right"):
                if t[side]:
                    lines.append(f"- **{side.title()}:** {t[side]['text']} {' '.join(f'[{c}]' for c in t[side]['citations'])}")
            lines.append("")
    lines += ["", "## Sources", "", sources, ""]
    return f"{name}.md", "text/markdown", "\n".join(lines)


def usage(db: Database, ctx: WorkspaceContext, days: int = 14) -> dict:
    since = utcnow() - timedelta(days=days)
    runs = db.ai_runs.aggregate([
        {"$match": {"workspaceId": ctx.workspace_id, "createdAt": {"$gte": since}}},
        {"$group": {"_id": {"day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$createdAt"}}, "agent": "$agent"},
                    "runs": {"$sum": 1}, "tokensIn": {"$sum": "$tokensIn"}, "tokensOut": {"$sum": "$tokensOut"},
                    "cost": {"$sum": {"$ifNull": ["$cost", 0]}},
                    "failed": {"$sum": {"$cond": [{"$eq": ["$status", "failed"]}, 1, 0]}}}},
        {"$sort": {"_id.day": -1}},
    ])
    requests = {u["dateKey"]: u["requests"] for u in db.daily_usage.find(
        {"workspaceId": ctx.workspace_id, "dateKey": {"$gte": since.strftime("%Y-%m-%d")}})}
    return {
        "dailyLimit": ctx.workspace.get("dailyAiLimit", 0),
        "today": requests.get(utcnow().strftime("%Y-%m-%d"), 0),
        "requestsByDay": [{"day": d, "requests": n} for d, n in sorted(requests.items(), reverse=True)],
        "runs": [{"day": r["_id"]["day"], "agent": r["_id"]["agent"], **{k: r[k] for k in ("runs", "tokensIn", "tokensOut", "cost", "failed")}}
                 for r in runs],
    }
