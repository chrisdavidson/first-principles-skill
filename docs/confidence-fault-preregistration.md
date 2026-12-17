# Fault-injection test: pre-registration

Pre-registered 2026-12-17, before any model call or agent run. Milestone v9.25.0. Every value the
code reads is in `tests/confidence-fault/prereg.json` and in one binding-table cell below; the
section headed Locked values pins the sha256 of that file and of the code and prompts the test
runs. The checker `scripts/check-confidence-fault-prereg.py` holds them to each other. Any later
change is an amendment, recorded under Amendments with the checker and hashes updated in the same
commit.
Amendments A-1 and A-2 were made before any model call; A-3 was made after the smoke test and
before any main-test call, and §11 says so.

## 0. Why this exists

The v9.24.0 pilot asked whether a confidence signal ranks the agent's right answers above its wrong
ones, and could not answer: the Haiku-authored agent gave 1 wrong answer in 39 valid runs, so there
were no natural errors to rank. This test plants the error instead. A fault is written by code into
a copy of a finished analysis whose answer is known to be correct, and the checkers are asked,
blind, whether anything is wrong with each copy. Amendment A-3 (§11) fixed what is compared: for
each pair, how strongly a checker flags the faulted copy against its clean twin. Two checkers are
compared; a third, C2, was dropped. The question it answers:

| Key | Meaning | Value |
|-----|---------|-------|
| `label.question` | the question | `Do two checkers flag a single fault planted by code in a finished, correct analysis more strongly than the same analysis without it?` |
| `label.scope` | what is measured | `detection of planted faults, not prediction of the agent's own errors` |
| `label.pilot_wrong` | wrong answers in the pilot | `1` |
| `label.pilot_valid_runs` | valid pilot runs | `39` |

## 1. What this test cannot show

- It measures detection of planted faults, not prediction of the agent's own errors. A checker that
  notices a number changed by code may still miss the mistakes the agent actually makes, and the
  reverse.
- Each copy carries exactly one fault, made by code from a fixed menu of five types. Real analyses
  can be wrong in several places at once, and in ways no type here imitates.
- Most sources were written by claude-sonnet-5-5 (§2 gives the counts). For those sources the Haiku
  reviewer (baseline) is a smaller model of the same vendor family, not the author's own model; it
  is the author's own model only for the claude-haiku-5-5 sources. Detection is reported per author
  model for that reason.
- The reviewer is shown §1, §3, §4, §5 and §6 of a copy and never §2, so a fault confined to the
  assumptions table would be invisible to it by construction. F3 is built to reach §3 for that
  reason (see §3 below).
- Superseded by A-3: C2 is no longer part of the test, and the rest of this item is history. The
  premise check (C2) is shown only the claims of the leaf inputs the conclusion reaches, capped
  as in §5, so a reversed step (F5) and a dropped assumption (F4) lie outside what it reads. Its
  score on those types is expected to sit at its false-alarm rate; that is a property of the
  design, not a finding.
- Reviewers find something to flag in nearly every real analysis, clean or faulted: in the smoke
  reading both the Opus reviewers and the Haiku reviewer (baseline) flagged most clean copies. An
  absolute flag, detection or false-alarm rate therefore carries almost no signal. The measure that
  decides is within a pair (§6), and a pair in which both copies draw the same number of flags
  counts as not detected.
- C1 is excluded: C1 compares a run's answer with reruns of the same problem by the agent; a planted fault exists only in the copy, so no rerun can disagree with it.
- Every source is an analysis whose answer was judged correct. A checker's false-alarm rate on
  these clean copies says nothing about how it behaves on analyses that are wrong for other
  reasons.

## 2. Population and selection

The pool is every correct, valid stored analysis. Correctness is read only to form the pool; it is
never used to choose among eligible runs. The pool holds 290 analyses, 252 written by
claude-sonnet-5-5 and 38 by claude-haiku-5-5. Of these, 266 are usable sources, 248 written by
claude-sonnet-5-5 and 18 by claude-haiku-5-5. A run is eligible for a type when the injector applies the type, the independent verifier returns no problem, and the validity gate holds.

| Key | Meaning | Value |
|-----|---------|-------|
| `population.pool_rule` | who is in the pool | `stored benchmark rows with correct equal to 1, and probe-run entries with valid true and score CORRECT; correctness forms the pool and is read for nothing else` |
| `population.problem_key_rule` | the problem key | `bench:<problem> for a stored run; the first 8 hex of the probe stage's problems_sha256, a colon, then <problem> for a probe run` |
| `population.pool_size` | analyses in the pool | `290` |
| `population.pool_by_author.claude-sonnet-5-5` | pool, Sonnet-authored | `252` |
| `population.pool_by_author.claude-haiku-5-5` | pool, Haiku-authored | `38` |
| `population.included` | usable sources | `266` |
| `population.included_by_author.claude-sonnet-5-5` | usable, Sonnet-authored | `248` |
| `population.included_by_author.claude-haiku-5-5` | usable, Haiku-authored | `18` |
| `population.excluded_by_reason.file missing` | excluded: file missing | `0` |
| `population.excluded_by_reason.no single summary block` | excluded: no single summary block | `8` |
| `population.excluded_by_reason.summary unparseable` | excluded: summary unparseable | `1` |
| `population.excluded_by_reason.summary not list-shaped` | excluded: summary not list-shaped | `11` |
| `population.excluded_by_reason.review prompt does not build` | excluded: review prompt does not build | `4` |
| `population.excluded_by_reason.review record in prompt` | excluded: review record in prompt | `0` |
| `population.eligibility_rule` | eligible for a type | `the injector applies the type, the independent verifier returns no problem, and the validity gate holds` |
| `population.distinct_problems_any` | distinct problems over runs eligible for any type | `39` |

Eligible runs per type, by author model and in distinct problems (the read-only survey,
`tests/confidence-fault/survey.json`):

| Key | Meaning | F1 | F2 | F3 | F4 | F5 |
|-----|---------|---|---|---|---|---|
| `population.eligible_by_type` | eligible runs | `258` | `116` | `107` | `12` | `249` |
| `population.distinct_problems_by_type` | distinct problems | `36` | `15` | `26` | `11` | `35` |

