FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy project metadata and source needed for editable install
COPY pyproject.toml ./
COPY src/ src/

# Install Python dependencies
RUN pip install --no-cache-dir -e ".[dev]"

EXPOSE 8000

CMD ["uvicorn", "organizational_rag.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
