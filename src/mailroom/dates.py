"""Send dates and date windows. Today's date is never read here: the run date is passed in."""

from datetime import date, timedelta


def window_start(run_date: date, days: int) -> date:
    """The first day that still counts as "the last N days".

    Decision: the window includes both ends. With 30 days and the run date 2026-11-20,
    someone who joined on 2026-10-21 counts, and someone who joined on 2026-10-20 does not.
    """
    return run_date - timedelta(days=days)


def joined_between(joined_on: date, start: date, run_date: date) -> bool:
    """True when joined_on is from start to run_date, both included."""
    return start <= joined_on <= run_date


def first_monday(year: int, month: int) -> date:
    """The first Monday of a month."""
    first = date(year, month, 1)
    days_until_monday = (0 - first.weekday()) % 7  # Monday is weekday 0
    return first + timedelta(days=days_until_monday)


def next_send(run_date: date) -> date:
    """The newsletter goes out on the first Monday of the month after the run date."""
    if run_date.month == 12:
        return first_monday(run_date.year + 1, 1)
    return first_monday(run_date.year, run_date.month + 1)
