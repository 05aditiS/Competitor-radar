---
title: Competitor Radar
emoji: 📡
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Competitor Radar

[![CI](https://github.com/05aditiS/Competitor-radar/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/05aditiS/Competitor-radar/actions/workflows/ci.yml)

Competitor Radar is a competitor-intelligence tool that will monitor competitor websites, identify meaningful changes, assess their business impact, and deliver actionable insights.

Live demo: _Not deployed yet. Follow [Deployment](docs/DEPLOY.md) to create one._

## Deployed architecture

```text
                  ┌───────────────────────────────┐
Browser ─────────▶│ Hugging Face Docker Space     │
Chrome extension │ FastAPI + built React UI      │
                  │ LLM_ENABLED=false             │
                  └───────────────┬───────────────┘
                                  │ HTTPS
                                  ▼
                         ┌────────────────┐
                         │ Neon Postgres  │
                         │ + pgvector     │
                         └───────▲────────┘
                                 │
        ┌────────────────────────┴────────────────────┐
        │ GitHub Actions (every 12 hours / daily)     │
        │ Ollama + llama3.2 → scrape, score, thesis,  │
        │ Notion sync / digest email                  │
        └─────────────────────────────────────────────┘
```

## Application components

- **Web app:** FastAPI serves the API and built React dashboard from one origin; PostgreSQL stores competitors, snapshots, and scored changes.
- **Scheduled jobs:** GitHub Actions runs scraping, scoring, thesis generation, Notion sync, and digest email. Ollama runs inside the pipeline job, not the web Space.
- **Integrations:** Important changes can be sent to Notion and summarized in email digests.
- **Browser extension:** The Chrome extension adds competitors from the current page and shows high-impact unread changes.
- **Hosting:** The Docker web app runs on Hugging Face Spaces and connects to Neon PostgreSQL with pgvector.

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
| Hosting and jobs | Hugging Face Docker Space, Neon Postgres, GitHub Actions |

## Local setup

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), and Docker with the Compose plugin.

1. Copy `backend/.env.example` to `backend/.env`:

   ```sh
   cp backend/.env.example backend/.env
   ```
2. Start PostgreSQL and install the backend dependencies. The Compose database is published on host port `5433` (container port `5432`) to avoid conflicts with PostgreSQL already installed on Windows:

   ```sh
   docker compose up -d db
   cd backend
   uv sync
   ```

   On first initialization, Compose creates both the `radar` and `radar_test` databases. The example `DATABASE_URL` and `TEST_DATABASE_URL` already use `localhost:5433`.

3. Apply the database migration and start the API:

   ```sh
   cd backend
   uv run alembic upgrade head
   uv run uvicorn app.main:app --reload
   ```

   The health endpoint is available at `http://127.0.0.1:8000/health`. Competitor routes are under `/api/v1`.

### Troubleshooting database connections

If `uv run alembic upgrade head` reports `password authentication failed for user "radar"`, a local PostgreSQL service may already be listening on port `5432`, causing the backend to connect to that service instead of the Docker database. Check with PowerShell:

```powershell
netstat -ano | findstr :5432
```

This project publishes Docker PostgreSQL on host port `5433` to avoid that clash, while PostgreSQL inside the container continues to use port `5432`. Keep the connection URLs in `backend/.env` pointed at `localhost:5433`.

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

List meaningful pricing changes, sort by impact, filter by a minimum impact score, page through all changes, or fetch one competitor's feed:

```sh
curl "http://127.0.0.1:8000/api/v1/changes?category=pricing"
curl "http://127.0.0.1:8000/api/v1/changes?sort=impact&min_impact=7"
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
uv run pytest -m "not model and not llm"
uv run pytest -m model -s
uv run pytest -m llm -s
```

## Local LLM

Phase 3 uses Ollama with `llama3.2` to write an intelligence card for every meaningful change and a strategic thesis after at least two changes have been enriched. The pulled `llama3.2:latest` Q4_K_M model occupied 2.0 GB on disk on the development machine. Allow at least 4 GB of free RAM while it is running; 8 GB of total system RAM is recommended alongside the API and database.

Install and start [Ollama](https://ollama.com/download), then pull the model:

```sh
ollama pull llama3.2
ollama list
curl http://localhost:11434/api/tags
```

Configure these values in `backend/.env` as needed: `LLM_ENABLED` (default `true`), `OLLAMA_HOST` (default `http://localhost:11434`), `LLM_MODEL` (default `llama3.2`), `LLM_TIMEOUT_SECONDS` (default `120`), `LLM_MAX_ATTEMPTS` (default `3`), and `LLM_TEMPERATURE` (default `0.2`). Set `LLM_ENABLED=false` when running where Ollama is unavailable.

The score is relative to the saved business profile, not a universal measure of a competitor's importance: unrelated products and customers should score 1–2, minor overlaps 3–4, changes worth watching 5–6, direct effects on our customers or pricing 7–8, and urgent threats 9–10. This comparison helps keep a striking but irrelevant competitor announcement below a less dramatic change that directly targets our customers.

Set or read the singleton business profile:

```sh
curl http://127.0.0.1:8000/api/v1/profile
curl -X PUT http://127.0.0.1:8000/api/v1/profile \
  -H "Content-Type: application/json" \
  -d '{"company_name":"Ledgerly","product":"Accounting software","customers":"Small-business finance teams","price_point":"$40/month","differentiators":"Automated bookkeeping and reconciliation"}'
```

Each change card includes its impact score, summary, recommendation, and LLM status. Use `POST /api/v1/changes/{change_id}/enrich` to rescore one change; competitor theses are available at `GET /api/v1/competitors/{competitor_id}/thesis` and can be regenerated with `POST /api/v1/competitors/{competitor_id}/thesis/refresh`. `GET /api/v1/llm/status` reports whether Ollama is reachable and the configured model is present.

On this machine, the full live `llama3.2` test scored the invoice-matching announcement 7/10 for accounting software and 1/10 for pet-food delivery. The two scoring calls averaged **35.18 seconds per change**; generating a thesis from three related changes took 23.91 seconds. All three calls averaged **31.42 seconds per call**. These timings are one local run and include model/runtime effects.

Run the fast fake-client tests separately, the real Ollama tests, or the full suite:

```sh
cd backend
uv run pytest -m "not llm"
uv run pytest -m llm -s
uv run pytest -q -s
```

## Notion CRM

Create a Notion integration, then share the parent page that should contain the database with that integration:

1. Open Notion Integrations and create an internal integration.
2. Copy the integration secret to `NOTION_TOKEN`.
3. Copy the parent page ID to `NOTION_PARENT_PAGE_ID` for the setup script.
4. Run `uv run python scripts/setup_notion.py` from `backend/`.
5. Put the printed database ID in `NOTION_DATABASE_ID`.

```sh
cd backend
NOTION_TOKEN=secret_xxx NOTION_PARENT_PAGE_ID=xxxxxxxx uv run python scripts/setup_notion.py
```

CRM sync is skipped cleanly when `NOTION_TOKEN` or `NOTION_DATABASE_ID` is missing. Synchronize now with `POST /api/v1/crm/sync`; inspect counts with `GET /api/v1/crm/status`.

## Digest email

The digest is rendered with Jinja2 and sent through SMTP. For Gmail, create an app password for the Google account, then use that app password rather than the account password:

```sh
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=you@gmail.com
DIGEST_TO=you@example.com,team@example.com
DIGEST_FREQUENCY=daily
DIGEST_MIN_IMPACT=1
PUBLIC_BASE_URL=http://localhost:8000
```

Preview the browser HTML without sending or updating digest state at `http://127.0.0.1:8000/api/v1/digest/preview`. Send it now with `POST /api/v1/digest/send`, or run the scheduled CLI command:

```sh
cd backend
uv run python -m app.digest
```

Digest sending is suppressed when no qualifying changes exist and reports `not_configured` when SMTP or recipients are missing.

## React dashboard

The frontend is a Vite + React + TypeScript application. Start the backend and apply migrations first, then in another terminal:

```sh
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://localhost:8000`; no CORS setup is needed in development. If `API_KEY` is configured, save it in Settings. The dashboard includes an onboarding business profile, overview and threat cards, a filterable change feed, competitor management and detail pages with theses and snapshots, plus LLM, Notion, and digest settings.

The dashboard code is organized into individual pages and shared components under `frontend/src/pages/` and `frontend/src/components/`.

To populate a local database with deterministic example data, run this from `backend/` after applying migrations:

```sh
uv run python scripts/seed_demo.py
```

Use `uv run python scripts/seed_demo.py --reset` to remove those deterministic demo rows before re-seeding. Seed data includes four `.example.com` placeholder URLs; they are illustrative only and are not scraped by the seed script.

Build the static UI for production:

```sh
cd frontend
npm install
npm run build
```

The resulting `frontend/dist` is served by FastAPI from the same origin at `http://localhost:8000`, including client-side routes. Set `FRONTEND_DIST` if the build output is located elsewhere.

## Chrome extension

The no-build-step Manifest V3 extension adds the current browser page as a competitor, optionally picks a page element to monitor, and shows unread high-impact changes. Follow the [extension setup and usage guide](extension/README.md) to load it unpacked and configure its backend connection.

## Deployment

See the beginner-friendly [deployment checklist](docs/DEPLOY.md) for Neon, Hugging Face Spaces, GitHub Actions secrets, and the extension's live connection.

## Known limitations

- The Hugging Face Space serves the API and UI only. It does not run Ollama or scheduled work; GitHub Actions handles scoring and integrations.
- Neon may suspend an idle database. The API and scheduled CLI jobs retry initial connections, but a cold start can add latency.
- GitHub Actions free minutes may be limited on private repositories. A pipeline run can take 10–20 minutes, especially while downloading Ollama models.
- A newly created deployment is not publicly available until the Neon project, Space secrets, and GitHub Actions variables are configured.

## Authentication

`AUTH_MODE=all` (the default) requires `X-API-Key` on every `/api/v1/*` route when `API_KEY` is set. In `AUTH_MODE=writes`, `GET` requests are public while `POST`, `PUT`, `PATCH`, and `DELETE` require the key; write requests are rejected until `API_KEY` is configured. `/health` remains public. Chrome extension origins are allowed through CORS together with the configured `CORS_ORIGINS` list.

## Roadmap

- [x] Phase 0: Repo setup and skeleton
- [x] Phase 1: Database, competitor CRUD API, static scraper, page snapshots
- [x] Phase 2: Change detection (embeddings, price diff, new-content signal, classifier) and pipeline CLI, with tests
- [x] Phase 3: Business profile and local LLM impact scoring (Ollama)
- [x] Phase 4: Notion CRM sync, email digest, API-key auth
- [x] Phase 5: React dashboard
- [x] Phase 6: Chrome extension
- [x] Phase 7: Docker build and deployment (Hugging Face Space, Neon Postgres, GitHub Actions cron)
- [x] Phase 8: Scheduled workflow secret checks, Ollama model caching, and Node 24 actions
