# Vendor Quotation Engine - FastAPI backend
# Build from the repository root:  docker build -f backend/Dockerfile -t vqe-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend

# Dependencies first, so code changes do not reinstall them.
COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# Same layout as the repository: the migration runner and the sample data are
# found relative to /app (backend/scripts -> ../../database, ../../data).
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY database /app/database
COPY data /app/data

# Never run as root inside the container.
RUN useradd --create-home --uid 1001 vqe && chown -R vqe /app
USER vqe

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# Apply new migrations (and demo data when SEED_DEMO_DATA=1), then serve.
COPY backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
ENTRYPOINT ["sh", "/usr/local/bin/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
