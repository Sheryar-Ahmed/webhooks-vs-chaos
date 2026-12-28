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
    sender_api: str = ""
    subscriptions: str = "lock-then-ask"
    """How to handle a changed subscription. See subscriptions.py."""
    email_api: str = ""
    """No receipts are sent if this is empty."""
    email_with_key: bool = True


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
        sender_api=env.get("SENDER_API", ""),
        subscriptions=env.get("SUBSCRIPTIONS", "lock-then-ask"),
        email_api=env.get("EMAIL_API", ""),
        email_with_key=env.get("EMAIL_WITH_KEY", "yes") == "yes",
    )
