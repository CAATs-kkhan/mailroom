# What the resend SDK does, and what it leaves to us

Read in resend 2.58.0 (`.venv/Lib/site-packages/resend/`).

| Question | Answer | Where |
|---|---|---|
| Where does it build the request? | `Request.make_request`: method, `{resend.api_url}{path}`, Bearer header, JSON body | `request.py:92` |
| Where does the address come from? | `api_url = os.environ.get("RESEND_API_URL", "https://api.resend.com")`, read once at import | `__init__.py:162` |
| Where does an error become an exception? | `perform` reads the status or the body's `statusCode` and calls `raise_for_code_and_type` | `request.py:51`, `exceptions.py:229` |
| What happens with no connection? | Any client exception is wrapped as `ResendError(code=500, error_type="HttpClientError")` | `request.py:126` |
| Its timeout? | 30 seconds, in the default `RequestsClient` | `http_client_requests.py:13` |
| Does it retry? | **No.** There is no retry anywhere in the package. | — |
| Idempotency key? | Sent only if you pass `options={"idempotency_key": ...}` | `request.py:84` |

## What it leaves to us

- Retrying, and deciding which failures are worth retrying. Because a refused connection is reported
  as a 500, "retry every 5xx" built on the SDK cannot tell a server that is down from a server error.
- An idempotency key on every send, so that a retry never sends twice.
- Any limit on how many requests run at once.
- Refusing to talk to anything but the practice server.

## Decision

Mailroom keeps its own httpx code (`src/mailroom/sending.py`). The SDK stays a dev dependency, so
its source can be read.

Checked against the practice server: the same idempotency key twice gives one email (both answers
carry the same id). The same key with another subject gets `409 invalid_idempotent_request`.
