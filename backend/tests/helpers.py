import io
import uuid
import zipfile

from tests.conftest import API

PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def docx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()


def create_workspace(client, headers, name="Team") -> str:
    r = client.post(f"{API}/workspaces", json={"name": name}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def join(client, owner, member, ws, email, role="viewer"):
    r = client.post(f"{API}/workspaces/{ws}/invitations", json={"email": email, "role": role}, headers=owner)
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/invitations/accept", json={"token": r.json()["data"]["token"]}, headers=member)
    assert r.status_code == 200, r.text
    me = client.get(f"{API}/users/me", headers=member).json()["data"]
    return me["id"]


def upload(client, headers, ws, name="notes.txt", content=b"hello world", key=None, **form):
    files = {"file": (name, content, "application/octet-stream")}
    h = {**headers, "Idempotency-Key": key or uuid.uuid4().hex}
    return client.post(f"{API}/workspaces/{ws}/documents", files=files, data=form, headers=h)
