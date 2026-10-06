# API

Base URL `/api/v1`. Interactive docs at `/docs` when the backend runs.
`W` = `/workspaces/{workspaceId}`.

## Implemented (Phase 1 — complete)

| Method | Route | Who | Notes |
|---|---|---|---|
| GET | /health | public | liveness |
| POST | /auth/register | public | 201 |
| POST | /auth/login | public | access JWT + HttpOnly refresh cookie |
| POST | /auth/refresh | cookie + `X-Requested-With: documind` | rotates refresh token |
| POST | /auth/logout | cookie + header | 204, revokes session |
| GET / PATCH | /users/me | user | profile + workspaces |
| GET / POST | /workspaces | user | list memberships / create (caller becomes owner) |
| GET | W | member | details and caller's role |
| PATCH | W | owner | name, `aiEnabled`, `dailyAiLimit` |
| GET | W/members | owner | |
| POST | W/invitations | owner | returns one-time `token` once |
| POST | /invitations/accept | invited user | email must match; idempotent |
| PATCH / DELETE | W/members/{userId} | owner | owner cannot be changed or removed |
| GET | W/activity | member | owners see all events, others their own |
| GET / POST | W/folders | member / editor | |
| PATCH / DELETE | W/folders/{id} | editor | move rejects cycles; delete only when empty |
| GET / POST | W/collections | member / editor | counts only readable documents |
| PATCH / DELETE | W/collections/{id} | editor | `name`, `addDocumentIds`, `removeDocumentIds`; delete archives only |
| GET | W/documents | member | `folderId, collectionId, type, status, q, page, limit` |
| POST | W/documents | editor | multipart `file, title?, folderId?, visibility`; needs `Idempotency-Key`; 202 + ingest job |
| GET / PATCH / DELETE | W/documents/{id} | reader / can-edit | delete archives and hides immediately |
| GET / POST | W/documents/{id}/revisions | reader / can-edit | new version needs `Idempotency-Key`; 202 |
| GET | W/documents/{id}/revisions/{rid}/file | reader | streams the original; PDFs inline with range support |
| GET / PUT | W/documents/{id}/permissions | owner or uploading editor | visibility + grants (members only; edit grants for editors only) |
| GET | W/dashboard | member | counts and lists over readable documents only |
| GET | W/jobs/{id} | reader of the job's document | state and safe error code |

## Status codes

201 create · 202 queued · 204 no content · 401 bad token · 403 role denied ·
404 missing or outside scope · 409 conflict · 413 too large · 415 bad type · 422 validation · 429 quota · 503 provider down.

Phase 2 and 3 endpoints (documents, search, conversations, AI) follow the spec and are listed in
[ROADMAP.md](../ROADMAP.md).
