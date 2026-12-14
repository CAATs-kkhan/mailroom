from mailroom.issue import Issue


def test_issue_01_has_one_link_to_the_steep_club(issue_01: Issue) -> None:
    assert [link.url for link in issue_01.links] == ["https://kettlebird.example/steep-club"]


def test_issue_01_knows_its_subject_and_preview(issue_01: Issue) -> None:
    assert issue_01.subject == "The Steep Club opens Monday"
    assert issue_01.preview is not None and issue_01.preview.startswith("Your monthly tea box")


def test_personalize_greets_ayesha(issue_01: Issue) -> None:
    assert "Hi Ayesha," in issue_01.personalize("Ayesha")


def test_personalize_leaves_the_unsubscribe_placeholder(issue_01: Issue) -> None:
    text = issue_01.personalize("Ayesha")
    assert "{{first_name}}" not in text
    assert "{{unsubscribe_url}}" in text


def test_the_body_does_not_include_the_subject_line(issue_01: Issue) -> None:
    assert "Subject:" not in issue_01.body
    assert issue_01.body.startswith("Hi {{first_name}},")
