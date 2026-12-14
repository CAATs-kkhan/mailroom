from datetime import date

from conftest import SUBSCRIBERS
from mailroom.report import SentLog, SentRecord, summarize
from mailroom.subscribers import read_subscribers


def log_for_everyone(failed_to: str | None = None) -> SentLog:
    records = [
        SentRecord(to=s.email, group=s.group, id=None, error="422") if s.email == failed_to
        else SentRecord(to=s.email, group=s.group, id=f"e_{n}")
        for n, s in enumerate(read_subscribers(SUBSCRIBERS).subscribers)
    ]
    return SentLog(issue="issue-01", run_date=date(2026, 12, 7), emails=records)


def test_after_a_send_to_all_24_each_group_got_8_and_nothing_failed() -> None:
    report = summarize(log_for_everyone())
    assert report.per_group == {"tea-curious": 8, "gift-buyers": 8, "daily-drinkers": 8}
    assert report.failures == []


def test_a_failure_is_listed_and_not_counted() -> None:
    report = summarize(log_for_everyone(failed_to="ayesha.khan@example.com"))
    assert report.per_group["tea-curious"] == 7
    assert [r.to for r in report.failures] == ["ayesha.khan@example.com"]
