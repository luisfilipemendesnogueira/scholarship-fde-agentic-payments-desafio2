# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM node:24.22.3-bookworm-slim AS node

FROM python:3.13.5-slim-bookworm AS base
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv UV_CACHE_DIR=/tmp/uv-cache \
    UV_PYTHON_DOWNLOADS=never PATH="/opt/venv/bin:$PATH"
RUN groupadd --gid 1000 app && useradd --uid 1000 --gid app --create-home app
WORKDIR /workspace
COPY pyproject.toml uv.lock ./

FROM base AS dependencies
RUN uv sync --locked --no-dev --no-install-project

FROM base AS seller
COPY --from=dependencies /opt/venv /opt/venv
COPY seller ./seller
USER app
EXPOSE 8000
CMD ["uvicorn", "seller.app:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS tools
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && npm install --global aws-cdk@2.1148.1 \
    && uv sync --locked --dev --no-install-project
COPY buyer ./buyer
COPY seller ./seller
COPY infra ./infra
COPY scripts ./scripts
COPY docs ./docs
COPY cdk.json .pre-commit-config.yaml ./
COPY .semgrep ./.semgrep
ENV UV_NO_SYNC=1 AWS_EC2_METADATA_DISABLED=true UV_CACHE_DIR=/tmp/uv-runtime-cache
USER app
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
