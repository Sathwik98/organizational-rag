"""Purge all data from Neo4j (graph) and Pinecone (vector store).

Usage:
    uv run python scripts/purge_stores.py
    uv run python scripts/purge_stores.py --yes   # skip confirmation prompt

WARNING: This is irreversible. All nodes, relationships, and vectors are deleted.
"""

from __future__ import annotations

import argparse
import sys
import ssl

# Patch httpcore SSL verification (same issue as in PineconeProvider)
import httpcore._backends.sync

_orig_start_tls = httpcore._backends.sync.SyncStream.start_tls


def _patched_start_tls(self, *args, **kwargs):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    kwargs["ssl_context"] = ctx
    return _orig_start_tls(self, *args, **kwargs)


httpcore._backends.sync.SyncStream.start_tls = _patched_start_tls

from neo4j import GraphDatabase
from pinecone import Pinecone

from organizational_rag.config import settings


def _purge_neo4j() -> int:
    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    with driver.session() as session:
        result = session.run("MATCH (n) DETACH DELETE n")
        summary = result.consume()
        nodes_deleted = summary.counters.nodes_deleted
        rels_deleted = summary.counters.relationships_deleted
    driver.close()
    print(f"  Neo4j: deleted {nodes_deleted} nodes, {rels_deleted} relationships.")
    return nodes_deleted


def _purge_pinecone() -> None:
    client = Pinecone(api_key=settings.pinecone_api_key)
    kwargs: dict = {}
    if settings.pinecone_host:
        kwargs["host"] = settings.pinecone_host
    index = client.Index(settings.pinecone_index_name, **kwargs)
    index.delete(delete_all=True, namespace="default")
    print(f"  Pinecone: deleted all vectors in index '{settings.pinecone_index_name}' (namespace=default).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Purge Neo4j and Pinecone stores.")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt.")
    args = parser.parse_args()

    print("This will permanently delete ALL data from:")
    print(f"  Neo4j  : {settings.neo4j_uri}")
    print(f"  Pinecone: index '{settings.pinecone_index_name}'")
    print()

    if not args.yes:
        answer = input("Type 'yes' to confirm: ").strip().lower()
        if answer != "yes":
            print("Aborted.")
            sys.exit(0)

    print("\nPurging...")
    _purge_neo4j()
    _purge_pinecone()
    print("\nDone.")


if __name__ == "__main__":
    main()
