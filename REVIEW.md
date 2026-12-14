# What a reviewer checks in Mailroom

Taken from AGENTS.md. The rules no test can catch come first: read the diff for these.

## Rules no test can catch

1. **Expected answers never changed to make a test pass.** Read the test diff: did an expected number,
   string or count change in the same pull request as the code it tests? Ask why.
2. **No real people's addresses.** Every address in code, tests, data and issues is @example.com or
   @resend.dev.
3. **Data from outside goes through a model** before any code uses it: CSV files, plan.json,
   sent.json, hook input. Look for new `json.loads`, `csv.reader` or `open()` that skip it.
4. **Our own rules check meaning**, separate from the model: a new rule about what a value means
   belongs in our code, not squeezed into a field's shape.
5. **One module per job, and only the commands module prints.** A new job gets its own module.
6. **Sending stays safe.** Both guards still run before any request (localhost only, practice
   recipients only). The key and the address come from the environment, never from code.
7. **Retries are only for what can succeed later.** A 4xx is never retried. Every send carries an
   idempotency key.
8. **A user's mistake is one plain sentence**, with exit 2, never a traceback.
9. **The pull request shows its evidence**: real pytest, pyright and mailroom check output, not "done".
10. **New Python the learner has not reached yet** (see How I learn in AGENTS.md) is named, not slipped in.

## Rules the checks already enforce

Say so only if a check was skipped or weakened:

- `uv run pytest` passes, one test per behavior, named for the behavior.
- `uv run pyright` is clean, with no `Any` and no ignore comments.
- `uv run mailroom check issues/*.md` passes: subject ≤ 50 and preview ≤ 90 by `len()`, the preview
  does not repeat the subject, `{{first_name}}` greeting, exactly one https:// link to kettlebird.example, the footer.
- Today's date is read only in the commands module.
