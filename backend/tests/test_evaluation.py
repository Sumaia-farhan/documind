"""Runs the 20 labelled synthetic questions through the real pipeline with the offline provider."""

from app.ai.evaluation.corpus import DOCUMENTS, QUESTIONS
from app.ai.evaluation.synthetic_files import text_to_pdf
from app.ai.evaluation.metrics import citation_correctness, recall_at_8
from app.ai.providers.base import set_provider_override
from app.ai.providers.fake import FakeProvider as ExtractiveProvider
from app.core.dependencies import WorkspaceContext
from app.database.connection import get_db
from tests.conftest import API
from tests.helpers import create_workspace, enable_ai, run_worker, upload


def test_retrieval_recall_and_citation_correctness(client, signup):
    set_provider_override(ExtractiveProvider())
    owner = signup("eval@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    for name, text in DOCUMENTS.items():
        assert upload(client, owner, ws, name.replace(".txt", ".pdf"), text_to_pdf(text)).status_code == 202
    run_worker()
    db = get_db()
    workspace = db.workspaces.find_one()
    ctx = WorkspaceContext(workspace=workspace, user=db.users.find_one({"email": "eval@documind.dev"}), role="owner")

    reports = {mode: recall_at_8(db, ctx, mode) for mode in ("keyword", "semantic", "hybrid")}
    for r in reports.values():
        print(r)
    assert reports["hybrid"].recall_at_8 >= 0.9, reports["hybrid"]
    assert reports["keyword"].recall_at_8 >= 0.8, reports["keyword"]

    conv = client.post(f"{API}/workspaces/{ws}/conversations", json={}, headers=owner).json()["data"]["id"]
    answers = []
    for i, (question, _, _) in enumerate(QUESTIONS):
        data = client.post(f"{API}/workspaces/{ws}/ai/chat", json={"conversationId": conv, "message": question,
                                                                    "requestId": f"eval-{i}"}, headers=owner).json()["data"]
        answers.append((i, data["citations"]))
    titles = {d["_id"]: d["title"] for d in db.documents.find({}, {"title": 1})}
    score = citation_correctness(answers, db, titles)
    print(f"citation correctness (extractive offline provider) = {score:.2f}")
    assert score >= 0.6
