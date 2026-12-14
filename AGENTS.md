# Mailroom

Mailroom is a command-line tool for one newsletter: **Kettlebird Tea's Steep Club**. It reads the
subscribers, checks an issue, and sends it to a practice mail server. It never sends real email.

## Project rules

- Use uv for everything: `uv run mailroom ...`, `uv run pytest`, `uv run pyright`.
- Never use a real person's email address. Use @example.com, and @resend.dev for practice sends.
- Commit and push after every step.
- Behaviors first: I give the expected answers, you write them as tests, show them failing, then write the code.
- I decide the test cases and their answers. Never change an expected answer to make a test pass.
  If you think one is wrong, stop and tell me.
- Never read today's date inside the logic. Pass the run date in. Only the commands module reads it.
- When something breaks, show me the full error before changing anything.
- Subject and preview length count what Python's `len()` counts. "👍🏽 Thanks for joining" is 21.
- One module per job. Only the commands module prints.
- Every function has type hints, and pyright must be clean. No `Any`, no ignore comments.
- Pass Subscriber and Issue objects around, never raw rows or raw text.
- Data from outside goes through the model before any code uses it.
- The model checks the shape. Our own rules check the meaning.
- Report every problem with its row. No traceback for a user's mistake.
  Exit codes: 0 good, 1 problems found, 2 stopped (no file, wrong columns, bad arguments).
- JSON read from a file is outside data: it goes through a model too.
- The key and the address come from the environment (`RESEND_API_KEY`, `RESEND_API_URL`).
  Sending works only against localhost.
- Handle each status on purpose. Never retry a 4xx.
- Send with a limit on how many at once.
- Retry only what can succeed later (no connection, a timeout, a 429, a 5xx), and every send has an
  idempotency key.
- We keep httpx, not the resend SDK: the SDK never retries, reports a refused connection as a 500,
  and is sync-first. With httpx we own the async limit, the retry and the key. See docs/sdk-notes.md.
- Every change goes on a branch and arrives as a pull request.
- A pull request shows its evidence: the real output of pytest, pyright and mailroom check.
- The checks must pass before a merge.
- Reviewers read REVIEW.md.
- Undo a bad merge with a revert pull request, then add the test that would have caught it.
- Fixed rules are checked by Mailroom's code. Claude handles the judgment.

## How I learn

- I am new to Python. I have completed up to **15.10** of
  https://agentfactory.panaversity.org/building-ai-workers/programming-fundamentals/ and I update
  this number as I learn.
- Write only with what I have learned. If something new would really help, stop and tell me its
  name in one line. I decide.
- When the code uses something new, show me that piece first and ask me to predict what it does.
  Stay quiet while I guess. Then run it, and explain a line only when I ask.
