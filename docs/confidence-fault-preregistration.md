# Fault-injection test: pre-registration

Pre-registered 2026-12-17, before any model call or agent run. Milestone v9.25.0. Every value the
code reads is in `tests/confidence-fault/prereg.json` and in one binding-table cell below; the
section headed Locked values pins the sha256 of that file and of the code and prompts the test
runs. The checker `scripts/check-confidence-fault-prereg.py` holds them to each other. Any later
change is an amendment, recorded under Amendments with the checker and hashes updated in the same
commit.

## 0. Why this exists

The v9.24.0 pilot asked whether a confidence signal ranks the agent's right answers above its wrong
ones, and could not answer: the Haiku-authored agent gave 1 wrong answer in 39 valid runs, so there
were no natural errors to rank. This test plants the error instead. A fault is written by code into
a copy of a finished analysis whose answer is known to be correct, and three checkers are asked,
blind, whether anything is wrong with each copy. The question it answers:

| Key | Meaning | Value |
|-----|---------|-------|
| `label.question` | the question | `Do three checkers notice a single fault planted by code in a finished, correct analysis?` |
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
- The premise check (C2) is shown only the claims of the leaf inputs the conclusion reaches, capped
  as in §5, so a reversed step (F5) and a dropped assumption (F4) lie outside what it reads. Its
  score on those types is expected to sit at its false-alarm rate; that is a property of the
  design, not a finding.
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
- **C2 premise check.** The phase 103 procedure: `c2_inputs` (up to 6 reached leaf inputs), the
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
| `checkers.c1.excluded` | C1 excluded | `true` |
| `checkers.c1.reason` | why | `C1 compares a run's answer with reruns of the same problem by the agent; a planted fault exists only in the copy, so no rerun can disagree with it` |

## 6. Measures

For each checker, over the pairs in which both items have a reading (dropped pairs are counted and
reported): detection is the share of faulted copies flagged and false alarm the share of clean
copies flagged, each with a Clopper-Pearson 95% interval. Separation is the mean over pairs of a
score giving full credit when the faulted copy's flag strength exceeds the clean copy's, none when
it is lower and 0.5 on a tie, with a bootstrap interval over pairs. The bootstrap draws B = 10000 resamples with
seed 104202612 through conf-eval's `seeded_resamples` over the sorted pair ids and reads the
interval by nearest rank at 2.5% and 97.5%; one resample sequence serves both separation and the
difference below. Detection by fault type and by author model is reported with exact intervals and
never decides anything. Against the Haiku reviewer (baseline), over the pairs complete for both:
the McNemar exact two-sided p on the faulted copies (reported) and the difference in detection with
the same pair-bootstrap interval.

| Key | Meaning | Value |
|-----|---------|-------|
| `measures.level` | interval level | `0.95` |
| `measures.b` | bootstrap resamples | `10000` |
| `measures.seed` | bootstrap seed | `104202612` |
| `measures.tail_low` | lower tail | `0.025` |
| `measures.tail_high` | upper tail | `0.975` |
| `measures.tie_weight` | separation score on a tie | `0.5` |

## 7. Pass rule and verdicts

A checker passes when all four clauses hold: detection of at least 0.60, false alarms of at most
0.10, a separation lower bound above 0.5, and the comparison clause.

The comparison clause, stated explicitly: the requirement that a checker's detection lower bound
sit above the baseline reviewer's reads two ways: (a) the checker's exact detection lower bound
above the Haiku reviewer (baseline)'s detection point estimate, or (b) a paired comparison. The locked reading is (b): the
lower bound of the paired 95% bootstrap interval of the checker's detection minus the baseline's
detection, over the pairs complete for both, is above 0. Reading (a) is computed and reported beside it and never decides.

