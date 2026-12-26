# One image: the API and the built web app it serves. Built by GitHub Actions; the server only pulls it.

FROM node:24-bookworm-slim AS web
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.8.12 /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY backend/src src
RUN uv sync --locked --no-dev --no-editable --no-cache
COPY --from=web /src/dist web
# Included so that the server needs no download and the app can run read-only.
RUN /app/.venv/bin/python -m planwright.download_models /app/models && chmod -R a+rX /app/models
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 \
    PLANWRIGHT_HOST=0.0.0.0 PLANWRIGHT_DATA_DIR=/data PLANWRIGHT_FRONTEND_DIST=/app/web \
    PLANWRIGHT_LOCAL_MODELS_DIR=/app/models HF_HUB_OFFLINE=1
EXPOSE 8010
CMD ["planwright"]
