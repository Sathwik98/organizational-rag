FROM python:3.12-slim

WORKDIR /app

# Install minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy project metadata and source needed for editable install
COPY pyproject.toml ./
COPY src/ src/

# Install Python dependencies
RUN pip install --no-cache-dir -e ".[dev]"

CMD ["dramatiq", "organizational_rag.workers.actors"]
