from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Shared configuration for API and worker processes."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ---- Knowledge base ---------------------------------------------------
    knowledge_base_path: str = "./knowledge_base"

    # ---- Redis / Dramatiq -------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"

    # ---- Database (job tracking) -------------------------------------------
    database_url: str = "mysql+asyncmy://orgbuddy:orgbuddy@localhost:3306/orgbuddy"

    # ---- Neo4j (graph) ----------------------------------------------------
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password"

    # ---- Pinecone (vector) ------------------------------------------------
    pinecone_api_key: str = ""
    pinecone_host: str = ""  # e.g., https://orgbuddy-xxx.svc.pinecone.io
    pinecone_environment: str = ""
    pinecone_index_name: str = "orgbuddy"

    # ---- Enrichment LLM ---------------------------------------------------
    enrichment_llm_provider: Literal["nebius", "fireworks"] = "nebius"
    nebius_api_key: str = ""
    nebius_base_url: str = "https://api.tokenfactory.nebius.com/v1/"
    nebius_model: str = "Qwen/Qwen3-32B"
    fireworks_api_key: str = ""
    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1/"
    fireworks_model: str = "accounts/fireworks/models/llama-v3p1-70b-instruct"

    # ---- Pinecone integrated inference -------------------------------------
    # Model that Pinecone uses to embed text server-side (no separate embedding call)
    pinecone_embed_model: str = "llama-text-embed-v2"  # 1024-dim, supports hybrid search
    pinecone_embed_dimension: int = 1024

    # ---- Parser -----------------------------------------------------------
    parser_backend: Literal["liteparse", "pdfplumber"] = "liteparse"

    # ---- Ingestion ---------------------------------------------------------
    chunk_size: int = 1024
    chunk_overlap: int = 128
    min_chunk_size: int = 50
    ingestion_job_ttl_seconds: int = 900  # 15-minute time limit

    # ---- Retry -------------------------------------------------------------
    max_retries: int = 3
    retry_backoff_seconds: list[int] = [60, 300, 900]  # 1min, 5min, 15min

    @property
    def raw_dir(self) -> Path:
        return Path(self.knowledge_base_path) / "raw"

    @property
    def metadata_dir(self) -> Path:
        return Path(self.knowledge_base_path) / "metadata"


settings = Settings()
