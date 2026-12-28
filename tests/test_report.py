from experiment.report import cell, spread


def test_spread() -> None:
    assert spread([0, 0]) == "0"
    assert spread([1, 2, 6]) == "3 (1 to 6)"


def test_cell_never_hides_a_problem() -> None:
    fine = {"outcome": {"lost": 0, "doubled": 0}}
    assert cell([fine, fine]) == "correct"
    assert cell([fine, {"outcome": {"lost": 2, "doubled": 4}}]) == "lost 1 (0 to 2), doubled 2 (0 to 4)"
    assert cell([fine] * 4 + [{"outcome": {"lost": 1, "doubled": 0}}]) == "lost 0.2 (0 to 1)"