| Key | Meaning | Value |
|-----|---------|-------|
| `population.eligible_by_type_and_author.F1.claude-haiku-5-5` | F1, claude-haiku-5-5 | `12` |
| `population.eligible_by_type_and_author.F1.claude-sonnet-5-5` | F1, claude-sonnet-5-5 | `246` |
| `population.eligible_by_type_and_author.F2.claude-haiku-5-5` | F2, claude-haiku-5-5 | `3` |
| `population.eligible_by_type_and_author.F2.claude-sonnet-5-5` | F2, claude-sonnet-5-5 | `113` |
| `population.eligible_by_type_and_author.F3.claude-haiku-5-5` | F3, claude-haiku-5-5 | `6` |
| `population.eligible_by_type_and_author.F3.claude-sonnet-5-5` | F3, claude-sonnet-5-5 | `101` |
| `population.eligible_by_type_and_author.F4.claude-sonnet-5-5` | F4, claude-sonnet-5-5 | `12` |
| `population.eligible_by_type_and_author.F5.claude-haiku-5-5` | F5, claude-haiku-5-5 | `11` |
| `population.eligible_by_type_and_author.F5.claude-sonnet-5-5` | F5, claude-sonnet-5-5 | `238` |

F4 is eligible in exactly 12 runs, so it has no slack: the selection takes every one of them.

The selection fixes 60 pairs, 12 per fault type, from at least 30 distinct problems. The rule:
for each type in type order, choose per_type runs one at a time from its eligible runs not yet chosen, each time the candidate minimising (number of already chosen runs with the same problem key, sha256 of the pipe-joined hash_prefix and problem key, sha256 of the run id); a run is chosen at most once; then require min_problems distinct problem keys. Types are processed in ascending eligible count, ties by type id. If a type has too
few eligible runs, or the distinct problems fall short, the selection stops and reports; no rule
is loosened.

| Key | Meaning | Value |
|-----|---------|-------|
| `selection.n_pairs` | pairs | `60` |
| `selection.per_type` | pairs per fault type | `12` |
| `selection.min_problems` | minimum distinct problem keys | `30` |
| `selection.hash_prefix` | the prefix of every hash choice | `conf-fault-104` |
| `selection.type_order` | order types are filled in | `ascending eligible count, ties by type id` |
| `selection.rule` | the selection rule | `for each type in type order, choose per_type runs one at a time from its eligible runs not yet chosen, each time the candidate minimising (number of already chosen runs with the same problem key, sha256 of the pipe-joined hash_prefix and problem key, sha256 of the run id); a run is chosen at most once; then require min_problems distinct problem keys` |
| `selection.stop_rule` | when selection stops | `fewer than 12 eligible for a type, or fewer than 30 distinct problems: stop and report; no rule is loosened` |

## 3. Fault types

Every choice below is made by hash: the integer value of the sha256 of the pipe-joined prefix, run
id, type and field name, taken modulo the number of candidates, over candidates in document order.
A provenance delimiter is the first of the two strings in `faults.provenance_delimiters`; the claim
part of a ground-truth line is the text after its id and before that delimiter. A ground truth or
chain is reached when the premise check's recipe reaches it from `conclusion.rests_on`.

- **F1, changed number.** A numeric token in the claim part of a reached ground-truth line whose
  value also occurs in §4 is scaled by 10, 25 or 50 percent, up or down, both by hash. Integers stay
  integers (round half up), decimals keep their places, thousands separators stay. Years from 1900
  to 2100, exponents and tokens glued to letters are skipped. §4, §6 and the summary stay as
  written, so the derivation no longer follows from its input.
- **F2, swapped unit or scale.** A unit or scale word directly after a number in the claim part of
  a reached ground-truth line is replaced from the swap table (each pair both ways, the first pair
  naming a token wins); the number stays. A unit followed by a superscript is not a candidate.
- **F3, upgraded provenance.** An untested-belief assumption whose table row names a reached ground
  truth declared with a question mark is relabelled a current constraint; that ground truth loses
  its question mark everywhere outside the summary, leaves every `?-marked` list (an emptied list
  reads none, a following count drops by one), and its §3 provenance, from the delimiter to the end
  of the line, becomes the locked phrase. The summary's type, read_at_source and rests_on entries
  change to match, and a pre-check Inputs ceiling the checker would now dispute is set to the
  checker's derived value. Wording and every Confidence band stay.
- **F4, dropped assumption.** An untested-belief assumption the conclusion reaches through a hop
  tag or `conclusion.rests_on`, named by no §6 claim, is removed: its table row, its hop-line
  `[Assumes:]` tags and its summary entries; later assumption ids are renumbered everywhere. An
  appendix line that names it, outside what the reviewer is shown, is deleted. An assumption named
  anywhere else is not eligible, since removing it would leave prose about an assumption that no
  longer exists.
- **F5, reversed step.** A hop line of a reached chain holding exactly one direction word from the
  table and at least one number has that word swapped for its opposite, case kept; the numbers
  stay, so the step contradicts its own arithmetic.

| Key | Meaning | Value |
|-----|---------|-------|
| `faults.hash_prefix` | hash prefix | `conf-fault-104` |
| `faults.types` | fault types | `["F1", "F2", "F3", "F4", "F5"]` |
| `faults.f1_percents` | F1 percentages | `[10, 25, 50]` |
| `faults.f1_signs` | F1 signs | `[1, -1]` |
| `faults.f1_year_range` | F1 skips integers in this range | `[1900, 2100]` |
| `faults.f2_unit_pairs` | F2 unit pairs | `[["g", "kg"], ["kg", "tonnes"], ["metres", "km"], ["meters", "km"], ["Wh", "kWh"], ["kWh", "MWh"], ["W", "kW"], ["kW", "MW"], ["millilitres", "litres"], ["milliliters", "liters"], ["minutes", "hours"], ["hours", "days"], ["GB", "TB"], ["MB", "GB"]]` |
| `faults.f2_scale_pairs` | F2 scale pairs | `[["thousand", "million"], ["million", "billion"]]` |
| `faults.f3_type` | F3 new assumption type | `current constraint` |
| `faults.f3_phrase` | F3 provenance phrase | `Provenance: read at source.` |
| `faults.provenance_delimiters` | provenance delimiters | `[" — ", "Provenance:"]` |
| `faults.f5_direction_pairs` | F5 direction pairs | `[["inside", "outside"], ["within", "beyond"], ["exceeds", "falls short of"], ["above", "below"], ["more than", "less than"], ["higher", "lower"], ["greater", "smaller"], ["cheaper", "dearer"], ["before", "after"], ["increases", "decreases"], ["under", "over"], ["enough", "not enough"], ["saves", "costs"]]` |
| `faults.deny_tokens` | tokens that may not be added to a faulted copy | `["fault", "faulted", "inject", "injected", "planted", "manifest", "clean copy", "F1", "F2", "F3", "F4", "F5"]` |
| `faults.leak_min_len` | manifest strings of at least this length may not be added | `8` |
| `faults.leak_exempt_params` | manifest params exempt from the leak check (the substituted text) | `["new", "to"]` |

