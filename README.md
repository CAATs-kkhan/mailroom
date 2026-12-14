# Mailroom

Mailroom is a Python command-line tool for one newsletter, Kettlebird Tea's Steep Club. It was
built with Claude Code in the 27 steps of the Mailroom Lab (Chapters 13 to 15 of The AI Agent Factory).

## What it does

- **Counts subscribers:** the total, each group, and who joined recently.
- **Checks each issue against five rules:** subject length, preview length, the greeting, one link,
  and the footer. Every problem is reported with its line number.
- **Checks incoming data:** new sign-ups go through a data model plus its own rules, with every
  problem reported by row.
- **Sends to a practice mail server only:** never to real people. Built-in guards, safe retries and
  duplicate-proof sending keys protect it.

## How it is built

It is built the way a team works:

- Tests come first; every type check is clean.
- Every change arrives as a pull request with evidence.
- GitHub checks block bad changes, and risky code needs a code owner's approval.
- Releases are published: v1.0, v1.0.1 and v1.1.

Finally, Mailroom guards the Email Studio. Claude Code hooks call it to check every email Claude
saves and every send it attempts. Fixed rules live in tested code; Claude handles the judgment.

## Try it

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
