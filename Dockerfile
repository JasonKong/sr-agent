# syntax=docker/dockerfile:1
# One image for every Python service: the MCP server, the agent API, the evaluation oracle
# and the one-off setup job. Compose picks the command. The web console has its own image
# (packages/web/Dockerfile).
FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    # sr_mcp.paths resolves .env and var/ against this, since the packages are installed
    # editable from /app/packages.
    CLAUDE_PROJECT_DIR=/app \
    # The embedding model is baked into the image, outside var/ so a volume cannot hide it.
    MCP_MODEL_DIR=/opt/models

WORKDIR /app

# Dependencies first, so editing source does not reinstall them.
COPY pyproject.toml uv.lock ./
COPY packages/db/pyproject.toml packages/db/pyproject.toml
COPY packages/simulator/pyproject.toml packages/simulator/pyproject.toml
COPY packages/mcp_server/pyproject.toml packages/mcp_server/pyproject.toml
COPY packages/agent/pyproject.toml packages/agent/pyproject.toml
COPY packages/evals/pyproject.toml packages/evals/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-workspace
COPY packages ./packages
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

# Download the local embedding model once, at build time (about 130 MB).
RUN python -c "from pathlib import Path; from sr_mcp.knowledge.embedder import make_embedder; \
make_embedder('bge-small', cache_dir=Path('/opt/models')).embed_query('warm up')"

COPY docker/entrypoint-api.sh docker/init.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/entrypoint-api.sh /usr/local/bin/init.sh \
    && useradd --uid 10001 --no-create-home --home-dir /app app \
    && mkdir -p /app/var \
    && chown -R app:app /app/var /opt/models
USER app

# The default command is the MCP server; compose overrides it per service.
EXPOSE 8765 8766
CMD ["sr-mcp", "--transport", "http", "--host", "0.0.0.0"]
