"""Sending, tested against a fake server: these tests never need the practice server."""

import asyncio
from datetime import date

import httpx
import pytest

from mailroom.plan import Plan, PlannedEmail
from mailroom.sending import (
    RetryPolicy,
    SendError,
    Settings,
    get_email,
    idempotency_key,
    limited,
    send_email,
    send_plan,
)

PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")
EMAIL = PlannedEmail(to="delivered@resend.dev", subject="The Steep Club opens Monday", text="Hi")
NO_WAIT = RetryPolicy(tries=3, first_wait=0.0)


class FakeServer:
    """Answers with the given responses in turn, and remembers every request."""

    def __init__(self, *answers: httpx.Response | Exception) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def send(server: FakeServer, email: PlannedEmail = EMAIL, settings: Settings = PRACTICE) -> str:
    async def go() -> str:
        async with httpx.AsyncClient(transport=httpx.MockTransport(server)) as client:
            sent = await send_email(client, settings, email, "issue-01:x", retry=NO_WAIT)
            return sent.id

    return asyncio.run(go())


def created(email_id: str = "e_1") -> httpx.Response:
    return httpx.Response(201, json={"id": email_id})


def failed(status: int, message: str) -> httpx.Response:
    return httpx.Response(status, json={"statusCode": status, "name": "error", "message": message})


def test_a_good_email_returns_its_id() -> None:
    assert send(FakeServer(created("e_42"))) == "e_42"


def test_the_request_is_a_post_with_the_key_in_a_header() -> None:
    server = FakeServer(created())
    send(server)
    [request] = server.requests
    assert (request.method, str(request.url)) == ("POST", "http://localhost:4000/emails")
    assert request.headers["Authorization"] == "Bearer re_practice"
    assert request.headers["Idempotency-Key"] == "issue-01:x"


def test_a_gmail_recipient_is_refused_before_any_request() -> None:
    server = FakeServer(created())
    with pytest.raises(SendError, match="not a practice address"):
        send(server, EMAIL.model_copy(update={"to": "sara.ali@gmail.com"}))
    assert server.requests == []


def test_the_real_service_is_refused_before_any_request() -> None:
    server = FakeServer(created())
    with pytest.raises(SendError, match="not the practice server"):
        send(server, settings=Settings(api_url="https://api.resend.com", api_key="re_x"))
    assert server.requests == []


def test_settings_come_from_the_environment_with_practice_defaults() -> None:
    assert Settings.from_env({}) == PRACTICE
    assert Settings.from_env({"RESEND_API_URL": "http://localhost:4999/"}).api_url == "http://localhost:4999"


def test_a_422_shows_the_servers_message_and_is_never_retried() -> None:
    server = FakeServer(failed(422, "Missing `subject` field."))
    with pytest.raises(SendError, match="Missing `subject` field"):
        send(server)
    assert len(server.requests) == 1


def test_a_401_says_the_key_was_refused_and_is_never_retried() -> None:
    server = FakeServer(failed(401, "API key is invalid"))
    with pytest.raises(SendError, match="refused the key"):
        send(server)
    assert len(server.requests) == 1


def test_no_connection_says_the_server_is_not_running_after_3_tries() -> None:
    server = FakeServer(httpx.ConnectError("refused"))
    with pytest.raises(SendError, match="npx emulate"):
        send(server)
    assert len(server.requests) == 3


def test_a_500_is_retried_and_can_succeed() -> None:
    server = FakeServer(failed(500, "oops"), created("e_7"))
    assert send(server) == "e_7"
    assert len(server.requests) == 2


def test_a_429_is_retried() -> None:
    server = FakeServer(failed(429, "slow down"), failed(429, "slow down"), created())
    send(server)
    assert len(server.requests) == 3


def test_every_retry_uses_the_same_idempotency_key() -> None:
    server = FakeServer(failed(503, "busy"), created())
    send(server)
    assert {r.headers["Idempotency-Key"] for r in server.requests} == {"issue-01:x"}


def test_waits_grow_between_tries() -> None:
    policy = RetryPolicy(tries=3, first_wait=0.5)
    assert [policy.wait_after(1), policy.wait_after(2)] == [0.5, 1.0]


def test_the_idempotency_key_is_made_from_the_issue_and_the_recipient() -> None:
    assert idempotency_key("issue-01", "a@example.com") == idempotency_key("issue-01", "a@example.com")
    assert idempotency_key("issue-01", "a@example.com") != idempotency_key("issue-01", "b@example.com")


def test_an_unknown_id_says_so() -> None:
    server = FakeServer(failed(404, "Email not found"))

    async def go() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(server)) as client:
            await get_email(client, PRACTICE, "does-not-exist")

    with pytest.raises(SendError, match="no email with the id does-not-exist"):
        asyncio.run(go())


def test_sending_at_once_keeps_the_order() -> None:
    async def slow_echo(n: int) -> int:
        await asyncio.sleep(0.01 * (5 - n % 5))
        return n

    assert asyncio.run(limited(list(range(12)), slow_echo, at_once=5)) == list(range(12))


def test_never_more_than_the_limit_run_at_once() -> None:
    running = 0
    most = 0

    async def work(n: int) -> int:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        running -= 1
        return n

    asyncio.run(limited(list(range(24)), work, at_once=5))
    assert most == 5


def test_one_failed_email_does_not_stop_the_others() -> None:
    emails = [EMAIL.model_copy(update={"to": f"p{n}@example.com"}) for n in range(3)]
    plan = Plan(issue="issue-01", run_date=date(2026, 12, 7), emails=emails)

    def answer(request: httpx.Request) -> httpx.Response:
        if b"p1@example.com" in request.content:
            return failed(422, "bad")
        return created()

    records = asyncio.run(send_plan(plan, PRACTICE, at_once=2, transport=httpx.MockTransport(answer)))
    assert [r.ok for r in records] == [True, False, True]
