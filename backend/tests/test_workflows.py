import json
import uuid

import pytest

from app.ai.providers.base import set_provider_override
from app.ai.providers.fake import FakeProvider as ExtractiveProvider
from app.database.connection import get_db
from tests.conftest import API
from tests.fakes import BrokenProvider, FakeProvider
from tests.helpers import create_workspace, enable_ai, join, run_worker, upload

POLICY_V1 = b"""Refund Policy
Customers may request a refund within 14 days.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com
Action: Finance updates the calculator before March 1, 2027."""
POLICY_V2 = b"""Refund Policy
Customers may request a refund within 30 days.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com"""


@pytest.fixture
def extractive():
    set_provider_override(ExtractiveProvider())


def _setup(client, signup, email):
    owner = signup(email)
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    doc = upload(client, owner, ws, "policy.txt", POLICY_V1).json()["data"]["document"]["id"]
    run_worker()
    return owner, ws, doc


def _post(client, headers, ws, path, body):
    return client.post(f"{API}/workspaces/{ws}/ai/{path}", json={"requestId": uuid.uuid4().hex, **body}, headers=headers)


def _artifact(client, headers, ws, art_id):
    return client.get(f"{API}/workspaces/{ws}/ai/artifacts/{art_id}", headers=headers)


def test_summary_with_coverage_and_export(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w1@documind.dev")
    r = _post(client, owner, ws, "summarize", {"documentId": doc, "mode": "short"})
    assert r.status_code == 202, r.text
    art_id = r.json()["data"]["artifactId"]
    assert _artifact(client, owner, ws, art_id).json()["data"]["state"] == "pending"
    run_worker()
    art = _artifact(client, owner, ws, art_id).json()["data"]
    assert art["state"] == "ready", art
    out = art["output"]
    assert out["coverage"]["complete"] is True and out["label"] == "Complete summary"
    assert out["keyPoints"] and all(p["citations"] for p in out["keyPoints"])
    assert art["citations"][0]["title"] == "policy" and art["citations"][0]["excerpt"]

    md = client.get(f"{API}/workspaces/{ws}/ai/artifacts/{art_id}/export", headers=owner)
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert "## Sources" in md.text and "[S1] policy" in md.text
    assert get_db().ai_runs.find_one({"agent": "summary"})["status"] == "succeeded"


def test_partial_summary_is_never_labelled_complete(client, signup, extractive):
    owner = signup("w2@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    # 60 pages => 60 chunks (pages never merge), more than the 48-passage cap.
    from tests.helpers import pdf_with_pages

    doc = upload(client, owner, ws, "long.pdf", pdf_with_pages(*[f"Section {i} covers topic {i}" for i in range(60)]))
    run_worker()
    art_id = _post(client, owner, ws, "summarize", {"documentId": doc.json()["data"]["document"]["id"]}).json()["data"]["artifactId"]
    run_worker()
    out = _artifact(client, owner, ws, art_id).json()["data"]["output"]
    assert out["coverage"] == {"complete": False, "processedChunks": 48, "totalChunks": 60,
                               "processedRange": {"kind": "page", "start": 1, "end": 48}}
    assert out["label"].startswith("Partial summary")


def test_compare_two_revisions(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w3@documind.dev")
    first = client.get(f"{API}/workspaces/{ws}/documents/{doc}", headers=owner).json()["data"]["activeRevisionId"]
    r = client.post(f"{API}/workspaces/{ws}/documents/{doc}/revisions", files={"file": ("policy.txt", POLICY_V2)},
                    headers={**owner, "Idempotency-Key": uuid.uuid4().hex})
    second = r.json()["data"]["revision"]["id"]
    run_worker()
    same = _post(client, owner, ws, "compare", {"left": {"documentId": doc, "revisionId": first},
                                                "right": {"documentId": doc, "revisionId": first}})
    assert same.status_code == 422
    art_id = _post(client, owner, ws, "compare", {"left": {"documentId": doc, "revisionId": first},
                                                  "right": {"documentId": doc, "revisionId": second}}).json()["data"]["artifactId"]
    run_worker()
    art = _artifact(client, owner, ws, art_id).json()["data"]
    topic = art["output"]["topics"][0]
    assert topic["relation"] == "differ"
    assert topic["left"]["citations"] == ["L1"] and topic["right"]["citations"] == ["R1"]
    assert art["outdated"] is True  # the left side is no longer the active version


def test_extraction_keeps_only_values_found_in_evidence(client, signup, fake_ai):
    owner, ws, doc = _setup(client, signup, "w4@documind.dev")
    fake_ai.replies = [json.dumps({"items": [
        {"name": "Amina Yusuf", "role": "Billing Lead", "email": "amina.yusuf@example.com", "phone": "+1 555 0100", "evidence": ["S1"]},
        {"name": "Invented Person", "role": None, "email": None, "phone": None, "evidence": ["S1"]},
        {"name": "Amina Yusuf", "role": None, "email": None, "phone": None, "evidence": ["S9"]},
    ]})]
    art_id = _post(client, owner, ws, "extract", {"documentId": doc, "preset": "contacts"}).json()["data"]["artifactId"]
    run_worker()
    items = _artifact(client, owner, ws, art_id).json()["data"]["output"]["items"]
    # The phone number is not in the document -> null; the invented person and the fake label are dropped.
    assert items == [{"name": "Amina Yusuf", "role": "Billing Lead", "email": "amina.yusuf@example.com", "phone": None,
                      "evidence": ["S1"]}]
    exported = client.get(f"{API}/workspaces/{ws}/ai/artifacts/{art_id}/export", headers=owner)
    assert exported.headers["content-type"].startswith("application/json")
    assert exported.json()["items"][0]["name"] == "Amina Yusuf"


def test_extraction_presets_with_extractive_provider(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w5@documind.dev")
    ids = {p: _post(client, owner, ws, "extract", {"documentId": doc, "preset": p}).json()["data"]["artifactId"]
           for p in ("key_dates", "action_items")}
    run_worker()
    dates = _artifact(client, owner, ws, ids["key_dates"]).json()["data"]["output"]["items"]
    assert dates[0]["date"] == "March 1, 2027"
    actions = _artifact(client, owner, ws, ids["action_items"]).json()["data"]["output"]["items"]
    assert "calculator" in actions[0]["action"]


def test_malformed_output_retries_once_then_fails(client, signup, fake_ai):
    owner, ws, doc = _setup(client, signup, "w6@documind.dev")
    fake_ai.replies = ["not json", "still not json"]
    art_id = _post(client, owner, ws, "summarize", {"documentId": doc}).json()["data"]["artifactId"]
    run_worker()
    art = _artifact(client, owner, ws, art_id).json()["data"]
    assert art["state"] == "failed" and art["errorCode"] == "INVALID_MODEL_OUTPUT"
    assert len(fake_ai.chat_calls) == 2


def test_provider_outage_requeues(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w7@documind.dev")
    set_provider_override(BrokenProvider())
    art_id = _post(client, owner, ws, "summarize", {"documentId": doc}).json()["data"]["artifactId"]
    run_worker()
    assert _artifact(client, owner, ws, art_id).json()["data"]["state"] == "pending"
    assert get_db().jobs.find_one({"type": "summary"})["state"] == "queued"


def test_revoked_access_hides_artifact_and_blocks_export(client, signup, extractive):
    owner, viewer = signup("w8@documind.dev"), signup("wv8@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    viewer_id = join(client, owner, viewer, ws, "wv8@documind.dev")
    doc = upload(client, owner, ws, "plan.txt", b"Launch on March 3, 2027.", visibility="restricted").json()["data"]["document"]["id"]
    run_worker()
    perms = f"{API}/workspaces/{ws}/documents/{doc}/permissions"
    client.put(perms, json={"visibility": "restricted", "grants": [{"userId": viewer_id, "permission": "read"}]}, headers=owner)
    art_id = _post(client, viewer, ws, "summarize", {"documentId": doc}).json()["data"]["artifactId"]
    run_worker()
    assert _artifact(client, viewer, ws, art_id).json()["data"]["state"] == "ready"
    # Other members never see someone else's artifact.
    assert _artifact(client, owner, ws, art_id).status_code == 404

    client.put(perms, json={"visibility": "restricted", "grants": []}, headers=owner)
    assert _artifact(client, viewer, ws, art_id).status_code == 404
    assert client.get(f"{API}/workspaces/{ws}/ai/artifacts/{art_id}/export", headers=viewer).status_code == 404
    assert client.get(f"{API}/workspaces/{ws}/ai/artifacts", headers=viewer).json()["data"] == []


def test_access_revoked_while_queued_fails_closed(client, signup, extractive):
    owner, editor = signup("w9@documind.dev"), signup("we9@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    editor_id = join(client, owner, editor, ws, "we9@documind.dev", role="editor")
    doc = upload(client, owner, ws, "a.txt", b"Some shared text about budgets.").json()["data"]["document"]["id"]
    run_worker()
    art_id = _post(client, editor, ws, "summarize", {"documentId": doc}).json()["data"]["artifactId"]
    client.delete(f"{API}/workspaces/{ws}/members/{editor_id}", headers=owner)
    run_worker()
    art = get_db().ai_artifacts.find_one()
    assert art["state"] == "failed" and art["errorCode"] == "ACCESS_REVOKED" and art["output"] is None
    assert str(art["_id"]) == art_id


def test_workflow_guards_and_idempotency(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w10@documind.dev")
    body = {"documentId": doc, "requestId": "same-request"}
    a = client.post(f"{API}/workspaces/{ws}/ai/summarize", json=body, headers=owner).json()["data"]
    b = client.post(f"{API}/workspaces/{ws}/ai/summarize", json=body, headers=owner).json()["data"]
    assert a == b and get_db().ai_artifacts.count_documents({}) == 1
    assert get_db().daily_usage.find_one()["requests"] == 1  # the replay was not charged again

    client.patch(f"{API}/workspaces/{ws}", json={"aiEnabled": False}, headers=owner)
    r = _post(client, owner, ws, "extract", {"documentId": doc, "preset": "contacts"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "AI_DISABLED"


def test_research_mode_and_usage_page(client, signup, extractive):
    owner, ws, doc = _setup(client, signup, "w11@documind.dev")
    conv = client.post(f"{API}/workspaces/{ws}/conversations", json={}, headers=owner).json()["data"]["id"]
    r = client.post(f"{API}/workspaces/{ws}/ai/research",
                    json={"conversationId": conv, "question": "What is the refund window?", "requestId": "r1"}, headers=owner)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["citations"][0]["label"] == "S1"
    usage = client.get(f"{API}/workspaces/{ws}/ai/usage", headers=owner).json()["data"]
    assert usage["today"] == 1 and usage["runs"][0]["agent"] == "research"
