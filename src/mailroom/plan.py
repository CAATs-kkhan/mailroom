"""The send plan: exactly what would go out, written as JSON before anything is sent."""

import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel, EmailStr, ValidationError

from mailroom.checks import MAX_SUBJECT
from mailroom.errors import Problem, StopError
from mailroom.issue import Issue
from mailroom.recipients import recipient_problem
from mailroom.subscribers import Group, Subscriber

COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"
PLACEHOLDER = re.compile(r"\{\{[^}]*\}\}")


class PlannedEmail(BaseModel):
    to: EmailStr
    subject: str
    text: str
    group: Group | None = None


class Plan(BaseModel):
    """JSON has no dates: run_date is written as the text "2026-12-07" and read back as a date."""

    issue: str
    run_date: date
    emails: list[PlannedEmail]


def fill(issue: Issue, first_name: str) -> str:
    """The body with every placeholder filled."""
    return (
        issue.personalize(first_name)
        .replace("{{company_address}}", COMPANY_ADDRESS)
        .replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    )


def build_plan(issue: Issue, subscribers: list[Subscriber], run_date: date) -> Plan:
    """One email per subscriber. Check the issue first: an issue without a subject cannot be planned."""
    if issue.subject is None:
        raise ValueError("check the issue before planning it")
    emails = [
        PlannedEmail(to=s.email, subject=issue.subject, text=fill(issue, s.first_name), group=s.group)
        for s in subscribers
    ]
    return Plan(issue=issue.name, run_date=run_date, emails=emails)


def write_plan(plan: Plan, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")


def read_plan(path: Path) -> Plan:
    """JSON read from a file is outside data: it goes through the model before anything uses it."""
    if not path.is_file():
        raise StopError(f"There is no plan at {path}. Run mailroom send <issue> --dry-run first.")
    try:
        return Plan.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise StopError(f"{path} is not a valid plan: {where}: {first['msg']}.") from None


def check_plan(plan: Plan) -> list[Problem]:
    """Check every planned email again: the file may have been edited since it was written."""
    problems: list[Problem] = []
    for number, email in enumerate(plan.emails, start=1):
        where = f"email {number}"
        length = len(email.subject)
        if not email.subject.strip():
            problems.append(Problem(where, "subject", "the subject is empty", email.to))
        elif length > MAX_SUBJECT:
            problems.append(
                Problem(where, "subject", f"the subject is {length} characters, more than {MAX_SUBJECT}", email.to)
            )
        for part, text in (("subject", email.subject), ("text", email.text)):
            for placeholder in PLACEHOLDER.findall(text):
                problems.append(Problem(where, part, f"{placeholder} is not filled", email.to))
        recipient = recipient_problem(email.to)
        if recipient:
            problems.append(Problem(where, "to", recipient, email.to))
    return problems
