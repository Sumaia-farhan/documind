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


def pdf_with_pages(*pages: str) -> bytes:
    """A small valid PDF with one line of Helvetica text per page (offsets computed, so pypdf reads it)."""
    objects: list[bytes] = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_id = 3 + 2 * len(pages)
    for i, text in enumerate(pages):
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode()
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
                       f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode())
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def real_docx(*paragraphs: str, heading: str | None = None, table: list[list[str]] | None = None) -> bytes:
    import docx

    d = docx.Document()
    if heading:
        d.add_heading(heading, level=1)
    for p in paragraphs:
        d.add_paragraph(p)
    if table:
        t = d.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, cell in enumerate(row):
                t.cell(r, c).text = cell
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def run_worker():
    from app.database.connection import get_db
    from app.workers.runner import run_once

    return run_once(get_db())


def enable_ai(client, headers, ws):
    r = client.patch(f"{API}/workspaces/{ws}", json={"aiEnabled": True}, headers=headers)
    assert r.status_code == 200, r.text
