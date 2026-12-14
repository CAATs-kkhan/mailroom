# Mailroom

A small Python tool for the Steep Club newsletter. It counts subscribers, checks an issue before it
goes out, and sends it to a practice mail server. No real email is ever sent.

```
uv run mailroom --help
uv run mailroom subscribers --since-days 30 --run-date 2026-11-20
uv run mailroom next-send --run-date 2026-11-20
uv run mailroom check issues/issue-01.md
uv run mailroom import data/new-signups.csv --run-date 2026-11-20
uv run mailroom send issues/issue-01.md --dry-run --run-date 2026-12-07    # writes outbox/plan.json
uv run mailroom send --from-plan --dry-run                                  # re-checks the plan
uv run mailroom send issues/issue-01.md --run-date 2026-12-07 --latency 0.3 --at-once 5
uv run mailroom send-one issues/issue-01.md --to delivered@resend.dev
uv run mailroom get <id>
uv run mailroom report
echo '{"tool_name":"send-email","tool_input":{"to":"x@gmail.com"}}' | uv run mailroom guard   # exit 2
```

Sending needs the practice server in a second terminal: `npx emulate@0.12.3 start --service resend`.

Exit codes: 0 good, 1 problems found or a send failed, 2 stopped by a user's mistake.

Checks: `uv run pytest` and `uv run pyright`.
