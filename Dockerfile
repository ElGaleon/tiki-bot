FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Rome

WORKDIR /app

# Dependencies first for layer caching.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY migrations ./migrations
COPY alembic.ini docker-entrypoint.sh ./
RUN uv sync --frozen --no-dev \
    && useradd --create-home --uid 1000 bot \
    && mkdir -p /app/data && chown bot:bot /app/data \
    && chmod +x docker-entrypoint.sh

USER bot
ENV PATH="/app/.venv/bin:$PATH"
ENTRYPOINT ["./docker-entrypoint.sh"]
