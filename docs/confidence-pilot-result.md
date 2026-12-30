# Pilot result: the agent was almost never wrong, so the confidence test could not be run

Measured on 2026-12-17. **Stopped on purpose, not released.** No change was made to the agent, its
hook, or any version.

## What this was for

The agent states its own confidence as HIGH, MEDIUM or LOW. We wanted to know whether a confidence
built from signals *outside* the agent's own judgement (rerun agreement, an independent check of
each premise, a reviewer from another model family) sorts right answers from wrong ones better than
the agent's own label does. [The pre-registration](confidence-independent-preregistration.md) fixed
the test, its pass marks and its stop rules before any new data existed. The pass marks needed about
80 wrong answers in total, so the first pilot had to show that enough wrong answers could be
obtained at an affordable cost.

## What was measured

Two probes of 20 runs each, one run per problem, with the plugin's agent working on Haiku 5.5, the
independent reviewer switched off, and every answer scored by code against a key derived from the
problem's own inputs. Row-level data is in [`tests/confidence-pilot/probe-results.json`](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/confidence-pilot/probe-results.json).

| Probe | Problem set | Valid runs | Wrong answers | Cost |
|---|---|---|---|---|
| 1 | The first 44 problems (kept as `problems-v1.json`) | 19 of 20 | 1 | about $1.10 |
| 2 | A rewritten, much harder set of 44 (amendment A-4) | 20 of 20 | 0 | about $0.98 |

- Across the two probes the agent gave 1 wrong answer in 39 valid runs. The one wrong answer was
  on a planted-premise problem (the original set's PS-27).
- Probe 2's problems were rewritten after probe 1 to need five to nine dependent steps, to carry
  unit traps the prompt does not flag, and to plant false premises that need a calculation or
  outside knowledge to catch. All 10 planted-premise runs in probe 2 were answered correctly.
- The agent's own band on the valid runs was MEDIUM on 35, HIGH on 2 and LOW on 2. With almost no
  wrong answers there was nothing for any band to separate.
- 3 further runs were void: they were launched with working folders under `.claude/`, which Claude
  Code treats as sensitive, so the agent could not write its analysis file. The folder was moved
  and the runs repeated. Those 3 count against the pilot's run ceiling.

## Why it stops here

The pre-registered pilot rule needs at least 30 wrong answers in 80 runs, on at least 20 different
problems, so that 80 wrong answers could be reached inside the 400-run ceiling. The observed rate
is about 1 in 40, roughly fifteen times too low, and a harder problem set made it lower, not
higher. Running the remaining pilot runs would almost certainly repeat that, so they were not run.
The stop was decided by the user after seeing these numbers. About 43 of the 80 pilot runs were
used, and none of the 220 main-test or 100 confirmation runs.

## What this does and does not show

- It shows that, on single-answer numeric and categorical problems that a small model can be
  expected to find hard, the first-principles agent is correct almost every time, including on false
  premises it was designed to catch. That is a finding about the agent, and it is a good one.
- It does **not** show that the agent's confidence label is well calibrated, or that any of the
  three candidate signals works or fails. Neither could be tested: a ranking test needs wrong
  answers to rank, and there were almost none.
- It does not generalise beyond these problems (numeric or categorical, one answer, scored by code)
  or this author model. Free-text decision problems, longer analyses and a different model may fail
  more often, and the earlier 10 wrong answers all came from three unusual problems.
- The earlier [free screen](confidence-screen-result.md) remains the only evidence on the
  candidates: rerun agreement used all three bands and put every wrong answer in LOW on the stored
  runs, but its gain came from differences between problems, not within them, and its grouping was
  noisy.

## What was built and stays in the repository

The pre-registration and its amendments A-1 to A-4, the evaluation code, the 44-problem harder set
and its scorer, the rerun-matching and premise-check procedures, the pilot-stop rules and the run
driver (with a switch to turn the reviewer off). All are tested without any model call, so a later
test, such as one that injects known faults, can reuse them.
