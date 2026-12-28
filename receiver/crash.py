"""Named places in the code where the experiment can kill the process."""

import os

POINTS: dict[str, tuple[str, ...]] = {
    "work-first": (
        "work started, nothing saved",
        "work saved, not answered",
    ),
    "answer-first": (
        "received, not answered",
        "answered, work not saved",
        "answered, work saved",
    ),
    "check-first": (
        "work started, nothing saved",
        "work saved, ID not saved",
        "ID saved, not answered",
    ),
    "inbox": (
        "received, not in the inbox",
        "in the inbox, not answered",
        "claimed by the worker",
        "work done, not committed",
        "work committed",
    ),
}

CRASHED = 137


def crash_point(name: str, event_id: str) -> None:
    """Die here if the experiment asked for it.

    os._exit stops the process at once, like `kill -9`: no cleanup code runs.
    """
    if os.environ.get("CRASH_AT") == name and os.environ.get("CRASH_EVENT") == event_id:
        os._exit(CRASHED)
