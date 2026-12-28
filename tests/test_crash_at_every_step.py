"""Experiment 1. The expected outcomes are the predictions in docs/method.md and docs/faults.md."""

import pytest

from experiment.steps import crash_at_step
from receiver.crash import POINTS
from receiver.loop import run

BROKEN = {
    ("work-first", "work saved, not answered"): (0, 1),
    ("answer-first", "answered, work not saved"): (1, 0),
    ("check-first", "work saved, ID not saved"): (0, 1),
}
STEPS = [(approach, step) for approach, steps in POINTS.items() for step in steps]


@pytest.mark.parametrize(("approach", "step"), STEPS)
def test_crash(database_url: str, approach: str, step: str) -> None:
    outcome = run(crash_at_step(database_url, approach, step))
    assert outcome.never_accepted == 0
    assert (outcome.lost, outcome.doubled) == BROKEN.get((approach, step), (0, 0))
