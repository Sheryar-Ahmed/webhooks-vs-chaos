from payments.api import seats_at
from payments.provider import create_changes


def test_changes_of_one_customer_come_close_together_and_differ() -> None:
    events = create_changes(seed=1, seconds=20, customers=50, changes=3, within=0.1)
    assert len({event.id for event in events}) == 150
    for n in range(50):
        mine = [event for event in events if event.customer == f"cus_{n}"]
        assert len({event.seats for event in mine}) == 3
        assert mine[-1].send_at - mine[0].send_at <= 0.1
        assert seats_at(events, f"cus_{n}", mine[0].send_at) == mine[0].seats
        assert seats_at(events, f"cus_{n}", 1000) == mine[-1].seats
        assert seats_at(events, f"cus_{n}", mine[0].send_at - 0.001) is None
