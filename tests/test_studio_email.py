"""Emails in the Email Studio's layout: notes around a "## Body" section. Only that section is checked."""

from mailroom.checks import check_issue
from mailroom.issue import Issue

STUDIO_EMAIL = """Subject: Find your next favourite tea
Preview: You waited. Now you can be one of our first members.

# Email 1: It's here

- **Send date:** Mon 7 Dec 2026
- **Audience group:** Whole waitlist

## Body

Hi {{first_name}},

The Steep Club is open, and you get in first.

[Join The Steep Club](https://kettlebird.example/steep-club)

Sip naturally,
The Kettlebird Tea team

You're getting this because you joined the Kettlebird Tea waitlist.
Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}

## Notes

- **Primary button:** Join The Steep Club. See also [the shop](https://kettlebird.example/shop).
"""


def test_a_studio_email_has_no_problems() -> None:
    assert check_issue(Issue(STUDIO_EMAIL)) == []


def test_the_body_is_only_the_body_section() -> None:
    issue = Issue(STUDIO_EMAIL)
    assert issue.body.startswith("Hi {{first_name}},")
    assert "## Notes" not in issue.body and "Send date" not in issue.body


def test_a_link_in_the_notes_does_not_count() -> None:
    assert len(Issue(STUDIO_EMAIL).links) == 1


def test_a_footer_only_in_the_notes_does_not_count() -> None:
    text = STUDIO_EMAIL.replace(
        "You're getting this because you joined the Kettlebird Tea waitlist.\n"
        "Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}\n\n## Notes\n",
        "## Notes\n\nYou're getting this because you joined the Kettlebird Tea waitlist.\n"
        "Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}\n",
    )
    assert [p.field for p in check_issue(Issue(text))] == ["footer"]


def test_problems_in_the_body_section_name_their_line_in_the_file() -> None:
    text = STUDIO_EMAIL.replace("https://kettlebird.example/steep-club", "http://kettlebird.example/steep-club")
    [problem] = check_issue(Issue(text))
    assert problem.where == "line 15"


def test_an_issue_without_a_body_heading_is_checked_as_before(issue_01: Issue) -> None:
    assert issue_01.body.startswith("Hi {{first_name}},")
    assert check_issue(issue_01) == []
