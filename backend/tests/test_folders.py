from tests.conftest import API
from tests.test_workspaces import _create_ws, _invite_and_join


def _folder(client, headers, ws, name, parent=None):
    return client.post(f"{API}/workspaces/{ws}/folders", json={"name": name, "parentId": parent}, headers=headers)


def test_create_list_and_duplicate(client, signup):
    owner = signup("f1@documind.dev")
    ws = _create_ws(client, owner)
    root = _folder(client, owner, ws, "Contracts")
    assert root.status_code == 201
    assert _folder(client, owner, ws, "  contracts ").json()["error"]["code"] == "FOLDER_EXISTS"
    # Same name under a different parent is fine.
    assert _folder(client, owner, ws, "Contracts", root.json()["data"]["id"]).status_code == 201
    assert len(client.get(f"{API}/workspaces/{ws}/folders", headers=owner).json()["data"]) == 2


def test_move_rejects_cycles(client, signup):
    owner = signup("f2@documind.dev")
    ws = _create_ws(client, owner)
    a = _folder(client, owner, ws, "A").json()["data"]["id"]
    b = _folder(client, owner, ws, "B", a).json()["data"]["id"]
    c = _folder(client, owner, ws, "C", b).json()["data"]["id"]

    r = client.patch(f"{API}/workspaces/{ws}/folders/{a}", json={"parentId": c}, headers=owner)
    assert r.status_code == 409 and r.json()["error"]["code"] == "FOLDER_CYCLE"
    r = client.patch(f"{API}/workspaces/{ws}/folders/{a}", json={"parentId": a}, headers=owner)
    assert r.status_code == 409

    # Move C to the root, then rename it.
    r = client.patch(f"{API}/workspaces/{ws}/folders/{c}", json={"parentId": None, "name": "C2"}, headers=owner)
    assert r.status_code == 200 and r.json()["data"]["parentId"] is None and r.json()["data"]["name"] == "C2"


def test_archive_only_empty_and_name_reuse(client, signup):
    owner = signup("f3@documind.dev")
    ws = _create_ws(client, owner)
    parent = _folder(client, owner, ws, "Parent").json()["data"]["id"]
    child = _folder(client, owner, ws, "Child", parent).json()["data"]["id"]

    r = client.delete(f"{API}/workspaces/{ws}/folders/{parent}", headers=owner)
    assert r.status_code == 409 and r.json()["error"]["code"] == "FOLDER_NOT_EMPTY"
    assert client.delete(f"{API}/workspaces/{ws}/folders/{child}", headers=owner).status_code == 204
    assert client.delete(f"{API}/workspaces/{ws}/folders/{parent}", headers=owner).status_code == 204
    assert _folder(client, owner, ws, "Parent").status_code == 201


def test_viewer_cannot_write(client, signup):
    owner, viewer = signup("f4@documind.dev"), signup("v4@documind.dev")
    ws = _create_ws(client, owner)
    _invite_and_join(client, owner, viewer, ws, "v4@documind.dev", "viewer")
    assert _folder(client, viewer, ws, "Nope").status_code == 403
    assert client.get(f"{API}/workspaces/{ws}/folders", headers=viewer).status_code == 200
