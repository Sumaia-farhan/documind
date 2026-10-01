# Database

MongoDB database `documind`. Every index is declared in
[`backend/app/database/indexes.py`](../backend/app/database/indexes.py) and created by
`python -m scripts.init_db` (safe to re-run).

| Collection | Purpose | Phase |
|---|---|---|
| users | accounts (`email` unique, Argon2id `passwordHash`, `tokenVersion`) | 1 |
| sessions | hashed rotating refresh tokens, TTL on `expiresAt` | 1 |
| workspaces | name, owner, embedded `members[{userId, role}]`, AI consent, daily limit | 1 |
| invitations | hashed one-time tokens, TTL on `expiresAt` | 1 |
| folders | tree via `parentId`; unique `(workspaceId, parentId, nameKey)` | 1 |
| audit_logs | append-only activity | 1 |
| collections, documents, document_revisions | library and versions | 1 |
| document_chunks, jobs | ingestion, text index, vectors | 2 |
| conversations, messages | assistant history | 2 |
| ai_artifacts, ai_runs, daily_usage, idempotency_keys | workflows, metrics, quotas | 3 |

Archived folders/collections get a suffixed `nameKey`, so names can be reused while the unique
index stays a plain compound index.
