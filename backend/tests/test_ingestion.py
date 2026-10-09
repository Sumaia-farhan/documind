from app.database.connection import get_db
from app.workers import jobs
from tests.conftest import API
from tests.helpers import create_workspace, enable_ai, pdf_with_pages, real_docx, run_worker, upload


def _doc(client, headers, ws, doc_id):
    return client.get(f"{API}/workspaces/{ws}/documents/{doc_id}", headers=headers).json()["data"]


def test_ingest_all_types_keyword_only(client, signup):
    owner = signup("i1@documind.dev")
    ws = create_workspace(client, owner)
    ids = [
        upload(client, owner, ws, "a.txt", b"Refund policy\nRefunds take 14 days").json()["data"]["document"]["id"],
        upload(client, owner, ws, "b.pdf", pdf_with_pages("Shipping is free", "Returns via mail")).json()["data"]["document"]["id"],
        upload(client, owner, ws, "c.docx", real_docx("Warranty lasts two years")).json()["data"]["document"]["id"],
    ]
    assert run_worker() == 3
    for doc_id in ids:
        d = _doc(client, owner, ws, doc_id)
        assert d["status"] == "ready" and d["activeRevisionId"] and d["pendingRevisionId"] is None
        assert d["activeRevision"]["chunkCount"] >= 1

    pdf = _doc(client, owner, ws, ids[1])
    chunks = client.get(f"{API}/workspaces/{ws}/documents/{ids[1]}/revisions/{pdf['activeRevisionId']}/chunks",
                        headers=owner).json()
    assert [c["locator"] for c in chunks["data"]] == [{"kind": "page", "start": 1, "end": 1}, {"kind": "page", "start": 2, "end": 2}]
    assert "embedding" not in chunks["data"][0]
    # AI is off, so nothing was embedded.
    assert get_db().document_chunks.count_documents({"embedding": {"$ne": None}}) == 0


def test_ingest_with_ai_stores_validated_vectors(client, signup, fake_ai):
    owner = signup("i2@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    upload(client, owner, ws, "a.txt", b"Refunds take 14 days")
    run_worker()
    chunk = get_db().document_chunks.find_one()
    assert len(chunk["embedding"]) == 1536 and chunk["embeddingModel"]
    assert fake_ai.embed_calls == 1


def test_unparseable_file_fails_with_clear_code_and_retry(client, signup):
    owner = signup("i3@documind.dev")
    ws = create_workspace(client, owner)
    data = upload(client, owner, ws, "scan.pdf", pdf_with_pages("")).json()["data"]
    run_worker()
    d = _doc(client, owner, ws, data["document"]["id"])
    assert d["status"] == "failed" and d["pendingRevision"]["status"] == "failed"
    assert get_db().document_revisions.find_one()["errorCode"] == "NO_TEXT"
    job = client.get(f"{API}/workspaces/{ws}/jobs/{data['jobId']}", headers=owner).json()["data"]
    assert job["state"] == "failed" and job["errorCode"] == "NO_TEXT"

    retry = client.post(f"{API}/workspaces/{ws}/documents/{d['id']}/revisions/{data['revision']['id']}/retry", headers=owner)
    assert retry.status_code == 202
    again = client.post(f"{API}/workspaces/{ws}/documents/{d['id']}/revisions/{data['revision']['id']}/retry", headers=owner)
    assert again.status_code == 409


def test_provider_outage_retries_then_succeeds(client, signup):
    from app.ai.providers.base import set_provider_override
    from tests.fakes import BrokenProvider, FakeProvider

    owner = signup("i4@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    set_provider_override(BrokenProvider())
    doc_id = upload(client, owner, ws, "a.txt", b"hello").json()["data"]["document"]["id"]
    run_worker()
    db = get_db()
    job = db.jobs.find_one()
    assert job["state"] == "queued" and job["errorCode"] == "PROVIDER_UNAVAILABLE" and job["runAfter"]
    assert db.document_chunks.count_documents({}) == 0  # the failed attempt left nothing behind

    set_provider_override(FakeProvider())
    db.jobs.update_one({"_id": job["_id"]}, {"$set": {"runAfter": job["createdAt"]}})  # skip the backoff wait
    run_worker()
    assert _doc(client, owner, ws, doc_id)["status"] == "ready"


def test_stale_worker_cannot_publish(client, signup):
    owner = signup("i5@documind.dev")
    ws = create_workspace(client, owner)
    upload(client, owner, ws, "a.txt", b"hello world")
    db = get_db()
    job = jobs.claim(db)
    # Another worker steals the lease (e.g. after ours expired).
    db.jobs.update_one({"_id": job["_id"]}, {"$set": {"leaseToken": "someone-else"}})
    from app.workers.ingestion import process

    process(db, job)
    rev = db.document_revisions.find_one()
    assert rev["generationId"] is None and rev["status"] != "ready"
    assert db.document_chunks.count_documents({}) == 0


def test_new_revision_replaces_active_only_when_ready(client, signup):
    owner = signup("i6@documind.dev")
    ws = create_workspace(client, owner)
    doc_id = upload(client, owner, ws, "a.txt", b"version one").json()["data"]["document"]["id"]
    run_worker()
    first_active = _doc(client, owner, ws, doc_id)["activeRevisionId"]

    r = client.post(f"{API}/workspaces/{ws}/documents/{doc_id}/revisions", files={"file": ("a.txt", b"version two")},
                    headers={**owner, "Idempotency-Key": "rev-two-0001"})
    assert r.status_code == 202
    pending = _doc(client, owner, ws, doc_id)
    assert pending["activeRevisionId"] == first_active and pending["pendingRevisionId"]
    run_worker()
    done = _doc(client, owner, ws, doc_id)
    assert done["activeRevisionId"] == r.json()["data"]["revision"]["id"] and done["pendingRevisionId"] is None
