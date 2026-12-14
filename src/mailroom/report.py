"""What was sent: outbox/sent.json, and the report made from it."""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mailroom.errors import StopError
from mailroom.subscribers import GROUPS, Group


class SentRecord(BaseModel):
    to: str
    group: Group | None = None
    id: str | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class SentLog(BaseModel):
    issue: str
    run_date: date
    emails: list[SentRecord]


@dataclass
class Report:
    per_group: dict[Group, int] = field(default_factory=lambda: {group: 0 for group in GROUPS})
    failures: list[SentRecord] = field(default_factory=lambda: [])


def write_sent(log: SentLog, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(log.model_dump_json(indent=2) + "\n", encoding="utf-8")


def read_sent(path: Path) -> SentLog:
    if not path.is_file():
        raise StopError(f"There is no send log at {path}. Send an issue first.")
    try:
        return SentLog.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError:
        raise StopError(f"{path} is not a valid send log.") from None


def summarize(log: SentLog) -> Report:
    """How many emails each group got, and which failed."""
    report = Report()
    for record in log.emails:
        if not record.ok:
            report.failures.append(record)
        elif record.group is not None:
            report.per_group[record.group] += 1
    return report