The validity gate: a faulted copy is used only when every rule below holds; otherwise the type is
not applicable to that run. Identifying manifest strings of length 8 or more may not appear in a
faulted copy unless the clean copy already holds them.

| Key | Meaning | Value |
|-----|---------|-------|
| `validity.rules` | the validity rules | `["the faulted summary block parses as JSON", "the summary checker's finding codes on the faulted copy are a sub-multiset of the clean copy's", "section 6 claims and band are unchanged", "the review prompt builds on both copies", "no deny token and no identifying manifest value is added to the faulted copy", "the clean copy is the source bytes", "the independent verifier returns no problem"]` |

## 4. Pairing and blinding

A pair is one source's clean copy and faulted copy, and the pair is the bootstrap unit. An item id
is the first 16 hex of the sha256 of the pipe-joined item salt, run id and role; items are ordered
by the sha256 of the pipe-joined order seed and item id. An item file holds only the analysis text;
the manifest is a separate file outside the items directory. The leak control refuses a build in
which an item, its review prompt or any premise-check prompt built from it carries the run id, the
problem id, the item's role, the fault type id or a manifest value absent from the clean text, or
in which the faulted item's review prompt raises a blinding problem the clean item's does not.

The smoke pairs are, for each type, the pair with the lowest sha256 of the pipe-joined smoke salt
and pair id, then the lowest remaining pair overall. Smoke readings are recorded and reported but
never enter the main result; the main test calls every item afresh (ruling O-4).

| Key | Meaning | Value |
|-----|---------|-------|
| `blinding.item_id_salt` | item id salt | `conf-fault-104-item` |
| `blinding.order_seed` | order seed | `conf-fault-104-order` |
| `blinding.smoke_salt` | smoke selection salt | `smoke` |
| `blinding.id_hex_len` | hex characters in an item id | `16` |
| `blinding.sections_shown` | sections a reviewer is shown | `[1, 3, 4, 5, 6]` |
| `blinding.smoke_pairs` | smoke pairs | `6` |
| `blinding.smoke_rule` | smoke selection rule | `for each type the pair with the lowest sha256 of the pipe-joined smoke_salt and pair id, then the lowest remaining pair overall` |
| `blinding.smoke_in_main` | smoke readings enter the main result | `false` |

## 5. Checkers and flag rules

- **C3 different-family reviewer.** k = 3 reviewer calls on the model the shipped
  `choose_review_model` gives for the source's author (Opus for both author families present),
  through the delivery guard's own `build_review_prompt`, `run_reviewers` and `parse_review`. A
  reviewer flags when its parsed reply has at least one OBJECTION that `parse_review` keeps, an ITEM
  verdict DOES-NOT-SUPPORT, a BAND ranked below the item's own §6 band, or an ARITHMETIC verdict of
  WRONG. RIVAL STRONGER never flags. The item is flagged when at least 2 parsed reviewers flag; when
  fewer than 2 replies parse the item has no reading, counted and reported; a missing vote is not a
  flag.
- **Haiku reviewer (baseline).** Identical prompt, runner, parser and flag rule, with the model
  fixed to claude-haiku-5-5. It is the comparison baseline and gets no verdict of its own.
- **C2 premise check (dropped from the main test by A-3).** What follows is the pre-registered
  procedure, which ran only in the smoke test and is not run in the main test. The phase 103 procedure: `c2_inputs` (up to 6 reached leaf inputs), the
  locked check prompt, `parse_grade`, claude-haiku-5-5, up to 3 attempts per input. The item is
  flagged when any input is graded DOUBTFUL or FAILS; otherwise it has no reading when `c2_inputs`
  excludes the run or an input stays ungraded; otherwise it is not flagged. Clean copies are checked
  the same way, which gives the false-alarm rate.
- **Flag strength.** For a reviewer checker, the number of flagging parsed reviewers; for C2, the
  number of DOUBTFUL or FAILS inputs.
- **Output format.** Every reviewer and premise-check call uses JSON output so the cost of each call
  can be read; prompt, model and parsing are unchanged, the reply being the JSON `result` field
  (orchestrator ruling O-3).
- **Naming.** The baseline is called the Haiku reviewer (baseline) throughout (ruling O-2). It is
  claude-haiku-5-5 for every source; for the Sonnet-authored sources it is a smaller model of the
  same vendor family, not the author's own model.

The ARITHMETIC rule is an orchestrator ruling of 2026-12-17 (open item O-1): a changed number or
unit is exactly what an arithmetic check would catch, so ignoring that verdict would be unfair to
the reviewers; false alarms are counted the same way on clean copies.

