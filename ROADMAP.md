# DocuMind roadmap

The 10-day plan from the system specification, divided into **three phases**.
Each phase ends with a working demo and passing CI. Check items off as they land.

---

## Phase 1 — Foundation: platform, identity and library (Days 1–3) ✅

**Goal:** a secure multi-tenant app where people sign in, share workspaces and organise documents.

- [x] Monorepo layout (`frontend/`, `backend/`, `docs/`), `.env.example` files, `.gitignore`
- [x] FastAPI app: config, structured logging, request IDs, error envelope, CORS, Swagger at `/docs`
- [x] MongoDB connection and `init_db` script with every index from the spec
- [x] GitHub Actions CI for backend (ruff + pytest on MongoDB) and frontend (typecheck, Vitest, build)
- [x] Auth: register, login, Argon2id, 15-min JWT, rotating HttpOnly refresh cookie, logout revocation, CSRF header
- [x] Workspaces: create, rename, AI opt-in, members, invitations (hashed one-time tokens), role changes, removal
- [x] Role dependencies (owner / editor / viewer) with 404 for outsiders; audit log + activity feed
- [x] Folders: tree, create, rename, move with cycle rejection, archive only when empty
- [x] Frontend: login, register, dashboard shell, workspaces page, in-memory access token with silent refresh
- [x] Collections: named cross-folder groups, add/remove documents, permission-filtered lists and counts
- [x] Documents metadata: title, tags, folder, visibility, grants, archive; list filters and pagination
- [x] Private multipart upload (extension + content sniffing, 20 MB cap, DOCX zip-bomb guard, sanitised names, SHA-256, Idempotency-Key), authorised download with range support
- [x] Revisions: upload a new version, version history; ingest job queued for each revision
- [x] Document permissions endpoints (`GET/PUT /documents/{id}/permissions`); removed members lose their grants
- [x] Dashboard API (permission-scoped counts, recent uploads, activity) and job status endpoint
- [x] Frontend: workspace switcher, dashboard, library list/grid with filters, upload with progress, document detail with versions and download, folders tree, collections, members & invite links, invite acceptance

**Demo:** register → create workspace → invite a teammate → build a folder tree → upload and download a file.

> The share-controls UI and returning to the invite link after signing in were finished in Phase 2.

---

## Phase 2 — Intelligence core: ingestion, retrieval and grounded chat (Days 4–7) ✅

**Goal:** uploaded files become searchable evidence, and the assistant answers only from it, with citations.

- [x] Worker process (`python -m app.workers.runner`): MongoDB job queue with `find_one_and_update` leases, retries with backoff, stale-lease fencing
- [x] Revision lifecycle: uploaded → parsing → indexing → ready / failed; generation CAS publish, pending → active promotion only when ready
- [x] Parsers: PDF by page (pypdf), DOCX by paragraph/table block, TXT by line; reject scanned/encrypted/empty files with clear codes
- [x] Chunking: 500-token target, 80 overlap, 800 max, never across a PDF page, with locators and text hashes
- [x] OpenRouter embeddings (batched, order/count/dimension validated, `data_collection: deny`), only when workspace AI consent is on
- [x] Keyword search (`$text` scoped to workspace + authorised published revisions)
- [x] Semantic search: exact cosine over authorised vectors only, top-20 heap, never mixing embedding models
- [x] Hybrid search with reciprocal rank fusion (k=60), de-duplication, per-document caps, 6k-token evidence budget, scope filters
- [x] Document Assistant: private conversations, read-only validated tool loop, S1/S2 evidence labels, fabricated citations stripped, abstains without calling the model when there is no evidence, daily quota, idempotent `requestId`, answers hidden when a source is revoked
- [x] Retry / "add semantic index" for revisions, chunk viewer API
- [x] Frontend: search page, assistant with evidence cards and jump-to-source, document preview (browser PDF viewer at the cited page; highlighted passage for DOCX/TXT), sharing controls, AI consent toggle, login → back to invite link

**Demo:** upload PDF/DOCX/TXT → run the worker → hybrid search → ask a question and click the citation to the exact page.

> Note: the PDF preview uses the browser's built-in viewer (`#page=N`) instead of bundling PDF.js; it is simpler and needs no extra package.

---

## Phase 3 — Workflows, quality and release (Days 8–10) ✅

**Goal:** the remaining AI workflows, proof that it is safe and accurate, and a reproducible demo.

- [x] Research mode: sub-questions, bounded read-only tool loop across documents, cited synthesis (`POST /ai/research`)
- [x] Summarization: map (8 batches × 6 passages) → synthesis, coverage label, never "complete" when partial
- [x] Comparison of two documents or two versions, with L#/R# citations on each side and "not covered" when absent
- [x] Extraction presets (contacts, key dates, action items): evidence per item, names/emails/dates must appear in the cited text or become null
- [x] Saved outputs: queued jobs, private per user, Markdown/JSON export, access re-checked before publishing and at every read/export
- [x] Usage: daily quota reservation, `ai_runs` tokens and reported cost, owner usage card in settings
- [x] Hardening: login/register rate limiting, prompt-injection, fabricated-citation, malformed-output, revocation and cross-workspace tests
- [x] Evaluation: 20 labelled synthetic questions, recall@8 per search mode and citation correctness (in CI, plus `scripts/evaluate.py`)
- [x] Playwright E2E in CI: register → workspace → AI on → upload → index → search → cited answer → extract → compare
- [x] Demo seed (`scripts/seed_demo.py`), offline `AI_PROVIDER=fake` for demos without a key, empty/error states, docs

> Not covered by the E2E browser test: the revoke-access step (it needs a second user). It is covered by the API tests
> (`test_assistant`, `test_workflows`). The walkthrough video is left for you to record.

**Demo / definition of done:** see the spec's checklist — three file types ingest, hybrid search returns only permitted content,
answers cite real locators, all workflows show evidence or limits, CI green, no secrets committed.

---

### Deferred if time runs short
LLM reranking, email delivery, OCR, public sharing, advanced version restore, production vector index.
**Never deferred:** authorization, source grounding, upload safety.
