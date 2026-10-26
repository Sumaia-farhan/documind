# DocuMind

Multi-tenant document intelligence workspace: organise documents, search them, and ask questions
that are answered **only** from your files, with verifiable citations.

**Stack:** Next.js (App Router, TypeScript, Tailwind, TanStack Query) · FastAPI (Python 3.12, Pydantic v2) ·
local MongoDB Community Server · OpenRouter for embeddings and chat.

> Status: **All three phases complete.** See [ROADMAP.md](ROADMAP.md) for the three-phase plan and what is done.

## Repository layout

```
documind/
├── backend/            FastAPI modular monolith (router → service → repository)
│   ├── app/core/       config, security, errors, logging, auth/role dependencies
│   ├── app/database/   MongoDB connection and index definitions
│   ├── app/integrations/ private file storage and upload validation
│   ├── app/modules/    auth, users, workspaces, folders, collections, documents,
│   │                   permissions, dashboard, jobs, audit
│   ├── scripts/        init_db
│   └── tests/          pytest suite (runs against a real MongoDB in CI)
├── frontend/           Next.js app, feature-based (src/features/*)
├── docs/               architecture, database and API notes
└── .github/workflows/  backend-ci.yml, frontend-ci.yml
```

## Run it locally (when you are ready)

Everything is verified in GitHub Actions, so nothing needs installing to work on the code.
To run the app on your machine later:

1. Install and start MongoDB Community Server bound to `127.0.0.1:27017`.
2. Backend:
   ```bash
   cd backend
   python -m venv .venv && .venv\Scripts\activate   # Windows
   pip install -e ".[dev]"
   copy .env.example .env    # then set JWT_SECRET
   python -m scripts.init_db
   python -m scripts.seed_demo      # optional: demo account + synthetic documents (prints the password)
   uvicorn app.main:app --reload
   python -m app.workers.runner     # second terminal: parses and indexes uploads
   ```
   Set `OPENROUTER_API_KEY` in `.env` and turn on AI in workspace settings for semantic search and the assistant;
   without it, keyword search still works. For an offline demo with no key, set `AI_PROVIDER=fake`
   (deterministic extractive answers; refused when `APP_ENV=production`).
   `python -m scripts.evaluate` prints retrieval recall@8 for the seeded questions.
   API docs: http://localhost:8000/docs
3. Frontend:
   ```bash
   cd frontend
   copy .env.example .env.local
   npm install
   npm run dev
   ```
   App: http://localhost:3000

## Security notes

- Never commit `.env`, uploads or source documents (`.gitignore` covers them).
- The refresh token is an HttpOnly cookie; the access token stays in memory only.
- Non-members always get `404` for workspace resources, so existence is not leaked.

## License

MIT