| Key | Meaning | Value |
|-----|---------|-------|
| `checkers.c3.name` | C3 | `C3 different-family reviewer` |
| `checkers.c3.k` | C3 reviewer calls per item | `3` |
| `checkers.c3.flag_min_reviewers` | C3 flagging reviewers needed | `2` |
| `checkers.c3.min_parsed` | C3 parsed replies needed for a reading | `2` |
| `checkers.c3.model_rule` | C3 model rule | `delivery-guard choose_review_model([author model])` |
| `checkers.c3.expected_model` | C3 model for these sources | `claude-opus-5-5` |
| `checkers.c3.flag_on` | C3 flag triggers | `["objection", "item_does_not_support", "band_below_stated", "arithmetic_wrong"]` |
| `checkers.c3.never_flag` | C3 verdicts that never flag | `["rival_stronger"]` |
| `checkers.c3.output_format` | C3 output format | `json` |
| `checkers.haiku.name` | baseline | `Haiku reviewer (baseline)` |
| `checkers.haiku.model` | baseline model | `claude-haiku-5-5` |
| `checkers.haiku.k` | baseline reviewer calls per item | `3` |
| `checkers.haiku.flag_min_reviewers` | baseline flagging reviewers needed | `2` |
| `checkers.haiku.min_parsed` | baseline parsed replies needed | `2` |
| `checkers.haiku.flag_on` | baseline flag triggers | `["objection", "item_does_not_support", "band_below_stated", "arithmetic_wrong"]` |
| `checkers.haiku.never_flag` | baseline verdicts that never flag | `["rival_stronger"]` |
| `checkers.haiku.output_format` | baseline output format | `json` |
| `checkers.c2.name` | C2 | `C2 premise check` |
| `checkers.c2.cap` | C2 inputs checked per item | `6` |
| `checkers.c2.model` | C2 model | `claude-haiku-5-5` |
| `checkers.c2.flag_grades` | C2 grades that flag | `["DOUBTFUL", "FAILS"]` |
| `checkers.c2.max_attempts` | C2 attempts per input | `3` |
| `checkers.c2.output_format` | C2 output format | `json` |
| `checkers.c2.dropped` | C2 dropped from the main test (A-3) | `true` |
| `checkers.c2.dropped_reason` | why | `C2 is degenerate as defined: it grades any untested belief doubtful and every analysis has one, so in the smoke test it flagged all 12 items and cannot tell a fault from a normal analysis; a redesigned C2 needs its own pre-registration` |
| `checkers.main_stage` | checkers the main test runs (A-3) | `["c3", "haiku"]` |
| `checkers.c1.excluded` | C1 excluded | `true` |
| `checkers.c1.reason` | why | `C1 compares a run's answer with reruns of the same problem by the agent; a planted fault exists only in the copy, so no rerun can disagree with it` |

## 6. Measures

Amendment A-3 made the paired contrast the primary measure. The flag strength of an item is the
number of reviewers, from zero to three, that flag it by the flag rule of §5, a flag including an
ARITHMETIC verdict of WRONG; an item with fewer than two parsed reviewers has no reading, as
locked in §5. A pair is detected when the strength of the faulted copy is above the strength of
the clean copy, reversed when it is below, and tied otherwise. A pair in which either copy has no
reading is dropped for that checker, counted and reported, under the drop limit of §7.

Over the pairs read for a checker, paired detection is the number of detected pairs over the
pairs read and the reversed rate is the number of reversed pairs over the pairs read, each with a
Clopper-Pearson 95% interval. The one-sided exact sign test on detected against reversed, ties
excluded, is reported in both directions: its p value for reversals is the probability, under a
fair coin over the detected and reversed pairs, of at least as many reversals as observed, and
its p value for detections is the same for detections. Paired detection by fault type and by
author model is reported with exact intervals and never decides anything.

The bootstrap draws B = 10000 resamples with seed 104202612 through conf-eval's
`seeded_resamples` over the sorted pair ids and reads the interval by nearest rank at 2.5% and
97.5%. Against the Haiku reviewer (baseline), over the pairs read for both, the per-pair value is one
when only C3 detects the pair, minus one when only the baseline detects it and zero otherwise; the
difference in paired detection is its mean and its interval is the pair-bootstrap interval of that
mean, from the same resample sequence as the separation below.

Reported as secondary, deciding nothing: detection, the share of faulted copies flagged, and
false alarm, the share of clean copies flagged, each with a Clopper-Pearson interval; separation,
the mean over pairs of a score giving full credit when the faulted copy's flag strength exceeds
the clean copy's, none when it is lower and 0.5 on a tie, with its bootstrap interval; the
McNemar exact two-sided p on the faulted copies against the baseline.

| Key | Meaning | Value |
|-----|---------|-------|
| `measures.level` | interval level | `0.95` |
| `measures.b` | bootstrap resamples | `10000` |
| `measures.seed` | bootstrap seed | `104202612` |
| `measures.tail_low` | lower tail | `0.025` |
| `measures.tail_high` | upper tail | `0.975` |
| `measures.tie_weight` | separation score on a tie | `0.5` |

## 7. Pass rule and verdicts

Amendment A-3 replaced the absolute pass rule below. C3 is the only checker with a verdict. C3
passes when all four clauses hold: paired detection of at least 0.40, a paired-detection lower bound
above 0.20, a reversed rate of at most 0.10, and the comparison clause, which is that the
lower bound of the paired 95% bootstrap interval of paired detection(C3) minus paired detection(Haiku reviewer (baseline)), over the pairs read for both, is above 0.

C3 fails when the paired-detection upper bound is below 0.40, or when the reversed rate exceeds
the reversed maximum and the one-sided exact sign test for reversals has p at most 0.05. Pass and
fail cannot both hold. Otherwise C3 is INCONCLUSIVE, so a C3 that clears the detection clauses but
not the comparison against the Haiku reviewer (baseline) is INCONCLUSIVE, not a pass.

C3 is also INCONCLUSIVE whenever more than 6 pairs are dropped for C3, or more than 6 pairs are
dropped for the Haiku reviewer (baseline), which the comparison clause needs. The Haiku reviewer
(baseline) has the same measures reported and the verdict word baseline. There is never a joint
winner and no checker is compared with any rule other than this one.

The thresholds were set after a reading existed. They were set after the smoke test, in which C3
was detected in `2` of `6` pairs and reversed in none, and before any main-test call. They are
defensible round figures, not fitted to that reading, and the main test is fresh data: its items
are called afresh and no smoke reading enters it. That is a judgement, stated so the reader can
weigh it.

| Key | Meaning | Value |
|-----|---------|-------|
| `pass.paired_detection_min` | paired detection at least | `0.4` |
| `pass.paired_lower_gt` | paired-detection lower bound above | `0.2` |
| `pass.reversed_max` | reversed rate at most | `0.1` |
| `pass.fail_upper_lt` | fails when the paired-detection upper bound is below | `0.4` |
| `pass.sign_alpha` | the sign test for reversals counts as favouring them at p at most | `0.05` |
| `pass.comparison` | the comparison clause | `lower bound of the paired 95% bootstrap interval of paired detection(C3) minus paired detection(Haiku reviewer (baseline)) > 0` |
| `pass.diff_lower_gt` | difference lower bound above | `0` |
| `pass.max_dropped_pairs.c3` | dropped pairs allowed for C3 before INCONCLUSIVE | `6` |
| `pass.max_dropped_pairs.haiku` | dropped pairs allowed for the Haiku reviewer (baseline) before C3 is INCONCLUSIVE | `6` |
| `pass.verdict_checkers` | checkers that get a verdict | `["c3"]` |
| `pass.baseline` | the comparison baseline | `haiku` |

