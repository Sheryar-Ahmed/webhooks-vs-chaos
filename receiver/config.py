"""Settings, read from the environment."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    database_url: str
    secret: str
    approach: str
    work_seconds: float
    """How long one job takes before its result is saved."""
    lease_seconds: float
    """How long a worker may hold an event before another worker can take it."""
    max_attempts: int
    concurrency: int


def load() -> Config:
    env = os.environ
    return Config(
        database_url=env["DATABASE_URL"],
        secret=env["WEBHOOK_SECRET"],
        approach=env.get("APPROACH", "inbox"),
        work_seconds=float(env.get("WORK_SECONDS", "0.2")),
        lease_seconds=float(env.get("LEASE_SECONDS", "30")),
        max_attempts=int(env.get("MAX_ATTEMPTS", "8")),
        concurrency=int(env.get("CONCURRENCY", "50")),
    )
