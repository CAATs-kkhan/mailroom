from datetime import date

from mailroom.dates import next_send, window_start


def test_the_30_day_window_from_20_november_starts_on_21_october() -> None:
    assert window_start(date(2026, 11, 20), 30) == date(2026, 10, 21)


def test_next_send_after_20_november_is_7_december() -> None:
    assert next_send(date(2026, 11, 20)) == date(2026, 12, 7)


def test_next_send_after_7_december_is_4_january() -> None:
    assert next_send(date(2026, 12, 7)) == date(2027, 1, 4)


def test_next_send_after_31_december_is_4_january() -> None:
    assert next_send(date(2026, 12, 31)) == date(2027, 1, 4)


def test_next_send_when_the_month_starts_on_a_monday() -> None:
    assert next_send(date(2027, 1, 20)) == date(2027, 2, 1)