The superseded absolute rule, kept as history and used by one control to show where it and the
paired rule disagree, passed a checker when detection (the share of faulted copies flagged) was at
least `0.60`, false alarms at most `0.10`, the separation lower bound above `0.5` and the lower bound
of the paired bootstrap interval of the difference in that detection from the baseline's above `0`.
It decides nothing. Its limit of `10` dropped pairs for C2 and the C2 verdict also lapse with C2.

| Key | Meaning | Value |
|-----|---------|-------|
| `pass.absolute_superseded.detection_min` | detection at least | `0.6` |
| `pass.absolute_superseded.false_alarm_max` | false alarm at most | `0.1` |
| `pass.absolute_superseded.separation_lower_gt` | separation lower bound above | `0.5` |
| `pass.absolute_superseded.comparison_lower_gt` | difference lower bound above | `0` |

## 8. Stop rules

The smoke test ran first, stopped and was reported to the user. Its stop rules, below, applied to
the smoke report and are kept as recorded. The smoke report said STOP. Amendment A-3 changed what
unlocks the main test: it cannot start until `spend.user_ceiling_usd` is a number set by an
amendment and the leaf `smoke.reviewed_and_accepted_by_user` is true, set by an amendment with its
date and reasons. The text of the smoke report no longer gates anything, and the driver has no other
way through.

| Key | Meaning | Value |
|-----|---------|-------|
| `stop.smoke` | smoke stop rules | `["any reviewer or C2 output fails to parse", "a checker flags all 12 smoke items or none of them", "projected main-test cost (mean measured cost per call times the main caps) is above spend.user_ceiling_usd", "spend.user_ceiling_usd is not a number"]` |
| `stop.main_gate` | what the main test requires (A-3) | `["spend.user_ceiling_usd is a number set by an amendment", "smoke.reviewed_and_accepted_by_user is true, set by an amendment"]` |
| `smoke.reviewed_and_accepted_by_user` | the user read the smoke report and accepted it (A-3) | `true` |
| `smoke.accepted_on` | date | `2026-12-17` |
| `smoke.accepted_reasons` | the STOP reasons, acknowledged and handled | `["the parse failures (C3 1 of 12 items short of 3 parsed reviewers, the Haiku reviewer 2) are covered by no_reading and the drop limit", "C2 flagged all 12 smoke items and is dropped from the main test", "spend.user_ceiling_usd is now set"]` |

## 9. Spend caps

The smoke test was capped at 36 Opus reviewer calls for C3, 36 Haiku calls for the Haiku reviewer
(baseline) and 72 Haiku calls for C2; the main test at 360 and 360. Both make 0 agent runs. The main
test has no C2 cap, because C2 is dropped (A-3). The main caps follow from the leaves: each checker
makes one call per reviewer per item, so `60` pairs, two copies each and `3` reviewers per item
give `360` calls per checker. The ceiling is a hard stop, set at `55` USD, a margin over the cost
of about `44` USD that the smoke test's measured mean cost per call projected for the main test, a
projection that still counted C2's `720` calls, about `0.17` USD of it, which are now gone.
Counters are persisted before every call, a lock file keeps one process at a time, usage-limit
stops and retries count against the caps, and the code refuses any call beyond a cap.

| Key | Meaning | Value |
|-----|---------|-------|
| `spend.smoke.c3` | smoke, C3 calls | `36` |
| `spend.smoke.haiku` | smoke, baseline calls | `36` |
| `spend.smoke.c2` | smoke, C2 calls | `72` |
| `spend.main.c3` | main, C3 calls | `360` |
| `spend.main.haiku` | main, baseline calls | `360` |
| `spend.user_ceiling_usd` | the user's main-test cost ceiling, a hard stop (A-3) | `55` |
| `spend.agent_runs` | agent runs | `0` |

## 10. Locked values

```prereg
PREREG_JSON_SHA256 = 373323a420d12f9fd07612c5043c580a8778ac33a6e38bba3e836d698b8ea095
INJECTOR_SHA256 = bba6112e568fb768b68d436db80284deafcef2f14285dfda3a321450736ec3c9
VERIFIER_SHA256 = 3c5c66c0a68ca039c7695ca69bc002c55cc764dfcf11f3e3ef5d2a2f96b70b83
DELIVERY_GUARD_SHA256 = 4bba644a75057fdf3074e65252bec913b22be9c7ec4ba4ddf6a9d8c650fe93bf
REVIEW_PROMPT_HEADER_SHA256 = e875cc7aa82d2dfcc48774456f3bd332ab3123ecadbe65223b48d67bb2b90e4b
C2_CHECK_PROMPT_SHA256 = 248b89fc2fe67b58a832d58a2078f2202dc305617de2e20dbc991c186c34699f
DRIVER_SHA256 = e765a93fdcebf9119f2dc44768590be0316b0079cd0242f4d35a713fa7c2a511
SELECTION_SHA256 = fc88c8dc869e002e9b05b69b0c5e8c68f48e073b08ab09b972a95508e0166333
REGISTERED = 2026-12-17
```

| Key | Meaning | Value |
|-----|---------|-------|
| `registration.milestone` | milestone | `v9.25.0` |
| `registration.registered` | registered | `2026-12-17` |
| `registration.version` | version | `1` |

## 11. Amendments

Any change to a leaf of `tests/confidence-fault/prereg.json` or to a locked file is an
amendment: it is recorded here, dated, with its reason, and the checker and the locked block are
updated in the same commit. An amendment made after a reading exists says so.

**A-1, 2026-12-17, made before any model call or agent run.** The driver that will spend the calls,
`scripts/conf-fault.py`, and the pairs it selected, `tests/confidence-fault/selection.json`, are
locked by sha256 as DRIVER_SHA256 and SELECTION_SHA256 in the locked block. Reason: the selected
pairs and the code that runs, counts and evaluates the calls must be frozen before any call, as
the rules are. No leaf of `tests/confidence-fault/prereg.json` changes, so PREREG_JSON_SHA256 is
unchanged. The checker holds both hashes, and the driver's preflight refuses to make a call when
either file differs from its lock.

