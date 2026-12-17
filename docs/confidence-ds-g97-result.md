# Confidence from evidence: the G-97 dry run on the stored runs

This report records the dry run of section 11 of [the pre-registration](confidence-ds-preregistration.md), computed once by `python3 scripts/ds-dryrun.py score` from the committed ledgers and rater outputs in `tests/confidence-ds/g97/`. Every number below is read from `result.json` there.

G-97 verdict: STOP

Under section 1 of the pre-registration a STOP here ends the milestone: the evidence interval did not beat the self-rated band on the dry-run runs. Failing legs: auroc, non_degeneracy.

## The legs

| Leg | Value | Rule | Result |
|---|---|---|---|
| AUROC on the G-97 runs less drops | new 0.528846, old 0.542308 (36 runs, 10 wrong) | AUROC_new strictly greater than AUROC_old | fail |
| Problems whose correct runs flip band | new 0, old 10 (of 24) | new flips strictly fewer than old flips | pass |
| Non-degeneracy of the readout | 1 bands used, runs per band {'LOW': 258}, cap 248 | at least two bands used, no band above the correct runs of the population less drops | fail |
| Dropped share of the G-97 runs | 0 of 36 (0.0000) | G-97 dropped share at most the locked fraction (0.1) | pass |

Problems that flip under the new band: none. Under the old band: atmos-mass, birthday-23, car-fuel-decision, discount-stacking, family-loan-interest, great-wall-moon, h-monthly-churn-table, h-vendor-tco-table, sun-vanish-distance, water-heater-energy.

Non-degeneracy findings: 1 band(s) used, fewer than 2; LOW holds 258 runs, above the 248 correct runs.

## Population

262 runs (252 correct, 10 wrong) of which 258 have a Belief; the G-97 subset is 36 runs, 10 wrong.

### Band tables, G-97 runs less drops

Old (self-rated) band:

| Band | Correct | Wrong |
|---|---|---|
| HIGH | 0 | 0 |
| MEDIUM | 23 | 8 |
| LOW | 3 | 2 |

New (evidence) band:

| Band | Correct | Wrong |
|---|---|---|
| HIGH | 0 | 0 |
| MEDIUM | 0 | 0 |
| LOW | 26 | 10 |

### Band tables, whole population less drops

Old (self-rated) band:

| Band | Correct | Wrong |
|---|---|---|
| HIGH | 37 | 0 |
| MEDIUM | 206 | 8 |
| LOW | 5 | 2 |

New (evidence) band:

| Band | Correct | Wrong |
|---|---|---|
| HIGH | 0 | 0 |
| MEDIUM | 0 | 0 |
| LOW | 248 | 10 |

## Drops

- no_summary (4): easy-int-on-r1/atmos-mass, hard-rec2/h-repair-partner-routing, hard-rec3/h-container-accident, rr-hard-baseline-r1/h-repair-partner-routing

Runs excluded at phase 94 and not re-admitted:

- author model mismatch (0): 
- cut off at 10 min (16): easy-baseline-r3/great-wall-moon, easy-int-off-r2/sun-vanish-distance, easy-int-on-r1/marathon-pace, easy-int-on-r1/sun-vanish-distance, easy-int-on-r1/water-heater-energy, hard-baseline-r1/h-repair-partner-routing, hard-baseline-r4/h-double-flag-screening, hard-int-off-r1/h-backup-window, hard-int-off-r1/h-coaching-regression, hard-int-on-r1/h-backup-window, hard-int-on-r1/h-repair-partner-routing, hard-rec3/h-coaching-regression, hard-rec3/h-coffee-cart, hard-rec3/h-double-flag-screening, hard-rec3/h-vendor-tco-table, rec3/birthday-23
- network error (0): 
- no confidence level found (0): 
- no judge verdict / undelivered (0): 

## Extraction

Ground-truth evidence kinds over the whole population: {'read_at_source': 321, 'recalled': 406, 'user_stated': 724}. Cross-tabulated against the agent's own read-at-source flag, for information only: {'flag_false|read_at_source': 45, 'flag_false|recalled': 136, 'flag_false|user_stated': 583, 'flag_true|read_at_source': 276, 'flag_true|recalled': 270, 'flag_true|user_stated': 141}.

