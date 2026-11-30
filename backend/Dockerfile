# Build context is the repo root: the backend depends on ../data-science (pennywise-ml).
#   docker build -f backend/Dockerfile .
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH=/srv/backend/.venv/bin:$PATH

COPY data-science/pyproject.toml data-science/uv.lock data-science/README.md /srv/data-science/
COPY data-science/src /srv/data-science/src

WORKDIR /srv/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app

RUN useradd --system --no-create-home app
USER app
EXPOSE 8000
# Migrations run on start (single replica). --proxy-headers trusts X-Forwarded-For, which is
# safe only because the backend is reachable solely through nginx, which overwrites it.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
