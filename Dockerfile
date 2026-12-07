FROM node:20-slim AS frontend-build

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS app

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/app \
    UV_CACHE_DIR=/tmp/uv-cache \
    FASTEMBED_CACHE_DIR=/home/app/.cache/fastembed \
    FRONTEND_DIST=/app/frontend/dist \
    LLM_ENABLED=false \
    SCHEDULER_ENABLED=false \
    AUTH_MODE=writes \
    PATH=/app/backend/.venv/bin:$PATH

WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 app \
    && useradd --uid 1000 --gid 1000 --create-home --home-dir /home/app app \
    && mkdir -p "$FASTEMBED_CACHE_DIR" \
    && uv sync --frozen --no-dev --no-install-project

COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
COPY backend/README.md ./README.md
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist
RUN uv sync --frozen --no-dev \
    && /app/backend/.venv/bin/python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir='$FASTEMBED_CACHE_DIR', cuda=False)" \
    && rm -rf "$UV_CACHE_DIR" \
    && chown -R app:app /home/app

COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

USER 1000:1000
EXPOSE 7860
ENTRYPOINT ["docker-entrypoint.sh"]
