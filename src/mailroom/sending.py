"""Sending to the practice mail server's REST API with httpx.

Decision: Mailroom keeps httpx, not the resend SDK. The SDK never retries, turns a refused
connection into a "500", and is sync-first. With httpx we own the async limit, the retry and
the idempotency key. See docs/sdk-notes.md.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from mailroom.plan import Plan, PlannedEmail
from mailroom.recipients import recipient_problem
from mailroom.report import SentRecord

DEFAULT_API_URL = "http://localhost:4000"
DEFAULT_API_KEY = "re_practice"
FROM_ADDRESS = "onboarding@resend.dev"
LOCAL_HOSTS: tuple[str, ...] = ("localhost", "127.0.0.1", "::1")
START_SERVER = "npx emulate@0.12.3 start --service resend"

RetryLog = Callable[[int, float, str], None]  # try number, wait in seconds, why
Sleep = Callable[[float], Awaitable[None]]


@dataclass(frozen=True)
class Settings:
    api_url: str
    api_key: str

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        """The address and the key come from the environment, never from the code."""
        return cls(
            api_url=env.get("RESEND_API_URL", DEFAULT_API_URL).rstrip("/"),
            api_key=env.get("RESEND_API_KEY", DEFAULT_API_KEY),
        )


@dataclass(frozen=True)
class RetryPolicy:
    tries: int = 3
    first_wait: float = 0.5  # then 1.0, 2.0, ...

    def wait_after(self, attempt: int) -> float:
        return self.first_wait * 2 ** (attempt - 1)


@dataclass(frozen=True)
class Sent:
    id: str
    to: str
    status_code: int


class SendError(Exception):
    """A send that failed. retryable is True only for what can succeed later."""

    def __init__(self, message: str, status: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.status = status
        self.retryable = retryable


def check_server(settings: Settings) -> None:
    """Guard 1: sending works only against the practice server on this computer."""
    host = urlparse(settings.api_url).hostname or ""
    if host not in LOCAL_HOSTS:
        raise SendError(f"Refusing to send: {settings.api_url} is not the practice server on localhost.")


def check_recipient(to: str) -> None:
    """Guard 2: only practice addresses may receive mail."""
    problem = recipient_problem(to)
    if problem:
        raise SendError(f"Refusing to send: {problem}.")


def idempotency_key(issue: str, to: str) -> str:
    """The same issue to the same person always has the same key, so a retry cannot send twice."""
    return f"{issue}:{to}"


def request_body(email: PlannedEmail) -> dict[str, object]:
    body: dict[str, object] = {"from": FROM_ADDRESS, "to": [email.to], "text": email.text}
    if email.subject:
        body["subject"] = email.subject
    return body


def server_message(response: httpx.Response) -> str:
    """The error body has statusCode, name and message. We show the message."""
    try:
        data: object = response.json()
    except ValueError:
        return response.text.strip() or response.reason_phrase
    if isinstance(data, dict) and "message" in data:
        return str(data["message"])
    return response.text.strip()


def error_for(response: httpx.Response) -> SendError:
    """Each status on purpose. Only a 429 or a 5xx may succeed later."""
    status, message = response.status_code, server_message(response)
    if status in (401, 403):
        return SendError(f"The server refused the key ({status}): {message}. Check RESEND_API_KEY.", status)
    if status == 404:
        return SendError(f"Not found (404): {message}", status)
    if status == 409:
        return SendError(f"Conflict (409): {message}", status)
    if status == 429:
        return SendError(f"Too many requests (429): {message}", status, retryable=True)
    if status >= 500:
        return SendError(f"The server failed ({status}): {message}", status, retryable=True)
    return SendError(f"The server rejected the email ({status}): {message}", status)


def not_running(settings: Settings) -> SendError:
    return SendError(
        f"Could not reach the practice server at {settings.api_url}. Is it running? Start it with: {START_SERVER}",
        retryable=True,
    )


async def send_email(
    client: httpx.AsyncClient,
    settings: Settings,
    email: PlannedEmail,
    key: str,
    *,
    latency: float = 0.0,
    retry: RetryPolicy = RetryPolicy(),
    on_retry: RetryLog | None = None,
    sleep: Sleep = asyncio.sleep,
) -> Sent:
    """POST /emails. Both guards run before any request. Retries only what can succeed later."""
    check_server(settings)
    check_recipient(email.to)
    headers = {"Authorization": f"Bearer {settings.api_key}", "Idempotency-Key": key}
    for attempt in range(1, retry.tries + 1):
        if latency:
            await sleep(latency)  # stands in for the internet
        try:
            response = await client.post(f"{settings.api_url}/emails", json=request_body(email), headers=headers)
        except httpx.TimeoutException:
            error = SendError(f"The practice server at {settings.api_url} did not answer in time.", retryable=True)
        except httpx.TransportError:
            error = not_running(settings)
        else:
            if response.status_code in (200, 201):
                data: object = response.json()
                sent_id = str(data.get("id", "")) if isinstance(data, dict) else ""
                return Sent(id=sent_id, to=email.to, status_code=response.status_code)
            error = error_for(response)
        if not error.retryable or attempt == retry.tries:
            raise error
        wait = retry.wait_after(attempt)
        if on_retry:
            on_retry(attempt, wait, str(error))
        await sleep(wait)
    raise AssertionError("unreachable: the loop always returns or raises")


async def get_email(client: httpx.AsyncClient, settings: Settings, email_id: str) -> dict[str, object]:
    """GET /emails/<id>. A 404 means the id is unknown."""
    check_server(settings)
    try:
        response = await client.get(
            f"{settings.api_url}/emails/{email_id}", headers={"Authorization": f"Bearer {settings.api_key}"}
        )
    except httpx.TransportError:
        raise not_running(settings) from None
    if response.status_code == 404:
        raise SendError(f"There is no email with the id {email_id} (404).", 404)
    if response.status_code != 200:
        raise error_for(response)
    data: object = response.json()
    if not isinstance(data, dict):
        raise SendError("The server sent something that is not an email.")
    return {str(k): v for k, v in data.items()}


async def limited[T, R](items: Sequence[T], work: Callable[[T], Awaitable[R]], at_once: int) -> list[R]:
    """Run work on every item, at most at_once at the same time. Results keep the items' order."""
    if at_once < 1:
        raise ValueError("at_once must be 1 or more")
    gate = asyncio.Semaphore(at_once)

    async def one(item: T) -> R:
        async with gate:
            return await work(item)

    return await asyncio.gather(*(one(item) for item in items))


async def send_plan(
    plan: Plan,
    settings: Settings,
    *,
    at_once: int = 1,
    latency: float = 0.0,
    retry: RetryPolicy = RetryPolicy(),
    on_retry: RetryLog | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[SentRecord]:
    """Send every planned email, at most at_once at a time. One failure does not stop the others."""
    check_server(settings)
    async with httpx.AsyncClient(transport=transport, timeout=10) as client:

        async def one(email: PlannedEmail) -> SentRecord:
            try:
                sent = await send_email(
                    client,
                    settings,
                    email,
                    idempotency_key(plan.issue, email.to),
                    latency=latency,
                    retry=retry,
                    on_retry=on_retry,
                )
            except SendError as error:
                return SentRecord(to=email.to, group=email.group, error=str(error))
            return SentRecord(to=email.to, group=email.group, id=sent.id)

        return await limited(plan.emails, one, at_once)
