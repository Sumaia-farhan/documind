from tests.conftest import API


def _create_ws(client, headers, name="Team"):
    r = client.post(f"{API}/workspaces", json={"name": name}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _invite_and_join(client, owner, member, ws, email, role="viewer"):
    r = client.post(f"{API}/workspaces/{ws}/invitations", json={"email": email, "role": role}, headers=owner)
    assert r.status_code == 201, r.text
    token = r.json()["data"]["token"]
    r = client.post(f"{API}/invitations/accept", json={"token": token}, headers=member)
    assert r.status_code == 200, r.text
    return token, r.json()["data"]


def test_create_and_list(client, signup):
    owner = signup("own@documind.dev")
    ws = _create_ws(client, owner)
    items = client.get(f"{API}/workspaces", headers=owner).json()["data"]
    assert [(w["id"], w["role"], w["aiEnabled"]) for w in items] == [(ws, "owner", False)]


def test_outsider_gets_404_and_bad_id_404(client, signup):
    owner, outsider = signup("o1@documind.dev"), signup("x1@documind.dev")
    ws = _create_ws(client, owner)
    assert client.get(f"{API}/workspaces/{ws}", headers=outsider).status_code == 404
    assert client.get(f"{API}/workspaces/not-an-id", headers=owner).status_code == 404


def test_invite_accept_roles_and_removal(client, signup):
    owner, member = signup("o2@documind.dev"), signup("m2@documind.dev")
    ws = _create_ws(client, owner)
    token, joined = _invite_and_join(client, owner, member, ws, "m2@documind.dev")
    assert joined["role"] == "viewer"

    # Accepting twice is idempotent.
    assert client.post(f"{API}/invitations/accept", json={"token": token}, headers=member).status_code == 200

    # Viewers cannot manage the workspace.
    assert client.patch(f"{API}/workspaces/{ws}", json={"name": "Hack"}, headers=member).status_code == 403
    assert client.get(f"{API}/workspaces/{ws}/members", headers=member).status_code == 403

    members = client.get(f"{API}/workspaces/{ws}/members", headers=owner).json()["data"]
    member_id = next(m["userId"] for m in members if m["email"] == "m2@documind.dev")
    owner_id = next(m["userId"] for m in members if m["role"] == "owner")

    assert client.patch(f"{API}/workspaces/{ws}/members/{member_id}", json={"role": "editor"}, headers=owner).status_code == 204
    assert client.get(f"{API}/workspaces/{ws}", headers=member).json()["data"]["role"] == "editor"

    # The owner can never be demoted or removed.
    assert client.patch(f"{API}/workspaces/{ws}/members/{owner_id}", json={"role": "viewer"}, headers=owner).status_code == 404
    assert client.delete(f"{API}/workspaces/{ws}/members/{owner_id}", headers=owner).status_code == 404

    assert client.delete(f"{API}/workspaces/{ws}/members/{member_id}", headers=owner).status_code == 204
    assert client.get(f"{API}/workspaces/{ws}", headers=member).status_code == 404


def test_invitation_bound_to_email(client, signup):
    owner, other = signup("o3@documind.dev"), signup("other@documind.dev")
    ws = _create_ws(client, owner)
    r = client.post(f"{API}/workspaces/{ws}/invitations", json={"email": "intended@documind.dev", "role": "editor"}, headers=owner)
    token = r.json()["data"]["token"]
    assert client.post(f"{API}/invitations/accept", json={"token": token}, headers=other).status_code == 404


def test_owner_updates_settings_and_activity(client, signup):
    owner = signup("o4@documind.dev")
    ws = _create_ws(client, owner)
    r = client.patch(f"{API}/workspaces/{ws}", json={"name": "Renamed", "aiEnabled": True}, headers=owner)
    assert r.status_code == 200
    assert (r.json()["data"]["name"], r.json()["data"]["aiEnabled"]) == ("Renamed", True)
    actions = [a["action"] for a in client.get(f"{API}/workspaces/{ws}/activity", headers=owner).json()["data"]]
    assert actions[:2] == ["workspace.updated", "workspace.created"]
