# Deploy Competitor Radar

This checklist deploys the React dashboard and FastAPI API to a Hugging Face Docker Space. Neon stores the database, and GitHub Actions runs the slower pipeline and daily email digest. No Ollama service runs in the web Space.

## 1. Create a Neon database

1. Sign up at [Neon](https://neon.tech/) and create a project. Choose a region near your Hugging Face Space and GitHub Actions.
2. Open the project dashboard and copy the connection string from **Connect**. Use the pooled connection string if Neon offers one. Keep the `sslmode=require` and `channel_binding=require` query parameters; the backend converts them for asyncpg.
3. Open Neon **SQL Editor**, select the application database, and run:

   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```

4. From your laptop, set the connection string for the current PowerShell session and run the migrations:

   ```powershell
   $env:DATABASE_URL = "postgresql://USER:PASSWORD@YOUR-NEON-HOST/DBNAME?sslmode=require&channel_binding=require"
   Set-Location backend
   uv run alembic upgrade head
   ```

   Replace the example URL with the Neon connection string. Do not commit it or put it in a checked-in `.env` file.
5. Optionally add illustrative demo rows:

   ```powershell
   uv run python scripts/seed_demo.py
   ```

   The seed script is safe to rerun. Its example competitor URLs are placeholders and are not scraped by the seed operation.

## 2. Create the Hugging Face Space

1. Sign in at [Hugging Face](https://huggingface.co/), choose **New Space**, and enter a name such as `competitor-radar`.
2. Set **SDK** to **Docker** and choose the free CPU hardware. Make the Space public if you want a public read-only demo.
3. In the Space's **Settings → Variables and secrets**, add these **secrets**:

   | Name | Value |
   | --- | --- |
   | `DATABASE_URL` | The Neon connection string from step 1 |
   | `API_KEY` | A long, randomly generated key for write operations |

4. Add these **variables**:

   | Name | Value |
   | --- | --- |
   | `AUTH_MODE` | `writes` |
   | `LLM_ENABLED` | `false` |
   | `SCHEDULER_ENABLED` | `false` |
   | `CORS_ORIGINS` | Your public Space origin, e.g. `https://YOUR-SPACE-SUBDOMAIN.hf.space` |
   | `PUBLIC_BASE_URL` | The same public Space URL |

   Hugging Face reads the Docker Space settings from the YAML front matter at the top of the repository README and serves the container on port `7860`.
5. In your Hugging Face account settings, create an access token with **write** scope. Keep it private; you will add it to GitHub in the next section.

## 3. Configure GitHub Actions

In the GitHub repository, open **Settings → Secrets and variables → Actions**. Add the following repository **secrets**:

| Secret | Used by | Value |
| --- | --- | --- |
| `DATABASE_URL` | Pipeline and digest | The same Neon connection string |
| `NOTION_TOKEN` | Pipeline | Notion integration secret; optional |
| `NOTION_DATABASE_ID` | Pipeline | Notion database ID; optional |
| `SMTP_HOST` | Digest | SMTP server, e.g. `smtp.gmail.com` |
| `SMTP_PORT` | Digest | SMTP port, commonly `587` |
| `SMTP_USER` | Digest | SMTP account username |
| `SMTP_PASSWORD` | Digest | SMTP app password or SMTP password |
| `DIGEST_TO` | Digest | Comma-separated recipient email addresses |
| `PUBLIC_BASE_URL` | Digest | Public Space URL |
| `HF_TOKEN` | Space deploy | Hugging Face token with write scope |
| `HF_USERNAME` | Space deploy | Your Hugging Face username |

Add this repository **variable**:

| Variable | Value |
| --- | --- |
| `HF_SPACE` | Hugging Face repository in `username/space-name` form, e.g. `yourname/competitor-radar` |

`NOTION_TOKEN` and `NOTION_DATABASE_ID` may be left unset; the pipeline skips CRM sync when they are missing. SMTP values may be left unset; the digest reports `not_configured`.

The scheduled pipeline and digest workflows finish successfully as skipped until `DATABASE_URL` is configured. The digest also skips until `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `DIGEST_TO` are configured. Each skipped run writes the missing configuration to its workflow summary. After adding the values, open **Actions**, select **Competitor pipeline** or **Daily email digest**, choose **Run workflow**, and trigger a run manually. You can also manually run **Deploy Hugging Face Space**. The deploy workflow prints a clear skip message until `HF_TOKEN`, `HF_USERNAME`, and `HF_SPACE` are configured. Subsequent deployments happen on pushes to `main`.

## 4. Connect the browser extension

1. Open the extension's **Settings** page.
2. Set **Backend URL** and **Dashboard URL** to the public Space URL, for example `https://YOUR-SPACE-SUBDOMAIN.hf.space`.
3. Save the API key from the Space secret as the extension's optional API key. Reads are public; writes require the key.
4. The backend already allows Chrome extension origins through its CORS middleware. If a custom backend build changes this, allow the Space origin in `CORS_ORIGINS` and allow `chrome-extension://` origins plus the `X-API-Key` header.

The React app and API are served from the same origin in production, so `CORS_ORIGINS` is not needed for the dashboard's own API requests.

## 5. Troubleshooting

- **Space build fails:** confirm the Space SDK is Docker, that the repository root contains `Dockerfile`, and that the Space is configured for port `7860`. Review the Space **Build logs** for dependency or memory failures.
- **The app takes a while to start or reports a database connection error:** Neon may be waking from suspend. Confirm `DATABASE_URL`, the Neon database/user/password, and that `vector` is enabled. Startup and migration connections retry for about 30 seconds; inspect the Space **Runtime logs** after that.
- **Dashboard reads work but changes cannot be made:** confirm the Space has `AUTH_MODE=writes` and an `API_KEY` secret, then save the exact key in the dashboard Settings or extension options.
- **GitHub Actions runs out of minutes:** private repositories have a limited monthly Actions allowance. A pipeline run may take around 10–20 minutes, particularly on its first run while Ollama downloads `llama3.2`. The scheduled job runs every 12 hours; consider disabling or adjusting the schedule if your allowance is small.
- **Ollama setup or model pull is slow:** the first scheduled run installs Ollama and downloads the model. Later runs use the Actions cache when available. Check the pipeline job logs for Ollama startup or model download errors.
- **Email reports `not_configured`:** verify `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, and `DIGEST_TO`. For Gmail, use an app password.
