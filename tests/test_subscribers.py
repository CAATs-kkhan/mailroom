from datetime import date
from pathlib import Path

import pytest

from conftest import NEW_SIGNUPS, SUBSCRIBERS
from mailroom.errors import StopError
from mailroom.subscribers import (
    Subscriber,
    count_by_group,
    count_with_consent,
    joined_in_window,
    read_subscribers,
)
from mailroom.dates import window_start

RUN_DATE = date(2026, 11, 20)


def test_there_are_24_subscribers() -> None:
    assert len(read_subscribers(SUBSCRIBERS).subscribers) == 24


def test_each_group_has_8_subscribers() -> None:
    counts = count_by_group(read_subscribers(SUBSCRIBERS).subscribers)
    assert counts == {"tea-curious": 8, "gift-buyers": 8, "daily-drinkers": 8}


def test_all_24_gave_consent() -> None:
    assert count_with_consent(read_subscribers(SUBSCRIBERS).subscribers) == 24


def test_the_count_is_not_fixed_to_our_file(tmp_path: Path) -> None:
    lines = SUBSCRIBERS.read_text(encoding="utf-8").splitlines()
    copy = tmp_path / "six.csv"
    copy.write_text("\n".join(lines[:7]) + "\n", encoding="utf-8")
    assert len(read_subscribers(copy).subscribers) == 6


def test_an_empty_last_line_adds_no_subscriber(tmp_path: Path) -> None:
    copy = tmp_path / "blank-end.csv"
    copy.write_text(SUBSCRIBERS.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    result = read_subscribers(copy)
    assert len(result.subscribers) == 24
    assert result.problems == []


def test_7_joined_in_the_last_30_days_before_20_november() -> None:
    subscribers = read_subscribers(SUBSCRIBERS).subscribers
    new = joined_in_window(subscribers, window_start(RUN_DATE, 30), RUN_DATE)
    assert len(new) == 7


def test_someone_who_joined_on_21_october_counts_but_20_october_does_not() -> None:
    subscribers = read_subscribers(SUBSCRIBERS).subscribers
    names = {s.first_name for s in joined_in_window(subscribers, window_start(RUN_DATE, 30), RUN_DATE)}
    assert "Amara" in names  # 2026-10-21
    assert "Hiroshi" not in names  # 2026-10-20


def test_since_an_exact_date_counts_from_that_date() -> None:
    subscribers = read_subscribers(SUBSCRIBERS).subscribers
    assert len(joined_in_window(subscribers, date(2026, 10, 1), RUN_DATE)) == 12


def test_a_date_that_does_not_exist_is_reported_with_its_row(tmp_path: Path) -> None:
    text = SUBSCRIBERS.read_text(encoding="utf-8").replace("2026-10-15", "2026-02-30")
    copy = tmp_path / "bad-date.csv"
    copy.write_text(text, encoding="utf-8")
    result = read_subscribers(copy)
    assert len(result.subscribers) == 23
    [problem] = result.problems
    assert (problem.where, problem.field, problem.who) == ("row 25", "joined_on", "Jonas Berg")


def test_a_missing_file_stops_everything(tmp_path: Path) -> None:
    with pytest.raises(StopError, match="no subscriber file"):
        read_subscribers(tmp_path / "nope.csv")


def test_wrong_columns_stop_everything(tmp_path: Path) -> None:
    copy = tmp_path / "renamed.csv"
    copy.write_text(SUBSCRIBERS.read_text(encoding="utf-8").replace("joined_on", "joined", 1), encoding="utf-8")
    with pytest.raises(StopError, match="joined_on missing"):
        read_subscribers(copy)


def test_the_model_checks_shape_only_so_sara_and_tom_pass_it() -> None:
    sara = Subscriber.model_validate(
        {"first_name": "Sara", "last_name": "Ali", "email": "sara.ali@gmail.com", "group": "gift-buyers",
         "joined_on": "2026-11-06", "consent": "waitlist form"}
    )
    tom = Subscriber.model_validate(
        {"first_name": "Tom", "last_name": "Lee", "email": "tom.lee@example.com", "group": "daily-drinkers",
         "joined_on": "2027-01-15", "consent": "waitlist form"}
    )
    assert sara.email == "sara.ali@gmail.com"
    assert tom.joined_on == date(2027, 1, 15)


def test_new_signups_accept_only_maria_and_ines() -> None:
    result = read_subscribers(NEW_SIGNUPS, RUN_DATE)
    assert [s.first_name for s in result.subscribers] == ["Maria", "Ines"]


def test_new_signups_report_six_problems_each_with_its_row_and_field() -> None:
    result = read_subscribers(NEW_SIGNUPS, RUN_DATE)
    found = [(p.where, p.who, p.field) for p in result.problems]
    assert found == [
        ("row 3", "Omar Farooq", "email"),
        ("row 4", "Lena Weber", "consent"),
        ("row 5", "Kofi Mensah", "group"),
        ("row 6", "Hana Sato", "joined_on"),
        ("row 7", "Sara Ali", "email"),
        ("row 8", "Tom Lee", "joined_on"),
    ]


def test_gift_buyers_with_capitals_is_not_turned_into_gift_buyers() -> None:
    result = read_subscribers(NEW_SIGNUPS, RUN_DATE)
    assert "Kofi" not in [s.first_name for s in result.subscribers]


def test_full_name_joins_first_and_last_name() -> None:
    subscriber = read_subscribers(SUBSCRIBERS).subscribers[0]
    assert subscriber.full_name == "Ayesha Khan"