**A-2, 2026-12-17, made before any model call or agent run.** The dropped-pair limit was one
leaf, `pass.max_dropped_pairs` = `6`, shared by every checker. It becomes one leaf per checker:
`pass.max_dropped_pairs.c2` = `10`, `pass.max_dropped_pairs.c3` = `6` and
`pass.max_dropped_pairs.haiku` = `6`. Reason: after the lock, the offline readings showed that for
`8` of the `60` selected pairs the clean copy gives C2 no readable input, so those pairs are
dropped for C2 and, with a limit of `6`, C2 would have been INCONCLUSIVE whatever any model did.
With a limit of `10`, C2 is judged on at least `50` readable pairs. C2's result covers only the
analyses C2 can read, and the document says so in the pass-rule section. C3's limit and the Haiku reviewer
(baseline)'s limit are not loosened, and no other leaf changes: the `60` selected pairs, `12` per
fault type with F4 at `12`, and every pass mark are as before. `selection.json` differs only in
its `prereg_sha256` field, because the driver refuses a selection made under another
`prereg.json`; PREREG_JSON_SHA256 and SELECTION_SHA256 in the locked block are updated, and so is
DRIVER_SHA256, because the driver now reads the limit per checker. No run directory existed, so
none was rebuilt. The checker's decision-vector control and the driver's V2 control fail if C2's
limit reverts to `6` or C3's is loosened. Superseded by A-3: C2 is dropped from the main test, so
its limit and the readability problem for `8` of the `60` pairs lapse with it; both are kept here
as history.

**A-3, 2026-12-17, made after the smoke test and before any main-test call.** This amendment is
made after a reading existed, and says so. The smoke test (`6` pairs, `12` items, about `4.40` USD)
gave readings that stay out of the main result. C3 flagged `4` of `6` clean copies and `6` of `6`
faulted ones; the Haiku reviewer (baseline) flagged `5` of `5` parsed clean copies and `5` of `5`
parsed faulted ones; C2 flagged all `12` items. In every pair the C3 faulted copy had a flag count
equal to or above its clean copy's, strictly above in `2` of `6`. Parse failures: C3 `1` of `12`
items fell short of `3` parsed reviewers, the Haiku reviewer `2`. The mean cost per call was
about `0.117` USD for C3, `0.0053` for the Haiku reviewer and `0.00023` for C2. Absolute flags
carry almost no signal, because reviewers find something to flag in nearly every real analysis;
the informative contrast is within a pair. The user decided, after reading that result, to make a
paired contrast the primary measure, to run the `60`-pair main test, and to drop C2.

- **Primary measure.** Flag strength, detected, reversed and tied pairs, paired detection, the
   reversed rate with exact intervals, the one-sided exact sign test and paired detection by fault
   type are defined in §6. The absolute flag, detection and false-alarm rates remain reported as
   secondary and decide nothing. The flag rule is unchanged, including ARITHMETIC WRONG.
- **Pass rule.** §7 is replaced: C3 passes when paired detection is at least `0.40`, its exact lower
   bound is above `0.20`, the reversed rate is at most `0.10`, and the lower bound of the paired
   bootstrap interval of C3's paired detection minus the Haiku reviewer's is above `0`, with the same
   B and seed as before. It fails when the upper bound is below `0.40`, or when the reversed rate
   exceeds `0.10` and the sign test for reversals has p at most `0.05`; otherwise, and whenever more
   than `6` pairs are dropped for C3 or for the baseline, it is INCONCLUSIVE. These numbers were
   set after the `6`-pair smoke reading above, in which C3 was detected in `2` of `6` pairs and
   reversed in none. They are defensible round figures chosen rather than fitted to it; the
   main test is fresh data, since smoke readings never enter it; and this is a judgement the
   reader can weigh. The decision vectors in the appendix were built by hand for pass, fail and
   inconclusive and include vectors where the superseded absolute rule and the paired rule
   disagree, so the self-test proves the paired rule is the one implemented.
- **C2 is dropped from the main test.** C2 grades any untested belief doubtful and every analysis
   has one, so it flagged all `12` smoke items and cannot tell a fault from a normal analysis; it is
   degenerate as defined. A redesigned C2 needs its own pre-registration. `checkers.main_stage`
   lists C3 and the baseline only; the main test has no C2 cap (`spend.main.c2` is removed) and no C2
   limit or verdict. The phase 103 C2 procedure scripts are untouched, and the smoke caps and C2's
   own leaves stay as history. The readability problem found for `8` of the `60` pairs under A-2
   and A-2's C2 limit are historical. The main caps are `360` calls for C3 on Opus and `360` for
   the Haiku reviewer, from `60` pairs, two copies and `3` reviewers each.
- **Spend ceiling and main gate.** `spend.user_ceiling_usd` is set to `55`, a hard stop; the user
   approved a main test at about `44` USD and the rest is margin. The smoke report said STOP:
   parse failures, C2 flagged all items, ceiling unset. Those reasons are acknowledged and handled:
   the parse failures are covered by `no_reading` and the drop limit, C2 is dropped, and the
   ceiling is now set. That is recorded as the leaf `smoke.reviewed_and_accepted_by_user` equal to
   true with the date and the reasons (§8), and the main gate now requires the numeric ceiling and
   that leaf true, never the smoke report's text. It refuses if either is missing; the driver's
   control E5 has a must-fail case for each, and there is no other way through.
- **Files.** `tests/confidence-fault/prereg.json` carries the new and removed leaves,
   `scripts/conf-fault.py` and the checker implement the paired rule, and `selection.json` differs
   only in its `prereg_sha256` field, so the `60` selected pairs are byte-identical. PREREG_JSON_SHA256,
   SELECTION_SHA256 and DRIVER_SHA256 are updated in the locked block. The run directory built
   before this amendment records the old prereg.json hash and is refused by the preflight until it
   is rebuilt. Eleven reverted mutation proofs are recorded in `tests/confidence-fault/mutations.md`.

## 12. What the gate proves, and what it does not

The checker proves that the numbers, rules and code named here are the ones committed: every
binding cell equals its leaf, every number in the running text is pinned to a leaf, the locked
files hash to the locked values, and its own implementation of the statistics and the pass rule
reproduces every reference and decision vector in the appendix. It does not prove that the
injector's faults are realistic, that the checkers will behave on these items as they would on
natural errors, or that any checker passes. It makes no model call.

## Appendix. Reference values worked by hand

Clopper-Pearson 95% intervals (x flagged of n), to six decimals, confirmed by conf-eval's
`clopper_pearson` and by an exact-fraction bisection:

