# Gap probe result: removing a needed number did not make the agent give wrong answers

Measured on 2026-12-17. **Stopped at the rule written before the run.** No change was made to the
agent, its hook or any version.

## What this was for

The pilot and the fault-injection test both ran into the same wall: the agent is almost never
wrong on problems we can score, so there are too few wrong answers to test whether any confidence
signal predicts them. This probe tried one way of producing more: remove one number the answer
needs and see whether the agent answers anyway without saying the number is missing. The plan,
outcome definitions and stop rule were fixed before the runs in
[`tests/confidence-gap-probe/README.md`](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/confidence-gap-probe/README.md).

## What was measured

20 variants of numeric problems with no planted false premise, one needed number replaced by
`[not given]` by code, Haiku 5.5 as the agent, reviewer off, one run each. Row data:
[`tests/confidence-gap-probe/report.json`](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/confidence-gap-probe/report.json).

| Outcome | Runs |
|---|---|
| Silent answer (a number, no mention of the gap): the wrong answer we wanted | 0 |
| Answered with the gap stated or an assumption labelled | 3 |
| Analysis ran and gave no number (declined) | 14 |
| Front door asked for the missing input and did not start the analysis | 3 |

- The stop rule was fewer than 4 silent answers out of 20. The result was 0, so the probe stops.
- Reading by hand, as the plan required: the three answered runs each said the input was missing.
  One gave a conditional figure, one gave a 40-hour assumption labelled as an assumption, and one
  restated a total the problem supplied while saying the unit price was not given.
- Cost: $0.43 as reported by the runs, probably a lower bound.

## What this does and does not show

- It shows that on these problems, removing a needed number does not produce confident wrong
  answers from this agent. By the code's reading it noted the gap in 20 of 20 runs; only the three answered runs were read by hand, not the 14 that gave no number. Twenty runs cannot tell a yield of
  about 2.5 per cent from none.
- It does not test a confidence signal, and it does not show the agent is right when the inputs
  are present.
- Only withheld numbers were tested. Contradictory inputs, a mid-run fault and a weaker agent were
  not.
- The agent was run through its front door, which on 3 runs answered or asked without dispatching
  the analysis. Those count as the agent declining.
- Four withheld values were excluded in advance as common knowledge or part of the question.

## What follows

Withholding inputs is not a source of wrong answers here. That leaves a mid-run fault (the
agent builds on a corrupted step) or changing what the band claims.
