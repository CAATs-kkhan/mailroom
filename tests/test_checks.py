"""My cases and their expected answers. Never change an answer to make a test pass."""

from mailroom.checks import check_footer, check_greeting, check_issue, check_links, check_preview, check_subject
from mailroom.issue import Issue


def with_subject(issue_text: str, subject_line: str | None) -> Issue:
    lines = issue_text.splitlines()
    if subject_line is None:
        lines = lines[1:]
    else:
        lines[0] = subject_line
    return Issue("\n".join(lines) + "\n")


# ---- rule 1: the subject ----


def test_a_short_subject_has_no_problems(issue_01_text: str) -> None:
    assert check_subject(with_subject(issue_01_text, "Subject: The Steep Club opens Monday")) == []


def test_a_subject_of_exactly_50_characters_is_fine(issue_01_text: str) -> None:
    subject = "Your Steep Club box ships on Monday with new teas."
    assert len(subject) == 50
    assert check_subject(with_subject(issue_01_text, f"Subject: {subject}")) == []


def test_a_subject_of_51_characters_is_too_long(issue_01_text: str) -> None:
    subject = "Your Steep Club box ships on Monday with fresh teas"
    assert len(subject) == 51
    [problem] = check_subject(with_subject(issue_01_text, f"Subject: {subject}"))
    assert "51 characters" in problem.message


def test_an_empty_subject_is_a_problem(issue_01_text: str) -> None:
    [problem] = check_subject(with_subject(issue_01_text, "Subject:"))
    assert "empty" in problem.message


def test_a_subject_of_only_spaces_is_empty(issue_01_text: str) -> None:
    [problem] = check_subject(with_subject(issue_01_text, "Subject:     "))
    assert "empty" in problem.message


def test_an_issue_with_no_subject_line_is_a_problem(issue_01_text: str) -> None:
    [problem] = check_subject(with_subject(issue_01_text, None))
    assert "no Subject line" in problem.message


def test_the_steep_club_box_subject_of_56_characters_is_too_long(issue_01_text: str) -> None:
    subject = "Your first Steep Club box ships Monday, and it is lovely"
    [problem] = check_subject(with_subject(issue_01_text, f"Subject: {subject}"))
    assert "56 characters" in problem.message


# ---- decision: a character is what Python's len() counts ----


def test_the_emoji_subject_counts_what_len_counts() -> None:
    subject = "👍🏽 Thanks for joining"
    assert len(subject) == 21  # a reader sees 20: the thumb and its skin tone are 2 code points


def test_an_emoji_subject_of_len_50_passes_and_len_51_fails(issue_01_text: str) -> None:
    fifty = "👍🏽 Thanks for joining" + "x" * 29
    assert len(fifty) == 50
    assert check_subject(with_subject(issue_01_text, f"Subject: {fifty}")) == []
    assert len(check_subject(with_subject(issue_01_text, f"Subject: {fifty}x"))) == 1


# ---- rules 2 to 5 ----


def test_issue_01_has_no_problems(issue_01: Issue) -> None:
    assert check_issue(issue_01) == []


def test_a_preview_of_91_characters_is_one_problem(issue_01_text: str) -> None:
    preview = "P" * 91
    lines = issue_01_text.splitlines()
    lines[1] = f"Preview: {preview}"
    problems = check_issue(Issue("\n".join(lines)))
    assert [(p.field, p.where) for p in problems] == [("preview", "line 2")]


def test_a_preview_of_90_characters_is_fine(issue_01_text: str) -> None:
    lines = issue_01_text.splitlines()
    lines[1] = "Preview: " + "P" * 90
    assert check_preview(Issue("\n".join(lines))) == []


def test_a_preview_that_repeats_the_subject_is_one_problem(issue_01_text: str) -> None:
    lines = issue_01_text.splitlines()
    lines[1] = "Preview: The Steep Club opens Monday"
    [problem] = check_preview(Issue("\n".join(lines)))
    assert "repeats the subject" in problem.message


def test_no_first_name_in_the_body_is_one_problem(issue_01_text: str) -> None:
    problems = check_issue(Issue(issue_01_text.replace("Hi {{first_name}},", "Hi there,")))
    assert [p.field for p in problems] == ["greeting"]


def test_a_greeting_with_first_name_is_fine(issue_01: Issue) -> None:
    assert check_greeting(issue_01) == []


def test_two_https_links_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.replace("Steep well,", "[Shop](https://kettlebird.example/shop)\n\nSteep well,")
    problems = check_issue(Issue(text))
    assert [p.field for p in problems] == ["link"]
    assert "2 links" in problems[0].message


def test_two_links_one_of_them_http_is_two_problems(issue_01_text: str) -> None:
    text = issue_01_text.replace("Steep well,", "[Shop](http://kettlebird.example/shop)\n\nSteep well,")
    problems = check_links(Issue(text))
    assert len(problems) == 2


def test_one_http_link_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.replace("https://kettlebird.example/steep-club", "http://kettlebird.example/steep-club")
    [problem] = check_issue(Issue(text))
    assert "not an https:// link" in problem.message


def test_no_link_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.replace("[Join The Steep Club](https://kettlebird.example/steep-club)", "")
    [problem] = check_issue(Issue(text))
    assert "no link" in problem.message


def test_the_unsubscribe_placeholder_is_not_a_link(issue_01: Issue) -> None:
    assert all("unsubscribe" not in link.url for link in issue_01.links)


def test_no_footer_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.split("You're getting this because")[0]
    problems = check_issue(Issue(text))
    assert [p.field for p in problems] == ["footer"]


def test_a_footer_in_the_middle_does_not_count(issue_01_text: str) -> None:
    assert check_footer(Issue(issue_01_text + "\nP.S. One more thing.\n")) != []


def test_no_footer_and_no_greeting_are_two_problems(issue_01_text: str) -> None:
    text = issue_01_text.split("You're getting this because")[0].replace("Hi {{first_name}},", "Hello,")
    problems = check_issue(Issue(text))
    assert sorted(p.field for p in problems) == ["footer", "greeting"]


def test_each_problem_names_its_line(issue_01_text: str) -> None:
    text = issue_01_text.replace("https://kettlebird.example/steep-club", "http://kettlebird.example/steep-club")
    [problem] = check_issue(Issue(text))
    assert problem.where == "line 10"


# ---- step 24: the test that would have caught issue-02 ----


def test_a_link_to_a_misspelled_domain_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.replace("https://kettlebird.example/", "https://ketlebird.example/")
    [problem] = check_issue(Issue(text))
    assert (problem.field, problem.where) == ("link", "line 10")
    assert "ketlebird.example" in problem.message


def test_a_link_to_another_site_is_one_problem(issue_01_text: str) -> None:
    text = issue_01_text.replace("https://kettlebird.example/steep-club", "https://shop.example.com/steep-club")
    assert [p.field for p in check_links(Issue(text))] == ["link"]


def test_a_link_to_our_own_site_is_fine(issue_01: Issue) -> None:
    assert check_links(issue_01) == []
