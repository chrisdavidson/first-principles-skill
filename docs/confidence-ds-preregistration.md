# Confidence-from-Evidence Pre-Registration — Does the evidence interval rank right answers above wrong ones?

**Status:** LOCKED before any new data. Registered 2026-12-16, milestone v9.23.0.
**Binding:** every number below is fixed before any new data exists. The block in §13 pins the
sha256 of `tests/confidence-ds/prereg.json`, the rater prompt, the baseline rows and the run
manifest; `python3 scripts/check-confidence-prereg.py --self-test` (gate CONF-PREREG) fails on any
drift between this document's binding tables, its pinned prose numbers and its locked block, those
files and the values recomputed from them. The pinned prose numbers are every go/no-go number and
population count written in running text; §15 says which prose numbers are not pinned. A change is a dated
amendment in §14 that edits the §13 block in the same commit, and it never loosens a go/no-go number
after data exists. Its form follows [the correctness-set pre-registration](correctness-set-preregistration.md).

**Binding-table rule.** A binding table is any Markdown table whose first header cell is exactly
`Key`. Each row's first cell is a backticked dotted path into `tests/confidence-ds/prereg.json`; the
second column is a free-text label; every further header cell names a leaf under that path, and that
row's cell holds its value. When the only value column is headed `Value`, the path itself is the
leaf. Numbers are written plainly (0.90 compares equal to 0.9). Every leaf of `prereg.json` appears
in exactly one binding-table cell, and no binding-table cell names a path absent from it. A blank
cell names no leaf and is not compared. No other table in this document starts with a `Key` header.

---

## 0. Why this exists

Today the agent's confidence band (HIGH, MEDIUM, LOW) is self-rated: the author reads its own
analysis and says how sure it is. This milestone tests whether a band computed from the evidence
behind a conclusion, by a fixed rule over what each cited input is worth, ranks right answers above
wrong ones better than the self-rated band does. The comparison is made on the full correctness label
of each run, and every number that decides it is fixed here, before any run exists to bend it.

## 1. What this test cannot show

- **G-97 can only stop the work.** The dry run of §11 reads three problems, 36 runs of which 10 are
  wrong. So few wrong answers cannot establish that the interval works; a GO there means only that the
  idea has not yet failed, and a STOP means it has.
- **A GO at G-99 shows ranking on this problem set.** It does not show calibration on other
  problems, other authors or other kinds of question.
- **The old band has three levels.** Its AUROC is tie-heavy by construction, so the old figure
  understates what a continuous self-rating would score.
- **The rater is unvalidated.** Whether Haiku's per-step verdicts are right is not measured against
  anything in this milestone; agreement with the judge is reported in phase 97 as information only.
- **A NO-GO does not show the interval is no better.** With a main block of 80 runs, or 68 after a
  retried pilot, the paired test detects at 80% power only an AUROC gain of about 0.16 to 0.26 (§9,
  from r = 0.5 to r = 0). A smaller real gain would
  most likely end in NO-GO, so a NO-GO shows only that this test could not show a gain, not that
  there is none.
- **The Brier leg is a weak sanity check.** The old band maps to correct rates of 0.75 or more
  (§10), measured where few runs are wrong. On a main block that is about a third wrong the old
  score's Brier is poor and easy to beat, so Brier_new no greater than Brier_old says little on its
  own; the AUROC legs carry the test.
- **The reviewer panel is off in the primary test.** The cautious rule of §5 is locked for the
  calculator but contributes nothing to any go/no-go number.
- **The dry-run extractor is lexical.** Open rivals are found by a fixed phrase list, the evidence
  kind of a ground truth by matching its figures and quotes against tool results and the prompt,
  and each dry-run problem's run gets one rater call, by the extractor rules at the end of this
  document. Its ledgers can therefore misclassify an input or a rival, and the dry-run verdict
  reads them as they are. The prompt is read from the benchmark's own problem file, so a fact the
  main session added when delegating cannot count as user-stated.

## 2. Population and label

