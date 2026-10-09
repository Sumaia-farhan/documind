from tests.conftest import API
from tests.helpers import create_workspace, enable_ai, join, run_worker, upload


def _search(client, headers, ws, q, **params):
    r = client.get(f"{API}/workspaces/{ws}/search", params={"q": q, **params}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _seed(client, owner, ws):
    upload(client, owner, ws, "refunds.txt", b"Refund policy\nCustomers may request a refund within 14 days of purchase.")
    upload(client, owner, ws, "shipping.txt", b"Shipping\nOrders ship within two business days.")
    secret = upload(client, owner, ws, "salaries.txt", b"Salary bands refund bonus confidential", visibility="restricted")
    run_worker()
    return secret.json()["data"]["document"]["id"]


def test_keyword_search_with_locators(client, signup):
    owner = signup("s1@documind.dev")
    ws = create_workspace(client, owner)
    _seed(client, owner, ws)
    data = _search(client, owner, ws, "refund", mode="keyword")
    assert data["mode"] == "keyword"
    titles = [r["title"] for r in data["results"]]
    assert "refunds" in titles and "shipping" not in titles
    top = next(r for r in data["results"] if r["title"] == "refunds")
    assert top["locator"] == {"kind": "line", "start": 1, "end": 2}


def test_hybrid_falls_back_to_keyword_when_ai_off(client, signup):
    owner = signup("s2@documind.dev")
    ws = create_workspace(client, owner)
    _seed(client, owner, ws)
    data = _search(client, owner, ws, "refund", mode="hybrid")
    assert data["mode"] == "keyword" and "keyword" in data["notice"]


def test_hybrid_and_semantic_with_ai(client, signup, fake_ai):
    owner = signup("s3@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    _seed(client, owner, ws)
    hybrid = _search(client, owner, ws, "refund within 14 days", mode="hybrid")
    assert hybrid["mode"] == "hybrid" and hybrid["results"][0]["title"] == "refunds"
    semantic = _search(client, owner, ws, "orders ship business days", mode="semantic")
    assert semantic["mode"] == "semantic" and semantic["results"][0]["title"] == "shipping"


def test_search_never_returns_unreadable_documents(client, signup, fake_ai):
    owner, viewer = signup("s4@documind.dev"), signup("sv4@documind.dev")
    ws = create_workspace(client, owner)
    enable_ai(client, owner, ws)
    join(client, owner, viewer, ws, "sv4@documind.dev")
    _seed(client, owner, ws)
    for mode in ("keyword", "semantic", "hybrid"):
        titles = [r["title"] for r in _search(client, viewer, ws, "salary refund bonus", mode=mode)["results"]]
        assert "salaries" not in titles
    assert "salaries" in [r["title"] for r in _search(client, owner, ws, "salary", mode="keyword")["results"]]


def test_search_scopes_and_archive(client, signup):
    owner = signup("s5@documind.dev")
    ws = create_workspace(client, owner)
    _seed(client, owner, ws)
    docs = client.get(f"{API}/workspaces/{ws}/documents", headers=owner).json()["data"]
    shipping = next(d["id"] for d in docs if d["title"] == "shipping")
    assert _search(client, owner, ws, "refund", mode="keyword", documentId=shipping)["results"] == []
    refunds = next(d["id"] for d in docs if d["title"] == "refunds")
    client.delete(f"{API}/workspaces/{ws}/documents/{refunds}", headers=owner)
    titles = [r["title"] for r in _search(client, owner, ws, "refund", mode="keyword")["results"]]
    assert "refunds" not in titles
