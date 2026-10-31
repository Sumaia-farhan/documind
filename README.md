# DocuMind

> Search, understand and interact with your documents using AI.

[![Backend CI](https://github.com/Sumaia-farhan/documind/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/Sumaia-farhan/documind/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/Sumaia-farhan/documind/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/Sumaia-farhan/documind/actions/workflows/frontend-ci.yml)
[![E2E](https://github.com/Sumaia-farhan/documind/actions/workflows/e2e.yml/badge.svg)](https://github.com/Sumaia-farhan/documind/actions/workflows/e2e.yml)

**Project status:** MVP complete (all three roadmap phases, see [ROADMAP.md](ROADMAP.md)) · **Development timeline:** October 1–30, 2026 (Phase 1: Oct 1–6 · Phase 2: Oct 9–14 · Phase 3: Oct 18–30)

DocuMind is a full-stack document intelligence platform for individuals and teams. Users upload and organize private documents, ask questions grounded in document content, compare versions, generate summaries and extract structured information. Retrieval-augmented generation (RAG) combines local MongoDB search with OpenRouter-hosted LLMs and embeddings.

## Features

- **Authentication and workspaces:** Email/password, short-lived JWT plus rotating refresh sessions, invitations and Owner, Editor and Viewer roles.
- **Document library:** Upload text-based PDF, DOCX and TXT, organize folders and collections, tag, filter, preview and download.
- **Version history:** Upload newer document revisions while preserving older versions and citations.
- **Document permissions:** Workspace-wide or restricted visibility with explicit read/edit grants.
- **Hybrid search:** Keyword, semantic or hybrid retrieval with ranked source excerpts and page/line locations.
- **Chat with documents:** Natural-language questions over a selected document, collection or workspace, with clickable source citations.
- **Research mode:** Splits a question into sub-questions and synthesizes evidence across authorized documents.
- **Document tools:** Summarize, compare two documents or revisions, and extract contacts, key dates or action items. Outputs are saved privately and export to Markdown or JSON.
- **Activity and settings:** Ingestion progress and retry, audit events, AI consent switch, daily limits and a usage report.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 15 (App Router), React 19, TypeScript |
| UI and forms | Tailwind CSS v4 (small in-house component set), React Hook Form, Zod |
| Data fetching | TanStack Query |
| Backend | Python 3.12+, FastAPI, Pydantic v2, Uvicorn |
| Database | MongoDB Community Server (localhost), PyMongo |
| Database GUI | MongoDB Compass (optional) |
| Authentication | JWT, Argon2id, rotating refresh sessions, rate-limited login |
| Document parsing | pypdf, python-docx, plain text parser |
| File storage | Private local filesystem |
| AI | OpenRouter, httpx, hosted LLMs and embeddings |
| RAG | MongoDB text search, exact cosine similarity, reciprocal rank fusion |
| Jobs | MongoDB-backed queue and Python worker |
| Quality | Pytest, Vitest, Playwright, GitHub Actions |

## System architecture

```mermaid
flowchart LR
    U[User] --> F[Next.js frontend]
    F --> A[FastAPI REST API]
    A --> S[Document and access services]
    S --> DB[(Local MongoDB)]
    S --> FS[Private files]
    S --> J[Jobs: ingest, summary, comparison, extraction]
    J --> W[Python worker]
    W --> P[Parse and chunk]
    P --> OR[OpenRouter embeddings]
    W --> DB
    A --> R[Authorized hybrid retrieval]
    R --> DB
    R --> AI[AI orchestration]
    AI --> LLM[OpenRouter LLM]
```

### RAG pipeline

1. Validate the file and workspace permissions; save original bytes privately.
2. Parse into source-located text (PDF pages, DOCX paragraphs/tables, TXT lines), then chunk (target 500 tokens, 80-token overlap, never across a PDF page).
3. If AI is enabled, request hosted embeddings from OpenRouter and store chunks/vectors in MongoDB.
4. Activate the indexed revision after successful processing; the previous version stays searchable until then.
5. For a query, first resolve the user's accessible documents and ready revisions.
6. Retrieve keyword matches using MongoDB text search and semantic matches using exact cosine similarity over authorized vectors. Fuse rankings using reciprocal rank fusion and select evidence within the context budget.
7. Pass only authorized excerpts to OpenRouter. Validate citation labels against actual sources and return the answer with document, revision and location references.
8. If sources are insufficient, explain that instead of inventing an answer.

The local MVP uses a bounded exact scan (up to 2,000 active chunks per workspace), not MongoDB Atlas Vector Search. Keyword search continues to operate if external AI is unavailable. Embeddings are hosted inference, not custom ML training.

## AI agents

| Agent / workflow | Responsibility |
| --- | --- |
| Document Assistant | Answers questions from retrieved excerpts with citations. |
| Research Agent | Runs bounded searches and synthesizes evidence across documents. |
| Summarization | Source-grounded short or detailed summaries, labelled partial when the document is longer than the 48-passage limit. |
| Comparison | Compares two selected documents or revisions with evidence from each side. |
| Information Extraction | Extracts schema-validated fields with citations; returns null for unknown values and for names, emails or dates not found in the cited text. |

The assistant and research agent may call read-only tools such as `search_documents`, `retrieve_document` and `retrieve_document_chunks`. Summary, comparison and extraction are bounded internal workflows, not unrestricted autonomous agents.

## Repository structure

```text
documind/
├── frontend/
│   ├── src/
│   │   ├── app/              # (auth) and (dashboard) routes
│   │   ├── features/
│   │   │   ├── auth/
│   │   │   ├── workspaces/
│   │   │   ├── members/
│   │   │   ├── dashboard/
│   │   │   ├── documents/
│   │   │   ├── folders/
│   │   │   ├── collections/
│   │   │   ├── search/
│   │   │   ├── assistant/
│   │   │   └── ai-tools/
│   │   ├── components/
│   │   ├── providers/
│   │   └── lib/
│   ├── tests/                # Vitest unit tests
│   └── e2e/                  # Playwright end-to-end test
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── api/v1/
│   │   ├── modules/          # auth, workspaces, documents, search, conversations, artifacts, ...
│   │   ├── database/
│   │   ├── ai/
│   │   │   ├── providers/    # OpenRouter + offline fake
│   │   │   ├── agents/
│   │   │   ├── tools/
│   │   │   ├── retrieval/
│   │   │   ├── guardrails/
│   │   │   ├── prompts/
│   │   │   └── evaluation/
│   │   ├── integrations/
│   │   └── workers/
│   ├── scripts/              # init_db, seed_demo, evaluate
│   ├── tests/
│   └── pyproject.toml
├── docs/                     # system spec, architecture, database, full API reference
├── .github/workflows/        # backend, frontend and E2E pipelines
├── ROADMAP.md
└── README.md
```

## Database design

Database: `documind` at `mongodb://127.0.0.1:27017`.

| Domain | Collections |
| --- | --- |
| Identity | users, sessions, workspaces, invitations |
| Library | folders, collections, documents, document_revisions |
| Retrieval | document_chunks |
| Workflows | jobs, ai_artifacts |
| Chat and usage | conversations, messages, ai_runs, daily_usage |
| Integrity | audit_logs, idempotency_keys, rate_limits |

Workspace records include a workspace ID; document grants and member roles are checked before querying or returning any content. Chunk records contain document, revision, generation, ordinal, text, locator and optional embedding. Unique indexes, conditional updates and job leases manage retries on standalone MongoDB without transactions. The original files are not stored publicly. Details: [docs/database.md](docs/database.md).

## API overview

Base URL: `http://localhost:8000/api/v1`. Workspace-scoped paths below are relative to `/workspaces/{workspaceId}`. Full reference: [docs/api.md](docs/api.md).

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /auth/register, /auth/login (global) | Authentication |
| POST | /auth/refresh, /auth/logout (global) | Session lifecycle |
| GET / POST | /workspaces (global) | List or create workspaces |
| GET / POST | /documents | List or upload documents |
| GET / POST | /documents/{id}/revisions | Version history / upload newer version |
| POST | /documents/{id}/revisions/{rid}/retry | Reprocess a failed or keyword-only version |
| GET | /documents/{id}/revisions/{rid}/chunks | Indexed passages |
| GET / PUT | /documents/{id}/permissions | Manage grants |
| GET / POST | /folders, /collections | Organize documents |
| GET | /search | Keyword, semantic or hybrid retrieval |
| GET / POST | /conversations | Chat history and creation |
| POST | /ai/chat | Ask a grounded question |
| POST | /ai/research | Cross-document research |
| POST | /ai/summarize | Generate summary |
| POST | /ai/compare | Compare documents or versions |
| POST | /ai/extract | Extract structured information |
| GET | /ai/artifacts, /ai/artifacts/{id} | List or retrieve saved outputs and citations |
| GET | /ai/artifacts/{id}/export | Download as Markdown or JSON |
| GET | /ai/usage | Owner usage report |
| GET | /jobs/{id} | Processing status |

Interactive API documentation: [Swagger UI](http://localhost:8000/docs) after backend startup.

## Local development

### Prerequisites

- Git, Node.js LTS and npm
- Python 3.12+
- MongoDB Community Server, installed natively (no Docker); MongoDB Compass optional
- OpenRouter account and API key for AI features (optional: see offline mode below)

### Start MongoDB

Start your operating system's MongoDB service, then verify the local connection:

```bash
mongosh "mongodb://127.0.0.1:27017/documind"
```

### Environment variables

Copy the examples and fill in the blanks: `frontend/.env.example` → `frontend/.env.local`, `backend/.env.example` → `backend/.env`.

`frontend/.env.local`:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
```

`backend/.env` (main settings; the example file lists them all):

```dotenv
APP_ENV=development
CORS_ORIGINS=http://localhost:3000
MONGODB_URI=mongodb://127.0.0.1:27017
MONGODB_DB=documind
UPLOAD_ROOT=./private_uploads
JWT_SECRET=
JWT_ACCESS_MINUTES=15
REFRESH_TOKEN_DAYS=7
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
AI_DEFAULT_MODEL=openai/gpt-4.1-mini
AI_AGENT_MODEL=openai/gpt-4.1-mini
EMBEDDING_MODEL=openai/text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
AI_MAX_AGENT_STEPS=5
AI_MAX_TOOL_CALLS=8
AI_DAILY_REQUEST_LIMIT=30
MAX_UPLOAD_BYTES=20971520
MAX_ACTIVE_CHUNKS=2000
```

Generate a JWT secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and keep it private.
Model IDs are proposed configurations that have not been tested against the live OpenRouter API yet. Confirm provider availability, tool support and costs; the proposed embedding model is paid. OpenRouter requires internet access, and authorized document excerpts are sent to the provider only after the workspace owner turns AI on in settings.

**Offline mode:** set `AI_PROVIDER=fake` to try every AI feature without a key. It uses a deterministic, extractive stand-in (it quotes the documents rather than writing real answers), and it is refused when `APP_ENV=production`. CI and the end-to-end test use it.

### Run backend and ingestion worker

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m scripts.init_db
python -m scripts.seed_demo   # optional: demo account + synthetic documents; prints the password once
uvicorn app.main:app --reload
```

In a separate terminal, activate the backend virtual environment and run `python -m app.workers.runner`. It parses and indexes uploads and runs summaries, comparisons and extractions.

### Run frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend: [http://localhost:3000](http://localhost:3000) · API: [http://localhost:8000/docs](http://localhost:8000/docs).

### Tests and evaluation

| What | Command |
| --- | --- |
| Backend tests (needs local MongoDB; uses a separate `documind_test` database) | `cd backend && pytest -q` |
| Backend lint | `cd backend && ruff check .` |
| Frontend type check and unit tests | `cd frontend && npm run typecheck && npm test` |
| End-to-end (API, worker and frontend running with `AI_PROVIDER=fake`) | `cd frontend && npx playwright install chromium && npm run e2e` |
| Retrieval recall@8 on the 20 labelled demo questions | `cd backend && python -m scripts.evaluate` (after `seed_demo`) |

All of these run automatically in GitHub Actions on every push.

## Security and quality

- Bind MongoDB to loopback; enable database credentials for shared/deployed environments.
- Validate access before search, downloads, AI inference and access to generated results; re-check it again before publishing and exporting saved outputs.
- Validate file type and size (20 MB), reject scanned/encrypted/empty files and avoid public upload paths.
- Treat document text as untrusted data, not as model instructions.
- Enforce quotas, bounded tool calls, structured validation, timeouts and source citations.
- Rate-limit login (10 attempts per account and 50 per IP per 15 minutes) and registration. Behind a reverse proxy, adjust the client-IP detection first.
- Refresh token in an HttpOnly cookie, access token in memory only; non-members get `404` so workspace existence is not leaked.
- Tested: cross-workspace access, revoked grants, malformed files, duplicate upload, stale worker leases, prompt injection, fabricated citations and groundedness.
- Exclude secrets, private uploads and user documents from Git. Test using synthetic files.

## License

[MIT](LICENSE)