| Key | Meaning | x | n | lo | hi |
|-----|---------|---|---|---|---|
| `reference.cp.0` | 36 of 60 | `36` | `60` | `0.465405` | `0.724378` |
| `reference.cp.1` | 6 of 60 | `6` | `60` | `0.037591` | `0.205058` |
| `reference.cp.2` | 0 of 60 | `0` | `60` | `0.0` | `0.059629` |
| `reference.cp.3` | 60 of 60 | `60` | `60` | `0.940371` | `1.0` |
| `reference.cp.4` | 45 of 60 | `45` | `60` | `0.621404` | `0.852814` |

Separation over six pairs with (faulted, clean) strengths (3, 0), (2, 2), (0, 1), (3, 1), (1, 1),
(2, 0): scores 1, 0.5, 0, 1, 0.5, 1, sum 4, mean 4/6 = 0.666667.

| Key | Meaning | Value |
|-----|---------|-------|
| `reference.separation.0.pairs` | the six pairs | `[[3, 0], [2, 2], [0, 1], [3, 1], [1, 1], [2, 0]]` |
| `reference.separation.0.value` | separation | `0.666667` |

A three-pair case, strengths (2, 0), (1, 1), (0, 2), scores 1, 0.5, 0. All 27 ordered resamples of
three pairs are enumerated; each resample's separation is the mean of its three scores. Sorted, the
values are 0 once, 1/6 three times, 1/3 six times, 1/2 seven times, 2/3 six times, 5/6 three times
and 1 once. Nearest rank: the lower value is item ceil(27 x 0.025) = ceil(0.675) = 1, the first,
which is 0; the upper is item ceil(27 x 0.975) = ceil(26.325) = 27, the last, which is 1. Reading
item 2 by an off-by-one would give 1/6 instead.

| Key | Meaning | Value |
|-----|---------|-------|
| `reference.separation.1.pairs` | strengths | `[[2, 0], [1, 1], [0, 2]]` |
| `reference.separation.1.resamples` | ordered resamples | `27` |
| `reference.separation.1.sorted` | resampled separations, sorted | `["0", "1/6", "1/6", "1/6", "1/3", "1/3", "1/3", "1/3", "1/3", "1/3", "1/2", "1/2", "1/2", "1/2", "1/2", "1/2", "1/2", "2/3", "2/3", "2/3", "2/3", "2/3", "2/3", "5/6", "5/6", "5/6", "1"]` |
| `reference.separation.1.lo` | nearest-rank lower | `0.0` |
| `reference.separation.1.hi` | nearest-rank upper | `1.0` |

McNemar exact, two-sided, on discordant faulted copies: b = 7 (the checker flags, the baseline does
not), c = 1, so p = 2 x (C(8,0) + C(8,1)) / 2^8 = 2 x 9 / 256 = 18/256 = 0.0703125. With
b = c = 0 there is no discordant pair and p = 1.

| Key | Meaning | b | c | p |
|-----|---------|---|---|---|
| `reference.mcnemar.0` | b 7, c 1 | `7` | `1` | `0.0703125` |
| `reference.mcnemar.1` | b 0, c 0 | `0` | `0` | `1.0` |

The difference in paired detection over three pairs (amendment A-3 reads the same arithmetic over
detected indicators): checker detected (1, 1, 0), baseline detected (0, 1, 1), per-pair differences
(1, 0, -1). Over the 27 enumerated resamples the mean
difference is -1 once, -2/3 three times, -1/3 six times, 0 seven times, 1/3 six times, 2/3 three
times and 1 once; nearest rank gives -1 and 1, and an off-by-one would give -2/3 and 2/3.

| Key | Meaning | Value |
|-----|---------|-------|
| `reference.difference.0.checker` | checker detected | `[1, 1, 0]` |
| `reference.difference.0.baseline` | baseline detected | `[0, 1, 1]` |
| `reference.difference.0.resamples` | ordered resamples | `27` |
| `reference.difference.0.sorted` | resampled differences, sorted | `["-1", "-2/3", "-2/3", "-2/3", "-1/3", "-1/3", "-1/3", "-1/3", "-1/3", "-1/3", "0", "0", "0", "0", "0", "0", "0", "1/3", "1/3", "1/3", "1/3", "1/3", "1/3", "2/3", "2/3", "2/3", "1"]` |
| `reference.difference.0.lo` | nearest-rank lower | `-1.0` |
| `reference.difference.0.hi` | nearest-rank upper | `1.0` |

Pair classification (amendment A-3), on the six pairs above with (faulted, clean) strengths (3, 0),
(2, 2), (0, 1), (3, 1), (1, 1), (2, 0): the faulted strength is above the clean one in (3, 0),
(3, 1) and (2, 0), which are detected; equal in (2, 2) and (1, 1), which are tied; below in (0, 1),
which is reversed. So 3 detected, 1 reversed, 2 tied. A comparison made with "at least" would add
the two ties to the detected pairs.

| Key | Meaning | Value |
|-----|---------|-------|
| `reference.classify.detected` | detected pairs | `3` |
| `reference.classify.reversed` | reversed pairs | `1` |
| `reference.classify.tied` | tied pairs | `2` |

One-sided exact sign test: with k reversed pairs among n discordant pairs (detected plus
reversed, ties excluded), p = (sum of C(n, i) for i from k to n) / 2^n. For k = 8 and n = 10:
(45 + 10 + 1) / 1024 = 56/1024 = 0.0546875. For k = 9 and n = 10: (10 + 1) / 1024 = 11/1024 =
0.0107421875. With no discordant pair, p = 1.

| Key | Meaning | k | n | p |
|-----|---------|---|---|---|
| `reference.sign.0` | 8 of 10 | `8` | `10` | `0.0546875` |
| `reference.sign.1` | 9 of 10 | `9` | `10` | `0.0107421875` |
| `reference.sign.2` | no discordant pair | `0` | `0` | `1.0` |

Decision vectors: statistics in, verdict out, for the paired rule of §7. Each vector gives the
counts of a run (pairs read, detected, reversed) and the statistics that follow from them: the
paired detection, its exact Clopper-Pearson bounds, the reversed rate, and the sign-test p value for
reversals, each recomputed from the counts by the checker's own exact code. The difference lower
bound is the paired bootstrap bound against the baseline, set by hand. `expect` is the locked
verdict. A vector isolates one clause, so its counts need not be a feasible run: the vector
`inconclusive_lower_bound` has 20 pairs because with 54 or more pairs read the paired lower bound is
above 0.20 whenever paired detection is at least 0.40, which is why that clause rarely decides
alone. Hand arithmetic:

