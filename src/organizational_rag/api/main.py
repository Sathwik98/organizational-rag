"""FastAPI application entrypoint."""

from __future__ import annotations

import uvicorn
from fastapi import FastAPI

from organizational_rag.api.routes import admin, health, ingestion, jobs, kb

app = FastAPI(
    title="OrgBuddy Ingestion API",
    version="0.1.0",
    description="Knowledge base ingestion pipeline for organizational RAG.",
)

# Register routes
app.include_router(health.router)
app.include_router(kb.router)
app.include_router(ingestion.router)
app.include_router(jobs.router)
app.include_router(admin.router)


def main() -> None:
    """CLI entrypoint: `orgbuddy-api`."""
    uvicorn.run("organizational_rag.api.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
