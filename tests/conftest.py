from pathlib import Path

import pytest

from mailroom.issue import Issue

ROOT = Path(__file__).resolve().parent.parent
SUBSCRIBERS = ROOT / "data" / "subscribers.csv"
NEW_SIGNUPS = ROOT / "data" / "new-signups.csv"
ISSUE_01 = ROOT / "issues" / "issue-01.md"


@pytest.fixture
def issue_01_text() -> str:
    return ISSUE_01.read_text(encoding="utf-8")


@pytest.fixture
def issue_01(issue_01_text: str) -> Issue:
    return Issue(issue_01_text, name="issue-01")
