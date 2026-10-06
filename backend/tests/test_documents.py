from app.core.config import get_settings
from tests.conftest import API
from tests.helpers import PDF_BYTES, create_workspace, docx_bytes, join, upload


def test_upload_all_types_queue_ingest_and_list(client, signup):
    owner = signup("d1@documind.dev")
    ws = create_workspace(client, owner)
    for name, content in [("a.txt", b"line one\nline two"), ("b.pdf", PDF_BYTES), ("c.docx", docx_bytes())]:
        r = upload(client, owner, ws, name, content)
        assert r.status_code == 202, r.text
        data = r.json()["data"]
        assert data["document"]["status"] == "uploaded" and data["jobId"]
        assert data["revision"]["revisionNo"] == 1 and len(data["revision"]["sha256"]) == 64
        job = client.get(f"{API}/workspaces/{ws}/jobs/{data['jobId']}", headers=owner).json()["data"]
        assert job["state"] == "queued" and job["type"] == "ingest"

    r = client.get(f"{API}/workspaces/{ws}/documents", headers=owner)
    assert r.json()["meta"]["total"] == 3
    r = client.get(f"{API}/workspaces/{ws}/documents?type=pdf", headers=owner)
    assert [d["title"] for d in r.json()["data"]] == ["b"]
    r = client.get(f"{API}/workspaces/{ws}/documents?q=A", headers=owner)
    assert [d["title"] for d in r.json()["data"]] == ["a"]


def test_rejects_bad_files(client, signup):
    owner = signup("d2@documind.dev")
    ws = create_workspace(client, owner)
    assert upload(client, owner, ws, "x.exe", b"MZ").status_code == 415
    fake_pdf = upload(client, owner, ws, "fake.pdf", b"not a pdf")
    assert fake_pdf.status_code == 415 and fake_pdf.json()["error"]["code"] == "FILE_CONTENT_MISMATCH"
    assert upload(client, owner, ws, "bin.txt", b"a\x00b").status_code == 415
    assert upload(client, owner, ws, "empty.txt", b"").status_code == 422
    assert upload(client, owner, ws, "x.docx", b"PK\x03\x04garbage").status_code == 415

    settings = get_settings()
    original = settings.max_upload_bytes
    settings.max_upload_bytes = 10
    try:
        assert upload(client, owner, ws, "big.txt", b"x" * 11).status_code == 413
    finally:
        settings.max_upload_bytes = original


def test_requires_idempotency_key_and_replays(client, signup):
    owner = signup("d3@documind.dev")
    ws = create_workspace(client, owner)
    r = client.post(f"{API}/workspaces/{ws}/documents", files={"file": ("a.txt", b"hi")}, headers=owner)
    assert r.status_code == 422

    first = upload(client, owner, ws, "a.txt", b"same", key="retry-key-123")
    again = upload(client, owner, ws, "a.txt", b"same", key="retry-key-123")
    assert first.json()["data"]["document"]["id"] == again.json()["data"]["document"]["id"]
    assert client.get(f"{API}/workspaces/{ws}/documents", headers=owner).json()["meta"]["total"] == 1
    other = upload(client, owner, ws, "a.txt", b"different", key="retry-key-123")
    assert other.status_code == 409


def test_download_streams_original_bytes(client, signup):
    owner = signup("d4@documind.dev")
    ws = create_workspace(client, owner)
    data = upload(client, owner, ws, "../../evil name.pdf", PDF_BYTES).json()["data"]
    doc, rev = data["document"]["id"], data["revision"]["id"]
    assert data["revision"]["originalName"] == "evil name.pdf"
    r = client.get(f"{API}/workspaces/{ws}/documents/{doc}/revisions/{rev}/file", headers=owner)
    assert r.status_code == 200 and r.content == PDF_BYTES
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_viewer_reads_but_cannot_write(client, signup):
    owner, viewer = signup("d5@documind.dev"), signup("v5@documind.dev")
    ws = create_workspace(client, owner)
    join(client, owner, viewer, ws, "v5@documind.dev")
    doc = upload(client, owner, ws).json()["data"]["document"]["id"]
    assert upload(client, viewer, ws).status_code == 403
    got = client.get(f"{API}/workspaces/{ws}/documents/{doc}", headers=viewer).json()["data"]
    assert got["canEdit"] is False
    assert client.patch(f"{API}/workspaces/{ws}/documents/{doc}", json={"title": "x"}, headers=viewer).status_code == 403
    assert client.delete(f"{API}/workspaces/{ws}/documents/{doc}", headers=viewer).status_code == 403


