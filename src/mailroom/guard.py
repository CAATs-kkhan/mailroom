"""The guard a Claude Code hook calls before a send tool runs. It uses the one recipient rule."""

import json

from mailroom.recipients import recipient_problem

GUARDED_TOOLS: tuple[str, ...] = ("send-email", "send-batch-emails")
ADDRESS_FIELDS: tuple[str, ...] = ("to", "cc", "bcc")


def short_tool_name(tool_name: str) -> str:
    """mcp__resend__send-email and send-email are the same tool."""
    return tool_name.rsplit("__", 1)[-1]


def addresses(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def addresses_in(tool_input: dict[str, object]) -> list[str]:
    """Every to, cc and bcc address, in one email or in each email of a batch."""
    emails: list[object] = [tool_input]
    batch = tool_input.get("emails")
    if isinstance(batch, list):
        emails.extend(batch)
    found: list[str] = []
    for email in emails:
        if isinstance(email, dict):
            for name in ADDRESS_FIELDS:
                found.extend(addresses(email.get(name)))
    return found


def guard(hook_json: str) -> list[str]:
    """The reasons to refuse this tool call. An empty list means let it run.

    Decision: a tool we do not know is let through, because the guard only judges sends.
    Input we cannot read is refused: when unsure, do not send.
    """
    try:
        hook: object = json.loads(hook_json)
    except json.JSONDecodeError:
        return ["the hook's input is not valid JSON"]
    if not isinstance(hook, dict):
        return ["the hook's input is not a JSON object"]
    tool_name = str(hook.get("tool_name", ""))
    if short_tool_name(tool_name) not in GUARDED_TOOLS:
        return []
    tool_input: object = hook.get("tool_input")
    if not isinstance(tool_input, dict):
        return [f"{tool_name} has no tool_input to check"]
    found = addresses_in({str(k): v for k, v in tool_input.items()})
    if not found:
        return [f"{tool_name} names no recipient"]
    return [problem for address in found if (problem := recipient_problem(address))]
