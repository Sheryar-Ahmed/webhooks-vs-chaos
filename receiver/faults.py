"""Faults the experiment can switch on for a while. All of them are off by default."""

import os
import time

SLOW_WORK_SECONDS = 3.0


def _active(variable: str) -> bool:
    """The variable holds a start and an end, as seconds since 1970: "100.5:110.5"."""
    window = os.environ.get(variable)
    if not window:
        return False
    start, end = map(float, window.split(":"))
    return start <= time.time() < end


def work_seconds(normal: float) -> float:
    return SLOW_WORK_SECONDS if _active("SLOW_BETWEEN") else normal


def rejects_everything() -> bool:
    """A mistake in our own check: valid events are turned away."""
    return _active("REJECT_BETWEEN")
