"""Seed a demo account, workspace and the synthetic corpus, then index it.

Usage: python -m scripts.seed_demo [--email demo@example.com]
Prints the generated password once. Goes through the real API (in-process), so every validation still applies.
Turn on AI in the workspace settings afterwards if OPENROUTER_API_KEY (or AI_PROVIDER=fake) is configured.
"""

import argparse
import secrets
import uuid

from fastapi.testclient import TestClient

from app.ai.evaluation.corpus import DOCUMENTS
from app.ai.evaluation.synthetic_files import text_to_pdf
from app.database.connection import get_db
from app.database.indexes import create_indexes
from app.main import create_app
from app.workers.runner import run_once

API = "/api/v1"


def seed(email: str, password: str) -> dict:
    db = get_db()
    create_indexes(db)
    client = TestClient(create_app())
    r = client.post(f"{API}/auth/register", json={"email": email, "password": password, "fullName": "Demo User"})
    if r.status_code != 201:
        raise SystemExit(f"Could not create {email}: {r.json()['error']['message']} (already seeded?)")
    token = client.post(f"{API}/auth/login", json={"email": email, "password": password}).json()["data"]["accessToken"]
    h = {"Authorization": f"Bearer {token}"}
    ws = client.post(f"{API}/workspaces", json={"name": "Demo workspace"}, headers=h).json()["data"]["id"]
    for i, (name, text) in enumerate(DOCUMENTS.items()):
        # Mix file types: PDFs (one page per line, so citations show page numbers) and plain text.
        data, name = (text_to_pdf(text), name.replace(".txt", ".pdf")) if i % 2 == 0 else (text.encode(), name)
        r = client.post(f"{API}/workspaces/{ws}/documents", files={"file": (name, data, "application/octet-stream")},
                        headers={**h, "Idempotency-Key": uuid.uuid4().hex})
        r.raise_for_status()
    indexed = run_once(db)
    return {"workspaceId": ws, "documents": len(DOCUMENTS), "jobs": indexed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", default="demo@example.com")
    args = parser.parse_args()
    password = secrets.token_urlsafe(12)
    result = seed(args.email, password)
    print(f"Seeded {result['documents']} documents ({result['jobs']} jobs processed) into workspace {result['workspaceId']}.")
    print(f"Sign in as {args.email} with password: {password}")