The baseline population is the set of stored runs under `.claude/bench-backup/runs/` that survive the
reading rule of `.claude/bench-backup/calib.py`, as reproduced by `scripts/build-confidence-baseline.py`.
A run is excluded when it has no judge verdict, was cut off (a `"status":"killed"` or "Background
tasks still running" ending), hit a network error, or has no band. A run whose author model differs
from the author below is excluded and counted; a run whose author model cannot be read is included
and listed under `author_model_unread` in the rows file. Only `analysis.md`, `score.json` and `stream.jsonl` per run
directory count. The cut-off originals are excluded and the `rr-*` re-runs are included. The measured
population:

| Key | Population | Value |
|---|---|---|
| `population.n_runs` | runs in the population | 262 |
| `population.n_correct` | runs with a correct answer | 252 |
| `population.n_wrong` | runs with a wrong answer | 10 |
| `population.n_problems` | distinct problems | 24 |
| `population.excluded_no_judge_verdict` | excluded, no judge verdict | 0 |
| `population.excluded_cut_off` | excluded, cut off at 10 min | 16 |
| `population.excluded_network_error` | excluded, network error | 0 |
| `population.excluded_no_band` | excluded, no confidence level found | 0 |
| `population.excluded_author_model_mismatch` | excluded, author model differs | 0 |

The label: a run is correct when the judge's `answer_correct` equals the value below, and wrong
otherwise, so a half-credit answer counts as wrong.

| Key | Label | Value |
|---|---|---|
| `label.correct_when_answer_correct_equals` | judge score that counts as correct | 1.0 |

Three models do three jobs. The author model is read from each run, as above. The judge model is
not read per run: the runner sets it as a constant for every stored run, so no run is excluded or
counted for it.

| Key | Role | Value |
|---|---|---|
| `models.author` | writes the analysis | claude-sonnet-5-5 |
| `models.judge` | scores answer correctness | claude-opus-5-5 |
| `models.rater` | rates each judged chain step | claude-haiku-5-5 |

## 3. Old and new score

**Old score.** Today's band is read exactly as `calib.py` reads it. For AUROC it maps ordinally, and a
tie between a correct and a wrong run counts for half. For Brier, each band maps to the share of its
runs that are correct in the baseline population; those three rates are measured and stated in §10.
At every gate the old score is computed on exactly the runs the new score is computed on (§11).

| Key | Label | Value |
|---|---|---|
| `old_score.ordinal_high` | HIGH maps to | 3 |
| `old_score.ordinal_medium` | MEDIUM maps to | 2 |
| `old_score.ordinal_low` | LOW maps to | 1 |
| `old_score.tie_credit` | credit for a correct/wrong tie | 0.5 |

**New score.** The conclusion's Belief (§5), used directly as P(correct) for Brier and as the ranking
score for AUROC.

## 4. Mass table

Each piece of evidence carries mass on three outcomes over {holds, fails}: it holds, it fails, or
nothing is known (don't know). The masses are frozen a priori and are not tuned in the primary test.

| Key | Evidence | holds | fails | dont_know |
|---|---|---|---|---|
| `mass.read_at_source` | read at source | 0.90 | 0 | 0.10 |
| `mass.user_stated` | user stated | 0.80 | 0 | 0.20 |
| `mass.recalled` | recalled | 0.50 | 0 | 0.50 |
| `mass.judged_unrated` | judged step, unrated | 0.90 | 0 | 0.10 |
| `mass.judged_supports` | judged step, rater SUPPORTS | 0.90 | 0 | 0.10 |
| `mass.judged_does_not_support` | judged step, rater DOES-NOT-SUPPORT | 0 | 0.90 | 0.10 |
| `mass.judged_undecidable` | judged step, rater UNDECIDABLE | 0 | 0 | 1.0 |
| `mass.arithmetic_recomputes` | arithmetic step, recomputes (ledgers only) | 1.0 | 0 | 0 |
| `mass.arithmetic_mismatch` | arithmetic step, mismatch | 0 | 0.90 | 0.10 |
| `mass.open_rival` | open rival, each | 0 | 0.20 | 0.80 |

Computed values inherit their inputs through the chain product of §5.

**Assumptions (amendment A-0, §14).** Assumption mass comes from the row's taxonomy type in the
analysis's section 2 table. A null or unknown type counts as untested belief. Pure ignorance, all
mass on don't know, is kept only for a cited id the table does not contain. The type is read by
one rule (amendment A-11): lowercase it, strip it, cut it at the first `(`, strip it again, and
match the result exactly against the four type names below, so `Physical law (Fourier)` is a
physical law. Anything else, null included, counts as untested belief and is counted per run as
`unknown_type`, so no mistyped assumption is silent.

| Key | Assumption type | holds | dont_know |
|---|---|---|---|
| `assumption_mass.physical_law` | physical law | 0.95 | 0.05 |
| `assumption_mass.current_constraint` | current constraint | 0.80 | 0.20 |
| `assumption_mass.convention` | convention | 0.70 | 0.30 |
| `assumption_mass.untested_belief` | untested belief | 0.30 | 0.70 |
| `assumption_mass.id_not_in_table` | cited id absent from the table | 0 | 1.0 |

## 5. Combination and readout

**Within a chain (conjunction).** holds is the product of h over the chain's inputs and steps; fails
is 1 minus the product of (1 − f) over them; don't know is 1 − holds − fails, clipped at 0, and if
fails + holds exceeds 1, fails is scaled down to 1 − holds. A chain that cites another chain uses
that chain's masses as an input. Every row of the mass tables has holds + fails at most 1, so the
product of the holds never exceeds the product of (1 − f) and the fails clip cannot fire on valid
masses; it guards rounding only, and §6 exercises it with a deliberately over-full input.

**Conclusion.** The same conjunction is applied over the set of leaf inputs (ground truths,
assumptions and cited ids) and chain steps reachable from `conclusion.rests_on` through chain
citations, each distinct id counted once (amendment A-11). An input cited by two chains, a chain
listed in `rests_on` and also cited by another, and an id written twice in one list each count
once: two chains that both cite one read-at-source input and nothing else give holds 0.90, not
0.81. When no input is shared this equals the nested product over the chains, so the worked
examples of §6 are unchanged. Every id is read with a trailing `?` removed, so `GT-5?` and `GT-5`
are the same input. Dempster's rule then combines each open rival in turn on the frame
{holds, fails}, with the conflict K accumulated as 1 − Π(1 − K_j). Belief is m(holds);
Plausibility is 1 − m(fails).

**Reviewer panel.** When the FP_REVIEW panel is on, its members combine by Denoeux's cautious rule
on {holds, fails}, never by Dempster's rule across members. A member with don't know 0 is first
discounted to (1 − ε) times its masses plus ε on don't know, ε being `cautious.dogmatic_discount`.
Each member's canonical weights are w(holds) = don't know / (holds + don't know) and w(fails) =
don't know / (fails + don't know). The panel takes the minimum of each weight across its members and
recombines holds ∝ (1 − w(holds)) × w(fails), fails ∝ w(holds) × (1 − w(fails)) and don't know ∝
w(holds) × w(fails), normalised to sum to 1; the weight on the empty set scales every non-empty set
alike, so it cancels in the normalisation and is omitted. The combined panel then enters the
conclusion by Dempster's rule after the open rivals, as one more independent source, and its
conflict joins K's accumulation 1 − Π(1 − K_j). The primary test runs with the reviewer off.

**Arithmetic steps.** A ledger's arithmetic step is recomputed by the calculator from its
expression, which may hold only numbers, + − × ÷, powers, unary minus and parentheses; ×, ÷ and
the minus sign − are read as `*`, `/` and `-` (amendment A-11). The step
recomputes when its value is within a relative tolerance of 0.005 of the claimed value, that is when
|value − claimed| ≤ tolerance × max(|claimed|, floor), with the floor at 1e-12 so that a claimed zero
still has a tolerance. An expression that does not parse or evaluate counts as a mismatch.

| Key | Label | Value |
|---|---|---|
| `arithmetic.tolerance_rel` | relative tolerance for an arithmetic step | 0.005 |
| `arithmetic.tolerance_floor` | floor under abs(claimed) in the tolerance | 1e-12 |
| `cautious.dogmatic_discount` | discount ε for a dogmatic panel member | 0.000001 |

**Band readout.** HIGH when Belief is at least the first value and K at most the second; LOW when
Belief is below the third value or K above the fourth; MEDIUM otherwise. Belief and K are compared
rounded to 9 decimal places (amendment A-11), so float noise such as 1 − (1 − 0.3) evaluating a
hair above 0.3 cannot cross a threshold.

| Key | Label | Value |
|---|---|---|
| `band.high_min_belief` | HIGH needs Belief at least | 0.80 |
| `band.high_max_k` | HIGH needs K at most | 0.20 |
| `band.low_below_belief` | LOW when Belief below | 0.50 |
| `band.low_above_k` | LOW when K above | 0.30 |
| `band.compare_decimals` | decimal places Belief and K are rounded to before comparison | 9 |

**Most valuable check.** The single input whose replacement by a read-at-source input (0.90 / 0 /
0.10) raises Belief most. The inputs are the ground truths, assumptions and chain steps the
conclusion depends on; a cited chain is not itself replaced. The check is reported by input id.
Ties go to the first input in this order: ground truths by number (GT-1, GT-2, …), then
assumptions by number (A-1, A-2, …), then chain steps by chain number and then step number (C1.1,
C1.2, C2.1, …). The candidates are only the inputs and steps the ledger defines; a cited id it
does not define is never one, and neither is an input whose replacement lowers Belief
(amendment A-11). A tie at no change is still a tie and goes by the order above (Example 3);
when every candidate would lower Belief, or there is none, no check is reported.

| Key | Label | Value |
|---|---|---|
| `most_valuable_check.replacement` | replacement evidence | read_at_source |
| `most_valuable_check.tie_break` | tie rule | gt_then_a_then_step_by_number |

## 6. Worked examples

**Example 1.** Chain C1 cites GT-1 (read at source, 0.90), GT-2 (user stated, 0.80) and has one
judged step C1.1, unrated (0.90), with one open rival. The chain holds
0.9 × 0.8 × 0.9 = 0.648, fails 0, don't know 0.352. The rival is 0 / 0.2 / 0.8. K = 0.648 × 0.2 =
0.1296. Belief m(holds) = 0.648 × 0.8 / (1 − K) = 0.5956; m(fails) = 0.352 × 0.2 / (1 − K) = 0.0809;
Plausibility = 1 − 0.0809 = 0.9191. Belief at least 0.50 and K at most 0.30, but Belief below 0.80:
MEDIUM. Replacing the user-stated input with read at source raises Belief to 0.683; replacing the
judged step (0.90 for 0.90) or the read input changes nothing, so the most valuable check is the
user-stated input, GT-2.

**Example 2.** With the user-stated input read at source instead: holds 0.729, K 0.1458, Belief
0.6827, m(fails) 0.0634, Plausibility 0.9366.

**Example 3, two open rivals.** Chain C1 cites GT-1 (read at source, 0.90 / 0 / 0.10) and has one
judged step C1.1 rated SUPPORTS (0.90 / 0 / 0.10); the conclusion rests on C1 and two rivals are
open. C1 holds 0.9 × 0.9 = 0.81, fails 0, don't know 0.19. First rival: K1 = 0.81 × 0.2 = 0.162;
holds 0.81 × 0.8 / 0.838 = 0.773270; fails 0.19 × 0.2 / 0.838 = 0.045346; don't know 0.181384.
Second rival: K2 = 0.773270 × 0.2 = 0.154654; holds 0.773270 × 0.8 / 0.845346 = 0.731790; fails
(0.045346 + 0.181384 × 0.2) / 0.845346 = 0.096556; Plausibility 0.903444. The conflict accumulates
as K = 1 − (1 − 0.162)(1 − 0.154654) = 0.2916. Summing K1 and K2 instead would give 0.3167, above
the LOW threshold for K, so the band would change. Belief at least 0.50 and below 0.80, K at most
0.30: MEDIUM. Both inputs are already at 0.90, so replacing either with read at source changes
nothing; the tie goes to GT-1.

**Example 4, an arithmetic mismatch.** Chain C1 cites GT-1 (read at source); step C1.1 is an
arithmetic step that does not recompute (0 / 0.90 / 0.10) and step C1.2 is judged SUPPORTS; one
rival is open. C1 holds 0.9 × 0 × 0.9 = 0, fails 1 − (1 − 0)(1 − 0.9)(1 − 0) = 0.9, don't know
0.1. Against the rival K = 0 × 0.2 + 0.9 × 0 = 0, holds stays 0, and fails is 0.9 × 0.2 + 0.9 ×
0.8 + 0.1 × 0.2 = 0.92. Belief 0, Plausibility 0.08, K 0: LOW. Replacing C1.1 with read at source
makes the chain 0.729 and Belief 0.6827 (example 2); replacing GT-1 or C1.2 changes nothing, so the
most valuable check is C1.1. Every input with non-zero fails has holds 0, so a chain with non-zero
fails always has holds 0.

**The fails clip.** It cannot fire on valid masses (§5), so the conjunction is also fed two
over-full inputs of holds 0.90 and fails 0.30, which are not valid masses and test the code path
only: holds 0.9 × 0.9 = 0.81, fails 1 − 0.7 × 0.7 = 0.51, the sum 1.32 exceeds 1, and fails is
clipped to 1 − 0.81 = 0.19.

**Example 6, three identical reviewers (cautious rule).** Each reviewer is 0.60 / 0.10 / 0.30.
w(holds) = 0.30 / 0.90 = 1/3 and w(fails) = 0.30 / 0.40 = 0.75; the minimum over three identical
members is the same pair. holds ∝ (2/3)(0.75) = 0.5, fails ∝ (1/3)(0.25) = 1/12, don't know ∝
(1/3)(0.75) = 0.25, total 5/6; normalised 0.60 / 0.10 / 0.30, the reviewer itself (idempotence).
Dempster's rule over three copies would give holds 0.916, counting one opinion three times.

**Example 7, two different reviewers.** R1 is 0.60 / 0.10 / 0.30 and R2 0.30 / 0.20 / 0.50. R1's
weights are 1/3 and 0.75 as above; R2's are 0.50 / 0.80 = 0.625 and 0.50 / 0.70 = 5/7. The minima
are 1/3 and 5/7. holds ∝ (2/3)(5/7) = 10/21, fails ∝ (1/3)(2/7) = 2/21, don't know ∝ (1/3)(5/7) =
5/21, total 17/21; normalised 10/17 = 0.588235, 2/17 = 0.117647 and 5/17 = 0.294118. Dempster's rule
would give 0.670588 / 0.152941 with K 0.15.

| Key | Mass function | holds | fails | dont_know |
|---|---|---|---|---|
| `worked_examples.cautious_identical.reviewer` | each of three identical reviewers | 0.6 | 0.1 | 0.3 |
| `worked_examples.cautious_identical.result` | Example 6, cautious result | 0.6 | 0.1 | 0.3 |
| `worked_examples.cautious_pair.reviewer_1` | Example 7, reviewer R1 | 0.6 | 0.1 | 0.3 |
| `worked_examples.cautious_pair.reviewer_2` | Example 7, reviewer R2 | 0.3 | 0.2 | 0.5 |
| `worked_examples.cautious_pair.result` | Example 7, cautious result | 0.588 | 0.118 | 0.294 |

**Example 5, a chain citing a chain.** Chain C1 cites assumption A-1, typed current constraint
(0.80 / 0 / 0.20), and has one judged step C1.1 SUPPORTS. Chain C2 cites C1 and GT-3 (user stated,
0.80 / 0 / 0.20) and has one judged step C2.1 SUPPORTS. The conclusion rests on C2 alone, with one
open rival. C1 holds 0.8 × 0.9 = 0.72; C2 takes C1 as an input and holds 0.72 × 0.8 × 0.9 =
0.5184, fails 0, don't know 0.4816. K = 0.5184 × 0.2 = 0.10368; Belief 0.5184 × 0.8 / 0.89632 =
0.462692; m(fails) 0.4816 × 0.2 / 0.89632 = 0.107462; Plausibility 0.892538. Belief below 0.50:
LOW. Replacing A-1 or GT-3 with read at source each raises C2 to 0.5832 and Belief to 0.528165, a
tie that goes to the ground truth GT-3 before the assumption; the judged steps are already at 0.90.

Rounded to three decimals the examples are locked below. Example 2 carries no band or
most-valuable cell, so those cells are blank.

| Key | Example | belief | plausibility | k | band | most_valuable |
|---|---|---|---|---|---|---|
| `worked_examples.ex1` | read, user stated, judged; one rival | 0.596 | 0.919 | 0.13 | MEDIUM | GT-2 |
| `worked_examples.ex2` | user stated replaced by read | 0.683 | 0.937 | 0.146 | | |
| `worked_examples.ex3` | read, judged; two rivals | 0.732 | 0.903 | 0.292 | MEDIUM | GT-1 |
| `worked_examples.ex4` | read, arithmetic mismatch, judged; one rival | 0 | 0.08 | 0 | LOW | C1.1 |
| `worked_examples.ex5` | chain C2 cites chain C1; one rival | 0.463 | 0.893 | 0.104 | LOW | GT-3 |

| Key | Label | Value |
|---|---|---|
| `worked_examples.decimals` | decimal places the examples are locked to | 3 |
| `worked_examples.clip_fails` | fails after the clip, two over-full inputs | 0.19 |
| `worked_examples.cautious_identical.count` | identical reviewers in Example 6 | 3 |

## 7. Rater

Phase 97 and 99 call the rater with `claude -p --model claude-haiku-5-5`: one call per run, one at a
time, after generation. The input is sections 2, 3, 4 and 6 of the analysis and nothing else; never
the answer key, the judge's verdict or the planted fault. It is built by `rater_input` in
`scripts/check-confidence-prereg.py`, which phases 97 and 99 import or copy byte for byte:

1. A section runs from its heading line (`# N.` or `## N.`, N its number) up to, not including, the
   next level-one or level-two heading. Sections 2, 3, 4 and 6 are kept in that order; a missing
   section is omitted.
2. Every line that begins `**Confidence:**` or `**Pre-check:**` is removed, and the kept lines are
   joined with newlines.
3. Every whole-word, case-sensitive `HIGH`, `MEDIUM` or `LOW` left in the text is replaced with
   `[band removed]`, because chain heads and ground truths also name a chain's band.

Steps 2 and 3 together keep the agent's own band from reaching the rater. A step is one arrow (`→`) line
of a chain, numbered from 1 within the chain. The output is one line per chain step,
`C<n>.<k>: SUPPORTS`, `C<n>.<k>: DOES-NOT-SUPPORT` or `C<n>.<k>: UNDECIDABLE`. Unparseable output
counts as UNDECIDABLE for every step of that run, and the count of such runs is reported. The exact
prompt is `tests/confidence-ds/rater-prompt.txt` (verbatim, never executed in this phase), and its
sha256 is in §13. Three models, three jobs: author Sonnet 5.5, judge Opus 5.5, rater Haiku 5.5.

| Key | Label | Value |
|---|---|---|
| `rater.calls_per_run` | rater calls for each run | 1 |
| `rater.concurrency` | rater calls at once | 1 |
| `rater.unparseable_verdict` | verdict for every step of unparseable output | UNDECIDABLE |

| Key | Label | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|
| `rater.sections` | analysis sections sent to the rater | 2 | 3 | 4 | 6 |

## 8. Statistics

**AUROC.** The positive class is a correct run. The area is the probability that a randomly chosen
correct run scores above a randomly chosen wrong one, with ties counting 0.5.

**Paired comparison.** DeLong's method for correlated ROC curves: DeLong, DeLong and Clarke-Pearson
(1988), Biometrics 44(3):837-845. For each AUROC, compute per-run structural components V10 (one per
correct run) and V01 (one per wrong run); the covariance of the two AUROCs comes from the
covariances of those components across the two scores; z is the difference of the two AUROCs over
its standard error; the interval is the two-sided 95% interval of that difference. Standard library
only. The checker implements it in the fast midrank form of Sun and Xu (2014), IEEE Signal
Processing Letters 21(11):1389-1393, with the z of the interval taken from the G-99-final
interval level by the inverse normal.

**DeLong reference.** Twelve runs with an old and a new score, locked below with the AUROCs, the
difference new minus old, its standard error and its interval. The appendix computes them by hand
from the definition, a different method from the checker's midrank form; the checker must reproduce
them to four decimals (control `H1-delong-reference`), and phase 99's analysis script must
reproduce the same vector before it reads any main-block run.

| Key | Label | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `delong_reference.correct` | 1 for a correct run | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `delong_reference.score_old` | old score (band ordinal) | 3 | 2 | 2 | 3 | 2 | 1 | 2 | 2 | 2 | 3 | 1 | 2 |
| `delong_reference.score_new` | new score | 0.91 | 0.85 | 0.72 | 0.66 | 0.58 | 0.47 | 0.40 | 0.62 | 0.35 | 0.52 | 0.30 | 0.44 |

| Key | Label | Value |
|---|---|---|
| `delong_reference.auc_old` | AUROC of the old score | 0.5571 |
| `delong_reference.auc_new` | AUROC of the new score | 0.8286 |
| `delong_reference.auc_diff` | AUROC_new − AUROC_old | 0.2714 |
| `delong_reference.se_diff` | DeLong standard error of the difference | 0.1409 |
| `delong_reference.ci_low` | lower bound of the two-sided 95% interval | -0.0048 |
| `delong_reference.ci_high` | upper bound of the two-sided 95% interval | 0.5477 |
| `delong_reference.decimals` | decimal places the reference is locked to | 4 |

**Brier.** The mean of (p − y)², with p the predicted probability of correct and y 1 for a correct run
and 0 for a wrong one.

## 9. Power

Informational: nothing here changes a go/no-go number. Hanley and McNeil (1982), Radiology
143:29-36. With A the AUROC, Q1 = A / (2 − A), Q2 = 2A² / (1 + A), and nA correct and nN wrong runs,
SE = sqrt((A(1 − A) + (nA − 1)(Q1 − A²) + (nN − 1)(Q2 − A²)) / (nA × nN)). The smallest difference
detectable at the stated alpha and power is (z_alpha + z_beta) × sqrt(2 × SE² × (1 − r)), where
z_alpha is the standard normal quantile at 1 − alpha / 2 and z_beta the quantile at the power, both
computed from the two leaves below by the inverse normal, with both
curves at the same SE and r the correlation between the two AUROC estimates, taken at 0 and at 0.5.
The number of wrong runs is the stated rounding of N times the wrong fraction. The two block sizes
are the main block (80) and the main block after a retried pilot (68), each at 33% wrong (the pilot
threshold) and at 50% wrong.

| Key | Label | Value |
|---|---|---|
| `power.auroc` | assumed AUROC | 0.7 |
| `power.alpha` | two-sided alpha | 0.05 |
| `power.power` | power | 0.8 |
| `power.wrong_rounding` | rule for the wrong-run count | `round(N*f)` |

| Key | Scenario | n | wrong_fraction | n_wrong | n_correct | se_hm | mdd_r0 | mdd_r05 |
|---|---|---|---|---|---|---|---|---|
| `power.scenarios.0` | 80 runs, 33% wrong | 80 | 0.33 | 26 | 54 | 0.0593 | 0.2350 | 0.1662 |
| `power.scenarios.1` | 80 runs, 50% wrong | 80 | 0.5 | 40 | 40 | 0.0585 | 0.2317 | 0.1638 |
| `power.scenarios.2` | 68 runs, 33% wrong | 68 | 0.33 | 22 | 46 | 0.0645 | 0.2554 | 0.1806 |
| `power.scenarios.3` | 68 runs, 50% wrong | 68 | 0.5 | 34 | 34 | 0.0635 | 0.2516 | 0.1779 |

## 10. Baseline

The baseline of today's self-rated band, measured on the §2 population by
`python3 scripts/build-confidence-baseline.py --values` and recomputed by the gate from the committed
`tests/confidence-ds/baseline-rows.json`. The band correct rates are the Brier mapping of §3. The
flip count is the number of problems whose fully correct runs show more than one band, out of all
problems in the population.

| Key | Label | Value |
|---|---|---|
| `baseline.band_correct_rate_high` | correct rate of HIGH runs | 1.0 |
| `baseline.band_correct_rate_medium` | correct rate of MEDIUM runs | 0.963134 |
| `baseline.band_correct_rate_low` | correct rate of LOW runs | 0.75 |
| `baseline.auroc_old_all` | AUROC of the old band, all runs | 0.646825 |
| `baseline.brier_old_all` | Brier of the old band, all runs | 0.035134 |
| `baseline.flip_problems` | problems whose correct runs show more than one band | 11 |
| `baseline.flip_total` | problems in the population | 24 |

The G-97 subset is the runs of three problems, with their old-band AUROC.

| Key | Label | n_runs | n_wrong | auroc_old |
|---|---|---|---|---|
| `baseline.g97` | marathon-pace, h-vendor-tco-table, h-coffee-cart | 36 | 10 | 0.542308 |

| Key | Label | 0 | 1 | 2 |
|---|---|---|---|---|
| `baseline.g97.problems` | G-97 problems, sorted | h-coffee-cart | h-vendor-tco-table | marathon-pace |

## 11. Go/no-go

**G-97 (dry run).** Computed on the runs of the three problems above, with ratings on those runs; runs
on other problems use the judged-step-unrated mass. GO needs both: AUROC_new strictly greater than
AUROC_old; and the interval's readout band flipping on strictly fewer problems than today's band.
Both old values are recomputed on the same runs as the new ones (see Comparator below); when no run
is dropped they equal the §10 values. Anything else is STOP. The interval's readout band over the
262-run population, less any dropped run, must use at least two bands, and no single band may hold
more runs than that same population has correct runs (amendment A-11); otherwise G-97 is STOP.
With nothing dropped that cap is 252 of 262 runs, so a readout that puts every correct run in one
band and every wrong run in another passes, and one that puts every run in one band does not. A
band that never moves never flips, so without this rule the flip leg alone could be passed by a
readout that puts every run in one band.

| Key | Label | auroc_rule | flip_rule | old_computed_on | max_single_band_runs | min_bands_used |
|---|---|---|---|---|---|---|
| `gates.g97` | dry-run comparison rules | strict_greater | strict_fewer | same_runs | n_correct | 2 |

**G-98 (smoke).** All three smoke runs emit a ledger that passes the phase-98 checks, after at most
one fix round. Otherwise STOP.

| Key | Label | smoke_runs | required_pass | max_fix_rounds |
|---|---|---|---|---|
| `gates.g98` | smoke test | 3 | 3 | 1 |

**G-99-pilot.** At least 4 of the 12 pilot runs must be wrong. Otherwise the set is rewritten and
re-piloted once; a second failure is STOP.

| Key | Label | runs | min_wrong | max_retries |
|---|---|---|---|---|
| `gates.g99_pilot` | pilot | 12 | 4 | 1 |

**G-99-interim.** After 40 main-block runs: STOP if AUROC_new is less than or equal to AUROC_old, and
STOP if fewer than 8 of the 40 are wrong (too few wrong answers to reach a verdict).

| Key | Label | after_runs | min_wrong | auroc_rule | old_computed_on |
|---|---|---|---|---|---|
| `gates.g99_interim` | interim check | 40 | 8 | stop_if_new_le_old | same_runs |

**G-99-final.** GO needs all three: the lower bound of the DeLong two-sided 95% interval of
(AUROC_new − AUROC_old) above 0; AUROC_new at least 0.70; Brier_new no greater than Brier_old.
Anything else is NO-GO.

| Key | Label | ci_level | ci_sides | lower_bound_above | min_auroc_new | brier_rule | old_computed_on |
|---|---|---|---|---|---|---|---|
| `gates.g99_final` | final verdict | 0.95 | 2 | 0 | 0.7 | new_le_old | same_runs |

**Comparator.** At G-97, G-99-interim and G-99-final, AUROC_old, Brier_old and today's flip count
are recomputed on exactly the runs that AUROC_new, Brier_new and the interval's flip count are
computed on, from those runs' self-rated bands: at G-99 the main-block runs so far, at G-97 the
G-97 runs less any dropped run. Brier_old maps each band to its correct rate in §10. The §10
population values describe the baseline; no gate reads them directly, and G-97 reproduces them only
when no run is dropped.

**Runs without a Belief.** A run whose Belief cannot be computed (it has no structured-summary
block, or the phase-97 extractor fails on it) is dropped from both the new and the old score of that
comparison and counted by reason. A rater failure is not a drop: its steps count as UNDECIDABLE
(§7). If more than 10% of a block's runs are dropped, where a block is the G-97 runs, the pilot, the
interim block or the final main block, that block's verdict is STOP, or NO-GO at G-99-final.

| Key | Label | Value |
|---|---|---|
| `gates.max_dropped_fraction` | dropped share above which a block's verdict is STOP or NO-GO | 0.10 |

**Budget.** The main block is at most 80 runs, or 68 if the pilot was retried. The milestone ceiling
is 95 agent runs (3 smoke, the pilot, the main block) and 171 Haiku calls. Agent runs use the existing
runner, one at a time, with the background-wait ceiling below and with void-ceiling detection and
network retry.

| Key | Label | Value |
|---|---|---|
| `budget.main_max` | main block runs | 80 |
| `budget.main_max_if_pilot_retried` | main block runs after a retried pilot | 68 |
| `budget.agent_run_ceiling` | agent runs, milestone | 95 |
| `budget.haiku_call_ceiling` | Haiku calls, milestone | 171 |
| `budget.bg_wait_ceiling_ms` | CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS | 2700000 |
| `budget.concurrency` | runs at once | 1 |

Tuning of the mass table is exploratory, runs after the verdict, and cannot turn a NO-GO into a GO in
this milestone.

## 12. Registration

| Key | Label | Value |
|---|---|---|
| `registration.version` | pre-registration version | 1 |
| `registration.registered` | date registered | 2026-12-16 |
| `registration.milestone` | milestone | v9.23.0 |

## 13. Locked values

The gate requires each line below to equal the sha256 of the named committed file, the
fingerprint of the rater-input rule (`rater_input_fingerprint` in the checker: the source of
`rater_input` and the constants it reads), or the stated constant:

```prereg
PREREG_JSON_SHA256 = a955b329f7f5345257f1017685394d36d994122040a68cee6fea813e61c6ed12
RATER_PROMPT_SHA256 = bc3afe88264dd8b3a984c9f90483c19b33578586f61d6e5a5a8cb4548d0da984
RATER_INPUT_SHA256 = 3fc238df9bb232ce4b5ee8d16e3b5ba404f4f052c66662d89bd1d0cd725c7494
BASELINE_ROWS_SHA256 = 8c21cc36de7d025b76faefc1475bfc444c6ff7ceebb5f50e61209c27902a7faf
RUN_MANIFEST_SHA256 = 3bc5ff1cfe6ec7b4b1be27d4beba1532dccabf6d12d596f73d22e3152f703b67
REGISTERED = 2026-12-16
```

## 14. Amendments

**A-0 (2026-12-16, before any data): assumption mass.** The design page gave assumptions the mass
0 / 1.0 (pure ignorance). Inside a conjunction holds is the product of the inputs' h, so any chain
citing an assumption gets Belief 0, and most chains cite one. Belief would be 0 on almost every run
and the test could not discriminate at all. Assumption mass is instead taken from the
taxonomy-typed table in §4, with pure ignorance kept only for a cited id absent from the table.

**A-1 (2026-12-16, before any data): rater input.** The first draft sent sections 3, 4 and 6 and
described them wrongly: it placed the assumptions and the chains in section 3, but the agent writes
assumptions in section 2 and chains in section 4. It also passed the agent's own Confidence and
Pre-check lines to the rater, which would leak today's band into the new score the test compares it
with. The input is now sections 2, 3, 4 and 6 with those lines removed, a step is defined as one
arrow line of a chain, and the prompt says so. No number was changed.

**A-2 (2026-12-16, before any data): band tokens in the rater input.** A-1 removed only the
Confidence and Pre-check lines, which does not keep the band from the rater. Applied to the frozen
population, that rule still left a `HIGH`, `MEDIUM` or `LOW` token in 56 of the 262 runs' rater
input, mostly in section 4 chain heads that cite another chain with its band (`C1 (…, HIGH)`) and in
section 3 ground truths that name the band of the chain they feed. The rater would then partly read
the old score, biasing the new score toward agreement with it. §7 now states the full rule in three
steps, every remaining band token is replaced with `[band removed]`, a section heading may be level one
or level two (one stored run writes `# N.`), and the rule is the function `rater_input` in the
checker. The prompt's sentence about removed ratings now says what was removed. Control
`M1-rater-input-masked` applies the rule to a fixture built from the measured leak shapes and, where
the local backup exists, to every frozen run, and fails when any band token survives. No number was
changed.

**A-3 (2026-12-16, before any data): the old comparator.** G-97 named its old value but
G-99-interim and G-99-final did not say which runs AUROC_old and Brier_old are computed on. Read as
the §10 population values, the Brier leg would compare against a population that is 3.8% wrong and
GO would be out of reach; read as the main-block runs, it would be nearly vacuous. A rule with two
readings and opposite outcomes would let the verdict be chosen after the data. §11 now states that
at every gate the old values are recomputed on exactly the runs the new values use, and each gate
row locks `old_computed_on` as `same_runs`. §1 now says the Brier leg is a weak sanity check. No
number was changed.

**A-4 (2026-12-16, before any data): runs without a Belief.** Nothing said what happens to a run
whose Belief cannot be computed. Four of the 262 baseline runs have no structured-summary JSON block naming `rests_on`, and
the phase-97 extractor can fail on a run. Such a run is now dropped from both scores and counted by
reason, and a block that drops more than its locked share (`gates.max_dropped_fraction`) is STOP or
NO-GO. That share is the only new go/no-go number, and it can only stop the work, never pass it.

**A-5 (2026-12-16, before any data): the power limit in §1.** §1 did not say that the main block
detects only large AUROC gains, so a NO-GO would read as evidence that the interval does not help.
§1 now gives the detectable range from §9. No number was changed.

**A-6 (2026-12-16, before any data): prose numbers.** The Binding paragraph said the gate fails on
any drift between this document and the locked files, but only the binding tables were compared:
editing a go/no-go threshold in running text left the gate green. The checker now holds a list of
pinned phrases, each with the `prereg.json` leaf every number in it restates, and control
`B2-prose-pins` requires each phrase to appear exactly once and each number to equal its leaf. The
Binding paragraph and §15 now say what is pinned and what is not. In the same pass §1 stopped
spelling a count as a word it would not pin. No number was changed.

**A-7 (2026-12-16, before any data): more worked examples, and the tie order.** The two worked
examples pinned only one path of the rule: one chain with fails 0 and one rival. Accumulating the
conflict over more than one rival, a chain with non-zero fails, a chain citing another chain and the
fails clip were untested, and a checker that summed K across rivals still passed. Examples 3 to 5
and the clip vector in §6 now cover those paths, with the hand arithmetic shown. Working them showed
that the fails clip cannot fire on valid masses, which §5 now says. "Ties go to the lowest id" left
the order across ground truths, assumptions and chain steps open; §5 now fixes it, the tie-rule
leaf names it, and the most valuable check is reported by input id, so example 1's locked value is
now GT-2, the id of the same user-stated input. No go/no-go number was changed.

**A-8 (2026-12-16, before any data): a DeLong reference.** The final GO turns on the lower bound of
the DeLong interval, but nothing pinned how that bound is computed, so a wrong covariance term in
phase 99 would move it undetected. §8 now locks a twelve-run reference vector, the appendix works it
by hand, the checker implements DeLong's paired variance and must reproduce the vector, and phase 99
must reproduce it too. No go/no-go number was changed.

**A-9 (2026-12-16, before any data): small corrections.** §2 promised a count of runs excluded for
a judge-model mismatch, but the judge model is never read per run; it now says the runner fixes it.
It also now says where a run with an unreadable author model goes. The power table carried z_alpha
and z_beta as their own leaves, so an amendment could change alpha or the power and leave the z
values behind; they are now computed from `power.alpha` and `power.power`, and the two leaves are
removed. No number was changed.

**A-10 (2026-12-16, before any data): arithmetic tolerance, the cautious rule, and G-97 non-degeneracy.**
The calculator recomputes each arithmetic step of a ledger and needs a tolerance for calling it a
match; a tolerance chosen after data could be tuned to the data, so §5 now locks it with the
arithmetic-steps paragraph and its table. §5 named Denoeux's cautious rule for the reviewer panel
without defining it, without saying what happens to a member with no mass on don't know, and with
no vector to pin it; §5 now defines the rule and its dogmatic discount, and Examples 6 and 7 in §6
work two vectors by hand, with their table. The G-97 flip leg could be passed by a readout that puts
nearly every run in one band, since a band that never moves never flips; the non-degeneracy rule in
§11 and its two `gates.g97` columns now close that. This only tightens G-97, and no existing number
was changed.

**A-11 (2026-12-16, before any data): code-review corrections to the calculator rules, and G-97
non-degeneracy replaced.** Made before any Belief has been computed on a stored run and before any
Haiku call. A code review of the phase-96 calculator found that the rules above left the following
open, or wrong:

- **G-97 non-degeneracy, a loosening.** The cap A-10 locked earlier the same day,
  `gates.g97.max_single_band_fraction` at 0.90, sat below the population's own base rate: a
  perfect readout puts every correct run in one band, which is 96.2% of the runs, so it failed the
  cap and G-97 would have stopped the milestone for being right. The leaf is replaced by
  `gates.g97.max_single_band_runs`, whose value `n_correct` means that no single band may hold
  more runs than the evaluated population (the 262 runs less any dropped run) has correct runs;
  `gates.g97.min_bands_used` stays at two. With nothing dropped this is a loosening from 0.90 to
  252/262 ≈ 0.962 of the runs. It is made now because no Belief exists yet on stored data, so the
  change cannot have been chosen to fit a result. The denominator, left open by A-10, is now the
  evaluated population. Control `N1-g97-non-degeneracy` requires a perfect readout to pass and
  a one-band readout to fail.
- **Shared evidence.** §5 now runs the conclusion's conjunction over the set of leaf inputs and
  steps reachable from `rests_on`, each distinct id once. Before, an input cited by two chains,
  or a chain listed in `rests_on` and also cited, was multiplied in once per citation path, so
  Belief fell with the number of chains and their overlap whatever the answer. The worked
  examples share no input and are unchanged.
- **Assumption types.** §4 now locks one normalisation (lowercase, strip, cut at the first `(`,
  strip, exact match) and counts anything else per run, so the template's qualified type cells
  score as the type they name.
- **Operators and ids.** ×, ÷ and the minus sign are read as their ASCII forms, as §5 already
  listed them; a trailing `?` is removed from every id, so an unverified ground truth keeps its
  place in the tie order.
- **Most valuable check.** The candidates are the ledger's own inputs and steps, never one whose
  replacement lowers Belief. A check that only strictly raises Belief would contradict Example 3,
  whose locked check is GT-1 at no change, so a tie at no change still counts and goes by the §5
  order, and no check is reported only when every candidate would lower Belief.
- **New locked leaves.** `band.compare_decimals` (the decimal places Belief and K are rounded
  to before they meet a band threshold, so float noise cannot cross one) and `arithmetic.tolerance_floor` (the
  floor of §5's tolerance, previously a constant in the code).
- **Ledger handling, no number involved.** A chain's absent `cites` or `steps` is empty; an
  empty or cyclic chain drops a run only when the conclusion reaches it, and is otherwise counted;
  one ledger that cannot be evaluated is dropped as malformed without ending the batch, and a file
  that does not parse keeps its file name as its run id.

Every other leaf of `prereg.json` is unchanged. No go/no-go number other than the G-97 cap was
changed, and that one only loosens.

**A-12 (2026-12-16, before any Belief on a stored run and before any Haiku call): the phase-97 extractor and rater parse.**
§16 now states how the dry run of §11 turns a stored run into a ledger and how it reads the
rater's output, and the new `dryrun` leaves of `prereg.json` lock every number and string those
rules use. No existing leaf and no go/no-go number is changed. The rule text drafted for this phase
was refined twice on the format of the stored runs, before any Belief existed. Measured on the
format of the 262 stored runs, the first user event of the stream is a tool result in 254 of them
and not the user's prompt, so the prompt is read instead from the benchmark's own problem file, the
`prompt` field of the run's problem and no other field, with both files locked by their sha256; and
37 of them Read their own output file, which would back every ground truth, so a Read of a path in
the run's own output directory or of a plugin reference file is not a source. Two rules are new: a
step the rater's output does not name is UNDECIDABLE and counted, and a summary chain with neither
steps nor cites follows A-11's reach rule rather than dropping the run unconditionally.

## 15. What the offline gate proves, and what it does not

The CONF-PREREG self-test proves the following, each by the control that fails if the claim is false:

- `prereg.json` is the file this document locks: control `A1-prereg-json-sha`;
- every number in a binding table equals the same leaf of `prereg.json`, and no leaf is missing from
  the tables: control `B1-tables-equal-json`;
- every pinned prose phrase appears exactly once and each number in it equals its `prereg.json`
  leaf: control `B2-prose-pins`. Pinned are the go/no-go numbers and population counts in running
  text (§1, §5, §7, §9, §11 and the amendments that restate a population count). Not pinned are the hand
  arithmetic of the worked examples and of the DeLong appendix, which controls `E1-worked-examples`
  and `H1-delong-reference` recompute,
  and explanatory figures that restate no leaf;
- the rater prompt is the one locked, byte for byte, and so is the rater-input rule, the function
  `rater_input` and the constants it reads, by its fingerprint: control `C1-rater-prompt-sha`;
- the rater input carries no band token, on a fixture and, where the local backup exists, on every
  frozen run: control `M1-rater-input-masked`;
- the baseline values recompute from the committed rows, and a stubbed AUROC that always returns 0.5
  fails that recomputation: controls `D1-baseline-recompute` and `G1-auroc-stub-detected`;
- the run manifest is intact against its locked hash and against the rows, and every file path in
  it names its own run: control `D2-manifest-integrity`;
- the worked examples, including the cautious-rule vectors of Examples 6 and 7, recompute with an
  independent implementation: control `E1-worked-examples`;
- G-97's non-degeneracy rule passes a perfect readout and fails a readout in one band, a band one
  run over the cap, and a cap taken from the full population when runs were dropped: control
  `N1-g97-non-degeneracy`;
- the power table recomputes from the stated formula: control `E2-power-recompute`;
- the checker's DeLong implementation reproduces the locked reference vector, and dropping the
  covariance terms does not: control `H1-delong-reference`;
- editing any locked constant in a temporary copy turns the gate red: control
  `F1-locked-constant-mutation`;
- every control ran, in order, against a separately written roster lock, so removing any control
  from both the call sequence and the control list turns the gate red: control
  `R1-roster-complete`.

It does not call a model, perform any live run, or verify in CI that the manifest's files exist (the
run backup is local only and is not committed). It does not prove the interval works; only a G-99 GO
on the live runs speaks to that, and §1 states what such a GO would still leave unshown.

## 16. Phase-97 extractor and rater parse

These rules (amendment A-12) turn each stored run of the §2 population into a ledger in the format
of `docs/confidence-ds-ledger.md`, and read the rater's output for the G-97 runs. They are fixed
before any Belief exists on a stored run and before any rater call.

**(a) Population and files.** The runs are the rows of `tests/confidence-ds/baseline-rows.json`.
Each run's files are the three paths `tests/confidence-ds/run-manifest.json` lists under its
`runs_root`, and each is verified against its manifest sha256 before it is read. A missing file or a
mismatch is an `extractor_failure` drop for that run, counted and named. `score.json` is never read
by the extractor or the rater's prompt.

**(b) Sections.** A section of an analysis runs from its `# N.` or `## N.` heading to the next
level-one or level-two heading, the same rule as §7.

**(c) Summary.** The summary is the last line-anchored ```` ```json ```` fenced block of the
analysis. It must parse as a JSON object with a `schema_version` key; otherwise the run is dropped as
`no_summary`, as §11 already says for a run with no block.

**(d) Ground-truth line.** For each ground truth, its line is the first line of section 3 whose
stripped text, after an optional list marker (`-`, `*`, `+` or a number and a dot), begins with the
bold id `**GT-n**` or `**GT-n?**`; failing that, the first such line beginning with the plain id
`GT-n` or `GT-n?` not followed by a digit. Failing both, the ground truth has no line and no
evidence strings, its kind is `recalled`, and it is counted as `gt_line_missing`. The claim text is
the rest of the line after the id token and one optional colon, up to the first
`dryrun.gt.claim_delimiter` (a space, an em dash and a space), or the whole rest when there is none.

**(e) Figures.** A ground truth's figures come from its claim text: a figure is a numeric token with
at least 2 digits. A numeric token is a maximal run that starts with an optional `$` and then a
digit, and continues over digits, commas, and digit groups joined by `.` or `:`, with an optional
trailing `%`. It is normalised by removing every comma that sits between a digit and exactly three
digits not followed by a further digit (a thousands comma), stripping a leading `$`, and stripping
any trailing `%`, `.` and `,`. Decimals and clock times such as 5:30 are kept as written. A figure
matches a target text when it occurs there with no digit immediately before or after it, after the
same thousands-comma removal is applied to the target.

**(f) Quotes.** A quote is a double-quoted string of at least 12 characters, straight or curly,
anywhere on the ground truth's section 3 line. It matches case-insensitively, with every run of
whitespace collapsed to one space on both sides.

**(g) Evidence and kind.** A ground truth's evidence strings are its figures if it has any, and its
quotes otherwise. It is backed by a text when at least 50% of its evidence strings, rounded up,
appear in that text. Its kind is the first that applies:

- `read_at_source` when it is backed by the newline-joined text of every successful tool result of
  a `dryrun.gt.read_tools` tool anywhere in `stream.jsonl`, subagent events included. A result is
  successful unless it carries `is_error: true`, its tool is found by its `tool_use_id`, and a
  `Read` whose `file_path` contains any `dryrun.gt.read_excluded_path_fragments` entry is skipped.
  `WebSearch` results never count.
- `user_stated` when it is backed by the prompt (`dryrun.prompt_source`): the `prompt` field
  (`dryrun.prompt_field`) of the entry whose `id` equals the run's problem in the benchmark's
  problem files `dryrun.problem_files`. No other field of those files is read. Each file is verified
  against its locked sha256 before use; a mismatch refuses the whole extract, and a run whose
  problem is in neither file is an `extractor_failure`.
- `recalled` otherwise, including a ground truth with no evidence strings.

The agent's own `read_at_source` flag and the `?` mark are never read for the kind. The report
cross-tabulates the flag against the kind, for information only.

**(h) Chains and steps.** The chain set is the summary's `chains[].id`, each with one trailing `?`
stripped. Each `### Conclusion C<n>` heading of section 4 opens a block that runs to the next `###`
or `##` heading; the first block for an id is used, and any further block for the same id is
counted. A step is a block line whose stripped text begins with `→`, lines tagged `[2nd]` and
`[3rd]` included, numbered C<n>.1, C<n>.2 and so on in order. Every step has kind `judged`. Its
rating is null except on a G-97 run, where it comes from the rater parse of (l). A chain cites its
summary `rests_on`, trailing `?` stripped, united with every `A-<n>` inside any `[Assumes: …]` tag
on its step lines. A summary chain with no block has no steps; if it also cites nothing it is
written as an empty chain, and the calculator's A-11 rule applies: the run is dropped as
`malformed` when the conclusion reaches that chain, and the chain is counted in
`unreachable_defects` otherwise. A section 4 block whose id is not a summary chain is ignored and
counted.

**(i) Inputs.** The inputs are the summary's `ground_truths` ids, trailing `?` stripped, with the
kinds of (g), and the summary's `assumptions` ids with kind `assumption` and their `type` string
passed through for the calculator's A-11 type rule. A cited `GT-<n>` or `A-<n>` absent from the
summary's ground truths or assumptions is an `unknown_assumption` input and is counted; any other
cited string that is not a chain id is passed through, and the calculator counts it in
`unknown_ids`.

**(j) Conclusion and open rivals.** `rests_on` is the summary's `conclusion.rests_on` with `?`
stripped. An open rival is a section 5 `### Dead End:` entry whose body, up to the next `###` or `##`
heading, contains case-insensitively any of the 9 phrases in the table below; `open_rivals` is the
count of such entries.

**(k) Rater calls.** There is one call per G-97 run that has a ledger, in `run_id` order, strictly
one at a time. The argv is `claude -p --model <models.rater> --safe-mode --no-session-persistence
--output-format text --tools ""` with the prompt on stdin. The prompt is `rater-prompt.txt` with
`{ANALYSIS_SECTIONS}` replaced by `rater_input` of the analysis text; the prompt file
(`RATER_PROMPT_SHA256`) and the fingerprint of `rater_input` (`RATER_INPUT_SHA256`) are checked
against §13 before the first call. Each call has a timeout of 600 seconds. An attempt fails on a
nonzero exit, a timeout, empty stdout, or stdout with no valid line of (l) that contains any
`dryrun.rater.limit_phrases` entry, case-insensitively. A failed attempt waits 60, 300 and 1200
seconds before its 3 retries; after the last failed retry the run is a rater failure and every step
is UNDECIDABLE, which §11 says is not a drop. The budget is at most 45 Haiku invocations in phase 97,
retries included. The invocation counter is persisted before each call, and a run reached after the
cap is a rater failure without a call (`dryrun.rater.cap_reached`).

**(l) Rater parse.** A valid line, after stripping, matches
`^C(\d+)\.(\d+): (SUPPORTS|DOES-NOT-SUPPORT|UNDECIDABLE)$`; any other line is ignored. With no valid
line at all, every step is UNDECIDABLE and the run is counted as unparseable (§7). A step with no
valid line is UNDECIDABLE and counted (`dryrun.rater.missing_step`). A valid line naming a step
that does not exist is ignored and counted. Of duplicate lines for one step, the first counts
(`dryrun.rater.duplicate_line`).

**(m) Flips.** A problem flips when its correct, non-dropped runs carry more than one band. Flips are
counted over all problems, for the old band and for the new readout band. This is the §10
definition, and it gives the locked count for the old band when nothing is dropped.

| Key | Label | Value |
|---|---|---|
| `dryrun.version` | version of these rules | 1 |
| `dryrun.prompt_source` | where the prompt is read from | bench_problem_prompt_field |
| `dryrun.prompt_field` | the only field read from a problem entry | prompt |
| `dryrun.gt.claim_delimiter` | end of a ground truth's claim text | ` — ` |
| `dryrun.gt.figure_min_digits` | digits a figure needs at least | 2 |
| `dryrun.gt.quote_min_chars` | characters a quote needs at least | 12 |
| `dryrun.gt.backed_fraction` | share of evidence strings that backs a ground truth | 0.5 |
| `dryrun.gt.backed_rounding` | rounding of that share | ceil |
| `dryrun.rater.timeout_s` | seconds one call may take | 600 |
| `dryrun.rater.max_invocations` | Haiku invocations in phase 97, retries included | 45 |
| `dryrun.rater.duplicate_line` | which of duplicate lines counts | first |
| `dryrun.rater.missing_step` | verdict for a step with no valid line | UNDECIDABLE |
| `dryrun.rater.cap_reached` | outcome of a run reached after the cap | rater_failure |

| Key | Problem file | path | sha256 |
|---|---|---|---|
| `dryrun.problem_files.problems` | benchmark problems | .claude/bench-backup/bench/problems.json | 047f4dafa97e055d25753dc2646885370ee989e510e0a40c639524c912f577f1 |
| `dryrun.problem_files.problems_hard` | hard benchmark problems | .claude/bench-backup/bench/problems_hard.json | a153de568872a4c709c85316f3a4cdf0a2fd007514214da18d4843725a2c5f1d |

| Key | Label | 0 | 1 |
|---|---|---|---|
| `dryrun.gt.read_tools` | tools whose results can back a ground truth | Read | WebFetch |

| Key | Label | 0 | 1 |
|---|---|---|---|
| `dryrun.gt.read_excluded_path_fragments` | Read paths that are not a source | /.first-principles/ | /references/ |

| Key | Label | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|---|
| `dryrun.rivals.phrases` | phrases that keep a dead end open | left open | stays open | remains open | still open | kept open | stays live | remains live | still live | survives |

| Key | Label | 0 | 1 | 2 |
|---|---|---|---|---|
| `dryrun.rater.retry_waits_s` | seconds waited before each retry | 60 | 300 | 1200 |

| Key | Label | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|
| `dryrun.rater.limit_phrases` | phrases that mark a usage-limit failure | usage limit | rate limit | limit reached | overloaded |

## Appendix. The DeLong reference by hand

This works the §8 reference from DeLong's definition, not from the checker's midrank form. Runs 1 to
7 are correct and runs 8 to 12 wrong. ψ(x, y) is 1 when x > y, 1/2 when x = y and 0 otherwise. A
correct run's component V10 is ψ against each wrong run, averaged over the 5 wrong runs; a wrong
run's component V01 is ψ of each correct run against it, averaged over the 7 correct runs. Each
AUROC is the mean of its V10.

**Old score.** Correct runs score 3, 2, 2, 3, 2, 1, 2 and wrong runs 2, 2, 3, 1, 2. A correct run at
3 beats four wrong runs and ties one: (4 + 0.5) / 5 = 0.9. At 2 it beats one and ties three:
(1 + 1.5) / 5 = 0.5. At 1 it ties one: 0.5 / 5 = 0.1. V10_old = 0.9, 0.5, 0.5, 0.9, 0.5, 0.1, 0.5,
so AUROC_old = 3.9 / 7 = 0.557143. A wrong run at 2 is beaten by two and tied by four: 4/7. At 3 it
is tied by two: 1/7. At 1 it is beaten by six and tied by one: 6.5/7. V01_old = 4/7, 4/7, 1/7,
6.5/7, 4/7.

**New score.** Correct runs score 0.91, 0.85, 0.72, 0.66, 0.58, 0.47, 0.40 and wrong runs 0.62,
0.35, 0.52, 0.30, 0.44. The first four correct runs beat every wrong run (1 each); 0.58 beats four
(0.8); 0.47 beats three (0.6); 0.40 beats two (0.4). V10_new = 1, 1, 1, 1, 0.8, 0.6, 0.4, so
AUROC_new = 5.8 / 7 = 0.828571. The wrong run at 0.62 is beaten by four correct runs (4/7), 0.35 by
seven (1), 0.52 by five (5/7), 0.30 by seven (1) and 0.44 by six (6/7).

**Difference.** AUROC_new − AUROC_old = 1.9 / 7 = 0.271429.

**Variance.** The variance of the difference is S10_11 + S10_22 − 2 S10_12 over the 7 correct runs
plus S01_11 + S01_22 − 2 S01_12 over the 5 wrong runs, which equals the sample variance (divisor
count − 1) of V10_new − V10_old over 7 plus that of V01_new − V01_old over 5.

- V10 differences: 0.1, 0.5, 0.5, 0.1, 0.3, 0.5, −0.1. Sum 1.9, sum of squares 0.87, sum of squared
  deviations 0.87 − 1.9² / 7 = 2.48 / 7 = 0.354286, sample variance 0.059048, over 7: 0.008435.
- V01 differences: 0, 3/7, 4/7, 0.5/7, 2/7. Sum 9.5/7, sum of squares 29.25/49, sum of squared
  deviations 29.25/49 − (9.5/7)² / 5 = 56/245 = 0.228571, sample variance 0.057143, over 5:
  0.011429.

The variance is 0.019864 (exactly 73/3675) and the standard error 0.140940. The two-sided 95% z is
1.959964, the half-width 0.276236 and the interval (−0.004808, 0.547665). It includes 0, so on these
runs the first condition of G-99-final would fail although AUROC_new is 0.83.
