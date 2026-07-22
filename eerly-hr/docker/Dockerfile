FROM ghcr.io/astral-sh/uv:latest as uv_setup
FROM python:3.13-slim as builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Install system build dependencies
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
       build-essential \
       libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy uv binaries
COPY --from=uv_setup /uv /uvx /bin/

# Copy dependency configs
COPY pyproject.toml uv.lock ./

# Sync dependencies using uv (dev dependencies excluded)
RUN uv sync --frozen --no-dev --no-install-project

# Final minimal runtime image
FROM python:3.13-slim as runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app

WORKDIR /app

# Install postgres runtime client dependency
RUN apt-get update && apt-get install --no-install-recommends -y \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual environment and app code
COPY --from=builder /app/.venv /app/.venv
COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
