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
| Change detection | FastEmbed (`BAAI/bge-small-en-v1.5`), pgvector |
| Optional scheduling | APScheduler |
| Local impact scoring | Ollama with `llama3.2` |
| Dashboard | React, Vite, TypeScript, Tailwind CSS v4 |
| Browser extension | Chrome Manifest V3 |
| Local database | Docker Compose, `pgvector/pgvector:pg16` |
| Planned deployment | Hugging Face Space, Neon Postgres, GitHub Actions cron |

## Local setup

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), and Docker with the Compose plugin.

1. Copy `backend/.env.example` to `backend/.env`:

   ```sh
   cp backend/.env.example backend/.env
   ```
2. Start PostgreSQL and install the backend dependencies:

   ```sh
   docker compose up -d db
   cd backend
   uv sync
   ```

   On first initialization, Compose creates both the `radar` and `radar_test` databases.

3. Apply the database migration and start the API:

   ```sh
   cd backend
   uv run alembic upgrade head
   uv run uvicorn app.main:app --reload
   ```

   The health endpoint is available at `http://127.0.0.1:8000/health`. Competitor routes are under `/api/v1`.

### API examples

Create a competitor:

```sh
curl -X POST http://127.0.0.1:8000/api/v1/competitors \
  -H "Content-Type: application/json" \
  -d '{"name":"Example competitor","url":"https://example.com","css_selector":"main"}'
```

Scrape it on demand, using its returned UUID:

```sh
curl -X POST http://127.0.0.1:8000/api/v1/competitors/{competitor_id}/scrape
```

List stored snapshot summaries:

```sh
curl http://127.0.0.1:8000/api/v1/competitors/{competitor_id}/snapshots
```

Retrieve a snapshot's clean text:

```sh
curl http://127.0.0.1:8000/api/v1/competitors/{competitor_id}/snapshots/{snapshot_id}
```

### Tests

Tests use the separate `radar_test` database and mock all website requests. Start the database and ensure the example `TEST_DATABASE_URL` is present in `backend/.env`, then run:

```sh
cd backend
uv run pytest
```

## How change detection works

Each successful scrape is stored as a snapshot with clean text, a SHA-256 content hash, structured price fields, and a normalized 384-dimensional BGE embedding. Identical hashes create no `Change` record and skip the embedding comparison. Every different hash creates a record, including non-meaningful changes, so filtered changes remain inspectable.

A change is meaningful when any of these independent signals fires:

1. **Semantic:** cosine similarity between snapshot embeddings is below `0.94`.
2. **Structured:** extracted price fields changed, were added, or were removed.
3. **New content:** added sentence characters minus removed sentence characters is at least `200`.

Meaningful changes are categorized by nearest-centroid embeddings for pricing, product, hiring, messaging, and leadership. Price diffs override the classifier as `pricing`. The default change feed hides non-meaningful records; use `meaningful_only=false` to inspect them.

The real-model tests measured these cosine similarities for representative cases:

| Case | Similarity | Signal and result |
| --- | ---: | --- |
| Identical page | 1.0000 | No change record |
| Cosmetic date rewording | 1.0000 | Recorded, filtered as non-meaningful |
| Price drop from $99 to $79 | 1.0000 | Structured price signal; meaningful, `pricing` |
| New feature paragraph | 0.9984 | New-content signal; meaningful, `product` |
| New job posting | 0.9952 | New-content signal; meaningful, `hiring` |

These measurements illustrate why semantic similarity alone is insufficient: the price, feature, and job changes all remained above the `0.94` semantic threshold. Structured extraction catches price changes, while the new-content threshold catches substantial additions without surfacing short cosmetic edits.

### Pipeline and change API

Run the pipeline from the backend directory, or trigger it through the API:

```sh
cd backend
uv run python -m app.pipeline
curl -X POST http://127.0.0.1:8000/api/v1/pipeline/run
```

List meaningful pricing changes, page through all changes, or fetch one competitor's feed:

```sh
curl "http://127.0.0.1:8000/api/v1/changes?category=pricing"
curl "http://127.0.0.1:8000/api/v1/changes?meaningful_only=false&limit=50&offset=0"
curl "http://127.0.0.1:8000/api/v1/competitors/{competitor_id}/changes"
```

Fetch full change details and mark a change as read:

```sh
curl http://127.0.0.1:8000/api/v1/changes/{change_id}
curl -X POST http://127.0.0.1:8000/api/v1/changes/{change_id}/read
```

Fast tests use a deterministic fake embedder and do not download the model. The marked model tests use the real FastEmbed model and print measured similarities:

```sh
cd backend
uv run pytest -m "not model"
uv run pytest -m model -s
```

## Roadmap

- [x] Phase 0: Repo setup and skeleton
- [x] Phase 1: Database, competitor CRUD API, static scraper, page snapshots
- [x] Phase 2: Change detection (embeddings, price diff, new-content signal, classifier) and pipeline CLI, with tests
- [ ] Phase 3: Business profile and local LLM impact scoring (Ollama)
- [ ] Phase 4: Notion CRM sync, email digest, API-key auth
- [ ] Phase 5: React dashboard
- [ ] Phase 6: Chrome extension
- [ ] Phase 7: Docker build and deployment (Hugging Face Space, Neon Postgres, GitHub Actions cron)
