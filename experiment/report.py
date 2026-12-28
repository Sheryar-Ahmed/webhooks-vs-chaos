"""Turns the results of many runs into tables.

python -m experiment.report results/full/*.json
"""

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import mean
from typing import Any

from experiment.rules import report as claims

APPROACHES = {
    "work-first": "Work first",
    "answer-first": "Answer first",
    "check-first": "Check first",
    "inbox": "Inbox",
    "inbox-and-compare": "Inbox and compare",
}
FAULTS = {
    "none": "No fault",
    "duplicates": "Duplicates",
    "lost-answers": "Lost answers",
    "crashes": "Crashes",
    "slow-work": "Slow work",
    "long-outage": "Long outage",
    "bad-events": "Bad events",
    "our-own-mistake": "Our own mistake",
}
WORKER_TESTS = (
    ("wrong-order", "wrong", "Customers wrong, of 500"),
    ("emails", "twice", "Receipts sent twice"),
)


def spread(values: Sequence[float]) -> str:
    """The mean, with the lowest and highest run."""
    if max(values) == 0:
        return "0"
    middle = mean(values)
    # A rare problem must not be rounded down to zero.
    return f"{middle:.{1 if middle < 1 else 0}f} ({min(values):.0f} to {max(values):.0f})"


def cell(runs: Sequence[dict[str, Any]]) -> str:
    parts = []
    for what in ("lost", "doubled"):
        values = [run["outcome"][what] for run in runs]
        if max(values) > 0:
            parts.append(f"{what} {spread(values)}")
    return ", ".join(parts) or "correct"


def tables(all_runs: Sequence[dict[str, Any]]) -> str:
    def of(approach: str, fault: str) -> list[dict[str, Any]]:
        return [run for run in all_runs if run["approach"] == approach and run["fault"] == fault]

    seeds = sorted({run["seed"] for run in all_runs})
    lines = [
        f"{len(all_runs)} runs, seeds {', '.join(map(str, seeds))}. Mean, with the lowest and highest run.",
        "",
    ]
    lines += ["| Fault | " + " | ".join(APPROACHES.values()) + " |", "|---" * 6 + "|"]
    for fault, name in FAULTS.items():
        cells = [cell(of(approach, fault)) for approach in APPROACHES]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += ["", "Seconds until the slowest 1% of payments were credited, mean of the runs:", ""]
    lines += ["| Fault | " + " | ".join(APPROACHES.values()) + " |", "|---" * 6 + "|"]
    for fault, name in FAULTS.items():
        cells = [f"{mean(run['finish_p99'] for run in of(approach, fault)):.2f}" for approach in APPROACHES]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    for test, what, title in WORKER_TESTS:
        lines += ["", f"| The worker | {title} |", "|---|---|"]
        for way in dict.fromkeys(run["approach"] for run in all_runs if run["fault"] == test):
            lines.append(f"| {way} | {spread([run[what] for run in of(way, test)])} |")
    return "\n".join(lines)


if __name__ == "__main__":
    found = [run for path in sys.argv[1:] for run in json.loads(Path(path).read_text())]
    print("# Full run\n\n## Claims\n\n" + claims(found) + "\n\n## Results\n\n" + tables(found))
