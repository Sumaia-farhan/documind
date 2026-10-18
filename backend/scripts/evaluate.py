"""Measure retrieval recall@8 (and citation correctness when AI is on) on the seeded demo workspace.

Usage: python -m scripts.evaluate --email demo@example.com
Uses whichever provider is configured (OpenRouter, or AI_PROVIDER=fake offline).
"""

import argparse

from app.ai.evaluation.metrics import recall_at_8
from app.core.dependencies import WorkspaceContext
from app.database.connection import get_db

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", default="demo@example.com")
    args = parser.parse_args()
    db = get_db()
    user = db.users.find_one({"email": args.email.lower()})
    ws = db.workspaces.find_one({"members.userId": user["_id"]}) if user else None
    if not ws:
        raise SystemExit("Run python -m scripts.seed_demo first.")
    ctx = WorkspaceContext(workspace=ws, user=user, role="owner")
    for mode in ("keyword", "semantic", "hybrid"):
        print(recall_at_8(db, ctx, mode))
