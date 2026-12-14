"""The commands as a user runs them: what they print, and their exit codes."""

import io
import json
import re
import sys
from pathlib import Path

import pytest

from conftest import ISSUE_01, NEW_SIGNUPS, ROOT, SUBSCRIBERS
from mailroom.commands import main


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def test_subscribers_prints_the_total_and_each_group(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "subscribers", "--subscribers", str(SUBSCRIBERS))
    assert code == 0
    assert "24 subscribers" in out and "tea-curious: 8" in out


def test_next_send_prints_the_first_monday(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "next-send", "--run-date", "2026-11-20")[1].strip() == "2026-12-07"


def test_check_prints_ok_and_exits_0_for_issue_01(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "check", str(ISSUE_01))
    assert code == 0 and out.strip().endswith("OK")


def test_check_prints_every_problem_and_exits_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    broken = tmp_path / "broken.md"
    text = ISSUE_01.read_text(encoding="utf-8").replace("Hi {{first_name}},", "Hello,")
    broken.write_text(text.split("You're getting")[0], encoding="utf-8")
    code, out, _ = run(capsys, "check", str(broken))
    assert code == 1
    assert len(out.strip().splitlines()) == 2


def test_import_reports_six_problems_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "import", str(NEW_SIGNUPS), "--run-date", "2026-11-20")
    assert code == 1
    assert out.count("rejected") == 6
    assert "2 accepted, 6 problems" in out


def test_import_strict_stops_at_the_first_problem(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "import", str(NEW_SIGNUPS), "--run-date", "2026-11-20", "--strict")
    assert code == 1
    assert "row 3" in out and "row 4" not in out


def test_a_missing_file_is_one_sentence_with_exit_2(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, out, err = run(capsys, "import", str(tmp_path / "nope.csv"))
    assert code == 2
    assert out == ""
    assert "Traceback" not in err and len(err.strip().splitlines()) == 1


def test_a_dry_run_writes_the_plan_and_sends_nothing(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code, out, _ = run(
        capsys, "send", str(ISSUE_01), "--dry-run", "--run-date", "2026-12-07", "--subscribers", str(SUBSCRIBERS)
    )
    assert code == 0
    plan = json.loads((tmp_path / "outbox" / "plan.json").read_text(encoding="utf-8"))
    assert len(plan["emails"]) == 24 and plan["run_date"] == "2026-12-07"


def test_an_issue_that_fails_the_check_writes_no_plan(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = tmp_path / "broken.md"
    broken.write_text(ISSUE_01.read_text(encoding="utf-8").replace("Hi {{first_name}},", "Hello,"), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    code, _, _ = run(capsys, "send", str(broken), "--dry-run", "--subscribers", str(SUBSCRIBERS))
    assert code == 1
    assert not (tmp_path / "outbox" / "plan.json").exists()


def test_sending_refuses_the_real_service(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RESEND_API_URL", "https://api.resend.com")
    code, _, err = run(capsys, "send", str(ISSUE_01), "--run-date", "2026-12-07", "--subscribers", str(SUBSCRIBERS))
    assert code == 2
    assert "not the practice server" in err


def test_guard_exits_2_for_gmail_and_0_for_a_practice_address(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    gmail = {"tool_name": "mcp__resend__send-email", "tool_input": {"to": "sara.ali@gmail.com"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(gmail)))
    code, _, err = run(capsys, "guard")
    assert code == 2 and "sara.ali@gmail.com" in err

    practice = {"tool_name": "mcp__resend__send-email", "tool_input": {"to": "delivered@resend.dev"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(practice)))
    assert run(capsys, "guard")[0] == 0


def test_only_the_commands_module_prints() -> None:
    printing = [
        path.name
        for path in (ROOT / "src" / "mailroom").glob("*.py")
        if path.name != "commands.py" and re.search(r"\bprint\(", path.read_text(encoding="utf-8"))
    ]
    assert printing == []


def test_only_the_commands_module_reads_todays_date() -> None:
    reading = [
        path.name
        for path in (ROOT / "src" / "mailroom").glob("*.py")
        if path.name != "commands.py" and re.search(r"date\.today\(|datetime\.now\(", path.read_text(encoding="utf-8"))
    ]
    assert reading == []
