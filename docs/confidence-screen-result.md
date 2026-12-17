# Free screen of the independent confidence candidates on the stored runs

Exploratory. Computed once by `python3 scripts/conf-screen.py score` from the committed records in `tests/confidence-screen/`.

this screen cannot show that any candidate works; it only removes designs that cannot produce a usable band

## What this is

The agent states its own confidence in each answer as a band: HIGH, MEDIUM or LOW. The question
behind this work is whether a band built from signals *outside* the agent's own judgement sorts
right answers from wrong ones better than the agent's own band does. [The pre-registration](confidence-independent-preregistration.md)
fixed every rule and number of that test before any new data existed. This screen applies those
rules to the 262 benchmark runs already stored, before any money is spent on new runs, to throw
out any candidate that cannot even produce a usable band.

Terms used below:

- **B0** is the agent's own band, read from the Answer section of its analysis. For a run whose
  analysis went through the independent reviewer, B0 is the band before review.
- **C1, rerun agreement.** Each run is compared with four other stored runs of the same problem
  (its *siblings*). A model sorts the final answers of one problem into groups of equivalent
  answers. The agreement `a` is the share of siblings in the run's own group. C1 is B0 lowered one
  level when `a` is below 1 and two levels when `a` is at most one half; it is never raised.
- **C2, weakest premise.** The lowest grade among the inputs the conclusion rests on. On stored
  data only an exploratory score exists for it (see the Exploratory section).
- **C3, different-family reviewer.** B0 lowered to the reviewer panel's band when that is lower.
- **AUROC** is the chance that a randomly chosen right answer gets a higher band than a randomly
  chosen wrong one, with ties counted half. 0.5 means the band carries no information; 1 means it
  separates perfectly.
- **Clopper-Pearson interval** is an exact 95 per cent interval for a proportion such as a correct
  rate.
- **The usability rule** (section 8 of the pre-registration): a candidate must use at least 2
  bands, and no band may hold more runs than the evaluated population has correct runs. A
  candidate that fails it is **degenerate**.

## Verdicts

C1 with four siblings is **not degenerate**. It uses 3 bands (HIGH 35, MEDIUM 125, LOW 98 runs). The largest band holds 125 runs, under the cap of 248 correct runs. Usability findings: none. C1 can only lower a band, so it cannot raise the agent's HIGH coverage.

**C2: not screened on stored data.** The free proxy for C2 was dropped before this screen (ruling R1 of the pre-registration) because it is degenerate by construction. C2 therefore has no stored-data band and no verdict here. It goes forward unscreened.

**C3: not screened on stored data.** It has no usability verdict. On the 17 measurable runs its rule lowered 0 bands: the reviewer panel's band was never below B0. It goes forward unscreened.

**Survivors.** C1 is not degenerate, so it was not eliminated. C2 and C3 go forward unscreened. No winner is declared. Phase 103 needs a new user approval and a decision on the run ceiling; the orchestrator acts on that, not this report.

## The agent's own band (B0)

On all 258 scored runs (248 correct, 10 wrong, the wrong ones in 3 problems), B0 uses all three bands and is itself not degenerate. Its AUROC is 0.649597.

At run level:

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 37 | 0 | 1.0 | 0.905109 to 1.0 |
| MEDIUM | 206 | 8 | 0.962617 | 0.927672 to 0.983725 |
| LOW | 5 | 2 | 0.714286 | 0.290421 to 0.963307 |

At problem level, a problem counts once in each band where it has a run, and is counted correct for that band only if all its runs in that band are correct:

| Band | Problems | All runs correct | Rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 9 | 9 | 1.0 | 0.663733 to 1.0 |
| MEDIUM | 23 | 20 | 0.869565 | 0.664111 to 0.972248 |
| LOW | 4 | 2 | 0.5 | 0.067586 to 0.932414 |

## C1, rerun agreement

Every scored run had at least four siblings with an Answer section, and every problem's first grouping parsed, so C1 was computed on all 258 runs at every sibling count.

