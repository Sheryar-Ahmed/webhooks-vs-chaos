"""python -m experiment [--seeds 1 2 3] [--seconds 20] [--output results.json]

Cuts the power at random moments and counts lost and doubled events.
Needs DATABASE_URL. It clears the tables it uses.
"""

import argparse
import json
import os
import statistics
from dataclasses import asdict
from pathlib import Path

from experiment.run import crash_at_random
from receiver.crash import POINTS
from receiver.loop import run

NAMES = {"work-first": "Work first", "answer-first": "Answer first", "inbox": "Inbox"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1])
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    database_url = os.environ["DATABASE_URL"]

    runs = []
    print("| Approach | Seed | Events | Lost | Doubled | Sender gave up | Slowest 1% of answers |")
    print("|---|---|---|---|---|---|---|")
    for seed in args.seeds:
        for approach in POINTS:
            outcome, events = run(crash_at_random(database_url, approach, seed, seconds=args.seconds))
            answers = [seconds for event in events for seconds in event.answer_seconds]
            p99 = statistics.quantiles(answers, n=100)[98]
            runs.append({"approach": approach, "seed": seed, **asdict(outcome), "answer_p99_seconds": p99})
            print(
                f"| {NAMES[approach]} | {seed} | {outcome.sent} | {outcome.lost} | {outcome.doubled} "
                f"| {outcome.never_accepted} | {p99 * 1000:.0f} ms |",
                flush=True,
            )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(runs, indent=2) + "\n")


main()
