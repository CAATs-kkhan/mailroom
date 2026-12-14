"""The command line. The only module that prints, reads today's date, or reads the environment.

Exit codes: 0 all good, 1 problems found or a send failed, 2 stopped by a user's mistake.
"""

import argparse
import asyncio
import io
import os
import sys
import time
from datetime import date
from pathlib import Path

import httpx

from mailroom.checks import check_issue
from mailroom.dates import next_send, window_start
from mailroom.errors import Problem, StopError
from mailroom.guard import guard
from mailroom.issue import Issue
from mailroom.plan import PlannedEmail, build_plan, check_plan, fill, read_plan, write_plan
from mailroom.report import SentLog, read_sent, summarize, write_sent
from mailroom.sending import (
    SendError,
    Settings,
    check_server,
    get_email,
    idempotency_key,
    send_email,
    send_plan,
)
from mailroom.subscribers import (
    Subscriber,
    count_by_group,
    count_with_consent,
    joined_in_window,
    read_subscribers,
)

DEFAULT_SUBSCRIBERS = Path("data/subscribers.csv")
OUTBOX = Path("outbox")
PLAN_FILE = OUTBOX / "plan.json"
SENT_FILE = OUTBOX / "sent.json"


def iso_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2026-11-20") from None


def positive(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} must be a whole number, 1 or more")
    return int(text)


def run_date_of(args: argparse.Namespace) -> date:
    """The one place that reads today's date: when no --run-date is given."""
    given: date | None = args.run_date
    return given if given is not None else date.today()


def print_problems(problems: list[Problem], prefix: str = "") -> None:
    for problem in problems:
        print(f"{prefix}{problem}")


def load_subscribers(args: argparse.Namespace, run_date: date | None) -> tuple[list[Subscriber], int]:
    """Read the subscribers. Returns them, and 1 when any row had a problem (already printed)."""
    result = read_subscribers(args.subscribers, run_date)
    if result.problems:
        print(f"{len(result.problems)} problems in {args.subscribers}:")
        print_problems(result.problems, "  ")
    return result.subscribers, 1 if result.problems else 0


# ---- commands -------------------------------------------------------------------------------


def cmd_subscribers(args: argparse.Namespace) -> int:
    since: date | None = args.since
    since_days: int | None = args.since_days
    run_date = run_date_of(args) if since is not None or since_days is not None else None
    subscribers, status = load_subscribers(args, run_date)
    print(f"{len(subscribers)} subscribers")
    for group, count in count_by_group(subscribers).items():
        print(f"  {group}: {count}")
    print(f"{count_with_consent(subscribers)} gave consent")
    if run_date is not None:
        if since is not None:
            start = since
        elif since_days is not None:
            start = window_start(run_date, since_days)
        else:
            return status
        new = joined_in_window(subscribers, start, run_date)
        print(f"{len(new)} joined from {start} to {run_date}:")
        for subscriber in new:
            print(f"  {subscriber.full_name} ({subscriber.joined_on})")
    return status


def cmd_next_send(args: argparse.Namespace) -> int:
    print(next_send(run_date_of(args)))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    status = 0
    for path in args.issues:
        problems = check_issue(Issue.from_file(path))
        if problems:
            status = 1
            print_problems(problems, f"{path}: ")
        else:
            print(f"{path}: OK")
    return status


def cmd_import(args: argparse.Namespace) -> int:
    result = read_subscribers(args.file, run_date_of(args))
    if args.strict and result.problems:
        print(f"stopped at the first problem: {result.problems[0]}")
        return 1
    for subscriber in result.subscribers:
        print(f"accepted  {subscriber.full_name} <{subscriber.email}>")
    for problem in result.problems:
        print(f"rejected  {problem}")
    print(f"{len(result.subscribers)} accepted, {len(result.problems)} problems")
    return 1 if result.problems else 0


def cmd_send(args: argparse.Namespace) -> int:
    if args.from_plan:
        plan = read_plan(PLAN_FILE)
        problems = check_plan(plan)
        if problems:
            print(f"{PLAN_FILE} has {len(problems)} problems, nothing sent:")
            print_problems(problems, "  ")
            return 1
        print(f"{PLAN_FILE} is OK: {len(plan.emails)} emails for {plan.run_date}")
    else:
        if args.issue is None:
            raise StopError("Name the issue to send, or use --from-plan.")
        issue = Issue.from_file(args.issue)
        problems = check_issue(issue)
        if problems:
            print(f"{args.issue} fails the check, no plan written:")
            print_problems(problems, "  ")
            return 1
        run_date = run_date_of(args)
        subscribers, status = load_subscribers(args, run_date)
        if status:
            print("Fix the subscribers first, no plan written.")
            return 1
        plan = build_plan(issue, subscribers, run_date)
        write_plan(plan, PLAN_FILE)
        print(f"wrote {PLAN_FILE}: {len(plan.emails)} emails for {plan.run_date}")
    if args.dry_run:
        return 0

    settings = Settings.from_env(os.environ)
    try:
        check_server(settings)
    except SendError as error:
        print(error, file=sys.stderr)
        return 2

    def log_retry(attempt: int, wait: float, why: str) -> None:
        print(f"  retry after try {attempt}, waiting {wait:.1f}s: {why}", file=sys.stderr)

    started = time.perf_counter()
    records = asyncio.run(
        send_plan(plan, settings, at_once=args.at_once, latency=args.latency, on_retry=log_retry)
    )
    seconds = time.perf_counter() - started
    write_sent(SentLog(issue=plan.issue, run_date=plan.run_date, emails=records), SENT_FILE)
    failures = [record for record in records if not record.ok]
    for record in failures:
        print(f"failed  {record.to}: {record.error}")
    print(f"sent {len(records) - len(failures)} of {len(records)} in {seconds:.2f} seconds ({args.at_once} at once)")
    print(f"wrote {SENT_FILE}")
    return 1 if failures else 0