def test_restricted_documents_and_grants(client, signup):
    owner, editor, viewer = signup("d6@documind.dev"), signup("e6@documind.dev"), signup("v6@documind.dev")
    ws = create_workspace(client, owner)
    join(client, owner, editor, ws, "e6@documind.dev", "editor")
    viewer_id = join(client, owner, viewer, ws, "v6@documind.dev", "viewer")

    data = upload(client, editor, ws, "secret.txt", b"classified", visibility="restricted").json()["data"]
    doc = data["document"]["id"]
    url = f"{API}/workspaces/{ws}/documents/{doc}"

    # Invisible to the viewer everywhere: detail, list, dashboard counts and download.
    assert client.get(url, headers=viewer).status_code == 404
    assert client.get(f"{API}/workspaces/{ws}/documents", headers=viewer).json()["meta"]["total"] == 0
    assert client.get(f"{API}/workspaces/{ws}/dashboard", headers=viewer).json()["data"]["documentCount"] == 0
    assert client.get(f"{url}/revisions/{data['revision']['id']}/file", headers=viewer).status_code == 404
    # The owner always sees it.
    assert client.get(url, headers=owner).status_code == 200

    # Viewers cannot get edit grants; read grants work.
    bad = client.put(f"{url}/permissions", json={"visibility": "restricted", "grants": [{"userId": viewer_id, "permission": "edit"}]}, headers=editor)
    assert bad.status_code == 422
    ok = client.put(f"{url}/permissions", json={"visibility": "restricted", "grants": [{"userId": viewer_id, "permission": "read"}]}, headers=editor)
    assert ok.status_code == 200 and ok.json()["data"]["grants"][0]["email"] == "v6@documind.dev"
    assert client.get(url, headers=viewer).status_code == 200
    assert client.get(f"{url}/permissions", headers=viewer).status_code == 403

    # Removing the member drops their grant.
    assert client.delete(f"{API}/workspaces/{ws}/members/{viewer_id}", headers=owner).status_code == 204
    assert client.get(f"{url}/permissions", headers=owner).json()["data"]["grants"] == []


def test_update_archive_and_revisions(client, signup):
    owner = signup("d7@documind.dev")
    ws = create_workspace(client, owner)
    folder = client.post(f"{API}/workspaces/{ws}/folders", json={"name": "Docs"}, headers=owner).json()["data"]["id"]
    doc = upload(client, owner, ws, "v1.txt", b"one").json()["data"]["document"]["id"]
    url = f"{API}/workspaces/{ws}/documents/{doc}"

    r = client.patch(url, json={"title": "Policy", "tags": ["HR", "hr", " legal "], "folderId": folder}, headers=owner)
    assert r.status_code == 200
    assert (r.json()["data"]["title"], r.json()["data"]["tags"]) == ("Policy", ["HR", "legal"])
    # A folder holding a document cannot be archived.
    assert client.delete(f"{API}/workspaces/{ws}/folders/{folder}", headers=owner).status_code == 409

    files = {"file": ("v2.txt", b"two")}
    r = client.post(f"{url}/revisions", files=files, headers={**owner, "Idempotency-Key": "rev-key-0001"})
    assert r.status_code == 202 and r.json()["data"]["revision"]["revisionNo"] == 2
    revs = client.get(f"{url}/revisions", headers=owner).json()["data"]
    assert [x["revisionNo"] for x in revs] == [2, 1]

    assert client.delete(url, headers=owner).status_code == 204
    assert client.get(url, headers=owner).status_code == 404
    assert client.get(f"{API}/workspaces/{ws}/dashboard", headers=owner).json()["data"]["documentCount"] == 0


def test_cross_workspace_isolation(client, signup):
    a, b = signup("ia@documind.dev"), signup("ib@documind.dev")
    ws_a, ws_b = create_workspace(client, a), create_workspace(client, b)
    doc = upload(client, a, ws_a).json()["data"]["document"]["id"]
    # B cannot reach A's document even through their own workspace path.
    assert client.get(f"{API}/workspaces/{ws_b}/documents/{doc}", headers=b).status_code == 404
