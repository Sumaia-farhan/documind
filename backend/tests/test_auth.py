from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import API, PASSWORD

CSRF = {"X-Requested-With": "documind"}


def _login(client, email):
    return client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})


def test_health(client):
    r = client.get(f"{API}/health")
    assert r.status_code == 200
    assert r.json()["data"] == {"status": "ok"} and r.json()["requestId"]


def test_register_login_and_me(client, signup):
    headers = signup("ana@documind.dev", "Ana")
    r = client.get(f"{API}/users/me", headers=headers)
    assert r.status_code == 200
    body = r.json()["data"]
    assert body["email"] == "ana@documind.dev" and body["workspaces"] == []
    assert "passwordHash" not in body


def test_duplicate_email_conflicts(client, signup):
    signup("dup@documind.dev")
    r = client.post(f"{API}/auth/register", json={"email": "DUP@documind.dev", "password": PASSWORD, "fullName": "x"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_login_errors_are_generic(client, signup):
    signup("gen@documind.dev")
    wrong_pw = client.post(f"{API}/auth/login", json={"email": "gen@documind.dev", "password": "nope-nope"})
    no_user = client.post(f"{API}/auth/login", json={"email": "ghost@documind.dev", "password": "nope-nope"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json()["error"]["message"] == no_user.json()["error"]["message"]


def test_validation_error_shape(client):
    r = client.post(f"{API}/auth/register", json={"email": "bad", "password": "short", "fullName": ""})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_INPUT"


def test_protected_route_requires_token(client):
    assert client.get(f"{API}/users/me").status_code == 401
    assert client.get(f"{API}/users/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_refresh_rotates_and_old_token_dies(client, signup):
    signup("rot@documind.dev")
    old = _login(client, "rot@documind.dev").cookies.get("documind_refresh")
    assert old

    fresh = TestClient(app)  # explicit Cookie headers, no shared cookie jar
    r = fresh.post(f"{API}/auth/refresh", headers={**CSRF, "Cookie": f"documind_refresh={old}"})
    assert r.status_code == 200
    new = r.cookies.get("documind_refresh")
    assert new and new != old

    replay = TestClient(app).post(f"{API}/auth/refresh", headers={**CSRF, "Cookie": f"documind_refresh={old}"})
    assert replay.status_code == 401


def test_refresh_requires_csrf_header(client, signup):
    signup("csrf@documind.dev")
    token = _login(client, "csrf@documind.dev").cookies.get("documind_refresh")
    r = TestClient(app).post(f"{API}/auth/refresh", headers={"Cookie": f"documind_refresh={token}"})
    assert r.status_code == 403


def test_logout_revokes_session(client, signup):
    signup("out@documind.dev")
    r = _login(client, "out@documind.dev")
    access, refresh = r.json()["data"]["accessToken"], r.cookies.get("documind_refresh")

    out = TestClient(app).post(f"{API}/auth/logout", headers={**CSRF, "Cookie": f"documind_refresh={refresh}"})
    assert out.status_code == 204
    # Both the refresh token and access tokens bound to that session stop working.
    again = TestClient(app).post(f"{API}/auth/refresh", headers={**CSRF, "Cookie": f"documind_refresh={refresh}"})
    assert again.status_code == 401
    assert client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {access}"}).status_code == 401