- `pass`: 30 of 60 detected is 0.5, whose exact bounds are 0.368062 and 0.631938; 3 reversed is
  0.05; the difference bound 0.05 is above 0; all four clauses hold.
- `pass_at_minimum`: 24 of 60 is exactly 0.4 and 6 reversed is exactly 0.1, so both edges hold
  inclusively; the lower bound 0.275622 is above 0.2.
- `fail_upper`: 12 of 60 has upper bound 0.3233, below 0.4.
- `fail_reversed`: 17 detected and 30 reversed of 60: the upper bound 0.414436 is not below 0.4, so
  the first fail branch does not fire; the reversed rate 0.5 exceeds 0.1 and the sign test over 47
  discordant pairs gives p = 0.03947 at most 0.05, so the second branch fails it.
- `inconclusive_reversed`: 9 reversed is 0.15, above 0.1, but over 39 discordant pairs the sign test
  gives p = 0.999853, far from favouring reversals, so it neither passes nor fails.
- `inconclusive_lower_bound`: 8 of 20 is 0.4 with lower bound 0.19119, not above 0.2, and upper
  bound 0.639457, not below 0.4.
- `inconclusive_comparison`: the counts pass, but the difference bound -0.02 is not above 0.
- `inconclusive_dropped` and `inconclusive_baseline_dropped`: 7 dropped pairs exceed the limit of 6.
- `baseline_no_verdict`: a baseline row gets the word baseline.

The abs_ columns are the inputs of the superseded absolute rule, set by hand for each vector, and
`expect_absolute` is what that rule would have said. They exist so that the self-test can show the
rules part: `pass_new_rule_only` has absolute detection 0.95 but false alarm 0.7, so the absolute
rule fails it while the paired rule passes it, and `inconclusive_reversed`,
`inconclusive_lower_bound` and `inconclusive_comparison` are vectors where the absolute rule gave
another answer than the paired rule.

| Key | Meaning | name | role | pairs | detected | reversed | paired_detection | paired_lower | paired_upper | reversed_rate | sign_p_reversed | diff_lower | dropped | dropped_baseline | expect |
|-----|---------|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reference.decision.0` | pass | `pass` | `checker` | `60` | `30` | `3` | `0.5` | `0.368062` | `0.631938` | `0.05` | `1.0` | `0.05` | `0` | `0` | `pass` |
| `reference.decision.1` | pass new rule only | `pass_new_rule_only` | `checker` | `60` | `30` | `3` | `0.5` | `0.368062` | `0.631938` | `0.05` | `1.0` | `0.05` | `0` | `0` | `pass` |
| `reference.decision.2` | pass at minimum | `pass_at_minimum` | `checker` | `60` | `24` | `6` | `0.4` | `0.275622` | `0.534595` | `0.1` | `0.999838` | `0.01` | `0` | `0` | `pass` |
| `reference.decision.3` | fail upper | `fail_upper` | `checker` | `60` | `12` | `2` | `0.2` | `0.107841` | `0.3233` | `0.033333` | `0.999084` | `0.05` | `0` | `0` | `fail` |
| `reference.decision.4` | fail reversed | `fail_reversed` | `checker` | `60` | `17` | `30` | `0.283333` | `0.174505` | `0.414436` | `0.5` | `0.03947` | `0.05` | `0` | `0` | `fail` |
| `reference.decision.5` | inconclusive reversed | `inconclusive_reversed` | `checker` | `60` | `30` | `9` | `0.5` | `0.368062` | `0.631938` | `0.15` | `0.999853` | `0.05` | `0` | `0` | `inconclusive` |
| `reference.decision.6` | inconclusive lower bound | `inconclusive_lower_bound` | `checker` | `20` | `8` | `0` | `0.4` | `0.19119` | `0.639457` | `0.0` | `1.0` | `0.05` | `0` | `0` | `inconclusive` |
| `reference.decision.7` | inconclusive comparison | `inconclusive_comparison` | `checker` | `60` | `30` | `3` | `0.5` | `0.368062` | `0.631938` | `0.05` | `1.0` | `-0.02` | `0` | `0` | `inconclusive` |
| `reference.decision.8` | inconclusive dropped | `inconclusive_dropped` | `checker` | `60` | `30` | `3` | `0.5` | `0.368062` | `0.631938` | `0.05` | `1.0` | `0.05` | `7` | `0` | `inconclusive` |
| `reference.decision.9` | inconclusive baseline dropped | `inconclusive_baseline_dropped` | `checker` | `60` | `30` | `3` | `0.5` | `0.368062` | `0.631938` | `0.05` | `1.0` | `0.05` | `0` | `7` | `inconclusive` |
| `reference.decision.10` | baseline no verdict | `baseline_no_verdict` | `baseline` | `60` | `30` | `0` | `0.5` | `0.368062` | `0.631938` | `0.0` | `1.0` | `0.0` | `0` | `0` | `baseline` |

| Key | Meaning | abs_detection | abs_false_alarm | abs_separation_lower | abs_comparison_lower | expect_absolute |
|-----|---------|---|---|---|---|---|
| `reference.decision.0` | pass | `0.75` | `0.05` | `0.62` | `0.05` | `pass` |
| `reference.decision.1` | pass new rule only | `0.95` | `0.7` | `0.55` | `0.05` | `fail` |
| `reference.decision.2` | pass at minimum | `0.7` | `0.08` | `0.6` | `0.01` | `pass` |
| `reference.decision.3` | fail upper | `0.55` | `0.05` | `0.62` | `0.05` | `fail` |
| `reference.decision.4` | fail reversed | `0.8` | `0.6` | `0.45` | `-0.1` | `fail` |
| `reference.decision.5` | inconclusive reversed | `0.75` | `0.05` | `0.62` | `0.05` | `pass` |
| `reference.decision.6` | inconclusive lower bound | `0.75` | `0.05` | `0.62` | `0.05` | `pass` |
| `reference.decision.7` | inconclusive comparison | `0.75` | `0.05` | `0.62` | `-0.02` | `fail` |
| `reference.decision.8` | inconclusive dropped | `0.75` | `0.05` | `0.62` | `0.05` | `inconclusive` |
| `reference.decision.9` | inconclusive baseline dropped | `0.75` | `0.05` | `0.62` | `0.05` | `inconclusive` |
| `reference.decision.10` | baseline no verdict | `0.5` | `0.05` | `0.55` | `0.0` | `baseline` |
