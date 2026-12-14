FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser \
 && mkdir -p /data/uploads && chown -R appuser:appuser /data
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app app
COPY alembic alembic
COPY alembic.ini .

# Used by `docker compose --profile test`: unit tests + integration tests.
FROM base AS test
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY tests tests
USER appuser
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

# Default target: production runtime (non-root).
FROM base AS runtime
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--no-server-header"]
