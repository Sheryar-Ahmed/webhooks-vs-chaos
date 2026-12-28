"""Checks the claims in docs/faults.md and docs/order-and-emails.md.

python -m experiment.rules results/*.json
"""

import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

Runs = dict[tuple[str, str, int], dict[str, Any]]


def _count(runs: Runs, approach: str, fault: str, seed: int, what: str) -> int:
    return int(runs[approach, fault, seed]["outcome"][what])


def answering_first_loses(runs: Runs, seed: int) -> tuple[bool, str]:
    first = _count(runs, "answer-first", "crashes", seed, "lost")
    inbox = _count(runs, "inbox", "crashes", seed, "lost")
    return first >= 1 and inbox == 0, f"answer first lost {first}, inbox lost {inbox}"


def checking_first_doubles(runs: Runs, seed: int) -> tuple[bool, str]:
    check = _count(runs, "check-first", "duplicates", seed, "doubled")
    inbox = _count(runs, "inbox", "duplicates", seed, "doubled")
    return check >= 1 and inbox == 0, f"check first doubled {check}, inbox doubled {inbox}"


def inbox_answers_fast(runs: Runs, seed: int) -> tuple[bool, str]:
    seconds = float(runs["inbox", "slow-work", seed]["answer_p99_in_fault"])
    return seconds < 0.25, f"{seconds * 1000:.0f} ms"


def outage_needs_compare(runs: Runs, seed: int) -> tuple[bool, str]:
    inbox = _count(runs, "inbox", "long-outage", seed, "lost")
    both = _count(runs, "inbox-and-compare", "long-outage", seed, "lost")
    return inbox >= 1 and both == 0, f"inbox lost {inbox}, inbox and compare lost {both}"


def bad_events_do_not_block(runs: Runs, seed: int) -> tuple[bool, str]:
    without = float(runs["inbox", "none", seed]["finish_p99"])
    with_bad = float(runs["inbox", "bad-events", seed]["finish_p99"])
    return with_bad <= 2 * without, f"{without * 1000:.0f} ms without, {with_bad * 1000:.0f} ms with"


def events_can_be_old(runs: Runs, seed: int) -> tuple[bool, str]:
    trust = int(runs["trust-the-event", "wrong-order", seed]["wrong"])
    lock = int(runs["lock-then-ask", "wrong-order", seed]["wrong"])
    return trust >= 1 and lock == 0, f"trusting the event left {trust} wrong, lock then ask {lock}"


def asking_is_not_enough(runs: Runs, seed: int) -> tuple[bool, str]:
    wrong = int(runs["ask-the-sender", "wrong-order", seed]["wrong"])
    return wrong >= 1, f"{wrong} wrong"


def emails_need_an_id(runs: Runs, seed: int) -> tuple[bool, str]:
    without, with_key = (runs[name, "emails", seed] for name in ("without-id", "with-id"))
    correct = all(
        run["missing"] == run["outcome"]["lost"] == run["outcome"]["doubled"] == 0
        for run in (without, with_key)
    )
    text = f"{without['twice']} sent twice without the ID, {with_key['twice']} with it"
    return correct and without["twice"] >= 1 and with_key["twice"] == 0, text


Check = Callable[[Runs, int], tuple[bool, str]]
CLAIMS: tuple[tuple[str, tuple[str, ...], Check], ...] = (
    ("Answering before saving loses events", ("crashes",), answering_first_loses),
    ('"Have I seen this ID?" is not enough', ("duplicates",), checking_first_doubles),
    ("The inbox answers fast even when the work is slow", ("slow-work",), inbox_answers_fast),
    ("An inbox alone cannot fix a long outage", ("long-outage",), outage_needs_compare),
    ("Bad events do not hold up the others", ("none", "bad-events"), bad_events_do_not_block),
    ("An event may be out of date", ("wrong-order",), events_can_be_old),
    ("Asking without a lock is not enough", ("wrong-order",), asking_is_not_enough),
    ("Only an ID stops double emails", ("emails",), emails_need_an_id),
)


def report(all_runs: Sequence[dict[str, Any]]) -> str:
    runs: Runs = {(run["approach"], run["fault"], run["seed"]): run for run in all_runs}
    if len(runs) != len(all_runs):
        raise ValueError("the same run is there twice")
    if thrown_away := [key for key, run in runs.items() if not run["valid"]]:
        raise ValueError(f"these runs do not count: {thrown_away}")
    lines = ["| # | Claim | Holds | Every run |", "|---|---|---|---|"]
    for number, (claim, faults, check) in enumerate(CLAIMS, start=1):
        seeds = sorted({seed for _, fault, seed in runs if fault in faults})
        results = [(seed, *check(runs, seed)) for seed in seeds]
        holds = "not run" if not results else "yes" if all(held for _, held, _ in results) else "**no**"
        details = "; ".join(f"seed {seed}: {text}" for seed, _, text in results)
        lines.append(f"| {number} | {claim} | {holds} | {details} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report([run for path in sys.argv[1:] for run in json.loads(Path(path).read_text())]))
