# Test plan (written before any scored run)

**Question:** does the 900-word plugin do as well as 9.23.0 (21,000 words)?

**Arms:** `full` (9.23.0), `lite`, and `plain` (Claude with a one-paragraph prompt). Same model
(Sonnet 5.5, the model the repo's correctness set uses), same tools and flags, a fresh empty folder
per run, no user settings or connectors.

**Questions** (`problems.py`): 12 trap questions with computed answers, one run each; 4 decisions
with 4 planted flaws each, two runs each. 20 runs per arm.

**What is scored:** the document the reader gets. For `full` that is its reader report, or the
analysis file if no report was rendered; for `lite` the report; for `plain` the reply. If there is
no file, the final message is scored and the missing file is counted.

1. *Correct answers*, out of 12: read by code from the last `ANSWER:` line.
2. *Flaws found*, out of 32: Opus 5.6 marks each planted flaw found or not. It sees one document at
   a time and is not told which arm wrote it, though the format may give it away.
3. *Preference:* Opus 5.6 picks the better of two documents for the same decision, in both orders.
   Reported as weaker evidence, because format and length can sway it.
4. *Cost, time, length and delivery.*

**Decision rule:** `lite` matches `full` if it has at most 1 fewer correct answer AND at most 3
fewer flaws found. Otherwise it loses. The same rule is applied to `plain` against `lite`.

**Limits known in advance:** the set was written by the same author as `lite`, who knew the traps
its instructions name. The sample is small: it can show a large loss, not a small one.
Runs stopped by usage limits or API errors are repeated; no other run is.

## Amendment 1 (during the runs, before any scoring)

Headless Claude Code stops background agents after 10 minutes by default. `full` works in a
background agent, so its long runs were cut off part-way; `lite` and `plain` do not use one. This
was a fault of the test, not of `full`. The limit is now off (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`),
each run has 60 minutes, and every cut-off run was set aside and repeated. No other run was repeated.

## Amendment 2 (after seeing the scores)

- The scorer read only the saved document. `full` left the requested `ANSWER:` line out of 9 of 12
  reports and `lite` out of 2, though every chat reply had it. Both counts are now reported.
- `full` against `plain` was added to the preference judging. It was not planned in advance.