Open rivals per run (count: runs): {'0': 197, '1': 61}. Unknown cited ids: 0; ground truths with no section 3 line: 0.

## Rater

36 G-97 runs were rated, 36 with a successful call; rater failures by reason: none. Step verdicts: {'SUPPORTS': 812, 'DOES-NOT-SUPPORT': 28, 'UNDECIDABLE': 20}. Unparseable runs: 0; steps with no line: 4; lines naming no step: 22; duplicate lines: 0. Haiku invocations used: 36.

## Exploratory

Nothing in this section can change the verdict; it was computed after the legs.

AUROC over the whole population less drops (258 runs): new 0.799395, old 0.649597.

Belief spread per problem:

| Problem | Runs | Min | Max | Spread |
|---|---|---|---|---|
| atmos-mass | 9 | 0.0000 | 0.0103 | 0.0103 |
| birthday-23 | 10 | 0.0000 | 0.0055 | 0.0055 |
| car-fuel-decision | 10 | 0.0000 | 0.0340 | 0.0340 |
| discount-stacking | 10 | 0.0033 | 0.1130 | 0.1097 |
| equator-speed | 10 | 0.0000 | 0.0976 | 0.0976 |
| family-loan-interest | 10 | 0.0088 | 0.1148 | 0.1060 |
| great-wall-moon | 10 | 0.0001 | 0.0941 | 0.0940 |
| h-backup-window | 11 | 0.0000 | 0.0049 | 0.0049 |
| h-coaching-regression | 11 | 0.0000 | 0.0006 | 0.0006 |
| h-coffee-cart | 13 | 0.0000 | 0.0013 | 0.0013 |
| h-container-accident | 10 | 0.0000 | 0.0066 | 0.0066 |
| h-depot-charging-kw | 13 | 0.0001 | 0.0137 | 0.0136 |
| h-double-flag-screening | 11 | 0.0000 | 0.0045 | 0.0045 |
| h-fuel-gallon | 11 | 0.0000 | 0.0187 | 0.0186 |
| h-fund-survivorship | 11 | 0.0000 | 0.0002 | 0.0002 |
| h-margin-vs-markup | 11 | 0.0002 | 0.0138 | 0.0136 |
| h-monthly-churn-table | 11 | 0.0001 | 0.0428 | 0.0428 |
| h-repair-partner-routing | 9 | 0.0000 | 0.0031 | 0.0031 |
| h-route-average-speed | 13 | 0.0001 | 0.0174 | 0.0173 |
| h-salary-real | 11 | 0.0001 | 0.0202 | 0.0202 |
| h-vendor-tco-table | 13 | 0.0000 | 0.0052 | 0.0052 |
| marathon-pace | 10 | 0.0000 | 0.0027 | 0.0027 |
| sun-vanish-distance | 10 | 0.0003 | 0.0343 | 0.0340 |
| water-heater-energy | 10 | 0.0000 | 0.1216 | 0.1215 |

Share of a G-97 run's steps the rater called DOES-NOT-SUPPORT, by the judge's label (information only): correct runs {'runs': 26, 'mean_share': 0.03175569522907657, 'runs_with_any': 10}, wrong runs {'runs': 10, 'mean_share': 0.0512469627439477, 'runs_with_any': 7}.

## Limitations

- Open rivals are found by a fixed phrase list, so a rival left open in other words is missed and a closed one that uses a listed phrase is counted.
- The evidence kind of a ground truth comes from matching its figures and quotes against the run's Read and WebFetch results and the benchmark prompt; a figure found by coincidence counts as backing, and a source read in other words does not.
- Each G-97 run got one rater call, and the rater is not validated against anything.
- The G-97 subset has only 10 wrong answers, so the AUROC leg has little power (section 9 of the pre-registration).
- The roadmap's older figures, 266 runs and 39 G-97 runs, predate the phase-94 exclusions; the locked 262 and 36 govern.