A checker is INCONCLUSIVE when more than 10 pairs are dropped for C2, more than 6 for C3, or more
than 6 pairs are dropped for the Haiku reviewer (baseline), which the comparison clause needs;
otherwise it FAILS when any clause fails. C2's result covers only the analyses it can read: a
pair in which either copy gives C2 no input to check is dropped for C2, and C2's verdict is
about the remaining pairs, not about every analysis. Verdicts are issued for C3 and C2 separately. The Haiku reviewer (baseline) has its first three clauses
reported and the verdict word baseline. There is never a joint winner.

| Key | Meaning | Value |
|-----|---------|-------|
| `pass.detection_min` | detection at least | `0.6` |
| `pass.false_alarm_max` | false alarm at most | `0.1` |
| `pass.separation_lower_gt` | separation lower bound above | `0.5` |
| `pass.comparison` | the comparison clause (reading b) | `lower bound of the paired 95% bootstrap interval of detection(checker) minus detection(Haiku reviewer (baseline)) > 0` |
| `pass.comparison_lower_gt` | difference lower bound above | `0` |
| `pass.max_dropped_pairs.c2` | dropped pairs allowed for C2 before INCONCLUSIVE | `10` |
| `pass.max_dropped_pairs.c3` | dropped pairs allowed for C3 before INCONCLUSIVE | `6` |
| `pass.max_dropped_pairs.haiku` | dropped pairs allowed for the Haiku reviewer (baseline) before any checker is INCONCLUSIVE | `6` |
| `pass.verdict_checkers` | checkers that get a verdict | `["c3", "c2"]` |
| `pass.baseline` | the comparison baseline | `haiku` |

## 8. Stop rules

The smoke test runs first, then stops and is reported to the user. It stops the test when any of
the rules below holds. The main test cannot start until `spend.user_ceiling_usd` is a number set
by an amendment and a smoke report with outcome proceed exists.

| Key | Meaning | Value |
|-----|---------|-------|
| `stop.smoke` | smoke stop rules | `["any reviewer or C2 output fails to parse", "a checker flags all 12 smoke items or none of them", "projected main-test cost (mean measured cost per call times the main caps) is above spend.user_ceiling_usd", "spend.user_ceiling_usd is not a number"]` |

## 9. Spend caps

The smoke test is capped at 36 Opus reviewer calls for C3, 36 Haiku calls for the Haiku reviewer
(baseline) and 72 Haiku calls for C2; the main test at 360, 360 and 720. Both make 0 agent runs.
Counters are persisted before every call, a lock file keeps one process at a time, usage-limit
stops and retries count against the caps, and the code refuses any call beyond a cap.

| Key | Meaning | Value |
|-----|---------|-------|
| `spend.smoke.c3` | smoke, C3 calls | `36` |
| `spend.smoke.haiku` | smoke, baseline calls | `36` |
| `spend.smoke.c2` | smoke, C2 calls | `72` |
| `spend.main.c3` | main, C3 calls | `360` |
| `spend.main.haiku` | main, baseline calls | `360` |
| `spend.main.c2` | main, C2 calls | `720` |
| `spend.user_ceiling_usd` | the user's main-test cost ceiling | `to be confirmed by the user` |
| `spend.agent_runs` | agent runs | `0` |

## 10. Locked values

