"""The rules in docs/email-rules.md, one function per rule. Each returns a list of problems.

Decision: length counts what Python's len() counts. "👍🏽 Thanks for joining" is 21, not 20.
"""

from mailroom.errors import Problem
from mailroom.issue import Issue

MAX_SUBJECT = 50
MAX_PREVIEW = 90
OUR_SITE = "kettlebird.example"  # the main link must go here: https://kettlebird.example/...
FOOTER_START = ("You're getting this because", "You’re getting this because")
FOOTER_UNSUBSCRIBE = "Unsubscribe: {{unsubscribe_url}}"


def check_subject(issue: Issue) -> list[Problem]:
    """Rule 1: a Subject line of 50 characters or fewer."""
    header = issue.headers.get("Subject")
    if header is None:
        return [Problem("line 1", "subject", "there is no Subject line")]
    if not header.value:
        return [Problem(f"line {header.line}", "subject", "the subject is empty")]
    length = len(header.value)
    if length > MAX_SUBJECT:
        return [
            Problem(f"line {header.line}", "subject", f"the subject is {length} characters, more than {MAX_SUBJECT}")
        ]
    return []


def check_preview(issue: Issue) -> list[Problem]:
    """Rule 2: a Preview line of 90 characters or fewer, which does not repeat the subject."""
    header = issue.headers.get("Preview")
    if header is None:
        return [Problem("line 2", "preview", "there is no Preview line")]
    where = f"line {header.line}"
    if not header.value:
        return [Problem(where, "preview", "the preview is empty")]
    problems: list[Problem] = []
    length = len(header.value)
    if length > MAX_PREVIEW:
        problems.append(Problem(where, "preview", f"the preview is {length} characters, more than {MAX_PREVIEW}"))
    subject = issue.subject
    if subject and header.value.casefold() == subject.casefold():
        problems.append(Problem(where, "preview", "the preview repeats the subject"))
    return problems


def check_greeting(issue: Issue) -> list[Problem]:
    """Rule 3: greet the reader with {{first_name}}."""
    if "{{first_name}}" in issue.body:
        return []
    return [Problem(f"line {issue.body_start}", "greeting", "the body never uses {{first_name}}")]


def check_links(issue: Issue) -> list[Problem]:
    """Rule 4: exactly one main link, [Button text](https://...).

    An http:// link still counts as a link, and is a problem of its own. So is a link that does
    not go to our own site (added after issue-02 linked to a misspelled domain, #3).
    """
    links = issue.links
    problems: list[Problem] = []
    if not links:
        problems.append(Problem(f"line {issue.body_start}", "link", "there is no link; there must be exactly one"))
    elif len(links) > 1:
        problems.append(
            Problem(f"line {links[1].line}", "link", f"there are {len(links)} links; there must be exactly one")
        )
    for link in links:
        if not link.url.startswith("https://"):
            problems.append(Problem(f"line {link.line}", "link", f"{link.url} is not an https:// link"))
        elif not link.url.startswith(f"https://{OUR_SITE}/"):
            problems.append(Problem(f"line {link.line}", "link", f"{link.url} does not go to our site, {OUR_SITE}"))
    return problems


def check_footer(issue: Issue) -> list[Problem]:
    """Rule 5: end with the two-line footer. Only the footer is checked, not the sign-off."""
    numbered = [(issue.body_start + i, line.strip()) for i, line in enumerate(issue.body_lines) if line.strip()]
    last_two = numbered[-2:]
    has_reason = len(last_two) == 2 and last_two[0][1].startswith(FOOTER_START)
    has_unsubscribe = bool(last_two) and FOOTER_UNSUBSCRIBE in last_two[-1][1]
    if has_reason and has_unsubscribe:
        return []
    where = f"line {numbered[-1][0]}" if numbered else f"line {issue.body_start}"
    return [
        Problem(
            where,
            "footer",
            "the issue must end with a line starting \"You're getting this because\" "
            f"and a line containing \"{FOOTER_UNSUBSCRIBE}\"",
        )
    ]


def check_issue(issue: Issue) -> list[Problem]:
    """Every rule, every problem."""
    return [
        *check_subject(issue),
        *check_preview(issue),
        *check_greeting(issue),
        *check_links(issue),
        *check_footer(issue),
    ]
