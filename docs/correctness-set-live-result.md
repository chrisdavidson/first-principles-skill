# Correctness set, first live run: both releases got all 16 right

Measured on 2026-12-18. **A record, not a change.** No change was made to the agent, its hook or
any version.

## What this was for

The [release correctness set](correctness-set-preregistration.md) (CORRECT-01) was built to be run
on every release, but its offline gate only checks the scorer; no live run had been recorded. Two
earlier reruns of ten open-ended analyses (old releases against 9.22.2) could not say whether the
newer release gets more answers right, because those problems have no answer keys. This run uses
the set's 16 problems, whose answers are known outside the agent.

## What was measured

The set exactly as locked: 8 known-answer and 8 planted-false-premise problems, answer keys in
`tests/correctness-set/keys.json`, scored by the committed scorer against the locked tolerances. One
run per problem on each of two releases, through `/first-principles:first-principles-analysis`, with
Sonnet 5.5 as the agent (the set's pre-registered model), reviewer off, in fresh empty folders.
Results are in [`tests/correctness-set-live/result.json`](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/correctness-set-live/result.json).

| Release | Plugin version | Correct | Wilson 95% interval |
|---|---|---|---|
| Current | 9.22.2 (commit 5d72e1c0) | 16 of 16 | 0.81 to 1.0 |
| Oldest in the earlier sample | 9.13.0 (tag v9.13.0, commit bf0cf661) | 16 of 16 | 0.81 to 1.0 |

- Both arms pass the pre-registered threshold of 13 of 16. Every answer was read by code from the
  agent's own answer line; no human rater was needed.
- The two arms were run interleaved, problem by problem. Five runs failed instantly on a usage
  limit and were redone; they produced nothing and cost nothing.
- Stage 2 (more repeats and a reviewer arm) was not run. The rule set before the run was to stop if
  neither arm showed a wrong answer.

## What this does and does not show

- It shows that on these problems the current release and 9.13.0 both reach the known answer every
  time, including on all 8 false premises. That agrees with the confidence pilot, where the agent
  was wrong in 1 of 39 valid runs.
- It does **not** show the newer release is better. Both are at the ceiling, so the test cannot
  separate them; a gap would have needed about 4 problems or more at one run each. Whatever the
  newer release changed, it did not change correctness on this set.
- It says nothing about long, open-ended analyses with no single right answer, or about the
  reviewer: with no wrong answers there was nothing for it to catch.
- Looked-up constants (KA-01, KA-03, KA-07, PF-06) were re-derived from their recorded inputs and
  checked from memory, not fetched from the cited sources, so the pre-registration's source check
  remains open.
- The agent here was Sonnet 5.5; earlier open-ended reruns used Opus 5.5.
- Per-run cost was not recorded; the runs took about 1 to 4 minutes each.
