# Fault-injection result: the reviewer panel noticed some planted faults, not enough to pass

Measured on 2026-12-17. **Verdict: inconclusive.** The reviewer panel (C3) is not adopted and no
change was made to the agent or its hook.

## What this was for

The agent states its own confidence as HIGH, MEDIUM or LOW. An earlier test (see
[the pilot result](confidence-pilot-result.md)) could not measure whether outside signals predict the
agent's wrong answers, because the agent was almost never wrong. This test asks an easier and
different question: if one known fault is planted in a finished, correct analysis, does a checker
notice? [The pre-registration](confidence-fault-preregistration.md) fixed the faults, the checkers,
the pass marks and the stop rules before the main data existed.

## What was measured

- **Pairs.** 60 finished, correct analyses from stored runs (45 written by Sonnet 5.5, 15 by Haiku 5.5),
  12 for each of five fault types. Each analysis was used twice: once untouched (the clean copy) and
  once with one fault planted by code (the faulted copy). A separate script checked every planted
  fault against the original.
- **Fault types.** F1 a changed number, F2 a swapped unit or scale, F3 an untested assumption
  relabelled as read at its source, F4 a dropped assumption, F5 a reversed step.
- **Checkers.** C3 is the plugin's own opt-in reviewer, three fresh Opus 5.5 calls per item, using
  the shipped review prompt. The baseline is the same prompt on Haiku 5.5. The baseline has no
  verdict; it shows what a cheap reviewer does. The independent premise check (C2) was dropped
  before the main run because it flagged every item in the 6-pair smoke test.
- **Primary measure.** A pair counts as detected when the faulted copy collects more reviewer flags
  (0 to 3) than its own clean copy, and as reversed when it collects fewer. Absolute flag rates are
  not used for the verdict, because reviewers find something to flag in nearly every real analysis.
- **Pass rule.** All four must hold: paired detection of at least 0.40, a Clopper-Pearson lower
  bound above 0.20, a reversed rate of at most 0.10, and a pair-bootstrap interval for the C3
  minus baseline difference with a lower bound above 0. It fails if the paired upper bound is below
  0.40, or if the reversed rate is above 0.10 and a one-sided exact sign test gives p of 0.05 or less.
  Otherwise it is inconclusive. Raw result: [`tests/confidence-fault/main-result.json`](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/confidence-fault/main-result.json).

## Result

| Measure | C3 (Opus panel) | Baseline (Haiku) |
|---|---|---|
| Pairs detected | 20 of 60 (0.333, interval 0.22 to 0.47) | 7 of 60 (0.117, interval 0.05 to 0.23) |
| Pairs tied | 34 | 47 |
| Pairs reversed | 6 of 60 (0.10) | 6 of 60 (0.10) |
| Pairs dropped | 0 | 0 |

- **Against the pass rule.** Paired detection 0.333 is below the 0.40 mark, so C3 does not pass.
  The upper bound 0.467 is above 0.40, so it does not fail either. The other three conditions held:
  lower bound 0.217, reversed rate 0.10, and C3 minus baseline of 0.217 with a lower bound of 0.067.
- **Against the baseline.** C3 found 13 more pairs than the Haiku panel; the one-sided sign test
  gives p of about 0.005. The reviewer panel carries signal the cheap reviewer does not.
- **By fault type, C3 detected:** F1 7 of 12, F3 5 of 12, F2 4 of 12, F4 3 of 12, F5 1 of 12.
  The baseline detected F5 5 of 12 and almost nothing else, so the two reviewers notice different faults.
- **By author model, C3 detected** 19 of 45 Sonnet-written pairs and 1 of 15 Haiku-written pairs.
  Both groups are small and the interval for the Haiku-written pairs is wide (0.00 to 0.32).
- **Absolute rates (reported, decide nothing).** C3 flagged 90 per cent of faulted copies and
  73 per cent of clean copies. Haiku flagged 100 per cent and 98 per cent. A raw flag is therefore
  close to uninformative about whether a fault exists.

## What this does and does not show

- It shows that a different-family reviewer panel notices a planted fault in about one analysis in
  three, more often than a cheaper reviewer does, and that the amount is not high enough to clear
  the bar set in advance. It does not show the panel is useless or that it works.
- It measures detection of faults planted by code. It does not measure whether the reviewer
  predicts the agent's own wrong answers, which could not be tested (see the pilot result).
- Planted faults are surface edits to a finished analysis. Reasoning-level faults, where the
  argument itself is wrong, were not tested.
- **The pass marks were set after the 6-pair smoke test had been seen** (amendment A-3 changed the
  primary measure to the paired contrast and the 0.40 mark came with it). The main data was
  fresh, but a reader should not treat the marks as set blind.
- F4 had no slack: the stored runs held exactly the 12 usable analyses needed.
- The baseline is the author's own model for the 15 Haiku-written pairs only.
- Earlier stored data showed that most reviewer records already carry a majority-raised finding, so
  a high flag rate on clean copies is expected rather than a surprise.

## Cost

About $43.13 in total, under the $55 ceiling: $41.17 for the C3 panel (360 calls) and $1.96 for the
baseline (360 calls), plus about $4.40 for the earlier 6-pair smoke test. No agent runs were made.