| Siblings | Runs | Bands used | Usability | AUROC of C1 | AUROC of B0 on the same runs |
|---|---|---|---|---|---|
| 1 | 258 | 3 | not degenerate | 0.839919 | 0.649597 |
| 2 | 258 | 3 | not degenerate | 0.852823 | 0.649597 |
| 3 | 258 | 3 | not degenerate | 0.840726 | 0.649597 |
| 4 | 258 | 3 | not degenerate | 0.822581 | 0.649597 |

The cheapest sibling count under the locked rule (the smallest count whose pooled AUROC is above B0's) is 1. That reading is reported and decides nothing.

With four siblings, at run level:

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 35 | 0 | 1.0 | 0.899968 to 1.0 |
| MEDIUM | 125 | 0 | 1.0 | 0.97092 to 1.0 |
| LOW | 88 | 10 | 0.897959 | 0.82034 to 0.949972 |

At problem level:

| Band | Problems | All runs correct | Rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 8 | 8 | 1.0 | 0.630583 to 1.0 |
| MEDIUM | 14 | 14 | 1.0 | 0.768364 to 1.0 |
| LOW | 10 | 7 | 0.7 | 0.347547 to 0.93326 |

On the same 258 runs, the AUROC of C1 with four siblings is 0.822581 and B0's is 0.649597. The AUROC of the agreement itself, as a continuous score, is 0.930645. The primary measure, the difference between the two band AUROCs, is 0.172984, with a problem-resampled bootstrap interval of 0.057917 to 0.322 at the locked 98.3 per cent level (414 of 10000 resamples skipped because they lacked a right or a wrong run). That interval is **uninformative at this sample size**: all 10 wrong answers sit in 3 problems, so the resampling has almost nothing to vary, and the interval says nothing reliable about new problems.

The secondary measures:

- The mean AUROC within a problem, over the 3 problems that have both right and wrong runs, is 0.5 for C1 against 0.527778 for B0. Within a problem, C1 does not separate better than B0, so its pooled advantage comes from differences between problems: it is lower on problems where the reruns disagree, which is where the wrong answers are.
- Risk and coverage: accepting only HIGH covers 0.135659 of runs under C1 (selective risk 0.0) against 0.143411 under B0 (risk 0.0). Accepting HIGH and MEDIUM covers 0.620155 under C1 (risk 0.0) against 0.972868 under B0 (risk 0.031873).

**Stability between the two grouping passes.** Each problem was grouped twice, with the answers in two different fixed orders. The two partitions of runs were identical for 15 of 24 problems (0.625), and the four-sibling C1 band was the same under both passes for 180 of 258 runs (0.697674). The first pass is primary; the second is a sensitivity reading only.

**Haiku against the hand-check.** Before anything was locked, C1 was computed by hand on five runs. The model's grouping gives the same four-sibling C1 band on 2 of the 5:

| Run | Hand-check C1 | Haiku C1 (4 siblings, pass 1) | Same |
|---|---|---|---|
| hard-baseline-r1/h-coffee-cart | MEDIUM | LOW | no |
| hard-baseline-r4/h-monthly-churn-table | MEDIUM | MEDIUM | yes |
| hard-int-on-r1/h-vendor-tco-table | LOW | LOW | yes |
| hard-rec2/h-backup-window | MEDIUM | LOW | no |
| rec6/atmos-mass | MEDIUM | LOW | no |

In each of the 3 disagreements, the hand grouping put all four siblings in the run's own group, and the model put at least one of them in a different group.

## C3 on the stored runs, a biased subset

The pre-registration's reviewer-record counts were recomputed and match: 62 records, 54 on scored runs, 18 with an established pre-review band (1 of them a reviewer error), 36 not established. That leaves 17 measurable runs. On these runs the reviewers raised no objection and the analysis was never revised, so they are a biased subset that supports no claim.

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 3 | 0 | 1.0 | 0.292402 to 1.0 |
| MEDIUM | 14 | 0 | 1.0 | 0.768364 to 1.0 |
| LOW | 0 | 0 | n/a | n/a |

None of the 17 runs is wrong, so C3's AUROC is undefined (one outcome class is empty). The panel band was never below B0, so C3 lowered no band (0 runs lowered).

## Drops

| Reason | Count |
|---|---|
| b0_fallback | 0 |
| c1_problem_excluded | 0 |
| c1_problem_excluded_p2 | 0 |
| c1_runs_in_excluded_problems | 0 |
| c2_no_reachable_inputs | 0 |
| c3_no_record | 0 |
| c3_not_established | 36 |
| c3_record_error | 1 |
| c3_reviewer_file_mismatch | 0 |
| fewer_than_k_1 | 0 |
| fewer_than_k_2 | 0 |
| fewer_than_k_3 | 0 |
| fewer_than_k_4 | 0 |
| manifest_mismatch | 0 |
| no_answer | 0 |
| no_row | 0 |
| no_summary | 4 |
| not_in_manifest | 0 |
| unfinished_at_cap | 0 |

The 4 `no_summary` runs have no structured summary and no ledger, leaving 258 scored runs of 262. No run was dropped from C1: none failed the manifest check, none lacked an Answer section, no grouping failed or failed to parse, and every run had four siblings. C3 excludes 36 runs whose pre-review band is not established and 1 with a reviewer error. Haiku calls used: 48 of 60, with no retries.

## Limitations

- **Ten wrong answers in three problems.** Every statistic that depends on wrong answers rests on 10 runs from 3 problems. That is why the primary interval is labelled uninformative, and why this screen can only remove designs, not support them.
- **Mixed benchmark arms.** Siblings of a problem can come from different benchmark arms (baseline, recommendation arms, reviewer on). There are 31 arm names here: baseline, the easy- and hard- baseline, int-off and int-on arms, the rec arms, and the rr- arms. A run's siblings can come from different prompts and settings, so disagreement can reflect the arm as well as the problem.
- **One grouping rater.** One model (Haiku) grouped the answers, in two passes. The passes disagree on 9 of 24 problems, and the model disagrees with the hand-check on 3 of 5 runs, so grouping noise is large next to the signal being measured.
- **The C2 proxy is not C2.** The share of inputs graded HIGH uses the proxy grade mapping, not an independent check of each premise.
- **C3 only on the review-on subset that never objected.** See the C3 section.
- **Reviewer records are verified by hashes taken at prepare time.** The reviewer records and stored analysis copies are not in the run manifest. They were hashed and committed (`inputs-sha256.json`, commit `06980b6c`) before any model call and re-hashed at scoring. That proves they did not change during the screen, not that they match what the benchmark originally wrote.

## Exploratory

Nothing in this section can change a verdict above.

**C2 exploratory score**, the share of each run's reachable inputs that the proxy mapping grades HIGH (exploratory: no band, no verdict). Over 258 runs: minimum 0.0, lower quartile 0.4, median 0.5, upper quartile 0.625, maximum 1.0. 0 runs had no reachable input.

| Score bin | Runs |
|---|---|
| 0.0-0.1 | 3 |
| 0.1-0.2 | 4 |
| 0.2-0.3 | 17 |
| 0.3-0.4 | 34 |
| 0.4-0.5 | 46 |
| 0.5-0.6 | 73 |
| 0.6-0.7 | 46 |
| 0.7-0.8 | 21 |
| 0.8-0.9 | 13 |
| 0.9-1.0 | 1 |

**Sibling counts one to three.** The C1 table above shows the AUROC of C1 at each sibling count. These are secondary readings, and the cheapest-count rule decides nothing.

## Defects found after the scoring run

- The scoring run recorded no defect of its own (`result.json` `defects` is empty).
- **Hand-check disagreement.** The model's four-sibling C1 band disagrees with the hand-check on 3 of 5 runs (hard-baseline-r1/h-coffee-cart, hard-rec2/h-backup-window, rec6/atmos-mass). In each case Haiku gives LOW and the hand-check MEDIUM, because the model put at least one sibling outside the run's group where the hand grouping had put all four inside it. For hard-baseline-r1/h-coffee-cart the second pass agrees with the hand-check and the first does not. Not fixed into the result.
- **Grouping instability.** The two passes give different partitions for 9 of 24 problems. This is a property of the grouping step, not a coding error, and it is reported rather than corrected. Not fixed into the result.
- **Backup timestamp.** During the grouping calls, the integrity check over `.claude/bench-backup` found one file newer than the start stamp: `LAST-BACKUP`, which a separate backup loop rewrites every ten minutes. No run, analysis, reviewer or problem file changed, and the scoring run's manifest and hash checks passed. Not fixed into the result.
