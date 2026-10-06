from tests.conftest import API
from tests.helpers import create_workspace, join, upload


def test_collections_crud_and_permission_filtering(client, signup):
    owner, viewer = signup("c1@documind.dev"), signup("cv1@documind.dev")
    ws = create_workspace(client, owner)
    join(client, owner, viewer, ws, "cv1@documind.dev", "viewer")
    public = upload(client, owner, ws, "public.txt", b"p").json()["data"]["document"]["id"]
    private = upload(client, owner, ws, "private.txt", b"s", visibility="restricted").json()["data"]["document"]["id"]

    base = f"{API}/workspaces/{ws}/collections"
    coll = client.post(base, json={"name": "Legal"}, headers=owner).json()["data"]["id"]
    assert client.post(base, json={"name": " legal "}, headers=owner).status_code == 409
    assert client.post(base, json={"name": "Nope"}, headers=viewer).status_code == 403

    r = client.patch(f"{base}/{coll}", json={"addDocumentIds": [public, private, public]}, headers=owner)
    assert r.status_code == 200 and r.json()["data"]["documentCount"] == 2

    # The viewer only sees what they may read.
    seen = client.get(base, headers=viewer).json()["data"][0]
    assert seen["documentIds"] == [public] and seen["documentCount"] == 1
    listed = client.get(f"{API}/workspaces/{ws}/documents?collectionId={coll}", headers=viewer).json()["data"]
    assert [d["id"] for d in listed] == [public]

    r = client.patch(f"{base}/{coll}", json={"removeDocumentIds": [public]}, headers=owner)
    assert r.json()["data"]["documentIds"] == [private]
    assert client.patch(f"{base}/{coll}", json={"addDocumentIds": ["0" * 24]}, headers=owner).status_code == 404

    assert client.delete(f"{base}/{coll}", headers=owner).status_code == 204
    assert client.get(base, headers=owner).json()["data"] == []
    assert client.post(base, json={"name": "Legal"}, headers=owner).status_code == 201