```prereg
PREREG_JSON_SHA256 = 84c0f0af886007d9510a6fbe8baedf652e668b1e4f8f1bb8a2d2c9982ef4b8e1
INJECTOR_SHA256 = bba6112e568fb768b68d436db80284deafcef2f14285dfda3a321450736ec3c9
VERIFIER_SHA256 = 3c5c66c0a68ca039c7695ca69bc002c55cc764dfcf11f3e3ef5d2a2f96b70b83
DELIVERY_GUARD_SHA256 = 4bba644a75057fdf3074e65252bec913b22be9c7ec4ba4ddf6a9d8c650fe93bf
REVIEW_PROMPT_HEADER_SHA256 = e875cc7aa82d2dfcc48774456f3bd332ab3123ecadbe65223b48d67bb2b90e4b
C2_CHECK_PROMPT_SHA256 = 248b89fc2fe67b58a832d58a2078f2202dc305617de2e20dbc991c186c34699f
DRIVER_SHA256 = c51b03243a6a3931b8a5581f3c2a885580621023320ca12bb25229693dc76bd4
SELECTION_SHA256 = f5c8e3a47b45111ba84be53cbc00ab8d229ad25d4a28f77a1696e5b1ca215172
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
limit reverts to `6` or C3's is loosened.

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

The difference in detection over three pairs: checker flags on the faulted copies (1, 1, 0),
baseline (0, 1, 1), per-pair differences (1, 0, -1). Over the 27 enumerated resamples the mean
difference is -1 once, -2/3 three times, -1/3 six times, 0 seven times, 1/3 six times, 2/3 three
times and 1 once; nearest rank gives -1 and 1, and an off-by-one would give -2/3 and 2/3.

| Key | Meaning | Value |
|-----|---------|-------|
| `reference.difference.0.checker` | checker flags | `[1, 1, 0]` |
| `reference.difference.0.baseline` | baseline flags | `[0, 1, 1]` |
| `reference.difference.0.resamples` | ordered resamples | `27` |
| `reference.difference.0.sorted` | resampled differences, sorted | `["-1", "-2/3", "-2/3", "-2/3", "-1/3", "-1/3", "-1/3", "-1/3", "-1/3", "-1/3", "0", "0", "0", "0", "0", "0", "0", "1/3", "1/3", "1/3", "1/3", "1/3", "1/3", "2/3", "2/3", "2/3", "1"]` |
| `reference.difference.0.lo` | nearest-rank lower | `-1.0` |
| `reference.difference.0.hi` | nearest-rank upper | `1.0` |

Decision vectors: statistics in, verdict out. `expect` is the locked reading (b);
`expect_reading_a` is what reading (a) would give. In `fail_comparison` the two readings disagree:
the checker's detection is 45/60 = 0.75, whose exact lower bound 0.621404 is above a baseline point
estimate of 0.6, so reading (a) passes it, while the paired difference's lower bound is -0.02, so
reading (b) fails it.

| Key | Meaning | name | role | detection | false_alarm | separation_lower | comparison_lower | detection_lower | baseline_detection | dropped | dropped_baseline | expect | expect_reading_a |
|-----|---------|---|---|---|---|---|---|---|---|---|---|---|---|
| `reference.decision.0` | pass | `pass` | `checker` | `0.75` | `0.05` | `0.62` | `0.05` | `0.621404` | `0.5` | `0` | `0` | `pass` | `pass` |
| `reference.decision.1` | fail detection | `fail_detection` | `checker` | `0.55` | `0.05` | `0.62` | `0.05` | `0.42` | `0.3` | `0` | `0` | `fail` | `fail` |
| `reference.decision.2` | fail false alarm | `fail_false_alarm` | `checker` | `0.75` | `0.12` | `0.62` | `0.05` | `0.621404` | `0.5` | `0` | `0` | `fail` | `fail` |
| `reference.decision.3` | fail separation | `fail_separation` | `checker` | `0.75` | `0.05` | `0.48` | `0.05` | `0.621404` | `0.5` | `0` | `0` | `fail` | `fail` |
| `reference.decision.4` | fail comparison | `fail_comparison` | `checker` | `0.75` | `0.05` | `0.62` | `-0.02` | `0.621404` | `0.6` | `0` | `0` | `fail` | `pass` |
| `reference.decision.5` | inconclusive | `inconclusive` | `checker` | `0.75` | `0.05` | `0.62` | `0.05` | `0.621404` | `0.5` | `7` | `0` | `inconclusive` | `inconclusive` |
| `reference.decision.6` | inconclusive baseline | `inconclusive_baseline` | `checker` | `0.75` | `0.05` | `0.62` | `0.05` | `0.621404` | `0.5` | `0` | `7` | `inconclusive` | `inconclusive` |
| `reference.decision.7` | baseline no verdict | `baseline_no_verdict` | `baseline` | `0.5` | `0.05` | `0.55` | `0.0` | `0.368` | `0.5` | `0` | `0` | `baseline` | `baseline` |
