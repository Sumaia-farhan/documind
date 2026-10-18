"""Run a queued summary / comparison / extraction and publish it, re-checking access before and after."""

import logging
import time

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.ai.agents import workflows
from app.ai.prompts.system_prompts import PROMPT_VERSION
from app.ai.providers.base import ProviderUnavailable
from app.core.dependencies import WorkspaceContext
from app.modules.permissions.service import readable_filter
from app.shared.utils import utcnow
from app.workers import jobs

log = logging.getLogger("documind.artifacts")


def _context(db: Database, art: dict) -> WorkspaceContext | None:
    ws = db.workspaces.find_one({"_id": art["workspaceId"]})
    user = db.users.find_one({"_id": art["createdBy"], "status": "active"})
    member = next((m for m in (ws or {}).get("members", []) if m["userId"] == art["createdBy"]), None)
    if not ws or not user or not member:
        return None
    return WorkspaceContext(workspace=ws, user=user, role=member["role"])


def _allowed(db: Database, ctx: WorkspaceContext | None, art: dict) -> str | None:
    """Return an error code if the requester may no longer run this, else None."""
    if ctx is None:
        return "ACCESS_REVOKED"
    if not ctx.workspace.get("aiEnabled"):
        return "AI_DISABLED"
    ids = list(set(art["sourceDocumentIds"]))
    if db.documents.count_documents({**readable_filter(ctx), "_id": {"$in": ids}}) != len(ids):
        return "ACCESS_REVOKED"
    return None


def _fail(db: Database, art: dict, code: str) -> None:
    db.ai_artifacts.update_one({"_id": art["_id"]}, {"$set": {"state": "failed", "errorCode": code, "updatedAt": utcnow()}})


def _record_run(db: Database, art: dict, run: workflows.Run | None, started: float, error: str | None) -> None:
    usage = run.usage if run else {}
    try:
        db.ai_runs.insert_one({
            "workspaceId": art["workspaceId"], "userId": art["createdBy"], "agent": art["type"],
            "requestId": f"artifact:{art['_id']}:{int(started * 1000)}", "status": "failed" if error else "succeeded",
            "model": run.model if run else None, "promptVersion": PROMPT_VERSION,
            "tokensIn": usage.get("prompt_tokens", 0), "tokensOut": usage.get("completion_tokens", 0),
            "cost": usage.get("cost", 0.0), "latencyMs": int((time.monotonic() - started) * 1000),
            "errorCode": error, "sourceRevisionIds": art["sourceRevisionIds"], "createdAt": utcnow(),
        })
    except DuplicateKeyError:
        pass


def process(db: Database, job: dict) -> None:
    art = db.ai_artifacts.find_one({"_id": job["entityId"]})
    if not art or art["state"] != "pending":
        jobs.finish(db, job)
        return
    ctx = _context(db, art)
    if code := _allowed(db, ctx, art):
        _fail(db, art, code)
        jobs.fail(db, job, code, retryable=False)
        return

    revisions = {r["_id"]: r for r in db.document_revisions.find({"_id": {"$in": art["sourceRevisionIds"]}})}
    revs = [revisions[r] for r in art["sourceRevisionIds"]]
    titles = {d["_id"]: d["title"] for d in db.documents.find({"_id": {"$in": art["sourceDocumentIds"]}}, {"title": 1})}
    started = time.monotonic()
    run = None
    try:
        if art["type"] == "summary":
            output, run = workflows.summarize(db, revs[0], titles[revs[0]["documentId"]], art["options"]["mode"])
        elif art["type"] == "comparison":
            output, run = workflows.compare(db, revs[0], revs[1], (titles[revs[0]["documentId"]], titles[revs[1]["documentId"]]),
                                            art["options"].get("focus"))
        else:
            output, run = workflows.extract(db, revs[0], titles[revs[0]["documentId"]], art["options"]["preset"])
    except workflows.WorkflowError as err:
        _record_run(db, art, run, started, err.code)
        _fail(db, art, err.code)
        jobs.fail(db, job, err.code, retryable=False)
        return
    except ProviderUnavailable:
        log.warning("provider unavailable for artifact", extra={"artifactId": str(art["_id"])})
        _record_run(db, art, run, started, "PROVIDER_UNAVAILABLE")
        if jobs.fail(db, job, "PROVIDER_UNAVAILABLE", retryable=True) == "failed":
            _fail(db, art, "PROVIDER_UNAVAILABLE")
        return

    # Access may have changed while the model was working: check again before publishing.
    if code := _allowed(db, _context(db, art), art):
        _fail(db, art, code)
        jobs.fail(db, job, code, retryable=False)
        return
    if not jobs.holds_lease(db, job):
        return
    db.ai_artifacts.update_one({"_id": art["_id"], "state": "pending"}, {"$set": {
        "state": "ready", "output": output, "citations": run.citation_records(), "model": run.model,
        "promptVersion": PROMPT_VERSION, "updatedAt": utcnow()}})
    _record_run(db, art, run, started, None)
    jobs.finish(db, job)
