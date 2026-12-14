import json

from mailroom.guard import guard


def hook(tool_name: str, **tool_input: object) -> str:
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_input": tool_input})


def test_a_gmail_recipient_is_refused_with_a_reason() -> None:
    [reason] = guard(hook("mcp__resend__send-email", to="sara.ali@gmail.com", subject="Hi"))
    assert "sara.ali@gmail.com is not a practice address" in reason


def test_a_practice_address_is_let_through() -> None:
    assert guard(hook("mcp__resend__send-email", to="delivered@resend.dev")) == []


def test_another_tool_is_let_through() -> None:
    assert guard(hook("Write", file_path="campaigns/a.md", content="to: sara.ali@gmail.com")) == []


def test_cc_and_bcc_are_checked_too() -> None:
    assert len(guard(hook("send-email", to="delivered@resend.dev", cc=["x@gmail.com"], bcc="y@yahoo.com"))) == 2


def test_one_bad_address_in_a_batch_is_refused() -> None:
    emails = [{"to": "delivered@resend.dev"}, {"to": ["ok@example.com", "bad@gmail.com"]}]
    [reason] = guard(hook("mcp__resend__send-batch-emails", emails=emails))
    assert "bad@gmail.com" in reason


def test_a_send_with_no_recipient_is_refused() -> None:
    assert guard(hook("send-email", subject="Hi")) != []


def test_input_that_is_not_json_is_refused() -> None:
    assert guard("not json") != []


def test_a_named_practice_address_is_let_through() -> None:
    assert guard(hook("mcp__resend__send-email", to="Ayesha Khan <ayesha.khan@example.com>")) == []


def test_a_named_gmail_address_is_refused() -> None:
    [reason] = guard(hook("mcp__resend__send-email", to="Sara Ali <sara.ali@gmail.com>"))
    assert "sara.ali@gmail.com" in reason


def test_the_address_inside_the_brackets_is_the_one_judged() -> None:
    assert guard(hook("send-email", to="delivered@resend.dev <sara.ali@gmail.com>")) != []
