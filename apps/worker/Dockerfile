FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    ripgrep \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

COPY apps/api/pyproject.toml apps/api/pyproject.toml
RUN pip install --no-cache-dir -e apps/api

COPY apps/api/ apps/api/
COPY apps/worker/ apps/worker/
COPY packages/ packages/

CMD ["python", "-m", "arq", "apps.worker.worker.WorkerSettings"]
