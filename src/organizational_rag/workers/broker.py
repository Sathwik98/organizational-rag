"""Dramatiq broker setup and worker entrypoint."""

from __future__ import annotations

import dramatiq
from dramatiq.brokers.redis import RedisBroker

from organizational_rag.config import settings

# ---- Broker ---------------------------------------------------------------
# RedisBroker already includes standard middleware such as Retries/TimeLimit.
# Actor-level settings control our retry and time-limit behavior.
redis_broker = RedisBroker(url=settings.redis_url)

dramatiq.set_broker(redis_broker)


# ---- Worker entrypoint ----------------------------------------------------
def main() -> None:
    """CLI entrypoint: `orgbuddy-worker`.

    Starts the Dramatiq worker process that consumes ingestion jobs.
    Import actors here so they are registered with the broker.
    """
    import organizational_rag.workers.actors  # noqa: F401 — registers actors
    from dramatiq.cli import main as dramatiq_main

    dramatiq_main()
