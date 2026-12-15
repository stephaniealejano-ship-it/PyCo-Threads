FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Reflex init/export requires curl and unzip for frontend toolchain setup.
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    unzip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY README.md rxconfig.py ./
COPY pycothreads ./pycothreads
COPY assets ./assets

RUN uv sync --frozen --no-dev && uv run reflex init

EXPOSE 3000 8000

CMD ["sh", "-c", "exec uv run reflex run --env prod --single-port --frontend-port ${PORT:-3000} --backend-host 0.0.0.0"]
