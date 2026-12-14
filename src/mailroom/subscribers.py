"""Reading subscribers: the model checks each field's shape, our own rules check the meaning."""

import csv
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError

from mailroom.dates import joined_between
from mailroom.errors import Problem, StopError
from mailroom.recipients import subscriber_address_problem

Group = Literal["tea-curious", "gift-buyers", "daily-drinkers"]
GROUPS: tuple[Group, ...] = ("tea-curious", "gift-buyers", "daily-drinkers")
COLUMNS: tuple[str, ...] = ("first_name", "last_name", "email", "group", "joined_on", "consent")


class Subscriber(BaseModel):
    """One subscriber. Only the shape of each field is checked here."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    first_name: str = Field(min_length=1)
    last_name: str
    email: EmailStr
    group: Group
    joined_on: date
    consent: str = Field(min_length=1)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass
class ReadResult:
    """The subscribers that passed every check, and every problem found on the way."""

    subscribers: list[Subscriber] = field(default_factory=lambda: [])
    problems: list[Problem] = field(default_factory=lambda: [])


def read_subscribers(path: Path, run_date: date | None = None) -> ReadResult:
    """Read a subscriber CSV file.

    A missing file or wrong columns stop everything (StopError). A bad row is reported with
    its row number and field, and reading carries on. Rows are numbered as in the file: the
    header is row 1. With a run date, anyone who joined after it is a problem too.
    """
    if not path.is_file():
        raise StopError(f"There is no subscriber file at {path}.")

    result = ReadResult()
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        found = reader.fieldnames or []
        missing = [column for column in COLUMNS if column not in found]
        if missing:
            raise StopError(
                f"{path} has the wrong columns: {', '.join(missing)} missing. "
                f"Expected: {','.join(COLUMNS)}."
            )

        for row_number, row in enumerate(reader, start=2):
            values = {column: row.get(column) or "" for column in COLUMNS}
            who = f"{values['first_name']} {values['last_name']}".strip()
            try:
                subscriber = Subscriber.model_validate(values)
            except ValidationError as error:
                for detail in error.errors():
                    result.problems.append(
                        Problem(
                            where=f"row {row_number}",
                            field=str(detail["loc"][0]),
                            message=f"{detail['msg']} (got {detail['input']!r})",
                            who=who,
                        )
                    )
                continue

            meaning = meaning_problems(subscriber, row_number, run_date)
            if meaning:
                result.problems.extend(meaning)
            else:
                result.subscribers.append(subscriber)
    return result


def meaning_problems(subscriber: Subscriber, row_number: int, run_date: date | None) -> list[Problem]:
    """Our own rules, which the model cannot know: the address is ours, and nobody joined in the future."""
    problems: list[Problem] = []
    where, who = f"row {row_number}", subscriber.full_name
    address = subscriber_address_problem(subscriber.email)
    if address:
        problems.append(Problem(where, "email", address, who))
    if run_date is not None and subscriber.joined_on > run_date:
        problems.append(
            Problem(where, "joined_on", f"{subscriber.joined_on} is after the run date {run_date}", who)
        )
    return problems


def count_by_group(subscribers: list[Subscriber]) -> dict[Group, int]:
    """How many subscribers are in each group, with every group listed, even when it has none."""
    counts: dict[Group, int] = {group: 0 for group in GROUPS}
    for subscriber in subscribers:
        counts[subscriber.group] += 1
    return counts


def count_with_consent(subscribers: list[Subscriber]) -> int:
    return sum(1 for subscriber in subscribers if subscriber.consent)


def joined_in_window(subscribers: list[Subscriber], start: date, run_date: date) -> list[Subscriber]:
    """Everyone who joined from start to run_date, both included."""
    return [s for s in subscribers if joined_between(s.joined_on, start, run_date)]
