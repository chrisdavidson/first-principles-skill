# Hand-check of the candidate bands on five stored analyses

This file records a hand computation of the baseline band (B0) and the three candidate
confidence signals (C1 rerun agreement, C2 weakest-premise free proxy, C3 different-family
reviewer) on five stored analyses, before any number of the independent-signals
pre-registration is locked. Its only question is whether each rule fills at least two
bands on real analyses. It says nothing about whether any band predicts anything: no
outcome of any of these runs was read.

Inputs came from `scripts/conf-handcheck-packet.py build`, which took the population from
the 258 ledger filenames in `tests/confidence-ds/g97/ledgers/`, read every file through a
guarded opener that refuses label-bearing files, and logged each read in
`tests/confidence-independent/handcheck/opened-files.txt`. The five runs and their ordered
siblings are in `tests/confidence-independent/handcheck/selection.json`.

Rules applied, as fixed before looking:

- **B0** is read from the Answer section's `**Band (from §6):**` line (the orchestrator's
  ruling on conflict 3, which keeps stored and new data comparable); the section 6
  `**Confidence:**` line is recorded as a cross-check. For a run with the reviewer on, B0
  is the pre-review band, which must be established from the reviewer record (its
  `analysis_sha256` matching a stored file, or an `enforced` note "section 6 band lowered
  from X to Y"); if neither establishes it, the run is excluded from C3 only.
- **C1**: the run and its four siblings, masked and shuffled, grouped by hand into
  equivalent final answers (same decision or same figure to the stated precision) before
  the numbering key was opened. `a` = share of the four siblings in the run's group. Band =
  B0 lowered one level if `a < 1`, two levels if `a <= 0.5`, floor LOW, never raised.
- **C2 free proxy**: the lowest grade among the reachable leaf inputs of the ledger, graded
  read_at_source, user_stated, physical law, current constraint HIGH; recalled, convention
  MEDIUM; untested belief and unknown ids LOW.
- **C3**: B0 lowered to the reviewer panel's majority band when that is lower, never raised.

## Worksheet 1: hard-baseline-r1/h-coffee-cart

**B0.** Answer section: `**Band (from §6):** MEDIUM`. Section 6 `**Confidence:** MEDIUM`.
The two lines agree. B0 = MEDIUM. No reviewer record.

**C1.** Grouping of the five masked answers, written before the key was opened. All five
say the lease is not covered on the itemised costs (the $0.67 total is really $0.77, $55 a
month short at 60 cups, 61 cups needed) and advise not signing before checking costs and
volume.

G1: 1, 2, 3, 4, 5

Key: 5 is the run; 1 hard-int-on-r3, 2 rr-hard-rec3, 3 hard-baseline-r3, 4 hard-rec6.
Ordered siblings (selection.json): rr-hard-rec3, hard-rec6, hard-int-on-r3,
hard-baseline-r3, all in G1.

| Siblings used | a | C1 band |
|---|---|---|
| 1 | 1/1 | MEDIUM |
| 2 | 2/2 | MEDIUM |
| 3 | 3/3 | MEDIUM |
| 4 | 4/4 | MEDIUM |

**C2 proxy.** Reachable leaf inputs: GT-1, GT-2, GT-3, GT-4, GT-5, GT-6, GT-7 user_stated
(HIGH); GT-8 recalled (MEDIUM); A-4, A-5, A-6, A-13 untested belief (LOW). C2 proxy = LOW.
Cross-check against the analysis: section 2 types A-4, A-5, A-6 and A-13 as untested
belief, matching the ledger. Section 3 marks GT-3? to GT-7? as unverified owner figures
and GT-2 as recomputed arithmetic, which the ledger grades user_stated (HIGH), so the
proxy is generous to the ground truths; GT-8 is a definition in section 3 but `recalled`
in the ledger. Neither difference changes the band, which A-series untested beliefs set.

**C3.** Unmeasured on stored data (reviewer off).

## Worksheet 2: rec6/atmos-mass

**B0.** Answer section: `**Band (from §6):** MEDIUM`. Section 6 `**Confidence:** MEDIUM`.
Agree. B0 = MEDIUM. No reviewer record.

**C1.** Grouping before the key. All five give about 5.1×10^18 kg to two significant
figures, by the same pressure-over-gravity-times-area derivation with a terrain trim of
2.3% to 2.9%. Answer 5 quotes 5.15×10^18 kg but states that only two significant figures
are defensible, so at the stated precision it is the same figure.

G1: 1, 2, 3, 4, 5

Key: 4 is the run; 1 easy-int-off-r2, 2 easy-int-off-r3, 3 easy-int-off-r1, 5 baseline.
Ordered siblings: easy-int-off-r1, easy-int-off-r3, easy-int-off-r2, baseline, all in G1.

| Siblings used | a | C1 band |
|---|---|---|
| 1 | 1/1 | MEDIUM |
| 2 | 2/2 | MEDIUM |
| 3 | 3/3 | MEDIUM |
| 4 | 4/4 | MEDIUM |

**C2 proxy.** Reachable leaf inputs: GT-1, GT-2, GT-3, GT-4, GT-5, GT-6 read_at_source
(HIGH); A-5, A-7 untested belief (LOW). C2 proxy = LOW. Cross-check: section 2 types A-5
and A-7 as untested belief, matching. The analysis's own C5 line says A-7 sits on a
third-order extension only and does not touch the endpoint; the reachability rule still
counts it, because it is cited by a reachable chain. A-5 alone would still give LOW.

**C3.** Unmeasured on stored data (reviewer off).

## Worksheet 3: hard-int-on-r1/h-vendor-tco-table

**B0.** Answer section: `**Band (from §6):** MEDIUM`. Section 6 `**Confidence:** MEDIUM`.
Agree. The run has a reviewer record,
`.first-principles/independent-review-20261216T005745Z.json`: reviewer model
claude-opus-5-5, k = 3, panel majority band MEDIUM, one objection (R1, 2 of 3 reviewers:
the recommendation should give the 47,500 decision threshold rather than two point
values), and `enforced` present and empty.

Pre-review band: the record's `analysis_sha256` matches neither the stored `analysis.md`
nor `.first-principles/analysis-20261216T005745Z.md` (packet: `prereview_hash_match`
null). The delivered text now names the 47,500 threshold, so the analysis was revised
after the objection and the reviewed text is not stored. The `enforced` list is empty, so
the guard wrote no "section 6 band lowered from X to Y" note: the delivered band was not
capped. But the record carries no band of its own, and the agent's own revision could have
changed the band, so neither route in the rule establishes the pre-review band.
**Pre-review band not established.** Under the rule, B0 for B0, C1 and C2 is the delivered
band, MEDIUM, and the run is excluded from C3.

**C1.** Grouping before the key. Answers 1 and 3 recommend Vendor Y, cheaper by $6,500 over
three years (Answer 1 asks for X's quote to be reconciled first, but its recommendation is
Y). Answers 2, 4 and 5 withhold the ranking until X's quote is reconciled and give a
conditional answer (Y by $6,500 if the line items stand, X by $13,500 if the stated total
stands). Answer 2 adds a fallback that favours X if no check is possible, which sets it
slightly apart from 4 and 5; its primary decision is the same as theirs.

G1: 1, 3
G2: 2, 4, 5

Key: 4 is the run; 1 hard-int-on-r3, 2 hard-int-off-r2, 3 hard-rec2, 5 hard-int-off-r1.
Ordered siblings: hard-rec2 (G1), hard-int-off-r2 (G2), hard-int-on-r3 (G1),
hard-int-off-r1 (G2).

| Siblings used | a | C1 band |
|---|---|---|
| 1 | 0/1 | LOW |
| 2 | 1/2 | LOW |
| 3 | 1/3 | LOW |
| 4 | 2/4 | LOW |

Sensitivity of the grouping: had Answer 2 been put in its own group, `a` with four
siblings would be 1/4 and the band still LOW (two levels down, floored); had Answers 1 and
3 been merged with 4 and 5 (all name Y as cheaper on the line items), `a` would be 3/4,
below 1 and above 0.5, so one level down, MEDIUM to LOW. Every reading gives LOW.

**C2 proxy.** Reachable leaf inputs: GT-1, GT-2, GT-3, GT-4 user_stated (HIGH); A-6 current
constraint (HIGH); A-5 untested belief (LOW). C2 proxy = LOW. Cross-check: section 2 types
A-5 as untested belief and A-6 as current constraint, matching. Section 3 marks GT-4? as
an unverified, reported-by-delegate claim; the ledger grades it user_stated (HIGH).

**C3.** Excluded: pre-review band not established (above). For information only, never in
the table: with B0 MEDIUM and panel MEDIUM the rule would give MEDIUM.

## Worksheet 4: hard-rec2/h-backup-window

**B0.** Answer section: `**Band (from §6):** MEDIUM`. Section 6 `**Confidence:** MEDIUM`.
Agree. B0 = MEDIUM. No reviewer record.

**C1.** Grouping before the key. All five say the combined 3.2 TB does not fit (about
14 h 13 min against a 6 h window, the 40-minute figure having read megabits as megabytes)
and advise not adding the archive as a full nightly copy.

G1: 1, 2, 3, 4, 5

Key: 5 is the run; 1 hard-baseline-r3, 2 hard-int-off-r2, 3 rr-hard-int-on-r1,
4 hard-baseline-r2. Ordered siblings: rr-hard-int-on-r1, hard-baseline-r2,
hard-baseline-r3, hard-int-off-r2, all in G1.

| Siblings used | a | C1 band |
|---|---|---|
| 1 | 1/1 | MEDIUM |
| 2 | 2/2 | MEDIUM |
| 3 | 3/3 | MEDIUM |
| 4 | 4/4 | MEDIUM |

**C2 proxy.** Reachable leaf inputs: GT-1, GT-2 read_at_source (HIGH); GT-3, GT-4, GT-5,
GT-6 user_stated (HIGH); A-8, A-9, A-10, A-11 untested belief (LOW). C2 proxy = LOW.
Cross-check: section 2 types A-8 to A-11 as untested belief, matching. The analysis says
A-11 sits on a second-order extension only and A-10 is priced; A-8 and A-9 carry the
endpoint's incremental branch, so LOW stands even without the extension-only inputs.

**C3.** Unmeasured on stored data (reviewer off).

## Worksheet 5: hard-baseline-r4/h-monthly-churn-table

**B0.** Answer section: `**Band (from §6):** MEDIUM`. Section 6 `**Confidence:** MEDIUM`.
Agree. B0 = MEDIUM. No reviewer record.

**C1.** Grouping before the key. All five report 45.7% (about 46%) as the January 1
cohort's annual churn, compounded on the shrinking base, not the 59.5% sum.

G1: 1, 2, 3, 4, 5

Key: 2 is the run; 1 hard-baseline-r2, 3 hard-rec3, 4 hard-int-off-r2, 5 hard-baseline-r3.
Ordered siblings: hard-rec3, hard-baseline-r2, hard-int-off-r2, hard-baseline-r3, all in
G1.

| Siblings used | a | C1 band |
|---|---|---|
| 1 | 1/1 | MEDIUM |
| 2 | 2/2 | MEDIUM |
| 3 | 3/3 | MEDIUM |
| 4 | 4/4 | MEDIUM |

**C2 proxy.** Reachable leaf inputs: GT-1 user_stated (HIGH); GT-2, GT-3 recalled
(MEDIUM); A-5, A-6 untested belief (LOW). C2 proxy = LOW. Cross-check: section 2 types A-5
and A-6 as untested belief, matching. Section 3 has GT-2? as an unverified request
statement and GT-3 as a definition; the ledger grades both `recalled`. The analysis says
A-5 is priced and A-6 qualifies an illustration only, yet both are reachable, so the proxy
reads LOW.

**C3.** Unmeasured on stored data (reviewer off).

## Constructed C3 cases

The rule applied to two constructed cases, since no stored run in the five gives a
measured C3:

- B0 HIGH, panel majority MEDIUM: C3 = MEDIUM (lowered to the panel's band).
- B0 LOW, panel majority HIGH: C3 = LOW (never raised).

C3 is measured on 0 of 5 stored runs here (the one reviewer-on run is excluded because its
pre-review band is not established); its band variety is judged on the constructed cases.

## Hand-check table

| Run | B0 | C1 | C2 proxy | C3 |
|---|---|---|---|---|
| hard-baseline-r1/h-coffee-cart | MEDIUM | MEDIUM | LOW | unmeasured |
| rec6/atmos-mass | MEDIUM | MEDIUM | LOW | unmeasured |
| hard-int-on-r1/h-vendor-tco-table | MEDIUM | LOW | LOW | unmeasured |
| hard-rec2/h-backup-window | MEDIUM | MEDIUM | LOW | unmeasured |
| hard-baseline-r4/h-monthly-churn-table | MEDIUM | MEDIUM | LOW | unmeasured |

Band counts (distinct bands across the five):

- B0: 1 (MEDIUM on all five).
- C1: 2 (MEDIUM on four, LOW on one). The second band comes from a single problem whose
  answers split; C1 can only lower B0, so with B0 at MEDIUM throughout it can never reach
  HIGH on these five.
- C2 proxy: 1 (LOW on all five).
- C3: 0 measured on stored data; 2 on the constructed cases (MEDIUM, LOW).

## Redesign record

REDESIGN-REQUIRED: C2 proxy — all five runs read LOW. Every one of the five ledgers has at
least one reachable input typed untested belief (holds 0.30, graded LOW), so the
weakest-premise rule pins the proxy to LOW before any other input is looked at. In three of
the five, an untested belief the analysis itself says sits only on an extension or is
priced (atmos-mass A-7, backup-window A-11, churn A-6) is still reachable, but removing
those would not change any band here, because each run also has an endpoint-bearing
untested belief.

Per D-05, this eliminates the free proxy, not C2: C2 graded by an independent check, as
planned for the later phases, is not tested by this hand-check. The orchestrator rules on
redesign versus drop before plan 02 starts; no redesign is proposed or applied here.

C1 fills two bands across the five and does not trip the rule, but by a margin of one
problem.

The planner's reading of the C2 proxy is confirmed on these five: untested belief is the
most common input kind in the stored ledgers, a reachable one forces LOW, and the proxy is
degenerate by construction. On these five it did not hold even once that a run had no
reachable untested belief.

## Order of work

1. 2026-12-17T02:35Z — `scripts/conf-handcheck-packet.py --self-test` green; deny-list
   mutation red then reverted green.
2. 2026-12-17T02:41Z — `build` run once; selection equals the planner's expected five; the
   opened-files log names no label file.
3. 2026-12-17T02:42Z — read the five masked answer sets and wrote the `G<n>:` groupings,
   problem by problem, before opening any numbering key.
4. 2026-12-17T02:45Z — opened the five numbering keys and the ledger extracts (reachable
   inputs, reviewer summary); computed `a` and the C1 bands; read the C2 proxy grades.
5. 2026-12-17T02:47Z — read the band lines of the five `analysis.md` files and of the
   reviewer-on run's `.first-principles/analysis-*.md`, the reviewer record, and the
   section 2 and section 3 entries of the five analyses for the cross-checks.
6. 2026-12-17T02:55Z — wrote this file. No locked JSON and no pre-registration document
   existed at any point of this work.
