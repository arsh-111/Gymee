FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/usr/local UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
COPY apps/api/pyproject.toml apps/api/uv.lock ./

# Checks and tests: source is mounted at /app by the api-dev service.
FROM base AS dev
RUN uv sync --frozen --no-install-project
ENV PYTHONDONTWRITEBYTECODE=1

FROM base AS prod
RUN uv sync --frozen --no-dev --no-install-project
COPY apps/api/ ./
RUN useradd --system app && mkdir -p /data && chown app /data
USER app
EXPOSE 8000
# Idle connections stay open longer than the web proxy keeps them (Node: about 5 s, the same
# as uvicorn's default), so the proxy never reuses a socket the API is closing (ECONNRESET, 500).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "65"]
