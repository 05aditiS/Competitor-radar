# Competitor Radar

Competitor Radar is a competitor-intelligence tool that will monitor competitor websites, identify meaningful changes, assess their business impact, and deliver actionable insights.

## Planned architecture

- **Backend:** An asynchronous FastAPI service will schedule page checks, store snapshots, detect structured and semantic changes, and score their impact against a business profile using a local Ollama model.
- **Integrations:** Important changes will be sent to Notion and summarized in email digests.
- **Frontend:** A React dashboard will present monitored competitors and change alerts.
- **Browser extension:** A Chrome extension will complement the dashboard.
- **Deployment:** Docker and hosted services will support production operation and scheduled processing.

## Tech stack

| Area | Planned technology |
| --- | --- |
| Backend runtime and API | Python 3.12, FastAPI (async) |
| Backend packages and tests | uv, pytest |
| Database access | SQLAlchemy 2 async, asyncpg |
| Database | PostgreSQL with pgvector |
| Local impact scoring | Ollama with `llama3.2` |
| Dashboard | React, Vite, TypeScript, Tailwind CSS v4 |
| Browser extension | Chrome Manifest V3 |
| Local database | Docker Compose, `pgvector/pgvector:pg16` |
| Planned deployment | Hugging Face Space, Neon Postgres, GitHub Actions cron |

## Local setup

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), and Docker with the Compose plugin.

1. Copy `backend/.env.example` to `backend/.env` and adjust values if needed.
2. Start the local PostgreSQL database:

   ```sh
   docker compose up -d db
   ```

3. Install backend dependencies and run the test:

   ```sh
   cd backend
   uv sync
   uv run pytest
   ```

4. Start the API locally:

   ```sh
   uv run uvicorn app.main:app --reload
   ```

   The health endpoint is available at `http://127.0.0.1:8000/health`.

## Roadmap

- [x] Phase 0: Repo setup and skeleton
- [ ] Phase 1: Database, competitor CRUD API, static scraper, page snapshots
- [ ] Phase 2: Change detection (embeddings, price diff, new-content signal, classifier) and pipeline CLI, with tests
- [ ] Phase 3: Business profile and local LLM impact scoring (Ollama)
- [ ] Phase 4: Notion CRM sync, email digest, API-key auth
- [ ] Phase 5: React dashboard
- [ ] Phase 6: Chrome extension
- [ ] Phase 7: Docker build and deployment (Hugging Face Space, Neon Postgres, GitHub Actions cron)
