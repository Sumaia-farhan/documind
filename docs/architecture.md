# Architecture

```
Browser → Next.js → FastAPI REST (/api/v1) → services → repositories → MongoDB
                                         └→ private file storage
Worker process (Phase 2) shares backend modules and claims MongoDB jobs by lease.
AI orchestrator (Phase 2–3) → retrieval (authorised chunks only) → OpenRouter → validated citations.
```

## Backend conventions

- Each module has `router.py` (HTTP + role checks), `service.py` (business rules),
  `repository.py` (database access) and `schemas.py` (Pydantic input models).
- `core/dependencies.py` resolves the current user (JWT + live session + token version) and the
  workspace context. `OWNER`, `EDITOR`, `MEMBER` are reusable role guards.
- All responses use `{"data": …, "requestId": …}`; errors use `{"error": {"code", "message"}, "requestId"}`.
- No multi-document transactions: correctness comes from unique indexes, conditional updates
  (compare-and-set) and idempotency keys.

## Frontend conventions

- `src/app` holds thin route files; `src/features/<name>` holds schemas, services and UI per feature.
- `lib/api-client.ts` keeps the access token in memory and refreshes it once on a 401.
- Auth state lives in `providers/auth-provider.tsx`; server data uses TanStack Query.
