import json
from datetime import date
from pathlib import Path

import pytest

from conftest import SUBSCRIBERS
from mailroom.errors import StopError
from mailroom.issue import Issue
from mailroom.plan import COMPANY_ADDRESS, UNSUBSCRIBE_URL, build_plan, check_plan, read_plan, write_plan
from mailroom.subscribers import read_subscribers

RUN_DATE = date(2026, 12, 7)


def plan_for(issue: Issue):
    return build_plan(issue, read_subscribers(SUBSCRIBERS).subscribers, RUN_DATE)


def test_the_plan_has_one_email_per_subscriber(issue_01: Issue) -> None:
    assert len(plan_for(issue_01).emails) == 24


def test_the_first_email_greets_ayesha(issue_01: Issue) -> None:
    first = plan_for(issue_01).emails[0]
    assert first.to == "ayesha.khan@example.com"
    assert "Hi Ayesha," in first.text


def test_every_placeholder_is_filled(issue_01: Issue) -> None:
    plan = plan_for(issue_01)
    assert all("{{" not in email.text for email in plan.emails)
    assert COMPANY_ADDRESS in plan.emails[0].text
    assert UNSUBSCRIBE_URL in plan.emails[0].text
    assert check_plan(plan) == []


def test_the_run_date_is_written_as_text_and_read_back_as_a_date(issue_01: Issue, tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    write_plan(plan_for(issue_01), path)
    assert json.loads(path.read_text(encoding="utf-8"))["run_date"] == "2026-12-07"
    assert read_plan(path).run_date == RUN_DATE


def test_a_subject_edited_to_60_characters_in_the_file_is_caught(issue_01: Issue, tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    write_plan(plan_for(issue_01), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["emails"][3]["subject"] = "S" * 60
    path.write_text(json.dumps(data), encoding="utf-8")
    [problem] = check_plan(read_plan(path))
    assert (problem.where, problem.field) == ("email 4", "subject")


def test_a_plan_with_a_broken_shape_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text('{"issue": "x", "run_date": "soon", "emails": []}', encoding="utf-8")
    with pytest.raises(StopError, match="not a valid plan"):
        read_plan(path)


def test_a_gmail_address_in_the_plan_is_caught(issue_01: Issue) -> None:
    plan = plan_for(issue_01)
    plan.emails[0].to = "sara.ali@gmail.com"
    assert [p.field for p in check_plan(plan)] == ["to"]
