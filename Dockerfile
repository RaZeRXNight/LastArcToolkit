# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Stage 1: Build the SvelteKit static SPA
# ---------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM node:26-slim AS frontend-builder

WORKDIR /frontend

COPY src/lastarctoolkit/web/frontend/package.json \
     src/lastarctoolkit/web/frontend/package-lock.json \
     src/lastarctoolkit/web/frontend/.npmrc \
     ./
RUN npm ci

COPY src/lastarctoolkit/web/frontend/ ./
RUN npm run build


# ---------------------------------------------------------------------------
# Stage 2: Build Python virtualenv and install lastarctoolkit
# ---------------------------------------------------------------------------
FROM python:3.14-slim AS python-builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Install third-party dependencies first for layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra redis --no-install-project

# Copy package source (excluding frontend sources) and install the project
COPY README.md ./
COPY src ./src
RUN rm -rf ./src/lastarctoolkit/web/frontend \
    && uv sync --locked --no-dev --extra redis --no-editable


# ---------------------------------------------------------------------------
# Stage 3: Minimal production runtime
# ---------------------------------------------------------------------------
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    APP_HOST="0.0.0.0" \
    APP_PORT="8000"

WORKDIR /app

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid appuser --no-create-home --home-dir /app --shell /usr/sbin/nologin appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

# Copy virtualenv, FastAPI entrypoint config, and built SPA assets
COPY --from=python-builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --from=python-builder --chown=appuser:appuser /app/pyproject.toml /app/pyproject.toml
COPY --from=frontend-builder --chown=appuser:appuser /frontend/dist \
    /app/.venv/lib/python3.14/site-packages/lastarctoolkit/web/frontend/dist

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('APP_PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/v1/api/query/schema', timeout=3)" || exit 1

CMD ["lastarctoolkit", "web", "run"]