def cmd_send_one(args: argparse.Namespace) -> int:
    issue = Issue.from_file(args.issue)
    problems = check_issue(issue)
    if problems and args.subject is None:
        print(f"{args.issue} fails the check, nothing sent:")
        print_problems(problems, "  ")
        return 1
    subject: str = args.subject if args.subject is not None else (issue.subject or "")
    email = PlannedEmail(to=args.to, subject=subject, text=fill(issue, args.first_name))
    settings = Settings.from_env(os.environ)

    async def send_and_fetch() -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            sent = await send_email(client, settings, email, idempotency_key(issue.name, args.to))
            created = " (created)" if sent.status_code == 201 else ""
            print(f"{sent.status_code}{created}: id {sent.id}")
            found = await get_email(client, settings, sent.id)
            print(f"status: {found.get('last_event') or found.get('status') or 'unknown'}")

    try:
        asyncio.run(send_and_fetch())
    except SendError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    settings = Settings.from_env(os.environ)

    async def fetch() -> dict[str, object]:
        async with httpx.AsyncClient(timeout=10) as client:
            return await get_email(client, settings, args.id)

    try:
        found = asyncio.run(fetch())
    except SendError as error:
        print(error, file=sys.stderr)
        return 1
    for key in ("id", "to", "subject", "last_event", "created_at"):
        if key in found:
            print(f"{key}: {found[key]}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    log = read_sent(SENT_FILE)
    report = summarize(log)
    print(f"{log.issue} for {log.run_date}")
    for group, count in report.per_group.items():
        print(f"  {group}: {count}")
    if report.failures:
        print(f"{len(report.failures)} failures:")
        for record in report.failures:
            print(f"  {record.to}: {record.error}")
        return 1
    print("no failures")
    return 0


def cmd_guard(args: argparse.Namespace) -> int:
    """Exit 2 tells Claude Code to block the tool call and show Claude the reason on stderr."""
    reasons = guard(sys.stdin.read())
    if reasons:
        for reason in reasons:
            print(f"Mailroom guard refused: {reason}", file=sys.stderr)
        return 2
    return 0


# ---- the parser -----------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mailroom", description="Mailroom: the Steep Club newsletter tool.")
    commands = parser.add_subparsers(dest="command", required=True)

    def with_subscribers(command: argparse.ArgumentParser) -> None:
        command.add_argument("--subscribers", type=Path, default=DEFAULT_SUBSCRIBERS, help="the subscriber CSV file")

    def with_run_date(command: argparse.ArgumentParser) -> None:
        command.add_argument("--run-date", type=iso_date, default=None, help="the run date, default today")

    p = commands.add_parser("subscribers", help="count the subscribers, and who is new")
    with_subscribers(p)
    with_run_date(p)
    window = p.add_mutually_exclusive_group()
    window.add_argument("--since-days", type=positive, help="who joined in the last N days")
    window.add_argument("--since", type=iso_date, help="who joined on or after this date")
    p.set_defaults(run=cmd_subscribers)

    p = commands.add_parser("next-send", help="the next send date: the first Monday of next month")
    with_run_date(p)
    p.set_defaults(run=cmd_next_send)

    p = commands.add_parser("check", help="check issues against docs/email-rules.md")
    p.add_argument("issues", type=Path, nargs="+")
    p.set_defaults(run=cmd_check)

    p = commands.add_parser("import", help="check new sign-ups: accepted or rejected, with the reason")
    p.add_argument("file", type=Path)
    with_run_date(p)
    p.add_argument("--strict", action="store_true", help="stop at the first problem")
    p.set_defaults(run=cmd_import)

    p = commands.add_parser("send", help="plan an issue, then send it to the practice server")
    p.add_argument("issue", type=Path, nargs="?")
    with_subscribers(p)
    with_run_date(p)
    p.add_argument("--dry-run", action="store_true", help="write outbox/plan.json, send nothing")
    p.add_argument("--from-plan", action="store_true", help="read outbox/plan.json back and check it again")
    p.add_argument("--latency", type=float, default=0.0, help="seconds to wait before each request")
    p.add_argument("--at-once", type=positive, default=1, help="how many requests at the same time")
    p.set_defaults(run=cmd_send)

    p = commands.add_parser("send-one", help="send one email to the practice server")
    p.add_argument("issue", type=Path)
    p.add_argument("--to", required=True)
    p.add_argument("--first-name", default="Friend")
    p.add_argument("--subject", default=None, help="send with this subject instead, even an empty one")
    p.set_defaults(run=cmd_send_one)

    p = commands.add_parser("get", help="fetch one email from the practice server")
    p.add_argument("id")
    p.set_defaults(run=cmd_get)

    p = commands.add_parser("report", help="how many each group got, and any failures")
    p.set_defaults(run=cmd_report)

    p = commands.add_parser("guard", help="for a Claude Code hook: read a tool call on stdin, exit 2 to refuse")
    p.set_defaults(run=cmd_guard)
    return parser


def use_utf8_output() -> None:
    """A Windows console may default to cp1252, which cannot print an emoji subject."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except StopError as error:
        print(error, file=sys.stderr)
        return 2
