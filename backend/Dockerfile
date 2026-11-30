# The Suraksha-Pay API as one container (Google Cloud Run; see docs/deployment.md).
# Build from the backend/ folder:  docker build -t suraksha-api backend
FROM python:3.12-slim

# uv installs exactly what uv.lock lists.
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /srv/backend

# Dependencies first, so a code change does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

# Do not run as root.
RUN useradd --system --uid 10001 suraksha && mkdir -p /srv/.media && chown suraksha /srv/.media
USER suraksha

ENV PATH="/srv/backend/.venv/bin:$PATH"

# Cloud Run sets PORT. One worker: with RATE_LIMIT_STORE=memory the counters live in this process.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
