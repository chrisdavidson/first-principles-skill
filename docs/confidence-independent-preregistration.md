# Independent-Signals Pre-Registration — Does an independent signal rank right answers above wrong ones better than the agent's own band?

**Status:** LOCKED before any new data. Registered 2026-12-16, milestone v9.24.0.
**Binding:** every number below is fixed before any new data exists. The block in §13 pins the
sha256 of `tests/confidence-independent/prereg.json`, of the answer-grouping prompt
`tests/confidence-independent/grouping-prompt.txt`, of the hand-check
`tests/confidence-independent/handcheck.md` and of the reference grouping-input code;
`python3 scripts/check-confidence-independent-prereg.py --self-test` (gate CONF-PREREG2) fails on
any drift between this document's binding tables, its pinned prose numbers and its locked block,
those files and the values recomputed from them, and on any digit-number in running text that no
pinned phrase covers. A change is a dated amendment in §14 that edits the §13 block in the same
commit, and it never loosens a go/no-go number after data exists. Its form follows
[the confidence-from-evidence pre-registration](confidence-ds-preregistration.md).

**Binding-table rule.** A binding table is any Markdown table whose first header cell is exactly
`Key`. Each row's first cell is a backticked dotted path into
`tests/confidence-independent/prereg.json`; the second column is a free-text label; every further
header cell names a leaf under that path, and that row's cell holds its value. When the only value
column is headed `Value`, the path itself is the leaf. Numbers are written plainly (`0.90` compares
equal to `0.9`). Every leaf of `prereg.json` appears in exactly one binding-table cell, and no
binding-table cell names a path absent from it. A blank cell names no leaf and is not compared. No
other table in this document starts with a `Key` header.

---

## 0. Why this exists

The agent ends every analysis with a confidence band, HIGH, MEDIUM or LOW, that it rates itself.
The previous attempt to replace that band with one computed from the evidence stopped at its dry
run ([the G-97 result](confidence-ds-g97-result.md)): every run read LOW, and its comparison rested
on too few wrong answers in too few problems to show anything. A literature review then ranked three
candidate signals that do not depend on the author grading itself:

- **C1, rerun agreement.** The same task is run again from its prompt; when the other runs reach a
  different final answer, the band is lowered. Agreement never raises it.
- **C2, weakest premise.** The band is the lowest grade among the premises the conclusion rests
  on, each graded by an independent check.
- **C3, different-family reviewer.** A reviewer panel on a model family the author did not use
  reads the finished analysis; when its majority band is lower, the band is lowered.

This document fixes how each candidate's band is computed, how it is compared with the agent's own
band (B0), and the numbers that decide whether any candidate goes forward, before any new run
exists. It was written after a hand-check (§4) tried each rule on stored analyses.

## 1. What this test cannot show

- **The free screen on stored runs only eliminates.** The stored runs hold so few wrong answers in
  so few problems that a screen on them can remove a design that cannot produce a usable band, and
  nothing more.
- **Stored siblings come from mixed benchmark arms.** The other runs of a stored problem were made
  under different agent bodies and settings, so stored rerun agreement mixes arm differences with
  run-to-run variation.
- **The C2 free proxy is not C2, and it is dropped.** It graded each premise by its evidence kind
  instead of an independent check, and the hand-check found it degenerate by construction (§5).
  C2 itself has no stored-data band.
- **C3 is nearly unmeasurable on stored runs** (§5), and the stored runs where it can be read are
  the ones whose reviewers raised no objection.
- **The HIGH-coverage half is a judgement.** It stops a candidate from passing by never saying HIGH;
  no source fixes its value.
- **C1 can never raise a band.** It is downgrade-only by design, so it cannot add HIGH coverage the
  agent's own band lacks.
- **A NO-GO does not show a candidate is useless**, only that this test could not show a gain.
- **Too few wrong answers is inconclusive, not no-go.** Below the minimum of §9 no verdict is drawn.

## 2. Population and label

A stored run is correct only when its answer was judged fully correct; a half-credit answer counts
as wrong. A new run (from phase 103 on) is correct when the problem's scorer passes it with the
tolerances locked with its key. The independent unit is the **problem**, not the run: runs of one
problem share its difficulty and its traps, so every interval below resamples problems.

The stored population is restated from the earlier pre-registration and its published dry-run
result, not recomputed here: 262 stored runs, 252 correct and 10 wrong, in 24 problems, after 16
runs were cut off; 4 runs with no structured summary have no ledger, leaving 258 scored runs, and
the wrong answers sit in 3 problems. The baseline rows carry 56 review-on rows, and 8 stored
analysis files have no Answer section. No correctness statistic of the stored runs is computed in
this phase.

| Key | Meaning | Value |
|---|---|---|
| `label.new_data_rule` | new runs: correct iff | scorer passes with locked tolerances |
| `label.stored_correct_when_answer_correct_equals` | stored run is correct iff answer_correct equals this | 1.0 |
| `label.stored_half_counts_as` | a half-credit stored answer counts as | wrong |
| `label.unit` | independent unit | problem |

| Key | Meaning | Value |
|---|---|---|
| `population.stored_answer_missing_files` | stored analysis files with no Answer heading | 8 |
| `population.stored_excluded_cut_off` | runs cut off | 16 |
| `population.stored_n_correct` | correct stored runs | 252 |
| `population.stored_n_wrong` | wrong stored runs | 10 |
| `population.stored_no_summary` | runs with no structured summary (no ledger) | 4 |
| `population.stored_problems` | problems | 24 |
| `population.stored_review_on_rows` | baseline rows with the reviewer on | 56 |
| `population.stored_runs` | stored runs after the cut-off exclusions | 262 |
| `population.stored_scored` | scored runs (ledger files) | 258 |
| `population.stored_wrong_problems` | problems holding the wrong stored runs | 3 |

## 3. Bands as numbers

Bands are compared as numbers, HIGH = 2, MEDIUM = 1 and LOW = 0, and a tied correct-wrong pair
counts half (weight 0.5) in every AUROC. Every comparison between a candidate and the baseline is
made on exactly the same runs.

| Key | Meaning | Value |
|---|---|---|
| `bands.HIGH` |  | 2 |
| `bands.LOW` |  | 0 |
| `bands.MEDIUM` |  | 1 |
| `bands.auroc_tie_weight` | weight of a tied correct-wrong pair | 0.5 |
| `bands.pairing` | comparisons are made on | `same_runs` |

## 4. Hand-check

