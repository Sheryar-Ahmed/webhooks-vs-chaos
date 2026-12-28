import time

from receiver.signature import is_valid, sign

NOW = int(time.time())
BODY = b'{"amount": 10}'
GOOD = sign("secret", "evt_1", NOW, BODY)


def test_accepts_a_correct_signature() -> None:
    assert is_valid("secret", "evt_1", str(NOW), BODY, GOOD, now=NOW)


def test_accepts_one_correct_signature_among_several() -> None:
    assert is_valid("secret", "evt_1", str(NOW), BODY, f"v1,old {GOOD}", now=NOW)


def test_rejects_anything_that_was_changed() -> None:
    assert not is_valid("other", "evt_1", str(NOW), BODY, GOOD, now=NOW)
    assert not is_valid("secret", "evt_2", str(NOW), BODY, GOOD, now=NOW)
    assert not is_valid("secret", "evt_1", str(NOW + 1), BODY, GOOD, now=NOW)
    assert not is_valid("secret", "evt_1", str(NOW), BODY + b" ", GOOD, now=NOW)


def test_rejects_old_and_missing_values() -> None:
    assert not is_valid("secret", "evt_1", str(NOW), BODY, GOOD, now=NOW + 301)
    assert not is_valid("secret", "evt_1", "", BODY, GOOD, now=NOW)
    assert not is_valid("secret", "evt_1", str(NOW), BODY, "", now=NOW)
    assert not is_valid("secret", "evt_1", str(NOW), BODY, "v1,\u00e9", now=NOW)
