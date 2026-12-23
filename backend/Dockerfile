# TestFlow FastAPI Backend Production Image (with optional Playwright browsers)
FROM python:3.12-slim

ARG INSTALL_PLAYWRIGHT=true

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# Create non-root runtime user
RUN groupadd --system testflow && useradd --system --gid testflow --create-home testflow

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /uvx /bin/
COPY pyproject.toml ./

RUN uv pip install --no-cache .

RUN if [ "$INSTALL_PLAYWRIGHT" = "true" ]; then \
      playwright install --with-deps chromium firefox webkit && \
      chmod -R o+rx /ms-playwright; \
    fi

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY demo_target ./demo_target
COPY scripts ./scripts
COPY docker-entrypoint.sh ./docker-entrypoint.sh

RUN chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /app/storage /app/logs \
    && chown -R testflow:testflow /app

USER testflow

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=3)" || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