Before any number here was locked, each rule was computed by hand on five stored analyses chosen by
a rule fixed before looking: among the scored runs, the run with the lowest sha256 of its run id,
skipping a run whose problem was already chosen, until five problems. The inputs came from
`scripts/conf-handcheck-packet.py`, which takes the population from the ledger filenames and reads
every file through an opener that refuses label-bearing files and logs each read. No outcome of any
of the five runs was read. The worksheets, the groupings and the order of work are in
[the hand-check](https://github.com/chrisdavidson/first-principles-skill/blob/v9.23.0/tests/confidence-independent/handcheck.md); its table, copied byte for byte:

| Run | B0 | C1 | C2 proxy | C3 |
|---|---|---|---|---|
| hard-baseline-r1/h-coffee-cart | MEDIUM | MEDIUM | LOW | unmeasured |
| rec6/atmos-mass | MEDIUM | MEDIUM | LOW | unmeasured |
| hard-int-on-r1/h-vendor-tco-table | MEDIUM | LOW | LOW | unmeasured |
| hard-rec2/h-backup-window | MEDIUM | MEDIUM | LOW | unmeasured |
| hard-baseline-r4/h-monthly-churn-table | MEDIUM | MEDIUM | LOW | unmeasured |

Band counts across the five: B0 one band (MEDIUM throughout); C1 two bands, the second from a single
problem whose answers split; the C2 free proxy one band; C3 measured on none of the five (the one
reviewer-on run has no established pre-review band) and two bands on the constructed cases. The
redesign record reads `REDESIGN-REQUIRED: C2 proxy`.

The hand-check table was committed alone (commit `07ab90b0`) before this document and
`prereg.json` existed; the commit that adds them descends from it.

| Key | Meaning | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|---|
| `handcheck.run_ids` |  | hard-baseline-r1/h-coffee-cart | rec6/atmos-mass | hard-int-on-r1/h-vendor-tco-table | hard-rec2/h-backup-window | hard-baseline-r4/h-monthly-churn-table |

| Key | Meaning | Value |
|---|---|---|
| `handcheck.commit` |  | 07ab90b0 |
| `handcheck.selection_rule` |  | `lowest sha256 of run_id among the 258 scored runs, one per problem` |

### Orchestrator ruling after the hand-check (2026-12-17)

The hand-check stopped for a ruling, as its redesign rule required. The ruling, recorded before
this document was written:

- **R1, the C2 proxy.** The free proxy is dropped as a stored-data candidate: it is degenerate by
  construction, and the evidence is the hand-check table above (LOW on all 5 hand-checked runs, each
  with a reachable untested belief). C2 itself stays for the new-data phases, graded by independent
  checks, subject to the user's decision on inclusion. C2 has no stored-data band; its first
  measurement is the phase 103 pilot, and the go/no-go rules apply to it from phase 104. The free
  screen reports only an exploratory continuous C2 score, never a band or a verdict.
- **R2, C3 on stored data.** The pre-review rule stands unchanged: when the pre-review band is not
  established, the run is excluded from C3 only, and counted. No reading of an empty enforcement
  list as the delivered band is added. C3's first real measurement is phase 104.
- **R3, B0 and C1.** B0 was MEDIUM on all five, and C1 can never rise above B0. No change: C1 is
  downgrade-only by design, so it cannot raise HIGH coverage.

## 5. Candidate band rules

**B0, the baseline.** The agent's own band, read from the Answer section's `**Band (from §6):**`
line, which restates §6 and is the line a reader sees first; the §6 `**Confidence:**` line is
recorded as a cross-check. When the Answer-section line is absent, B0 falls back to §6, and the
run is counted. Stored rows read the same line (their band source is `answer`), so stored
and new data stay comparable. For a run with the reviewer on, B0 is the **pre-review** band, never
the capped one: the Band line of the stored file whose sha256 equals the record's
`analysis_sha256`; failing that, the X of an enforcement note `section 6 band lowered from X to Y`;
failing both, the pre-review band is not established, and B0 for B0 and C1 is the delivered band
while the run is excluded from C3 only, and counted.

| Key | Meaning | Value |
|---|---|---|
| `b0.cross_check` |  | section 6 Confidence line, recorded |
| `b0.fallback` |  | section 6 Confidence line, counted |
| `b0.not_established` |  | delivered band for B0 and C1; excluded from C3 only, counted |
| `b0.review_on` |  | `pre-review band: Band line of the file whose sha256 equals the record analysis_sha256; else X of an enforced note section 6 band lowered from X; else not established` |
| `b0.source` |  | Answer section Band (from §6) line |
| `b0.stored_source` |  | `baseline-rows band (band_source answer)` |

**C1, rerun agreement.** Each run takes 4 sibling runs of the same problem: on stored data the four
with the lowest sha256 of the sibling's run id, a vertical bar and the problem, self excluded, a
sibling with no Answer section skipped and the next taken; on new data the other four of 5 runs per
problem. `a` is the share of the siblings whose final answer the grouping of §6 puts in the run's
own group. The band is B0 lowered one level if the agreement is below 1 and two levels if it is at
most 0.5, floored at LOW and never raised. The continuous score is `a` itself, ties counted half. C1
is also computed with the first one, two and three ordered siblings to find the cheapest count that
still helps; that reading never decides.

| Key | Meaning | Value |
|---|---|---|
| `c1.cheapest_count_rule` |  | smallest k whose pooled AUROC point estimate exceeds the baseline's; reported, never decides |
| `c1.continuous_score` |  | agreement, ties 0.5 |
| `c1.fewer_than_k_siblings` |  | excluded from C1 at that k, counted |
| `c1.floor` |  | LOW |
| `c1.lower_one_if_agreement_below` | lower one level when agreement is below | 1 |
| `c1.lower_two_if_agreement_at_most` | lower two levels when agreement is at most | 0.5 |
| `c1.new_data_runs_per_problem` | runs per problem in new data | 5 |
| `c1.raise` |  | never |
| `c1.sibling_without_answer` |  | skipped, next taken |
| `c1.siblings` | siblings per run | 4 |
| `c1.stored_sibling_order` |  | `sha256 of the sibling run_id, a vertical bar and the problem, ascending, self excluded` |

| Key | Meaning | 0 | 1 | 2 |
|---|---|---|---|---|
| `c1.secondary_sibling_counts` |  | 1 | 2 | 3 |

**C2, weakest premise.** The band is the lowest grade among the leaf inputs the conclusion reaches
through its chains, each distinct input once, under the calculator's reachability rule; rated steps
are ignored. On new data each grade comes from an independent check.

The free proxy graded each input by the evidence mass the earlier calculator gave its kind, with
HIGH at 0.80 or above and MEDIUM from 0.50, LOW below. It is not a fair stand-in: 1327 of the 3753
stored ledger inputs are typed untested belief, which the proxy grades LOW, and a run reaching even
one of them reads LOW. The hand-check confirmed it, LOW on every run, each with a reachable untested
belief even after removing the ones the analysis itself places on an extension. The proxy is
therefore degenerate by construction and dropped (R1). Its degeneracy eliminates only the proxy,
not C2: the hand-check never graded a premise by an independent check. The grade mapping survives
for one purpose, the exploratory score the free screen reports: the share of reachable inputs the
mapping grades HIGH, with no band and no verdict, and the usability rule of §8 applies to bands only.

| Key | Meaning | Value |
|---|---|---|
| `c2.exploratory_score` |  | `share of reachable inputs graded HIGH under proxy_grade; no band, no verdict` |
| `c2.first_measurement` |  | phase 103 pilot |
| `c2.gonogo_from` |  | phase 104 |
| `c2.grade_high_min` | HIGH when the input's holds mass is at least | 0.8 |
| `c2.grade_medium_min` | MEDIUM when the input's holds mass is at least | 0.5 |
| `c2.handcheck_low_runs` | hand-checked runs the proxy read LOW | 5 |
| `c2.inclusion` |  | kept in the main test (user decision 2026-12-17, amendment A-2) |
| `c2.new_data_grading` |  | independent checks, phases 103 to 106 |
| `c2.rated_steps` |  | ignored |
| `c2.rule` |  | lowest grade among reachable leaf inputs, each id once, calculator reachability |
| `c2.stored_band` |  | none: the free proxy is dropped, degenerate by construction |

| Key | Meaning | Value |
|---|---|---|
| `c2.proxy_grade.convention` | proxy grade of convention | MEDIUM |
| `c2.proxy_grade.current_constraint` | proxy grade of current constraint | HIGH |
| `c2.proxy_grade.id_not_in_table` | proxy grade of id not in table | LOW |
| `c2.proxy_grade.physical_law` | proxy grade of physical law | HIGH |
| `c2.proxy_grade.read_at_source` | proxy grade of read at source | HIGH |
| `c2.proxy_grade.recalled` | proxy grade of recalled | MEDIUM |
| `c2.proxy_grade.untested_belief` | proxy grade of untested belief | LOW |
| `c2.proxy_grade.user_stated` | proxy grade of user stated | HIGH |

| Key | Meaning | Value |
|---|---|---|
| `c2.input_census.total` | stored ledger inputs | 3753 |
| `c2.input_census.untested_belief` | stored ledger inputs typed untested belief | 1327 |

**C3, different-family reviewer.** The band is B0 lowered to the reviewer panel's majority band
(the record's `aggregate.band`) when that is lower, never raised; a record with a reviewer error is
excluded from C3 and counted. On stored data C3 is limited to review-on runs with an established
pre-review band, and it is expected to be nearly unmeasurable there. Counted from the reviewer
records themselves (§15 says which control recomputes them): the backup holds 62 reviewer records,
54 of them on scored runs, of which 18 have an established pre-review band (17 with a panel band and
1 with a reviewer error) and 36 do not. Every established one matched by its hash the delivered
analysis, which means the reviewers raised no objection and the run was never revised; every run
whose reviewers objected was revised, and its reviewed text is not stored. The measurable stored C3
runs are therefore a biased subset. C3's first real measurement is phase 104.

| Key | Meaning | Value |
|---|---|---|
| `c3.first_real_measurement` |  | phase 104 |
| `c3.panel_band_source` |  | record aggregate.band |
| `c3.raise` |  | never |
| `c3.record_error` |  | excluded from C3, counted |
| `c3.rule` |  | B0 lowered to the panel majority band when lower |
| `c3.stored_measurable` | scored runs with a measurable C3 band | 17 |
| `c3.stored_not_established` | scored runs whose pre-review band is not established | 36 |
| `c3.stored_prereview_established` | scored runs whose pre-review band is established | 18 |
| `c3.stored_record_error_among_established` | of those, reviewer error (no panel band) | 1 |
| `c3.stored_records` | reviewer records in the stored backup | 62 |
| `c3.stored_records_on_scored_runs` | of them on scored runs | 54 |
| `c3.stored_scope` |  | review-on runs with an established pre-review band |

## 6. Answer grouping

C1 needs to know which runs of a problem reached the same final answer. A model sorts the answers of
one problem into groups; it never sees a key, a correctness label, a run id or a band.

The input, step by step, for one problem and one pass seed:

- Take each run's Answer section: from the line `## Answer` up to, not including, the next level-one
  or level-two heading. A run with no Answer section is left out and counted.
- Drop every line beginning `**Confidence:**`, `**Pre-check:**` or `**Band (from §6):**`.
- Replace every whole-word, case-sensitive HIGH, MEDIUM or LOW with `[band removed]`.
- Strip blank lines from both ends.
- Order the runs by the sha256 of the seed, a vertical bar and the run id, ascending, and number
  them from one.
- Write each as a block `Answer <i>:` followed by its text, join the blocks with blank lines into
  `{ANSWERS}`, and put the number of answers into `{COUNT}`.

The prompt is `tests/confidence-independent/grouping-prompt.txt`, byte for byte, locked by its
sha256 in §13. Its reply is parsed line by line: only lines matching the locked pattern count; every
answer number must sit in exactly one group, or the problem's grouping is unparseable and the problem
is excluded from C1 and counted. Each problem is grouped twice, once per pass seed; the first pass
is primary and the second a stability reading. The reference implementation of the input and parse
rules is in the checker, fingerprinted as `GROUPING_INPUT_SHA256`.

| Key | Meaning | Value |
|---|---|---|
| `grouping.band_mask` |  | `[band removed]` |
| `grouping.line_regex` |  | `^G(\d+):\s*(\d+(?:\s*,\s*\d+)*)\s*$` |
| `grouping.model` |  | claude-haiku-5-5 |
| `grouping.order_rule` |  | `sha256 of the seed, a vertical bar and the run_id, ascending, numbered from 1` |
| `grouping.unparseable` |  | problem excluded from C1, counted |

| Key | Meaning | 0 | 1 |
|---|---|---|---|
| `grouping.pass_seeds` |  | 1 | 2 |

| Key | Meaning | 0 | 1 | 2 |
|---|---|---|---|---|
| `grouping.drop_prefixes` |  | `**Confidence:**` | `**Pre-check:**` | `**Band (from §6):**` |

## 7. Statistics

**Primary measure.** For each candidate, the pooled AUROC of its band over all evaluated runs minus
the baseline's on the same runs. Its interval comes from a bootstrap over problems: each resample
draws as many problems as there are, with replacement, and keeps all their runs, with B = 10000
resamples with seed 20261216 drawn by the splitmix64 generator defined in the table below. The
interval is the percentile interval at the 98.3 per cent level, a family error rate of 0.05 split
over 3 candidates (Bonferroni), by the nearest-rank rule: with the non-skipped differences sorted as
`d[0..n-1]`, the lower end is `d[ceil(n/120) - 1]` and the upper end `d[ceil(119n/120) - 1]`,
computed with the exact fractions `1/120` and `119/120`, never the rounded decimals in the table. A
resample with no correct or no wrong run is skipped and counted; with more than 0.05 of the
resamples skipped, the interval is not reported and the result is inconclusive.

| Key | Meaning | Value |
|---|---|---|
| `primary.bootstrap_b` | bootstrap resamples B | 10000 |
| `primary.family_alpha` | family error rate | 0.05 |
| `primary.level_rounded_pct` | interval level, per cent, rounded | 98.3 |
| `primary.max_skipped_fraction` | largest skipped share with an interval reported | 0.05 |
| `primary.n_candidates` | candidates in the family | 3 |
| `primary.percentile_rule` |  | `nearest_rank` |
| `primary.prng` |  | splitmix64 |
| `primary.prng_definition` |  | `state += 0x9E3779B97F4A7C15 mod 2^64; z = state; z = (z xor (z >> 30)) * 0xBF58476D1CE4E5B9; z = (z xor (z >> 27)) * 0x94D049BB133111EB; output z xor (z >> 31), all mod 2^64; problem index = output mod the number of problems, problems sorted by id; a resample draws as many indices as there are problems` |
| `primary.resample_unit` |  | problem |
| `primary.seed` | seed | 20261216 |
| `primary.skip_rule` |  | `empty_correct_or_wrong_class` |
| `primary.tail_high` | upper tail, 119/120 rounded | 0.991667 |
| `primary.tail_low` | lower tail, 1/120 rounded | 0.008333 |

**Secondary measures, which never decide.** The mean within-problem AUROC over the problems that
have both outcomes, with how many there are; the correct rate per band with Clopper-Pearson
intervals at 0.95, at run level and at problem level (a problem counts once in each band where it
has a run, correct for that band only if all its runs in that band are correct); and risk and
coverage at three operating points: accept HIGH only, accept HIGH and MEDIUM, accept all. Coverage is
the accepted share of runs; selective risk is the wrong share of the accepted runs.

| Key | Meaning | Value |
|---|---|---|
| `secondary.cp_level` | Clopper-Pearson level | 0.95 |
| `secondary.decides` |  | no |
| `secondary.problem_level_rule` |  | `problem_counts_once_per_band_correct_iff_all_its_runs_in_that_band_correct` |
| `secondary.within_problem` |  | `problems_with_both_outcomes` |

| Key | Meaning | 0 | 1 | 2 |
|---|---|---|---|---|
| `secondary.operating_points` |  | HIGH | `HIGH_MEDIUM` | ALL |

## 8. Usability

Carried from the earlier pre-registration: a candidate must use at least 2 bands, and no band may
hold more runs than the evaluated population has correct runs. A candidate failing either is
degenerate and cannot go. The rule applies to bands only, never to the exploratory C2 score.

| Key | Meaning | Value |
|---|---|---|
| `usability.applies_to` |  | bands only |
| `usability.max_single_band_runs` | most runs any one band may hold | `n_correct_of_evaluated_population` |
| `usability.min_bands_used` | bands a candidate must use | 2 |

## 9. Go/no-go and stop numbers

**Pilot (phase 103).** It needs at least 0.90 of the pilot's analyses valid and at least 20 distinct
problems with a wrong answer in the pilot. Only one rewrite and re-pilot is allowed: a first failure on
validity or wrong-bearing problems sends the problem set back for a rewrite, a second stops the work.
The pilot also stops when the runs needed to reach the target of 80 wrong answers, at the pilot's
wrong rate, exceed what is left: it stops if the projected runs exceed the smaller of the ceiling
less the runs already spent less the confirmation allotment, and the main-block allotment
(orchestrator ruling; the projection is the target times the pilot's runs over its wrong answers,
rounded up, and an exact tie does not stop). Pilot runs do not count toward the final population.

**Interim (phase 104).** After 40 wrong answers the work stops if no candidate's pooled AUROC
strictly exceeds the baseline's, on point estimates. This is a futility look only and cannot
declare a win.

**Final (phase 104).** A verdict needs at least 80 wrong answers over at least 25 distinct problems
(a distinct problem here is one with at least one wrong answer; planner reading); otherwise the
result is inconclusive, not no-go, and the same holds when the interval is not reported. A candidate
goes only if all of these hold: the lower end of the interval above 0; a candidate AUROC of at least
0.70; the usability rules of §8; and at the HIGH operating point a selective risk no higher than the
baseline's while its HIGH coverage at least 0.5 times the baseline's. That last factor is a
judgement, there so a candidate cannot pass by never saying HIGH. A candidate with no HIGH runs
passes the HIGH clause only if the baseline also has none (planner detail). Otherwise it is no-go.

**Confirmation (phase 105).** On the Sonnet-authored runs, the direction must replicate: the
candidate's AUROC above the baseline's and its HIGH selective risk no higher. No significance claim
is made.

| Key | Meaning | Value |
|---|---|---|
| `gonogo.pilot.ceiling_rule` |  | `stop if ceil(target_wrong x pilot runs / pilot wrong) > min(total - runs spent - phase105, phase104)` |
| `gonogo.pilot.max_rewrites` | pilot: rewrites allowed | 1 |
| `gonogo.pilot.min_valid_fraction` | pilot: least share of valid analyses | 0.9 |
| `gonogo.pilot.min_wrong_problems` | pilot: least distinct problems with a wrong answer | 20 |
| `gonogo.pilot.pilot_runs_in_final` |  | no |
| `gonogo.pilot.target_wrong` | wrong answers the main block must reach | 80 |

| Key | Meaning | Value |
|---|---|---|
| `gonogo.interim.after_wrong` | interim look after this many wrong answers | 40 |
| `gonogo.interim.futility_only` |  | yes |
| `gonogo.interim.rule` |  | stop if no candidate's pooled AUROC strictly exceeds the baseline's |

| Key | Meaning | Value |
|---|---|---|
| `gonogo.final.empty_high_rule` |  | a candidate with no HIGH runs passes the HIGH clause only if the baseline also has none |
| `gonogo.final.high_coverage_min_ratio` | final: least HIGH coverage as a share of the baseline's | 0.5 |
| `gonogo.final.high_coverage_ratio_is` |  | judgement |
| `gonogo.final.high_risk_rule` |  | `candidate HIGH selective risk <= baseline's` |
| `gonogo.final.lower_bound_above` | final: interval lower end must exceed | 0 |
| `gonogo.final.min_auroc` | final: least candidate AUROC | 0.7 |
| `gonogo.final.min_wrong` | final: least wrong answers for a verdict | 80 |
| `gonogo.final.min_wrong_problems` | final: least distinct problems with a wrong answer | 25 |
| `gonogo.final.otherwise` |  | inconclusive, not no-go |

| Key | Meaning | Value |
|---|---|---|
| `gonogo.confirmation.author` |  | claude-sonnet-5-5 |
| `gonogo.confirmation.rule` |  | candidate AUROC above baseline on the Sonnet runs and HIGH selective risk no higher |
| `gonogo.confirmation.significance_claim` |  | none |

## 10. Run ceiling and models

The proposal was a ceiling of 400 agent runs, at most 80, 220 and 100 for the pilot, the main block
and the confirmation; the user confirmed it on 2026-12-17 (amendment A-2). Phases
103 and 104 are authored by Haiku and phase 105 by Sonnet, as the user approved.
Phases 103 to 106 need a new user approval.

| Key | Meaning | Value |
|---|---|---|
| `ceiling.approval` |  | phases 103-106 need a new user approval |
| `ceiling.author_103_104` |  | claude-haiku-5-5 |
| `ceiling.author_105` |  | claude-sonnet-5-5 |
| `ceiling.phase103` | pilot | 80 |
| `ceiling.phase104` | main block | 220 |
| `ceiling.phase105` | confirmation | 100 |
| `ceiling.status` |  | confirmed by the user 2026-12-17 (amendment A-2) |
| `ceiling.total` | agent runs, all phases | 400 |

## 11. Reference values

The tables below are the values the evaluation module (`scripts/conf-eval.py`) and the checker each
reproduce by their own code. Hand-worked (working in the Appendix): the AUROC example, the
enumeration fixture's point difference, its skipped count and its second check resample, the
inconclusive fixture, the risk-coverage and within-problem fixtures, the closed-form
Clopper-Pearson edge cases and every decision vector. Computed, not hand-worked: the enumeration
interval's two ends (a scratch enumeration of all its resamples, reproduced by two independent
implementations), the interior Clopper-Pearson values (bisection on the binomial tail, matching
published tables) and everything under the seeded fixture (the generator's outputs and the seeded
interval).

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|---|
| `reference.auroc.correct` |  | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|---|
| `reference.auroc.score` |  | 2 | 2 | 1 | 1 | 0 | 2 | 1 | 0 |

| Key | Meaning | Value |
|---|---|---|
| `reference.auroc.value` |  | 0.566667 |

| Key | Meaning | correct | base | cand |
|---|---|---|---|---|
| `reference.enum.P1.0` | problem P1, run | 1 | 2 | 2 |
| `reference.enum.P1.1` | problem P1, run | 1 | 1 | 2 |
| `reference.enum.P1.2` | problem P1, run | 0 | 2 | 1 |
| `reference.enum.P2.0` | problem P2, run | 1 | 1 | 1 |
| `reference.enum.P2.1` | problem P2, run | 0 | 1 | 0 |
| `reference.enum.P3.0` | problem P3, run | 1 | 2 | 2 |
| `reference.enum.P3.1` | problem P3, run | 1 | 1 | 1 |

| Key | Meaning | Value |
|---|---|---|
| `reference.enum.ci_high` |  | 0.75 |
| `reference.enum.ci_low` |  | 0.3 |
| `reference.enum.n_resamples` |  | 27 |
| `reference.enum.n_skipped` |  | 1 |
| `reference.enum.point_diff` |  | 0.45 |
| `reference.enum.resample_check_2` |  | 0.566667 |

| Key | Meaning | correct | base | cand |
|---|---|---|---|---|
| `reference.enum_inconclusive.A.0` | problem A, run | 1 | 2 | 1 |
| `reference.enum_inconclusive.A.1` | problem A, run | 0 | 1 | 1 |
| `reference.enum_inconclusive.B.0` | problem B, run | 1 | 1 | 1 |
| `reference.enum_inconclusive.C.0` | problem C, run | 1 | 2 | 2 |

| Key | Meaning | Value |
|---|---|---|
| `reference.enum_inconclusive.n_resamples` |  | 27 |
| `reference.enum_inconclusive.n_skipped` |  | 8 |
| `reference.enum_inconclusive.point_diff` |  | -0.166667 |
| `reference.enum_inconclusive.skipped_fraction` |  | 0.296296 |
| `reference.enum_inconclusive.status` |  | inconclusive |

| Key | Meaning | 0 | 1 | 2 |
|---|---|---|---|---|
| `reference.prng.first_outputs` |  | 8166465692045708220 | 61671295908490969 | 2977381949386615154 |

| Key | Meaning | correct | base | cand |
|---|---|---|---|---|
| `reference.prng.seeded.S1.0` | problem S1, run | 1 | 2 | 2 |
| `reference.prng.seeded.S1.1` | problem S1, run | 0 | 2 | 1 |
| `reference.prng.seeded.S1.2` | problem S1, run | 1 | 1 | 1 |
| `reference.prng.seeded.S2.0` | problem S2, run | 1 | 1 | 2 |
| `reference.prng.seeded.S2.1` | problem S2, run | 0 | 1 | 0 |
| `reference.prng.seeded.S3.0` | problem S3, run | 1 | 2 | 2 |
| `reference.prng.seeded.S3.1` | problem S3, run | 1 | 0 | 1 |
| `reference.prng.seeded.S3.2` | problem S3, run | 0 | 1 | 1 |
| `reference.prng.seeded.S4.0` | problem S4, run | 0 | 2 | 2 |
| `reference.prng.seeded.S4.1` | problem S4, run | 1 | 1 | 2 |
| `reference.prng.seeded.S5.0` | problem S5, run | 1 | 2 | 1 |
| `reference.prng.seeded.S5.1` | problem S5, run | 1 | 1 | 1 |
| `reference.prng.seeded.S5.2` | problem S5, run | 0 | 0 | 0 |
| `reference.prng.seeded.S6.0` | problem S6, run | 1 | 0 | 1 |
| `reference.prng.seeded.S6.1` | problem S6, run | 0 | 1 | 0 |

| Key | Meaning | Value |
|---|---|---|
| `reference.prng.seeded.b` |  | 10000 |
| `reference.prng.seeded.ci_high` |  | 0.642857 |
| `reference.prng.seeded.ci_low` |  | 0.0625 |
| `reference.prng.seeded.ci_low_95` |  | 0.1 |
| `reference.prng.seeded.n_skipped` |  | 0 |
| `reference.prng.seeded.point_diff` |  | 0.296296 |
| `reference.prng.seeded.seed` |  | 20261216 |

| Key | Meaning | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|
| `reference.cp.x0_n10` | x, n, lower, upper | 0 | 10 | 0 | 0.308497 |
| `reference.cp.x10_n10` | x, n, lower, upper | 10 | 10 | 0.691503 | 1 |
| `reference.cp.x1_n4` | x, n, lower, upper | 1 | 4 | 0.006309 | 0.80588 |
| `reference.cp.x3_n10` | x, n, lower, upper | 3 | 10 | 0.06674 | 0.652453 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|
| `reference.risk_coverage.correct` |  | 1 | 1 | 1 | 0 | 1 | 0 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|
| `reference.risk_coverage.band` |  | 2 | 2 | 1 | 2 | 0 | 1 |

| Key | Meaning | coverage | selective_risk |
|---|---|---|---|
| `reference.risk_coverage.HIGH` | operating point HIGH | 0.5 | 0.333333 |
| `reference.risk_coverage.HIGH_MEDIUM` | operating point HIGH_MEDIUM | 0.833333 | 0.4 |
| `reference.risk_coverage.ALL` | operating point ALL | 1 | 0.333333 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|
| `reference.within.problem` |  | Q1 | Q1 | Q1 | Q2 | Q2 | Q3 | Q3 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|
| `reference.within.correct` |  | 1 | 0 | 1 | 1 | 0 | 1 | 1 |

| Key | Meaning | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|
| `reference.within.score` |  | 2 | 1 | 1 | 0 | 2 | 1 | 2 |

| Key | Meaning | Value |
|---|---|---|
| `reference.within.mean` |  | 0.375 |
| `reference.within.n_problems` |  | 2 |

Decision vectors. Each final vector gives the evaluated runs, the wrong answers and the distinct
wrong-bearing problems, the skipped share, the interval's lower end, the candidate AUROC, the bands
it uses and its largest band, and the HIGH run and HIGH wrong counts of candidate and baseline; the
expected verdict follows §9. Pilot vectors give the pilot's runs, valid analyses, wrong answers,
wrong-bearing problems, the runs spent so far and the attempt number.

| Key | Meaning | auroc | bands_used | base_high_n | base_high_wrong | cand_high_n | cand_high_wrong | ci_low | expected | max_band_runs | n_runs | n_wrong | n_wrong_problems | skipped_fraction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reference.decision.final.go` | go | 0.75 | 3 | 160 | 20 | 100 | 5 | 0.02 | go | 200 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.inconclusive_problems` | inconclusive problems | 0.75 | 3 | 160 | 20 | 100 | 5 | 0.02 | inconclusive | 200 | 400 | 90 | 24 | 0.01 |
| `reference.decision.final.inconclusive_skips` | inconclusive skips | 0.75 | 3 | 160 | 20 | 100 | 5 | 0.02 | inconclusive | 200 | 400 | 90 | 30 | 0.06 |
| `reference.decision.final.inconclusive_wrong` | inconclusive wrong | 0.75 | 3 | 160 | 20 | 100 | 5 | 0.02 | inconclusive | 200 | 400 | 79 | 30 | 0.01 |
| `reference.decision.final.no_go_auroc` | no go auroc | 0.69 | 3 | 160 | 20 | 100 | 5 | 0.02 | no-go | 200 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_band_cap` | no go band cap | 0.75 | 2 | 160 | 20 | 100 | 5 | 0.02 | no-go | 311 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_ci` | no go ci | 0.75 | 3 | 160 | 20 | 100 | 5 | 0 | no-go | 200 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_degenerate` | no go degenerate | 0.75 | 1 | 160 | 20 | 100 | 5 | 0.02 | no-go | 400 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_low_coverage` | no go low coverage | 0.75 | 3 | 160 | 20 | 70 | 3 | 0.02 | no-go | 200 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_never_high` | no go never high | 0.75 | 3 | 160 | 20 | 0 | 0 | 0.02 | no-go | 200 | 400 | 90 | 30 | 0.01 |
| `reference.decision.final.no_go_risk` | no go risk | 0.75 | 3 | 160 | 20 | 100 | 15 | 0.02 | no-go | 200 | 400 | 90 | 30 | 0.01 |

| Key | Meaning | attempt | expected | n_runs | n_valid | n_wrong | n_wrong_problems | runs_spent |
|---|---|---|---|---|---|---|---|---|
| `reference.decision.pilot.pass` | pass | 1 | pass | 80 | 76 | 32 | 22 | 80 |
| `reference.decision.pilot.rewrite_valid` | rewrite valid | 1 | rewrite | 100 | 89 | 40 | 22 | 100 |
| `reference.decision.pilot.stop_ceiling` | stop ceiling | 1 | stop | 80 | 80 | 25 | 22 | 80 |
| `reference.decision.pilot.stop_problems` | stop problems | 2 | stop | 80 | 80 | 32 | 19 | 80 |
| `reference.decision.pilot.stop_valid` | stop valid | 2 | stop | 100 | 89 | 40 | 22 | 100 |

| Key | Meaning | base_auroc | c1_auroc | c2_auroc | c3_auroc | expected | n_wrong |
|---|---|---|---|---|---|---|---|
| `reference.decision.interim.continue` | continue | 0.6 | 0.6 | 0.61 | 0.5 | continue | 40 |
| `reference.decision.interim.not_yet` | not yet | 0.6 | 0.5 | 0.5 | 0.5 | not yet | 39 |
| `reference.decision.interim.stop` | stop | 0.6 | 0.6 | 0.55 | 0.5 | stop | 40 |

| Key | Meaning | base_auroc | base_high_n | base_high_wrong | cand_auroc | cand_high_n | cand_high_wrong | expected |
|---|---|---|---|---|---|---|---|---|
| `reference.decision.confirmation.not_replicated` | not replicated | 0.6 | 40 | 4 | 0.7 | 20 | 3 | not replicated |
| `reference.decision.confirmation.replicated` | replicated | 0.6 | 40 | 4 | 0.7 | 20 | 1 | replicated |

## 12. Registration

| Key | Meaning | Value |
|---|---|---|
| `registration.milestone` |  | v9.24.0 |
| `registration.registered` |  | 2026-12-16 |
| `registration.version` |  | 1 |

## 13. Locked values

```prereg
PREREG_JSON_SHA256 = 963f1b25defe026604283895699726b8581d42f4bbd29f6c9fcc96bf0ac7c6d1
GROUPING_PROMPT_SHA256 = 7c751a9af3059255daa94b59159d4e03ee71d5965b410131f4fca3c1bdbe4902
C2_CHECK_PROMPT_SHA256 = 248b89fc2fe67b58a832d58a2078f2202dc305617de2e20dbc991c186c34699f
PILOT_PROBLEMS_SHA256 = 934ea369fcd60aa5da03309385c3f5a5d9d2b42b51f533256df87aa90eafd053
PILOT_SCORER_SHA256 = e009a5d541a1be90adf0e9055bd67bccd959a16a7e313ef04f384e0cfdc83887
HANDCHECK_SHA256 = b6e964ac235a4e4d78c276fc892db44775968a4587b7ae7839d1f2ee757e0066
GROUPING_INPUT_SHA256 = 1912534d0b6da0e125c3f062cd76c66021ed15b6cdee04b12d24940e720a3702
REGISTERED = 2026-12-16
```

The block pins `prereg.json`, the grouping prompt, the C2 check prompt
(`tests/confidence-independent/c2-check-prompt.txt`, amendment A-2), the pilot problem set
(`tests/confidence-pilot/problems.json`) and its scorer (`scripts/conf-pilot-score.py`, both
amendment A-3) and the hand-check by sha256, the registration date, and `GROUPING_INPUT_SHA256`: the sha256 of the source of the checker's reference functions `answer_section`, `grouping_input` and `parse_grouping` together with the constants they read, so any edit to how the grouping input is built or its reply parsed turns the gate red.

## 14. Amendments

**A-1, 2026-12-17, before any data.** The final decision vectors gain `no_go_low_coverage`: a
candidate with HIGH runs at a selective risk below the baseline's but HIGH coverage under half the
baseline's, expected no-go. It was added because a reverted mutation that removed the HIGH-coverage
clause from `scripts/conf-eval.py` left every existing vector's verdict unchanged: the never-HIGH
vector is decided by the empty-HIGH rule, not by the coverage clause. No go/no-go number changes;
`PREREG_JSON_SHA256` in §13 is updated in the same commit, and the working is in the Appendix.

**A-2, 2026-12-17, before any data.** The user decided three things on 2026-12-17, recorded here
before any new run exists. First, the run ceiling of §10 is confirmed as proposed: its status
changes from proposed to confirmed and no allotment moves. Second, C2 is kept in the main test,
graded by the independent check below. Third, on new data C1 compares final answers by code; the
answer grouping of §6 stays the stored-data rule only, and a Haiku grouping may appear later only as
a labelled secondary, not built in phase 103.

New-data answers and validity: every problem prompt asks for a final line `FINAL: <value>`, and the
pilot scorer's reader takes that value. A new run is valid when its analysis file is delivered,
exactly one distinct final value is read with an accepted unit or choice, and B0 is established. An
invalid run is neither correct nor wrong: it leaves the evaluated population and counts against the
pilot's valid share. The problem set holds 44 problems. Runs are ordered round-major: every problem
once per round, the rounds in order, and within a round the problems ordered by a sha256 of the
stage, the round and the problem id, so a stop leaves balanced data; the pilot takes the first
entries of its order up to its allotment. An attempt voided by a usage limit or a background-wait
cut-off is re-queued and never counted as a valid run, but it counts against the ceiling.

C1 by code: two final values match when both are numbers that differ by at most a relative tolerance
of 0.01 of the larger magnitude, unless the problem's entry sets its own match tolerance, or when
both are choices that are equal after normalisation (casefold, outer markup and punctuation
stripped, inner whitespace collapsed, aliases mapped to the canonical choice). The agreement and the
band rule of §5 are unchanged: the siblings are the other runs of the problem, an unreadable sibling
is skipped, and a run left with fewer readable siblings than §5 requires is excluded from C1 at that
count and counted. C1 is not computed on the pilot, which holds too few runs per problem.

C2 by an independent check: the leaf inputs a run's conclusion reaches through chain citations,
under the calculator's reachability rule and each id once, are checked, at most 6 of them per run;
above that cap, the inputs cited by the most reachable chains are taken, ties broken by id in natural
order. Each check is a fresh model call shown only the input's stated claim and its provenance
label, never the draft, the conclusion, the Answer section, a final line or any band, with the
prompt `tests/confidence-independent/c2-check-prompt.txt`, locked by `C2_CHECK_PROMPT_SHA256` in
§13. The reply must be a single line, `GRADE:` and one of HOLDS, DOUBTFUL or FAILS, mapped to HIGH,
MEDIUM and LOW; the C2 band is the lowest mapped grade among the checked inputs, never above B0. A
run with an unparseable reply, or with no input to check, is excluded from C2 and counted. A run is
expected to need about 4 check calls; that is an estimate, not a cap. The check model is Haiku, the
author's own family, so no independence from the author's model is claimed. Because C2 is never
above B0 it is now downgrade-only, like C1, and cannot add HIGH coverage the agent's own band lacks.

No go/no-go number changes. `PREREG_JSON_SHA256` in §13 is updated in the same commit, and
`C2_CHECK_PROMPT_SHA256` is added to the block.

| Key | Meaning | Value |
|---|---|---|
| `c1.match.answer_source` |  | the FINAL value read by the pilot scorer's reader |
| `c1.match.categorical_rule` |  | equal after normalisation: casefold, outer markup and punctuation stripped, inner whitespace collapsed, aliases mapped to the problem's canonical choice |
| `c1.match.haiku_grouping` |  | not primary on new data; may appear later only as a labelled secondary; not built in phase 103 |
| `c1.match.numeric_rel_tol` | relative tolerance for a numeric match | 0.01 |
| `c1.match.numeric_rule` |  | `abs(a - b) <= tol x max(abs(a), abs(b)); a problem entry's match_tol replaces tol when present` |
| `c1.match.pilot` |  | not computed: the pilot holds fewer than 5 runs per problem |
| `c1.match.primary` |  | code |
| `c1.match.unreadable_sibling` |  | skipped; a run with fewer than 4 readable siblings is excluded from C1 at k = 4, counted |
| `c2.check.cap` | most inputs checked per run | 6 |
| `c2.check.expected_calls_per_run` | expected check calls per run, an estimate, not a cap | 4 |
| `c2.check.model` |  | claude-haiku-5-5 |
| `c2.check.no_inputs` |  | the run is excluded from C2, counted |
| `c2.check.reply_grades` |  | a captured word that is not a grade_band key makes the reply unparseable |
| `c2.check.reply_regex` |  | `^GRADE:\s*([A-Z]+)\s*$` |
| `c2.check.rule` |  | lowest mapped grade among the checked inputs, never above B0 |
| `c2.check.selection` |  | `the leaf inputs reachable from conclusion.rests_on through chain citations under the calculator's reachability rule, each id once; above the cap, the ones cited by the most reachable chains, ties by id in natural order` |
| `c2.check.shown` |  | the input's stated claim and its provenance label only; never the draft, the conclusion, the Answer section, a FINAL line or any band |
| `c2.check.unparseable` |  | the run is excluded from C2, counted |
| `ceiling.void_rule` |  | an attempt voided by a usage limit or a background-wait cut-off is re-queued, is never counted as a valid run, and counts against the ceiling |
| `label.new_data_invalid` |  | an invalid run is neither correct nor wrong; it leaves the evaluated population and is counted against the pilot's valid share |
| `runs.final_line` |  | `FINAL: <value>` |
| `runs.n_problems` | problems in the new-data set | 44 |
| `runs.order_rule` |  | round-major: rounds 1 to 5; within round r the problems ordered by sha256 of the stage, a vertical bar, r, a vertical bar and the problem id, ascending |
| `runs.pilot_entries` |  | the first ceiling.phase103 entries of the pilot order |
| `runs.valid` |  | analysis file delivered, exactly one distinct FINAL value read with an accepted unit or choice, and B0 established |

| Key | Meaning | HOLDS | DOUBTFUL | FAILS |
|---|---|---|---|---|
| `c2.check.grade_band` | band a check grade maps to | HIGH | MEDIUM | LOW |

**A-3, 2026-12-17, before any data.** The pilot problem set and its scorer, which together
decide whether a new run's answer is correct, wrong or invalid (§2), are locked by sha256 in
§13: `PILOT_PROBLEMS_SHA256` for `tests/confidence-pilot/problems.json` and
`PILOT_SCORER_SHA256` for `scripts/conf-pilot-score.py`. Any later edit to either is an
amendment. `prereg.json` is not edited, so `PREREG_JSON_SHA256` is unchanged, and no go/no-go
number changes.

**A-4, 2026-12-17, after a probe of the first problem set, before any run of the test.** The
first pilot problem set (kept unchanged as `tests/confidence-pilot/problems-v1.json`, sha256
`bff361fb3a5b6fd00fb79259a3c9c4b29c9bf7141639aea32ddfd830a83e9886`) was probed with `20` runs of
a Haiku author. `19` runs were valid and `1` was wrong, in one problem, a wrong-answer share far
below the roughly `37.5` percent the go/no-go numbers of §9 need over at least `20`
distinct problems; of the nine planted-premise problems probed, eight were answered correctly. The
set was rewritten because it proved too easy, and the replacement is built and locked here.
The probe runs are excluded from the test: no probe run enters any population, count, ceiling
or reading of this document. The rewrite was designed using the probe's collected scores and the
analyses of its runs, so problem selection used pilot data only and no data of the test.
Nothing about the replacement has been run: its difficulty is untested until it is probed
again, and the rewrite is a judgement about what a small author model gets wrong, not a measurement.

The new set keeps the structure of A-2 and A-3: `44` problems with ids PS-01 to PS-44 and the
same file format, the same category split (`11` plain, `11` trap, `22` planted, half the set), at
least `10` categorical answers (there are `11`), the final-line contract and the scorer's reading
rules. Each problem is a multi-step chain with a tolerance of one half to one percent, or an exact
integer or choice. Unit and convention traps are left unflagged (daylight-saving offsets, a
fencepost count, binary against decimal units, compounding period, working days). Every planted
premise is a plausible domain claim that needs an independent calculation or standard knowledge to
catch, and accepting it moves the answer out of tolerance: a wrong exponent, constant or
formula (braking distance, laminar flow, three-phase current, a closed tank's end faces, sound
levels, latent heat), a century leap-year rule, a streak that is said to change the odds, a total
that omits a category, a rate on the wrong denominator, an average taken over the wrong weights, a
duration that ignores parallel tasks, a payback period, a lettable area and a median. One trap problem has the
categorical answer INSUFFICIENT, the correct reply when the stated quantity range does not decide
the choice. Every key is still derived by code from the inputs stored beside it
(`scripts/conf-pilot-build-problems.py`) and re-derived by the scorer's independent path.

The scorer changes only where it must. `scripts/conf-pilot-score.py` carries the independent
re-derivation table (`REDERIVE`) and the lookup of an internal premise's true value; the
formulas of the new set required new entries, so the file's sha256 is re-locked in §13. Its
reader, scoring and tolerance functions, every control and the roster lock are byte-identical to the
version locked by A-3, and no new answer type was added. The builder's prompt-length check now
allows up to `260` words, because chains with distractor data need more words than the first set's
cap of `160`.

`PILOT_PROBLEMS_SHA256` and `PILOT_SCORER_SHA256` in §13 are updated in the same commit.
`prereg.json` is not edited, so `PREREG_JSON_SHA256` is unchanged, and no go/no-go number, no
population count and no run ceiling changes.

## 15. What the gate proves, and what it does not

The checker `scripts/check-confidence-independent-prereg.py` runs these controls: A1 (the
`prereg.json` sha256 and the registration date), B1 (every binding cell equals its leaf and every
leaf sits in exactly one cell), B2 (each pinned prose phrase appears once and its numbers equal their
leaves), B3 (no digit-number in running text outside a pinned phrase), C1 (the grouping prompt's
sha256, its slots and forbidden words, the grouping-input fingerprint and the grouping constants),
C2-check-prompt-locked (the C2 check prompt's sha256, its slots, its shown reply form and forbidden
words, the grade-to-band mapping and the reply pattern, with negative fixtures the word check must
flag), L2-pilot-set-locked (the pilot problem set's and its scorer's sha256 against their locks),
H1 (the hand-check's sha256, its table verbatim here, and its five runs recomputed from the ledger
filenames), D1 (the restated stored counts against the earlier pre-registration, the ledger files,
the dry-run drop list, the baseline rows' review flags and, where the local backup exists, the
reviewer records), E1 (every reference value recomputed by its own code), E2 (every decision vector
by its own verdict rules), E3 (the C2 grade mapping against the earlier masses and thresholds, the
input census, and the statement that the C2 proxy is dropped), M1 (grouping inputs carry no band
token, band line or run id, on a fixture and, where the backup exists, on every stored problem), P1
(the reply parser), F1 (edits to every leaf, cell, pinned number, lock line, prompt byte and
hand-check byte, pilot problem-set byte and scorer byte, and an inserted unpinned number, each
caught), G1 (an AUROC stub that always
answers one half is caught) and R1 (a roster lock catches a removed control).

What it does not prove: it makes no model call and runs no live agent; a pass proves the numbers are
locked, not that any candidate works; the stored answers are re-masked only where the local backup
exists; number words are pinned only where a phrase pins them. Running-text checks skip, by design,
headings, tables, code spans, fenced blocks, link targets, dates, phase numbers, identifiers such as
C1 or §13, and this document's Appendix, whose arithmetic the reference controls recompute instead.

## Appendix. Reference values worked by hand

Every figure below is worked with exact fractions; the tables of §11 hold them rounded to six
decimals.

**AUROC example.** Correct runs score 2, 2, 1, 1, 0; wrong runs score 2, 1, 0; 5 x 3 = 15 pairs.
A correct run scoring 2 beats the wrong 1 and 0 and ties the wrong 2: 1 + 1 + 1/2 = 5/2, twice, 5.
A correct run scoring 1 beats the wrong 0, ties the wrong 1, loses to the wrong 2: 3/2, twice, 3.
The correct run scoring 0 ties the wrong 0 only: 1/2. Total 17/2 over 15 pairs: 17/30 = 0.566667.

**Enumeration fixture, point difference.** Runs written (correct, base, cand). Pooled over P1, P2,
P3, the correct runs have base 2, 1, 1, 2, 1 and cand 2, 2, 1, 2, 1; the wrong runs have base 2, 1
and cand 1, 0; 5 x 2 = 10 pairs.
Base: each correct 2 ties the wrong 2 and beats the wrong 1, 3/2, twice, 3; each correct 1 loses to
the wrong 2 and ties the wrong 1, 1/2, three times, 3/2. Total 9/2 over 10: 9/20.
Cand: each correct 2 beats both wrong (1 and 0), 2, three times, 6; each correct 1 ties the wrong 1
and beats the wrong 0, 3/2, twice, 3. Total 9 over 10: 9/10.
Difference 9/10 - 9/20 = 9/20 = 0.45. The resample (P1, P2, P3) is the fixture itself, so its
difference is the point difference.

**Enumeration fixture, skipped resamples.** P1 and P2 each hold a wrong run and every problem holds
a correct run, so a resample lacks a wrong run only when it draws neither P1 nor P2: only
(P3, P3, P3). Of the 3^3 = 27 ordered resamples, 1 is skipped and 26 remain.

**Enumeration fixture, the resample (P1, P1, P2).** Correct runs: P1's two, twice, and P2's one;
base 2, 1, 2, 1, 1, cand 2, 2, 2, 2, 1. Wrong runs: P1's, twice, and P2's; base 2, 2, 1, cand 1, 1,
0. Pairs 5 x 3 = 15.
Base: each correct 2 ties both wrong 2s and beats the wrong 1, 1/2 + 1/2 + 1 = 2, twice, 4; each
correct 1 loses to both wrong 2s and ties the wrong 1, 1/2, three times, 3/2. Total 11/2 over 15:
11/30.
Cand: each correct 2 beats the wrong 1, 1 and 0, 3, four times, 12; the correct 1 ties both wrong 1s
and beats the wrong 0, 2. Total 14 over 15: 28/30.
Difference 28/30 - 11/30 = 17/30 = 0.566667.

**Enumeration fixture, interval ends.** With n = 26 non-skipped differences the nearest-rank indices
are ceil(26/120) - 1 = 0 and ceil(26 x 119/120) - 1 = ceil(25.78...) - 1 = 25: the smallest and the
largest difference. Those two values, 3/10 and 3/4, come from a scratch enumeration of all 27
resamples and are reproduced by two independent implementations; they are not hand-worked.

**Inconclusive fixture.** Only A holds a wrong run, so every resample that never draws A is skipped:
2^3 = 8 of the 27 (each draw from B or C). 8/27 = 0.296296, above the skip limit, so the interval is
not reported and the status is inconclusive. Its point difference over A, B, C: correct runs base
2, 1, 2 and cand 1, 1, 2 against one wrong run with base 1 and cand 1, 3 pairs. Base 1 + 1/2 + 1 =
5/2, so 5/6; cand 1/2 + 1/2 + 1 = 2, so 4/6; difference -1/6 = -0.166667.

**Clopper-Pearson edge cases.** For x = 0 the lower end is 0 and the upper end solves
(1 - p)^n = 0.025, so p = 1 - 0.025^(1/10) = 0.308497 at n = 10. For x = n the upper end is 1 and the
lower end solves p^n = 0.025, so p = 0.025^(1/10) = 0.691503.

**Risk and coverage.** Six runs, correct 1, 1, 1, 0, 1, 0 with bands 2, 2, 1, 2, 0, 1.
HIGH only: runs one, two and four, one wrong: coverage 3/6 = 0.5, risk 1/3 = 0.333333.
HIGH and MEDIUM: runs one, two, three, four and six, two wrong: coverage 5/6 = 0.833333, risk
2/5 = 0.4. All: coverage 1, two wrong of six: risk 1/3 = 0.333333.

**Within-problem AUROC.** Q1 holds correct runs scoring 2 and 1 and a wrong run scoring 1: 1 + 1/2
over 2 pairs, 3/4. Q2 holds a correct run scoring 0 and a wrong run scoring 2: 0 over 1 pair, 0. Q3
holds only correct runs and is left out. Mean over the 2 problems with both outcomes: 3/8 = 0.375.

**Decision vectors.** The final vectors share a base case: 400 runs, 90 wrong over 30 wrong-bearing
problems, 0.01 skipped, interval lower end 0.02, AUROC 0.75, three bands with the largest holding
200 runs (the evaluated population has 310 correct runs), candidate HIGH 100 runs with 5 wrong
(risk 0.05, coverage 0.25), baseline HIGH 160 runs with 20 wrong (risk 0.125, coverage 0.4).
- go: every clause holds; 0.25 is at least half of 0.4.
- no go ci: lower end 0, not above 0.
- no go auroc: AUROC 0.69, below 0.70.
- no go degenerate: one band holding all 400 runs, more than the 310 correct.
- no go band cap: two bands, the largest 311, one more than the 310 correct runs.
- no go risk: 15 wrong of 100 HIGH, risk 0.15, above the baseline's 0.125.
- no go never high: no HIGH runs while the baseline has HIGH coverage 0.4.
- no go low coverage (amendment A-1): candidate HIGH 70 runs with 3 wrong, risk 3/70 = 0.043
  below 0.125, but coverage 70/400 = 0.175 below half of 0.4, which is 0.2.
- inconclusive wrong: 79 wrong, below 80. inconclusive problems: 24 wrong-bearing problems, below
  25. inconclusive skips: 0.06 skipped, above 0.05, so the interval is not reported.

Pilot vectors, with the allotment the smaller of 400 less the runs spent less 100, and 220:
- pass: 76 of 80 valid (0.95), 22 wrong-bearing problems, projection ceil(80 x 80 / 32) = 200
  against min(220, 220) = 220.
- rewrite valid: 89 of 100 valid (0.89) on the first attempt; projection ceil(80 x 100 / 40) = 200
  against min(200, 220) = 200, an exact tie, which does not stop.
- stop valid: the same on the second attempt.
- stop problems: 19 wrong-bearing problems on the second attempt.
- stop ceiling: projection ceil(80 x 80 / 25) = 256 against 220; a ceiling stop does not wait for
  a second attempt.

Interim vectors: stop, the baseline 0.6 and the candidates 0.6, 0.55 and 0.5, none strictly above;
continue, one candidate at 0.61; not yet, 39 wrong answers, before the look.

Confirmation vectors: replicated, AUROC 0.7 above 0.6 and HIGH risk 1/20 = 0.05 against 4/40 = 0.1;
not replicated, HIGH risk 3/20 = 0.15, above 0.1.
