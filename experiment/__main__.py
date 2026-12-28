"""Runs the approaches against the faults and counts lost and doubled events.

python -m experiment --faults crashes --seeds 1
python -m experiment --faults wrong-order emails

Needs DATABASE_URL. It clears the tables it uses.
"""

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from experiment.faults import APPROACHES, FAULTS, MAX_LATE_SHARE, run_fault
from experiment.worker_tests import WORKER_TESTS, run_worker_test
from receiver.loop import run


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--faults", nargs="+", choices=(*FAULTS, *WORKER_TESTS), default=["crashes"])
    parser.add_argument("--approaches", nargs="+", choices=APPROACHES, default=APPROACHES)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    results = []
    worker_tests: list[tuple[str, int]] = []
    print("| Fault | Approach | Seed | Events | Lost | Doubled | Answer p99 | Finish p99 | Late tries |")
    print("|---|---|---|---|---|---|---|---|---|")
    for seed in args.seeds:
        for fault in args.faults:
            if fault in WORKER_TESTS:
                worker_tests.append((fault, seed))
                continue
            for approach in args.approaches:
                result = run(run_fault(os.environ["DATABASE_URL"], approach, fault, seed))
                results.append({**asdict(result), "valid": result.valid})
                outcome = result.outcome
                print(
                    f"| {fault} | {approach} | {seed} | {outcome.sent} | {outcome.lost} | {outcome.doubled} "
                    f"| {result.answer_p99:.3f} s | {result.finish_p99:.2f} s "
                    f"| {result.late_share:.1%}{'' if result.valid else ' **THROWN AWAY**'} |",
                    flush=True,
                )
    if worker_tests:
        print("\n| Test | The worker | Seed | Result | Late tries |\n|---|---|---|---|---|")
    for fault, seed in worker_tests:
        for result in run(run_worker_test(os.environ["DATABASE_URL"], fault, seed)):
            valid = result["late_share"] < MAX_LATE_SHARE
            results.append({**result, "valid": valid})
            text = result["text"]
            late = f"{result['late_share']:.1%}{'' if valid else ' **THROWN AWAY**'}"
            print(f"| {fault} | {result['approach']} | {seed} | {text} | {late} |", flush=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2) + "\n")
    if not all(result["valid"] for result in results):
        sys.exit("The sender fell behind in at least one run, so those runs do not count.")


main()
