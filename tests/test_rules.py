from typing import Any

import pytest

from experiment.rules import report


def made_up(approach: str, fault: str, seed: int = 1, **values: Any) -> dict[str, Any]:
    outcome = {"lost": values.pop("lost", 0), "doubled": values.pop("doubled", 0)}
    return {"approach": approach, "fault": fault, "seed": seed, "outcome": outcome, "valid": True, **values}


def verdicts(runs: list[dict[str, Any]]) -> list[str]:
    return [line.split(" | ")[2] for line in report(runs).splitlines()[2:]]


def test_a_claim_must_hold_in_every_run() -> None:
    good = [made_up("answer-first", "crashes", lost=90), made_up("inbox", "crashes")]
    assert verdicts(good)[0] == "yes"
    second = [made_up("answer-first", "crashes", 2, lost=90), made_up("inbox", "crashes", 2, lost=1)]
    assert verdicts(good + second)[0] == "**no**"


def test_the_limits() -> None:
    def slow(seconds: float) -> str:
        return verdicts([made_up("inbox", "slow-work", answer_p99_in_fault=seconds)])[2]

    def blocked(seconds: float) -> str:
        none = made_up("inbox", "none", finish_p99=0.3)
        return verdicts([none, made_up("inbox", "bad-events", finish_p99=seconds)])[4]

    assert (slow(0.249), slow(0.25)) == ("yes", "**no**")
    assert (blocked(0.6), blocked(0.61)) == ("yes", "**no**")


def test_missing_and_repeated_runs() -> None:
    assert verdicts([]) == ["not run"] * 8
    with pytest.raises(ValueError, match="twice"):
        report([made_up("inbox", "none"), made_up("inbox", "none")])
    with pytest.raises(ValueError, match="do not count"):
        report([made_up("inbox", "none", valid=False)])


def test_emails_must_not_be_missing() -> None:
    def email(approach: str, twice: int, missing: int = 0) -> dict[str, Any]:
        return made_up(approach, "emails", twice=twice, missing=missing)

    assert verdicts([email("without-id", 20), email("with-id", 0)])[7] == "yes"
    assert verdicts([email("without-id", 20), email("with-id", 0, missing=1)])[7] == "**no**"
    assert verdicts([email("without-id", 0), email("with-id", 0)])[7] == "**no**"
