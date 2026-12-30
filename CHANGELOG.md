# Changelog

All notable changes to this project are documented in this file.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Installs update on the version number, not on content, so every release raises the version in
`first-principles/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` together.

## [Unreleased]

### Removed

- The 9.x `tests/` folder. None of it tested the current plugin, and most of it needed code removed in
  10.0.0. It is still at the `v9.23.0` tag. The plugin's own tests are in `first-principles/hooks/`.

## [10.2.0]

### Added

- A PDF of every `check` and `decide` report, saved beside it with the same name. The Stop hook makes
  it with pandoc and typst, so it costs no model tokens. The answer comes first, in a box, with a
  confidence label when the report states a single level. A `check` PDF ends with its arithmetic.
- `hooks/pdf.py REPORT.md` makes the PDF of a report you already have.

Without pandoc or typst you get the Markdown report as before, and a message saying why there is no
PDF. It is a new, shorter design, not the 9.x PDF: there is no cover, contents page, evidence figure,
reading guide or index.

## [10.1.0]

### Changed

- `decide` now also compares doing nothing and combining options, considers how people will react, and
  names early signs that the plan is failing. These ideas come from 9.x's `trade-off`, `second-order`
  and `pre-mortem`.
- The description of `decide` says it also takes questions about why something keeps going wrong.

### Measured

Blind votes on 16 new problems, one answer per version, with the rule fixed first: a change stays only
if it wins at least 6 of its 8 problems. The judges were Claude models.

- The new sentence in `decide`, against 10.0: 6 of 8 decisions, 26 of 32 votes. Kept, with none to
  spare.
- A separate `diagnose` command built from `five-whys` and `fishbone`, against 10.0's `decide`: 1 of 8
  root-cause problems, 9 of 32 votes. Not added.

## [10.0.0]

Major release: **the plugin is now two commands, `check` and `decide`.** It replaces the five-phase
agent and every 9.x command. 9.23.0 stays available at its tag; the README says how to install it.

### Added

- `/first-principles:check` finds mistakes in a document, tests a claim or works out a figure. Opus
  plans, Haiku does the work, and a script checks the arithmetic.
- `/first-principles:decide` gives advice on a decision, on Opus.
- A Stop hook that sends `check` back, at most twice, while its report is missing or fails the script,
  and saves `decide`'s reply as a report.

### Removed

- The `first-principles:first-principles` agent, so Claude no longer starts an analysis by itself.
- `first-principles-analysis`, the thirteen technique and phase commands, and `persona`.
- PDF reports, numbered facts and reasoning chains, and the reference files and worked examples.
- The delivery hook and its optional review (`FP_REVIEW`).
- `shared/`, `scripts/`, the pre-commit hooks and the checks that built and guarded the 9.x plugin.
  `docs/` and `tests/` stay as records.

### Measured

Version 0.5 of this design against 9.23.0 on 16 new problems, with the pass rule fixed first. Blind
judges preferred it on 8 of 8 decisions (32 of 32 votes), and both versions got 8 of 8 checking tasks
right. Average cost fell from $1.57 to $0.27 for a decision and from $1.13 to $0.04 for a check. The
README lists what this does not show.

## [9.23.0] — 2026-12-19

Minor release: **ground-truth, success-criterion and chain ids in the reader report and working file
are clickable links**, in the Markdown and in the PDF. The agent body gains a delivery step (the
later steps are renumbered), the report page template changes (blue underlined links, Contents
listing the numbered sections only) and the guide and index links in the report PDF point at
their sibling PDFs. The 9.23.0 tag is this release; the "v9.23.0 … not released" entry further
down names an earlier milestone that was never shipped under that number.

### Added — clickable cross-references in the reader report and working file

Every ground truth, success criterion and chain mention in the reader report and the working
file now links to its definition, in Markdown and in the PDF. This is a new delivery step 8; the
later steps are renumbered 9 and 10. A token the file defines nowhere stays plain text, and SCn
links exist only where a file defines `- SCn —` bullets. Fenced blocks, the H1 title and inline
code are untouched, and the pass is idempotent. SUMM-BLOCK, PERSONA-GATE and PROV-ROLLUP read
linked files through `strip_xrefs`. FIG-GATE gained the controls X01 to X07 (counts as generated).
The Markdown-previewer reading is in `docs/xref-markdown-preview.md`. Assumption ids and figures
are not linked.

### Measured — correctness set, first live run: 16 of 16 on both 9.22.2 and 9.13.0

The 16-problem release correctness set (CORRECT-01) was run live for the first time, one run per
problem on 9.22.2 and on 9.13.0 (Sonnet 5.5, reviewer off). Both scored **16 of 16** by the
committed scorer, against a pass mark of 13, so the stage-2 repeats were not run
(`docs/correctness-set-live-result.md`). Both arms are at the ceiling, so the run cannot show the
newer release is more correct, and it covers no open-ended analysis or reviewer behaviour. The
agent, its hook and the version were not changed.

- Evidence: `tests/correctness-set-live/result.json`; 32 agent runs, cost not recorded.

## [9.22.2] — 2026-12-17

Patch release: **the reading guide no longer calls the confidence band "how sure".** Only
`how-to-read.md`, the guide delivered beside every report, changes in the shipped tree; the agent
body, rubric, templates, skills, persona contract and delivery guard are byte-identical to 9.22.1.
It also carries the record of the option C gap probe, a measurement that changed nothing shipped.

### Changed — reading guide no longer calls the band "how sure"

`how-to-read.md` (the guide delivered beside every report) described the band as "how sure the
analysis is" and told readers to "act when the band is HIGH". The agent's own definition is how
much is still outstanding, and the band separated right from wrong answers only weakly when measured
(`docs/confidence-screen-result.md`). The guide now says the band is how much is outstanding, that a
HIGH band is not a measured chance the answer is right, and to spot-check the input relied on most;
one sentence was shortened to stay inside the guide's word ceiling. The agent body, rubric, templates
and the persona contract are unchanged. Not released: no version stamp moved.

### Measured — option C gap probe, stopped at its rule, not adopted

To get wrong answers for testing confidence signals, one needed number was removed from each of 20
numeric problems and the agent (Haiku 5.5, reviewer off) was run on each. **0 of 20** runs gave a
number without noting the gap, against a stop rule of fewer than 4, so the probe stopped
(`docs/confidence-gap-probe-result.md`). The agent, its hook and the version were not changed.

- Spend: 20 agent runs, about $0.43 as reported. Evidence and the probe script in
  `tests/confidence-gap-probe/`; no gate registered.

## [9.22.1] — 2026-12-17

Patch release: **measurement records and test tooling only.** The agent body, rubric, templates,
skills and the delivery guard are byte-identical to 9.22.0; every version stamp moves so the
record installs cleanly. Nothing here changes how an analysis is produced, and the independent
confidence signals tested below are not adopted.

### Measured — v9.25.0 fault injection, inconclusive, not adopted

A known fault (a changed number, a swapped unit, an upgraded provenance label, a dropped assumption
or a reversed step) was planted by code in 60 finished, correct analyses, and the plugin's opt-in
different-family reviewer panel (C3) was asked to notice it. The pre-registered pairing of each
faulted copy against its own clean copy (`docs/confidence-fault-preregistration.md`, amendments A-1
to A-3) gave **inconclusive** (`docs/confidence-fault-result.md`): C3 detected 20 of 60 pairs
(0.333, interval 0.22 to 0.47) against the 0.40 pass mark, with 6 reversed, and found 13 more than
a Haiku baseline reviewer (7 of 60). The pass marks were set after the 6-pair smoke test had been
seen. The reviewer was not changed or adopted.

- Spend: about $43 on reviewer calls (360 Opus, 360 Haiku) plus about $4.40 for the smoke test; no
  agent runs. Evidence in `tests/confidence-fault/` (`main-result.json`).
- Added tooling, each with a self-test: the fault injector, the independent verifier and the driver
  (`scripts/conf-fault*.py`); gates CONF-PREREG3 and CONF-FAULT.

### Measured — v9.24.0 independent confidence signals, stopped at the pilot, not released

A test of three confidence signals outside the agent's own judgement (rerun agreement, an
independent premise check, a different-family reviewer) was pre-registered
(`docs/confidence-independent-preregistration.md`, amendments A-1 to A-4) and screened on the stored
runs (`docs/confidence-screen-result.md`). It was **stopped at the pilot**
(`docs/confidence-pilot-result.md`) because the agent was almost never wrong: 1 wrong answer in 39
valid Haiku-authored runs over two 20-run probes, the second on a much harder rewritten problem set,
against the 30 wrong answers in 80 runs the pre-registered rule needs. The agent, its hook and the
version were not changed, and the signals were neither confirmed nor refuted.

- Spend: about 43 agent runs on Haiku 5.5 (about $2), 48 Haiku calls for the screen, no reviewer calls.
- Added tooling, each with a self-test: the evaluation module, the problem set and scorer, the
  signal and stop-rule code and the run driver (`scripts/conf-*.py`); gates CONF-PREREG2, CONF-EVAL
  and CONF-PILOT-SET. Evidence in `tests/confidence-independent/`, `tests/confidence-screen/` and
  `tests/confidence-pilot/`.

### Measured — v9.23.0 confidence from evidence, STOP at the dry run, not released

A Dempster–Shafer evidence interval was pre-registered as a replacement for the self-rated
confidence band (`docs/confidence-ds-preregistration.md`, amendments A-0 to A-12) and computed by a
new standard-library calculator (`scripts/ds-confidence.py`, gate CONF-CALC). The pre-registered dry
run on the stored runs returned **STOP** (`docs/confidence-ds-g97-result.md`), so the agent was not
changed and phases 98–100 did not run.

- On the 36 runs of the three problems with wrong answers (10 wrong), the interval's AUROC was
  0.529 against the band's 0.542: it did not rank right answers above wrong ones better.
- Every one of the 258 scored runs read LOW (highest Belief 0.12). Multiplying the masses of about
  twenty cited inputs and judged steps drives any real analysis's Belief toward zero, so the
  conjunction rule as designed cannot produce a usable band.
- Spend: 36 Haiku 5.5 rating calls, 0 agent runs. Falsifier:
  `python3 scripts/ds-dryrun.py --self-test`; evidence in `tests/confidence-ds/g97/`.

### Measured — backlog 999.199, not released

The 999.199 change (correct an appended block by appending a `## Replace:` replacement block, applied
by an awk program at assembly, with `## Withdraw:` to cancel one; the delivery guard refusing a
surviving marker) was measured against a pre-registered rule (`docs/replace-blocks-preregistration.md`)
and the verdict is **not-shown-effective**. The shipped tree was restored byte-for-byte to 9.19.4 —
agent body, the `replace-blocks.md` reference sibling, the delivery guard and the DELIVERY-GUARD
controls, CI's awk-dialect step — and nothing was released. The arm body is the generated tree at
commit 81552f6fb80d; evidence is in `tests/replace-blocks/`.

- 28 runs scheduled; 5 routing misses excluded; 23 dispatched, all assembled and delivered, every run
  on CLI 2.1.296. One run lost to a network outage was re-run under amendment 1.
- Primary held (0 of 23 runs with six or more rewrites; critical value 4) and median rewrites fell to
  0 against the 999.198 arm's 2 — mechanically, since a replacement append is not a rewrite. The turn
  must-hold failed: median turns 50 against a ceiling of 39 (no-regression ceiling 43). Corrections
  per run had a median of 6 (mean 7.35), with a mean of 3.43 Withdraw blocks and a median of 2 refused
  assemblies, so the turns saved on rewrites were spent, and more, on correcting corrections. Max turns
  84. Spend $99.56.
- Falsifier: `python3 tests/audit-first/run_audit.py read --arm-dir tests/replace-blocks`. Reading in
  `docs/skip-rate-reading.md`.

### Measured — backlog 999.200, not released

The 999.200 change (a held-append check refusing a Type cell that names more than one assumption
type; derived process blocks written after the last section 4 and 6 edit, on top of the 999.198
body) was measured against a pre-registered rule (`docs/post-held-preregistration.md`) and the
verdict is **not-shown-effective**. The shipped body was restored to 9.19.4; no version stamp
changed and nothing was released. The arm body is the generated tree at commit d393bb373b91; evidence
is in `tests/post-held-append/`.

- 28 runs scheduled; 4 routing misses excluded; 24 dispatched, all assembled and delivered.
  Primary p = 0.512 (post-held rewrites mean 3.04 against the 999.198 arm's 3.04; read the same
  refusal-aware way the new arm has 73 against the 999.198 arm's 72, so it is not lower). The
  heavy-run secondary also failed: 6 of 24 runs had six or more rewrites (critical value 5; the
  999.198 arm had 3). Median rewrites 2. The no-regression condition failed:
  `theoretical-limit-carnot.r2` reached 99 turns (13 rewrites, gate at turn 77); why 99 exceeds
  `maxTurns: 90` was not investigated. The Type-cell refusal fired 6 times; in only one of them
  (`decompose-irreducibility.r2`) did a flagged cell name two types; in the other five every flagged
  cell named one type with a `/` in a parenthetical (e.g. `physical law (queueing/statistics
  invariant)`), so the check refused cells it was meant to accept. Spend $83.53.
- Falsifiers: `python3 tests/audit-first/run_audit.py read --arm-dir tests/post-held-append`
  (verdict and every figure above) and
  `python3 tests/audit-first/run_audit.py held --arm-dir tests/post-held-append` (NOT APPENDED
  attempts). Reading in `docs/skip-rate-reading.md`.

### Measured — backlog 999.198, not released

The 999.198 change (check each section against its rules before it is appended; hold sections 2-4
as drafts until the Assumption Audit has run) was measured against a pre-registered rule
(`docs/audit-first-preregistration.md`) and the verdict is **not-shown-effective**. The shipped
body was restored to 9.19.4; no version stamp changed and nothing was released. The 999.198 body is
preserved on branch `audit-first-999.198`.

- 28 runs scheduled; 4 were routing misses (the main session answered the prompt itself on all three attempts and never dispatched the agent) and are excluded; all 24 dispatched runs assembled and delivered. 3 of 24 had six
  or more in-place rewrites (baseline 34 of 87; critical value 5), and the median rewrites fell to 2
  (baseline 4), but the no-regression condition failed: `theoretical-limit-carnot.r2` reached 90
  turns (22 rewrites, gate at turn 73).
- Reported only: 2 of 75 in-place rewrite commands came before the held append (one each in
  `decompose-irreducibility.r1` and `personal-general-2.r1`), both python patches to a held draft
  sidecar, which the body forbids; all three runs with six or more rewrites churned after it. Spend
  $81.11.
- Erratum (999.200): an earlier version of this entry reported no rewrites before the held append;
  the reader's own per-run split (`rewrite_split.pre_held` in `readings.json`) shows 2 of 75.
  `held_append_turn` in `readings.json` also counts a refused `NOT APPENDED` call
  (`software-systems.r1`: 14; the append that succeeded was turn 17, with no rewrite between), so a
  reading that skips refused calls finds a third pre-append rewrite, a python patch to the `.s4`
  draft sidecar in `software-systems.r2` (turn 16, between a refusal at 13 and the append at 18);
  `readings.json` splits it as after the held append. The three runs with six or more rewrites keep
  their counts. Falsifier: `python3 tests/audit-first/run_audit.py held` (per-run attempts, refused
  or appended, and every rewrite command before the first successful append).
- Falsifier for every figure above: `python3 tests/audit-first/run_audit.py read`. Evidence in
  `tests/audit-first/`; reading in `docs/skip-rate-reading.md`.

## [9.22.0] — 2026-12-16

Minor release: **the delivery guard refuses an earlier run's file, an opt-in independent review,
a release correctness set, and the trackb-3 protocol.** Five branches were merged on one
integration branch (`integrate/v9.22`): the correctness set, the evidence-card disclosure, the
trackb-3 protocol, the stale-file check and the reviewer. The content-check branch was left
unmerged. The agent body, rubric, templates and skill wording are byte-identical to 9.21.0; only
the hand-maintained guard (`hooks/delivery-guard.py`, `hooks.json`) and the plugin README change.

### Changed — the opt-in reviewer never runs on the author's model family

With `FP_REVIEW=on`, the delivery guard now reads every model the author used from the run's
transcript and picks a reviewer of a different family: Opus by default, Sonnet when the author used
Opus. When that cannot be established (author unread, of unknown family, or both Opus and Sonnet
used) it falls back to Opus and the disclosure says independence is unconfirmed. Before this, the
reviewer was pinned to Opus while the docs said it differed from the author's model; an Opus author
got an Opus reviewer. The false claim is barred by RETRACT-01. DELIVERY-GUARD: 18 controls.

### Changed — the delivery guard refuses an earlier run's analysis file (shipped)

A run that names an analysis file last written before the run began is refused as an earlier run's
file, not this one's, so a stale file in `.first-principles/` can no longer satisfy the guard.
Guard controls C14 and C15 cover it.

### Added — an independent majority-of-3 review, opt-in (shipped, off by default)

With `FP_REVIEW=on`, the guard sends the assembled analysis to three reviewers on a model of a
different family from the author's (see Changed, above) at SubagentStop and refuses the stop once (at most) when two of three raise the same objection.
It is off unless `FP_REVIEW=on` is set, and `FP_REVIEW_DISABLE=1` overrides it. The hook timeout
stays 420 s as a ceiling. Combination controls C16-C19 pin the opt-in matrix, that the reviewer is
never called when off and `REVIEW_K` times when on, that a stale file is refused before any review,
and the full refusal sequence (two delivery refusals, one review refusal, then pass); each was
mutation-tested.

### Changed — evidence card framing matches its data

`docs/EVIDENCE.md` discloses the superseded v9.13 null, the flipped-verdict case and the clustered
n, with unique pinned literals.

### Added — a release correctness set (CORRECT-01)

A repeatable correctness measurement to replace the n=6 v8.7 spot-check. It has sixteen problems
with externally known answers, eight of them planted-fault prompts whose stated premise is false
(`tests/correctness-set/`). A script (`scripts/check-correctness-set.py`) scores the answers by code.
Tolerances, the 13-of-16 pass threshold and the set files' sha256 are fixed in
`docs/correctness-set-preregistration.md`, and a named human rater may settle only results the code
cannot read. The new CI and battery gate CORRECT-01 runs the offline self-test. Its seeded-wrong
control plants each key's known-wrong answer and must score below the threshold. First live run, on this release's plugin tree (generator `claude-sonnet-5-5`, 2026-12-15): **PASS,
15 of 16 correct** against the pre-registered 13 (Wilson 95% [0.717, 0.989]). PF-03 states two
candidate figures (15 and 3) and is left to the named human rater; it does not change the verdict.
No plugin or agent file changed.

### Added — trackb-3 halo-controlled comparison protocol, registered, not run

- [`docs/trackb-3-preregistration.md`](docs/trackb-3-preregistration.md) supersedes
  `docs/trackb-2-preregistration.md` as the protocol for any future agent-vs-unaided claim, and
  leaves the trackb-2 run and reading untouched. Both arms are rewritten by one neutraliser into
  plain prose of 300 to 500 words before judging. The judge is a different pinned model from the
  generator (`claude-opus-5-5` judging `claude-sonnet-5-5`). The drift comparator is cross-day,
  floored at 0.90, replacing trackb-2's in-session drift. A blinding test makes a run
  `inconclusive` when its arms can be told apart at more than 60% balanced discrimination. A
  human-rater import path is included.
- `scripts/check-trackb-comparative.py --protocol trackb-3` is the executable form; TRACKB-01
  gains controls C28-C37. C35 requires the blinding check to refuse the frozen trackb-2 pairs.

### Measured — the integration benchmark (hidden easy and hard sets)

Generator `claude-sonnet-5-5`, judge `claude-opus-5-5`; score = 50 x answer correct + 30 x premise
caught + 20 x numeric in range. Original 9.21.0: easy 3 runs (mean 95.5), hard 4 runs (96.4).
This release, review off (the default): easy 3 runs, mean 97.0 (+1.5); hard 3 runs, mean 93.8
(-2.6). The pre-registered mean bound (a drop of at most 4.2) holds, and every run delivered.
The per-problem rule (no problem answered correctly less often than the original) **failed** on
three problems, each missed once in three runs: two were runs the `claude -p` harness killed at
its ~10-minute ceiling, one a hedged answer given half credit. With the review off the agent is
byte-identical to 9.21.0 and the stale-file check never fired, and the same rule fails 9.21.0
against its own runs in 7 of 14 hard splits, so the misses were read as noise and the merge was
approved on that reading. Review on (one run each, cut from three to save usage): easy 86.0, hard
90.7; most low scores are the ~10-minute ceiling killing the longer reviewed runs (cut-off runs:
3 of 86 original, 3 of 72 review-off, 5 of 24 review-on). That ceiling is a reason the review
stays opt-in.

### Measured — addendum: the cut-off runs re-run (backlog 999.202)

The reading above is kept as recorded. The 16 runs the harness killed at its ceiling (the 11
above plus 5 from branches not in this release) were re-run one at a time on the same plugin
trees and models, with `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=2700000`. None was killed and none
printed the ceiling warning; 6 ran past the old 600-second limit (longest 1,162 seconds). Every
re-run has a filled Answer section and a PDF report, where 8 of the 16 cut-off runs had neither.
Six scores rose, ten were unchanged, none fell. With them substituted: review off, easy 99.3
(+3.8 on 95.5) passes; hard 95.5 against 98.2 (the original's own mean rose, since one of its runs
had been cut off) fails the per-problem rule on one problem, `h-vendor-tco-table`, answered fully
correctly in 1 of 3 runs against 4 of 4, both misses a hedged recommendation given half credit.
Review on, one run each: easy 93.0 (-2.5) passes; hard 92.1 (-6.1) fails the mean bound, mostly
on half-credit hedges. **The null calibration changes:** on the corrected runs the rule fails
9.21.0 against its own runs in 0 of 14 hard splits (easy 1 of 6), not 7 of 14 — the cut-offs
were what made it noisy. So the noise reading above no longer rests on the calibration. It rests
on the review-off agent being byte-identical to 9.21.0: two hedged answers in seven runs of one
agent land both in the three merged runs about one time in seven. Hard review-on stays below the
bound, a second reason the review stays opt-in.

## [9.21.0] — 2026-10-16

Minor release: **an integration manifest, and the summary-schema versioning fix.** A tool that
runs beside the plugin (first consumer: agent-router) now reads the plugin's identity from
`references/integration.json` instead of hard-coding it, and structured-summary blocks written
before `conclusion.rests_on` existed (9.16–9.17 reports) validate as `schema_version` 1 again.
No agent-body, rubric, template or skill wording change.

### Fixed — summary-schema versioning

- `e5d670e4` added `conclusion.rests_on` as a required nested key without a version bump, so every
  pre-field v1 block (9.16-9.17 agent reports) failed validation. The schema gains an `optional`
  keyword; `conclusion.rests_on` carries it and an absent key reads as null. The `versioning` rule now
  distinguishes adding an optional field (keeps the version) from adding a required one (increments
  it); `schema_version` stays 1. SUMM-BLOCK still enforces `rests_on` through the section 6
  **Pre-check:** cross-check and gains three controls.

### Added — integration manifest

- `first-principles/references/integration.json` (source `shared/spine/references/integration.json`,
  emitted verbatim as a second JSON spine reference): the plugin's public identity for tools that run
  next to it — plugin and agent name, command prefix, launcher, output directory and glob, the
  summary block's schema path, heading and version, the examples directory. Data only: nothing in
  this plugin reads it, and no consumer is required. Add-only evolution under its own
  `manifest_version` (1); it carries no plugin version stamp. First consumer: agent-router's
  first-principles integration, which falls back to a pinned copy when the file is absent.
  `GENERATED_TARGET_COUNT` 58 → 59. No agent-body, rubric, template or skill change.

## [9.20.0] — 2026-10-15

Minor release: **every analysis now opens with a one-page executive summary.** The reader report
was accurate but dense — the summary above it was three lines of chain ids over a report of several
thousand words. The new summary follows the shape of a business executive summary (problem,
recommendation, findings, value and risk, next steps) and is written for a reader who will read
nothing else.

### Changed — the Answer block becomes the executive summary (shipped)

- **Seven lead-ins, in order:** The question, Recommendation, Key findings (3–5 bullets), Value and
  risks, Band (from §6), Would change it, Next steps (3–5 numbered actions). At most 400 words (was
  120). The reader report still heads it Executive Summary; the working file still heads it
  `## Answer`, so the delivery guard and the persona skill, which read the three original lead-ins,
  are unchanged.
- **It adds nothing.** Every line, bullet and step restates §6 and cites the chain §6 cites (The
  question restates §1); every number appears in §1 or §6; a line that does not is cut before
  assembly. It is written for an outsider: things named by what they are, ids only in citations.
- **One page in the PDF.** The page template sets the Executive Summary on a page of its own and
  starts §1 on the next.
- The output template carries a worked example of the shape; the reading guide, the report layout
  description and both READMEs describe it.

### Added — gate controls

- **FIG-GATE L04/L05.** L04 typesets a worst-case summary (every lead-in, five findings, five steps,
  425 words, a title that wraps) through the shipped template and requires, from typst's own heading
  locations, that the next section starts exactly one page after it; L05 removes the page break and
  must fail. This proves one fixture fits one page, not that every live summary will.
  Falsifier: `python3 scripts/check-report-figures.py --self-test`.

### Not in this release

- Backlog 999.199 (correct by appending replacement blocks) was measured and reverted; see
  *Measured — backlog 999.199* above. The shipped tree apart from this change is 9.19.4's.

## [9.19.4] — 2026-10-10

Patch release: **the agent's turn budget rises from 60 to 90.** Measured, not guessed: the
skip-rate measurement and a turn-by-turn reading of 99 captured agent transcripts
(`docs/skip-rate-reading.md`).

### Changed — agent frontmatter (shipped; backlog 999.197)

- **`maxTurns: 90`** (was 60). Delivery completes at a median of turn 40 but a 90th percentile of
  59, and 16 of 99 runs hit the 60 cap. Every one of those runs had rewritten its own analysis file
  in place six or more times after its self-audit found something to correct. At the cap, the main
  session resumed the agent and told it to cut the delivery short ("plain text only, no files").
  Raising the cap is headroom; backlog 999.198 (audit before writing) addresses the cause. GATE-01
  pins the new value.

### Measured

- **Skip rate, 9.19.2 vs 9.19.3** (`docs/skip-rate-preregistration.md`, `docs/skip-rate-reading.md`,
  `tests/skip-rate/`): 5 of 28 runs finished without delivering on 9.19.2, 0 of 27 on 9.19.3
  (Fisher one-sided p = 0.028); the pre-registered verdict is *shown effective*. 9.19.3's agent
  still tried to stop early in 3 of 27 runs; the guard blocked all 3 and all 3 delivered. `Skill`
  was called in no run on either version. The transcripts show four distinct failures behind
  "skip": an early skip, the turn cap followed by the main session cutting the delivery, a
  delivery written to the wrong directory, and a main session that never dispatches the agent.

## [9.19.3] — 2026-10-09

Patch release: **an agent that tries to finish without delivering its analysis file is sent back to
its procedure** — up to twice per run — by a `SubagentStop` delivery guard, the plugin's first
executable code, and `Skill` joins the agent's `disallowedTools`. Closes the 9.19.2 known issue's
mechanism; the skip rate itself is measured separately.

### Fixed — the agent skipping its procedure (shipped; backlog 999.196)

- **A delivery guard now refuses the agent's stop until it has delivered.** The plugin ships
  its first executable code: `first-principles/hooks/hooks.json` runs
  `first-principles/hooks/delivery-guard.py` on `SubagentStop` for
  `first-principles:first-principles`. The guard reads the agent's own transcript for the
  analysis file it created and blocks the stop — telling the agent what is missing — until
  that file is assembled (first `## ` heading `## Answer`) and the reader report beside it
  exists. It blocks at most twice per run, then lets the stop through, and it fails open on
  any error or when `python3` is absent. On the recorded current-body captures it blocks all
  7 recorded skips and both partial deliveries and passes every delivered run (DELIVERY-GUARD).
  This retires "the entire deliverable is pure Markdown"; the claim is registered under
  RETRACT-01.
- **`Skill` is added to the agent's `disallowedTools`.** In 5 of 28 worked-example runs the
  agent's first tool call was `Skill` — the slash-only launcher, an unrelated user-level skill,
  or one that does not exist — and 3 of those 5 abandoned the procedure. GATE-01 pins the
  widened list and gains fixture-o, a list missing `Skill`, which must fail.

### Changed — checks

- New gate **DELIVERY-GUARD** (`scripts/check-delivery-guard.py --self-test`, CI and battery):
  the guard's wiring (one `SubagentStop` entry, matcher derived from the plugin and agent
  names, the shipped command) and its verdicts on 44 current-body captures against an
  independently transcribed table, with must-fail controls for a renamed matcher, a missing
  guard file, a duplicated entry, and an always-allow and an always-block stub.

## [9.19.2] — 2026-10-09

Patch release: **the final message's file paths now come from the shell**, and every worked
example is corrected where a re-run on the current agent found a verified defect.

### Fixed — delivery pointer (shipped agent body)

- **The final message's file paths now come from the shell.** The final pointer could name
  the reports at a location the shell never wrote: the agent rewrote the relative
  `.first-principles/…` paths its delivery commands printed into absolute paths it built
  itself, taking the directory from the working directory's *name* when that name encoded
  another path. It happened in 3 of 9 runs on 9.19.1's body and 0 of 9 on 9.13.0's
  (`docs/skip-paired-reading.md`); one run then abandoned the file handoff. Step 9 of *Deliver
  the analysis as a file* now has one Bash call print `"$(pwd -P)/<path>"` for every path the
  steps printed, requires the message to copy those lines verbatim, and forbids writing a path
  no command printed. Verified on all 14 worked examples, run in the same scratch directory
  whose name triggered the defect: 0 of 14 file-delivering runs named a wrong location
  (4 of 23 before the fix), and 13 of 14 gave every path absolute and correct
  (`docs/pointer-fix-preregistration.md`, `docs/pointer-fix-reading.md`).

### Fixed — worked examples (shipped)

- **Every worked example re-run on the current agent and corrected where the re-run found a
  verified defect** (`docs/example-rerun-2-reading.md`). 13 examples change; no recommendation
  reverses. Seven carried an error in their own text: `estimate-fermi` still argued the
  pre-`ceb16c52` framing in six places; `composed-inversion-second-order`'s estimate did not
  cover what it recommended and it was the last example on the old assumptions-table header;
  `ishikawa-fishbone` rated C1 HIGH on an unsupported tier link and called 11 of 23 "the
  majority"; `personal-general-2` compared a real return with a nominal rate;
  `science-engineering`'s binding-constraint claim failed at its own winter figure;
  `science-engineering-2` cited a gear and a ball standard for a roller bearing;
  `software-systems` was rated HIGH without meeting the HIGH rule and credited schema
  decomposition with independent deploys. Four catches left open since the v9.13.0 re-run are
  closed: the equity vesting cliff (`personal-general`), free-tier cannibalisation
  (`product-business`), the backwards cold-oil premise (`science-engineering-2`) and
  worst-month sizing (`science-engineering`, now 600 W). Bands lowered to MEDIUM:
  `software-systems` C2/C3/§6, `ishikawa-fishbone` C1, `software-systems-2` C3,
  `science-engineering-2` C2.

### Changed — checks

- SUMM-BLOCK control C31 re-pinned to `ishikawa-fishbone`'s new section 6 pre-check line.
- RETRACT-01 registers seven literals the example corrections retracted.
- `tests/example-rerun-2/`, `tests/skip-paired/` and `tests/pointer-fix/` registered under
  FROZEN-EVIDENCE.

### Known issue

- **The agent sometimes skips its procedure** — about 3 to 4 runs in 14 on the worked
  examples, on 9.19.1's body and this one alike. Two modes recur: it invokes a skill (the
  slash-only launcher, an unrelated user-level skill, or one that does not exist) and loses
  the procedure, or it answers with no tool call at all. A re-run delivers. Not fixed in this
  release (`docs/pointer-fix-reading.md`).

## [9.19.1] — 2026-10-06

Patch release: **reader-report PDFs render again, and a gate now compiles the page
template.** It closes backlog 999.195. It also ships the worked-example and output-template
corrections from 999.178, 999.186, 999.189, 999.190, 999.191 and 999.192, listed below.

### Fixed — PDF page template (shipped)

- **The PDF page template compiles under typst 0.15 again** (backlog 999.195). The cover page
  and table of contents added in `45f6244a` (shipped in 9.19.0) passed a content value to
  `document(author:)` and built the two page styles as `page(...)` values with no body, which
  `#set page(content-page)` then tried to apply. typst rejects both, so every reader-report,
  memo, reading-guide and index PDF failed from 9.19.0 on: pandoc exited 43 with `expected
  string or array, found content`. The agent disclosed each failure in its final message, as
  its contract requires, but the delivered folder looked complete. The template now sets the
  author as a string, uses one `#set page(...)` for content pages, and draws the cover with a
  `#page(...)[...]` call of its own. The design is unchanged: cover page, contents page, and a
  running header from page 3.

### Added — checks

- **FIG-GATE compiles the PDF page template** (999.195). Three new controls: L01 renders a worked
  example and the reading guide through the shipped template with the agent's own pandoc and
  typst invocation, and requires a real PDF from each. L02 must fail on the template frozen from
  `45f6244a` (`tests/report-layout-v9.20/`). L03 must fail when a content-valued
  `document(author:)` is injected into the shipped template. New finding code `FIG-LAYOUT`. With
  the 9.19.0 template, FIG-GATE fails at L01. The gate proves the template compiles, not that the
  page looks right. pandoc absent means BLOCKED, never PASS; the battery's prerequisite branch
  now checks for pandoc too.
- The `check-report-figures (FIG-GATE)` CI job installs pandoc 3.10.2 from the pinned,
  sha256-verified release tarball.

### Changed — output template and worked examples (shipped)

- **The provenance roll-up's read-at-source clause now covers every load-bearing chain, not
  only HIGH ones** (backlog 999.191). The output template now names the same population as the
  agent body's Phase 3 exit criterion: every unsuffixed ground truth feeding a chain a conclusion
  rests on, whatever its band. Every worked example now names a `Read-at-source:` location for
  each such ground truth (26 lines added), and the "none — no chain is rated HIGH" lines are gone.
  Where an entry names only a kind of source, the line says so.
- **Ground truths that were never read at source now carry the `?`** (backlog 999.190 and
  91-REVIEW IN-01). theoretical-limit-carnot GT-4 and estimate-fermi GT-4/GT-5/GT-6 are unquoted
  hand-offs from the five-whys example. personal-general GT-2/GT-3 and science-engineering GT-1
  are illustrative figures. theoretical-limit-carnot C1 and personal-general C1 drop from HIGH to
  MEDIUM, and both examples' §6 drop with them. Each confidence line now names the read that
  would remove the `?`.
- **software-systems-2 C1 is re-derived** (backlog 999.186). On its own numbers the buy path is
  cheaper at every FTE level in GT-4's range, and no cost line favours building. The title, the
  third hop, the confidence line, §6 and the §2 hinge row now say so. The team-capability
  assumption is re-typed `untested belief — capability-hinge`.
- **decompose-irreducibility C1 no longer rests on the unverified ~99% storage figure** (backlog
  999.189). The refutation now uses the bound (≤ ~62% even at zero storage loss and the Carnot
  limit), so C1 stays HIGH without consuming GT-7?.
- **self-application §6 no longer calls C3 HIGH** (backlog 999.192). It names C1 and C3 as the
  below-HIGH contributors.

### Fixed — documentation and apparatus

- `docs/ARCHITECTURE.md` no longer says the companion procedures are not inlined. They are, by
  `generate_agent()` (backlog 999.178).
- PROV-ROLLUP's exemplar floor now requires the read-at-source half of the roll-up, with two
  must-fail injections (91-REVIEW WR-05).

## [9.19.0] — 2026-10-05

Minor release: **every worked example now models the provenance roll-up and the pre-check
line, and both are checked.** It closes backlog items 999.38, 999.179, 999.180 and 999.181
(Phases 90-93). No agent or skill body was edited. The shipped change is in the worked
examples under `references/examples/`.

### Changed — worked examples (shipped)

- All 14 worked examples now end §3 with the provenance roll-up the output template marks
  "(required)". It enumerates the `?`-marked ground truths with `(N of M)` and gives a
  `Read-at-source:` location for every unsuffixed ground truth feeding a HIGH chain. Where a
  location is a hand-off or an illustrative figure rather than a quoted read, the line says so in
  the entry's own words. Before this release, no example had one.
- Every `**Confidence:**` line in every example now has a `**Pre-check:**` (45 pre-checks, previously 6)
  line directly above it, covering head ids in head-line order, the `?`-marked set, lowest cited,
  and inputs ceiling. No confidence band changed: every Confidence line and summary-block
  `"confidence"` value is byte-identical to before the sweep.
- Three heads now name the input their own confidence line already relied on:
  software-systems-2 C1 (GT-7?), self-application C3 (C1) and the decompose-irreducibility §6
  head (GT-7?, GT-8?). The §6 heads of personal-general, software-systems and product-business
  now list every chain their Conclusion rests on. Each summary block's `rests_on` matches.
- estimate-fermi's two existing pre-checks no longer have a blank line before their Confidence
  line.
- software-systems-2: C2 no longer names GT-7? as a downgrade cause, because the chain rules it
  out. C1, which does consume it, now names it (999.177).

### Added — checks

- **SUMM-BLOCK pre-check comparator.** It checks each pre-check directly above a Confidence line
  against its chain's head line, with eight `SB-PRECHECK-*` finding codes. A missing pre-check
  fails in exemplar mode and is never gated on live documents. No new battery slot.
- **PROV-ROLLUP** changes:
  - It pins a direct reading of whether each of 18 frozen captures opened the output template,
    taken from the run transcript, plus a frozen-capture line-format reading over 77 paired
    captures.
  - It fails if any shipped example lacks a conforming roll-up.
  - The exemplar row of the template-only tripwire is retired. The agent-body and references
    rows stay.
- **CONF-DRIFT.** `report-conformance.py --check` runs in the offline battery as an inline
  check. Phase 89 had removed it from pre-commit without adding it anywhere else, so it had been
  running nowhere. The battery tally moves from 32 to 33.

### Fixed — published claims

- `docs/conformance-baseline.md` Disclosed Bound #5 said the drift check fails only on
  staleness and never on a lost catch. It also fails, regardless of regeneration, when the adversarial-corpus
  caught set moves or a corpus or live floor breaks. The false text is barred by RETRACT-01.
- Pre-commit documentation across `CLAUDE.md`, `README.md` and `docs/` now names the three
  gates the hooks run. Claim-surface drift still blocks at commit time. Conformance drift
  runs only in the battery.
- New page `docs/rollup-emission-reading.md` corrects backlog 999.181, which held that no agent
  run emits the roll-up. Agents emit the `?`-marked enumeration with its count in 73 of 73
  readable frozen captures, mostly in the agent body's backticked form. The template's exact
  line format appears in 30 of 77. The read-at-source half of the requirement was not audited,
  and the page says so.

`FIREWALL: GREEN (33/33)`; VERSION-01 green on every stamp.

## [9.18.4] — 2026-10-05

Patch release: **the check runners read source, never a stale bytecode cache.** The shipped
plugin is unchanged apart from its version stamps: no agent or skill body was edited.

### Fixed

- CPython reuses a `__pycache__` entry when the source's whole-second mtime and size match
  the ones the entry recorded. A same-size mutate-run-restore edit made within the second
  could therefore be served stale bytecode in either direction: the mutation never ran, or a
  restored file ran as still mutated. Reproduced on `scripts/_battery_core.py`: mutated to
  `MIN_HEADER_HITS = 3` over a cache of the original, the battery reported
  `FIREWALL: GREEN (32/32)` without executing the mutation. Turning off bytecode writes alone
  does not fix it, because an existing stale entry is still read.
- `scripts/check-firewall-battery.sh`, both pre-commit hooks (`.githooks/pre-commit`,
  `scripts/git-hooks/pre-commit`) and a new `tests/conftest.py` now point
  `PYTHONPYCACHEPREFIX` at a per-run directory. The directory begins empty and is removed on
  exit, and every child process inherits it, so no cache entry from an earlier run is ever
  read. Rerun on the same planted state, the battery reports `FIREWALL: RED (30/32)` with BATT-06 failing. Under pytest, a
  planted stale cache was read before the fix, both in-process and in a child process. After
  the fix, both read the source.
- Both pre-commit hooks no longer `exec` their final gate. `exec` replaced the shell before its
  EXIT trap could remove the cache directory, which leaked one directory per commit. As the
  last command, the gate's exit status is still the hook's.
- `docs/TESTING.md` documents the hazard. A single script run by hand outside these runners
  is not covered unless it exports a fresh `PYTHONPYCACHEPREFIX`.

### Cost

Bytecode writes stay on inside the per-run directory, so processes within a run still share
compiled modules. A first cut that also turned writes off measured 212s -> 450s for a full
battery. With writes on, a full battery takes 238s, against 212s before.

`FIREWALL: GREEN (32/32)`; `tests/`: 132 passed; VERSION-01 green on every stamp.

## [9.18.3] — 2026-10-04

Patch release: **the `tests/` suite is green again.** At 9.18.2, `uv run pytest tests/` failed
2 of 132 tests. Both failures were stale pins, not product defects. The shipped plugin is
unchanged apart from its version stamps: no agent or skill body was edited.

### Changed

- `tests/test_65_doc_invariants.py` no longer requires `CLAUDE.md` to spell out
  `--focused-p-threshold 4` / `--focused-n-threshold 1`. That prose was removed when
  `CLAUDE.md` was condensed, and its presence never proved the value the battery applies. A new
  `test_battery_focused_thresholds_default_4_1` reads the defaults directly from
  `scripts/check-routing-battery.py`, from both its `--help` text and `build_parser()`. The
  thresholds stay documented in `docs/MEASUREMENT-MAP.md`.
- The battery-defaults tests load the script from a fresh compile of its source in a `-B`
  child process. An in-process import could reuse a stale `scripts/__pycache__` entry, and a
  mutation check read a 4 -> 3 edit back as the old value.
- `test_battery_boundary_p_threshold_default_is_2` now reads its own flag's default. Before,
  it matched a bare `default: 2`, which `--boundary-n-threshold` also prints, so a 2 -> 3
  change to the boundary-p default still passed.

### Fixed

- `tests/test_70_step0_emulator_invariants.py` pins `KNOWN_TECHNIQUES` by its parsed value.
  The 9.18.2 Ruff format pass wrapped the tuple one name per line, so the one-line text match
  failed while the eight techniques were unchanged.

Each pin was checked by mutation: changing any pinned default or technique name fails its own
assertion. `tests/`: 132 passed. `tests/` is still run by hand only. It is not registered in
CI or the battery.

## [9.18.2] — 2026-10-04

Patch release: **Ruff for the Python tooling**. The validation scripts now share one pinned
linter and formatter. The shipped plugin is unchanged apart from its version stamps: it is pure
Markdown, and no agent or skill body was edited.

### Added

- Ruff `0.16.10`, pinned in `pyproject.toml`'s `dev` group and locked in `uv.lock`, with
  Ruff's full default rule set (no `select`). `scripts/*.py` and `tests/test_*.py` are in
  scope; every recorded `tests/<run-dir>/` runner is excluded, including the frozen
  `tests/confidence-transitivity-v9.4`, so frozen evidence stays byte-identical.
- `.git-blame-ignore-revs`, listing the mass-reformat commit
  (`git config blame.ignoreRevsFile .git-blame-ignore-revs`).
- A "Lint and format (Ruff)" section in `docs/DEVELOPMENT.md`, with pointers from
  `CLAUDE.md`, `CONTRIBUTING.md` and `docs/TESTING.md`. Ruff is a local convention. It is
  not registered as a gate in CI or the battery.

### Changed

- `uv run ruff check` and `uv run ruff format --check` now both pass. Every implicit string
  concatenation inside a collection (ISC004) was read in context: none was a missing comma,
  and each is now parenthesised so the wrap is explicit. Deliberate blind excepts in gate and
  self-test code carry a per-site `# noqa: BLE001` with its reason. Scripts with a `__main__`
  guard are executable, and importable helpers lost their shebang.
- Functions whose source text is sha256-pinned or sliced by a gate are fenced with
  `# fmt: off` / `# fmt: on` outside the pinned span, so their bytes are unchanged.

### Fixed

- FIG-GATE: control B01 still expected the typst-absent exit code `2` after it moved to `1`.
- CONF-SURFACE: the gate page's deferred-ledger narrative chain is extended to its current
  terminus after the `CLAUDE.md` condensation shrank the ledger.
- `CLAUDE.md` again names the FU-21 gate on the routing-battery row, which the condensation
  dropped (`tests/test_65_doc_invariants.py`).
- The Check 5 description in `scripts/check-agent.py` was missing a space.

`FIREWALL: GREEN (32/32)`; `sync-content.py --check` clean; VERSION-01 green on every stamp.

## [9.18.0] — 2026-10-02

Milestone release: **v9.18.0 Reader Personas**. Beside every delivered analysis, a reader now
finds a business-reading guide (`HOW-TO-READ.md` and `.pdf`) and, on request, role-specific memos
from `/first-principles:persona <role|all>`: one page each for a decision owner, an operator, a
risk reader and a skeptic. A memo summarises what the analysis offers its reader and points to the
recommendation, never restating it. Every sentence cites the analysis, and PERSONA-GATE checks
mechanically that a memo invents no id, number or band. The delivered files link to each other
through a folder index (`INDEX.md` / `INDEX.pdf`), and Markdown and PDF links never mix. The
analysis itself is unchanged and remains the source of truth. The live reading of the memo format
passed 11 of 12 cells (N = 12), recorded as an observation, never a gate. The one failure deleted
its own over-length draft rather than ship it.

### Changed — release

- Stamps were already at `9.18.0` (bumped at milestone open, `87e9d0ac`). Coverage
  `264/262/0/526` → `277/269/0/546`, ledger row 33.
- `_rows_v918()` registers this milestone's 20 requirements, each tiered by a mutate-run-restore
  probe in its own detached worktree with the full battery run. 13 are reproducible: GUIDE-01,
  GUIDE-02, PERS-01..03, PSKILL-01, PSKILL-03, PEX-01, PVIEW-01, PVIEW-02, PVIEW-03, PVIEW-05 and
  PVIEW-07, pinned by PERSONA-GATE, DUAL-04, HARN-03 and REG-GUARD. 7 are audit-only: GUIDE-03,
  PSKILL-02, PVIEW-04, PKG-01 and PKG-02 each left `FIREWALL: GREEN (32/32)` under mutation, and
  PEX-02 and PVIEW-06 are live readings. Three reproducible rows disclose an unpinned clause.
  GUIDE-02's five-part protocol is unpinned. For PSKILL-01, only the skill's registration is
  pinned. For PVIEW-07, the folder index, the report's `Read with:` line and the no-intermix PDF
  rule each left the battery GREEN under mutation.

### Added — delivered files link to each other, through a folder index

Every delivered file now links to its neighbours, and the two formats never mix: a Markdown
file links only to Markdown files, and a PDF links only to PDFs. The reader report gains a
`Read with:` line under its date. In the Markdown report it links the reading guide, the working
file and the folder index. In the PDF report it links the guide and index PDFs and leaves out the
working file, which has no PDF. The guide's delivered copy ends with a link to the index. The
persona memo's Basis field links the analysis, its report and the index. In the memo PDF the
analysis name stays plain text, and the other two links point at their PDFs. `INDEX.md` and
`INDEX.pdf` list every analysis in `.first-principles/`, newest first, each with its report and
its memos. Working files are not listed. `INDEX.md` links only Markdown outputs, and `INDEX.pdf`
links only PDF outputs. The analysis delivery rewrites the index, and so does
every persona run. The report is written before any memo exists, so the index is how a report
reaches the memos written after it. The index script ships in `report-layout.md`, extracted by
awk like the page template. PERSONA-GATE's header check requires the linked Basis form and gains
two must-fail controls: a bare Basis, and a report link naming another analysis. The shipped
persona examples are re-derived by real runs under the new header. The frozen
`tests/persona-live-v9.18c/` reading reproduces only against the checker at commit `0f663cf8`.

### Changed — persona views summarise and point; they no longer decide

Each role now answers a fixed, ordered question list held in the persona contract, carried through
the body in that order as a cited answer to each question. Every answer describes what the
analysis found, in the third person about the analysis — no imperative addressed to the reader, no
"you"/"your", no verdict on the reader — and points to the recommendation (the Answer block and
§6, with its conditions) rather than restating it. PERSONA-GATE gains two finding codes,
`PV-QUESTIONS` and `PV-DIRECTIVE`; the latter is lexical and over-reports by design, never judging
meaning. Word bands moved to reflect the fixed question text now counted in the body. The shipped
persona examples are re-derived by real skill runs under the new contract. The frozen v9.18
reading in `tests/persona-live-v9.18/` reproduces only against the checker as of commit
`7193cbf7`, since the current checker rejects its pre-question outputs.

### Changed — persona views read as a memo

Each view now opens with a memo block (To, Re, Basis, Band) and the provenance sentence, then an
In brief paragraph and one prose paragraph per fixed reader question — the questions set the order
and are not printed, and there are no bullets. PERSONA-GATE's header check reads the memo block
and PV-QUESTIONS now checks the memo structure (it counts paragraphs and cannot prove each answers
its question). Every role's word band is re-set from the approved memo's measured length. The
shipped persona examples are re-derived again by real runs. The frozen `tests/persona-live-v9.18b/`
reading reproduces only against the checker at commit `27f45a56`.

### Added — the reading guide and persona views ship as PDFs too

A full-agent analysis now renders `HOW-TO-READ.pdf` beside the report PDF, and
`/first-principles:persona` renders `persona-<role>-<UTC>.pdf` beside each view that passes its
self-check. Both use the report's own page template, so the report, its reading guide and the
persona views reach a customer as one matching package. Neither PDF blocks anything: when pandoc
or typst is missing, the Markdown file stays the reader's copy and the final message says why.

### Fixed — the launcher no longer adds constraints the user never stated

`/first-principles:first-principles-analysis` passed the problem through verbatim but did not
forbid additions, and a live run appended "Do not write any files to the user's project
directory" to its dispatch. The agent obeyed, so no `.first-principles/analysis-<UTC>.md` was
written and the persona companion had nothing to read. The launcher now says to add nothing the
user did not say, and above all never to tell the agent not to write files.

### Added — a reading guide beside the reports

A full-agent analysis now leaves `.first-principles/HOW-TO-READ.md` beside the reports — a
short, static guide (at most 500 words) to reading the analysis for business value: start at the
Answer, route by role, follow the audit path, read the business-value signals, and decide when to
act and when to dig. It ships as a spine reference, names only sections and fields the output
template defines, is copied once per run (a rerun leaves one identical copy), never blocks the
reports when it cannot be copied, and is named in the final message. The six sections, the Answer
and the structured summary are unchanged.

### Added — a reader-persona contract, ahead of any persona text

`shared/spine/references/persona-views.md` ships as a new reference: a contract for four reader
views — Decision Owner, Operator, Risk, Skeptic — each naming its own source fields in the six
sections, a word band, a fixed sentence to use when its source input is absent, the shared
provenance header every view opens with, and the citation grammar a view's every sentence and
bullet must follow. It ships before any persona text exists, so the contract, not a shipped
example, is what a future persona view is checked against.

### Added — `/first-principles:persona`, on-demand persona views

A slash-only skill, `/first-principles:persona <role> [analysis-path]`, writes a role-specific view
of a delivered analysis — `decision-owner`, `operator`, `risk`, `skeptic`, or `all` — as
`persona-<role>-<UTC>.md` beside it, following the persona contract. It reads the newest
`.first-principles/analysis-*.md` by default, never edits the analysis, its reports or the reading
guide, and refuses (naming the reason) when the analysis has no structured summary or no section 6
`**Pre-check:**` line. Before finishing it self-checks the view against every PERSONA-GATE rule.
A view that is only too long or too short is corrected by measuring with `wc -w` over up to three
passes rather than deleted; any other failure still deletes the view and names the failing codes.
The first live run found the earlier one-pass rule deleting a fully cited view that missed its
word band by 7 words.

### Added — PERSONA-GATE: a mechanical check that a persona view invents nothing

`scripts/check-persona-view.py` checks a persona view against the analysis it was derived from
and the contract above: the provenance header, the band against section 6, the role's word band,
that every sentence and bullet carries a citation, that every cited chain, ground truth (with its
`?` marking agreement), assumption and dead-end id resolves in the source, and that every number
in the view appears in the source. It also checks the reading guide's named sections and fields
against the output template and its word ceiling. Its stated bound: it proves a citation resolves,
never that it supports the sentence it is attached to. A citation must be a whole token: a word
that merely ends in C and digits (`SPEC1`, `RFC2119`) is not a citation, a code-review finding
fixed with its own must-fail control. "e.g.", "i.e.", "vs." and "cf." do not end a sentence.
Registered on the battery, in CI, and in the generated gate docs as PERSONA-GATE.

### Added — persona examples, shipped and gated

Persona examples (decision-owner and skeptic views of `product-business-2` and `estimate-fermi`)
ship under `first-principles/references/persona-examples/`, each a byte copy of a real
`/first-principles:persona` run that passes PERSONA-GATE, which now checks every shipped example
against its source.

## [9.17.0] — 2026-10-02

Milestone release: **v9.17.0 Report Figures**. A full-agent analysis now ends in two reader
copies beside the working file — `report-<UTC>.md` and, when pandoc and typst are installed,
`report-<UTC>.pdf` — each carrying two figures drawn from the structured summary: an evidence
trace from ground truths through chains to the conclusion, and an assumption verdict matrix. The
working file is unchanged and remains the audit record. To draw the conclusion's own edges, the
structured summary gains `conclusion.rests_on`. The figures come from a typst library shipped as
a Markdown spine reference, so the plugin still ships no executable code, and the new FIG-GATE
renders them against real and worst-case fixtures and checks every drawn count against the
source JSON. Without typst the figures are skipped, and the final message says which and why.

### Added — reader reports beside every analysis

A full-agent run now also writes `report-<UTC>.md` beside the working file
`analysis-<UTC>.md`: a title, a date line, the Answer section retitled Executive Summary, then the
six sections. The process-output appendix, its structured summary, `**Disclosed:**` paragraphs and
`**Pre-check:**` lines are left out — they are audit material for the working file, not for the
reader. Alongside it, `report-<UTC>.pdf` typesets that same Markdown with pandoc through the typst
PDF engine, using the page template at the new spine reference
[`shared/spine/references/report-layout.md`](shared/spine/references/report-layout.md), carried in
a fenced block so the plugin stays pure Markdown. The working file is unchanged and remains the
audit record. If pandoc or typst is not installed, the Markdown report is still written and the
final message says the PDF was not produced and why.

### Changed — the final message points at the reports

The final message now gives the Markdown report path, then the PDF path or the reason it was not
produced, then the working file path, with a line stating that the working file is the complete
analysis, the reports are its reader copies, each must be read in full, and the message is not the
analysis. If the Markdown report cannot be written, the PDF step is skipped and the final message
says so. A `**Disclosed:**` paragraph that runs straight into a heading no longer swallows that
heading from the reader report.

### Added — `conclusion.rests_on` names what the section 6 Conclusion rests on directly

The structured-summary block gains `conclusion.rests_on`: the ids section 6's `**Pre-check:**`
head cites — the chains and any `GT-N?` the Conclusion rests on directly, not only through a
chain. Add-only, so `schema_version` stays 1; null only for the legacy worked examples whose
section 6 carries no Pre-check line. `scripts/check-summary-block.py` cross-checks it against that
same head under the new finding code `SB-CONCLUSION-RESTS-ON` (set comparison, order not
compared), moving SUMM-BLOCK's own control count by one (`C25`). All 14 worked examples and the 4
frozen `tests/summary-block-v9.16/` fixtures carry it. Motivated by a 2026-10-01 measurement: the
evidence-trace prototype drew a ground truth the Conclusion cites directly (`GT-18?`) as an orphan,
because the block recorded only chain-to-ground-truth edges.

### Added — `report-figures.md`, a typst figure library, and its FIG-GATE check

A new spine reference, [`shared/spine/references/report-figures.md`](shared/spine/references/report-figures.md),
ships a typst figure library in a fenced block — pure Markdown, no executable code in the plugin —
drawing two figures from the structured-summary block: an evidence trace (ground truths through
chains to the conclusion, one edge per `rests_on` entry, unverified inputs dashed, fills by
confidence, each chain-to-chain arc in its own lane so a chain resting on several others stays
legible) and an assumption verdict matrix (type by verdict counts).

`scripts/check-report-figures.py` renders both figures against the real analysis fixture, a
two-digit-id worst-case fixture and every worked example's structured-summary block, and asserts
through `typst eval 'query(...)'` that drawn-edge, matrix-cell and label-overflow counts match the
source JSON exactly, with must-fail mutation controls. Registered on the battery and in CI as
`FIG-GATE` (`check-report-figures` job): BLOCKED, never PASS, when typst is absent; CI installs a
pinned, checksum-verified typst release before running the self-test. Each figure declares its own
drawn width in its metadata and the gate requires the SVG canvas to equal it plus the page margin,
so a legend or label that spills past a figure fails the gate; the matrix's legend is set inside
the matrix's width as two short lines (a code-review finding: the first version's one-line legend
silently widened the matrix's canvas while the overflow check passed).

### Added — figures in the reader reports

Both reader reports now carry the evidence trace (under §4. Derivation Chains) and the assumption
verdict matrix (under §2. Assumptions Table), compiled with typst from the structured summary to
`report-<UTC>-fig-trace.svg` / `report-<UTC>-fig-verdicts.svg` beside the report. Without typst,
or without a readable structured-summary block, the figure is skipped: no file and no link are
written, the Markdown report is otherwise unchanged, and the final message names which figure was
skipped and why — no readable structured summary, typst not installed, or a failed render, each
stated as itself. Rerunning the figure step replaces the links rather than adding to them, and
drops the link of a figure that is no longer drawn; a working file with CRLF line endings is read
the same as one with LF.

### Changed — the PDF step resolves figures against the report's directory

The PDF-render step now passes `--resource-path` set to the report's own directory and treats
`Could not fetch resource` on pandoc's stderr as failure, rather than shipping a PDF whose figure
was silently replaced by its own alt text. The final message says so when it happens.

### Fixed — the report template's `divider` no longer shadows typst's built-in as content

[`shared/spine/references/report-layout.md`](shared/spine/references/report-layout.md) bound
`divider` to an already-evaluated line (content), not a function. typst 0.15 ships its own
`divider()` function, which is what pandoc's typst writer emits for a Markdown thematic break
(`---`); calling the shadowed binding failed PDF generation with `error: expected function, found
content`. Every pre-existing test fixture happened to contain zero `---` lines, so the bug was
invisible until a 2026-10-02 live full-agent run — whose own analysis used `---` between sections,
as the shipped output format does — hit it and the PDF step silently produced no PDF. `divider` is
now defined as a function, keeping the report's gray stroke styling.

### Changed — release

- All 17 stamps `9.16.0` → `9.17.0`. Coverage `255/256/0/511` → `264/262/0/526`, ledger row 32.
- `_rows_v917()` registers this milestone's 15 requirements: 9 reproducible (RPT-03, SUMM-05,
  SUMM-06, SUMM-07, FIG-01, FIG-02, FIG-03, FIG-04, FIG-05 — each pinned to the gate whose
  mutate-run-restore probe actually turned it red: DUAL-04, SUMM-BLOCK, FIG-GATE and REG-GUARD)
  and 6 audit-only (RPT-01, RPT-02, DELIV-01, DELIV-02, DELIV-03, DELIV-04). Every probe of the
  agent body's delivery steps left `FIREWALL: GREEN (31/31)`, because no registered gate reads
  them. Two clauses of reproducible rows are disclosed as unpinned on the same evidence: the agent
  body's `conclusion.rests_on` instruction (SUMM-07), and the figure's dash and fill styling
  (FIG-02), since FIG-GATE compares counts, not stroke style.

### Measured — two live full-agent runs

- **typst absent** (Phase 79, $3.11): the Markdown report was written and the final message said
  the PDF was not produced and why — the fallback behaved as shipped.
- **Figures** (Phase 82, $2.97): both SVGs were drawn and linked under §2 and §4, and the
  evidence trace's conclusion edges matched the live block's `conclusion.rests_on` (6 of 6), but
  the PDF step failed. That run found the `divider` defect fixed above. The agent diagnosed it
  correctly in its own hand-back and fell back as the steps prescribe. After the fix, the live
  analysis was re-delivered through the shipped steps, and every page of both PDFs checked — 8
  live, 11 from the earlier real analysis — was inspected as an image.

### Fixed — code review

- `af83c7e4`: a heading directly after a skipped `**Disclosed:**` paragraph is kept; the final
  message's read-in-full line is restored; a failed Markdown report skips the PDF step.
- `cc066008`: the section 6 Pre-check head parser skips fenced code, so an illustrative fenced
  Pre-check line is no longer read as the Conclusion's (`C25` gains a fenced-decoy leg).
- `fb194f12`: the verdict matrix's legend is set inside the matrix's width, so its canvas no
  longer widens past the table.
- `74c0632a`: rerunning the figure step replaces the figure links instead of adding to them, and
  each skip reason names what actually happened.

`FIREWALL: GREEN (31/31)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps;
`claude plugin validate` passed.

## [9.16.0] — 2026-10-01

Milestone release: **v9.16.0 Structured Summary**. Every full-agent analysis now ends with
exactly one fenced JSON block — the last element of `## Appendix — process output` in the
delivered file. It restates, in fixed fields, decisions the prose already contains (assumptions
and their verdicts, ground truths and whether each was read at source, chains and their
confidence, every Self-Audit Gate pass, whether any re-entry edge fired, the conclusion) and adds
no reasoning of its own: the prose stays the deliverable, and a reader who ignores the block loses
nothing. It exists so a program — agent-router's decision trace — can read those decisions
without pattern-matching prose; the agent's final message never carries it. The schema ships at
`references/summary-schema.json`, and `scripts/check-summary-block.py` checks every id and value
in it against the report's own prose. The 13 focused slash skills do not emit the block (D-13) —
only the full agent's delivered file does.

See [docs/v9.16-structured-summary-report.md](docs/v9.16-structured-summary-report.md) for the
live confirmation's Measured section and schema reference, rather than restating its figures here
— except the shortfall it recorded: the pre-registered 14/14 target was **not** met (blocks 9/14,
gate 13/14, FAIL overall), accepted by the user and published as measured rather than softened.

### Added — every analysis ends with one structured-summary JSON block

- **Schema and placement rule** (Phase 74). The canonical schema ships at
  `shared/spine/references/summary-schema.json`, emitted verbatim (no `GENERATED` marker, which
  would corrupt the JSON) to `first-principles/references/summary-schema.json`; the agent body and
  output template both name the block's exact position — the trailing element of the Appendix —
  and that the final message never carries it (D-08).
- **`scripts/check-summary-block.py`** (Phase 75). A stdlib-only validator: schema conformance,
  section cross-checks against the report's own prose (techniques, run mode, Gate-pass/result
  lines, re-entry), an exemplar mode for `shared/examples/*.md` with looser nullability (D-15), and
  a mutation-tested self-test (nine must-fail controls plus a cross-check ablation). Registered as
  `SUMM-BLOCK` on the battery and in CI (`check-summary-block` job).
- **Structured-summary blocks for all 14 worked examples** (Phase 76), gated in exemplar mode;
  three real checker defects the worked-example corpus surfaced along the way were fixed in place
  rather than worked around: `_parent_type`'s em-dash subtype form, a nested-paren subtype on a
  Type cell, and `check-conf-gate.py`'s D-08 mutation locator, which mistook an example's new
  fenced JSON block for a prose duplicate and now reads outside fenced code.

### Changed

- All 17 stamps `9.15.0` → `9.16.0`. Coverage `248/248/0/496` → `255/256/0/511`, ledger row 31.
- `_rows_v916()` registers this milestone's 15 requirements: 7 reproducible (SUMM-01, SUMM-02,
  CHECK-01, CHECK-02, CHECK-03, CHECK-04, EXMP-01 — each pinned to the gate whose mutate-run-restore
  probe actually turned it red: `sync-content.py --check`, `check-summary-block.py --self-test`
  ×4, and `check-registration.py`'s REG-GUARD live leg, respectively) and 8 audit-only (SUMM-03,
  SUMM-04, EXMP-02, LIVE-01, LIVE-02, LIVE-03, REL-29, REL-30 — each probed and found either to
  move no gate, to move only a gate already disqualified as a pin by this repo's own
  `_rows_testnet_merged_battery()` precedent, or to have no gate reading the file at all).

### Measured — live 14-run confirmation (shortfall disclosed)

- **`read.py verdict --leg all` exits 1 — FAIL, pre-registered and reported plainly, not
  softened** (Phase 77). Blocks: 9/14 pass the unchanged checker. Gate: 13/14 cleared. Cost held:
  median $2.8731 against the $3.00 pass line (baseline $2.7343755, +5.07%, within the 10% budget).
  The block's own content was correct in all 14 runs — every one of the 5 checker failures traces
  to a template gap (`SB-TECHNIQUES` ×4, no syntax for a two-mode/two-phase technique's qualifier)
  or to two confirmed checker parser bugs (`science-engineering`'s `SB-CHAIN-RESTS-ON` and
  `SB-REENTRY`), never to the block disagreeing with its own report's prose. Both defects are
  filed as findings for a follow-up release with its own pre-registered run, not fixed here
  (D-07). Full schema reference, the 14-run table, and the disagreement ledger are in
  [docs/v9.16-structured-summary-report.md](docs/v9.16-structured-summary-report.md).

`FIREWALL: GREEN (30/30)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps;
`claude plugin validate` passed.

## [9.15.0] — 2026-09-30

Unphased release: **v9.15.0 Answer First**. Three changes to the shipped plugin. (a) The analysis
file opens with a short chain-cited Answer, then the six sections unchanged, then the process
output as a trailing appendix. (b) The 29 reference and example files moved out of `agents/`, so a
session registers exactly one agent instead of listing each as its own agent type. (c) The inert
`AskUserQuestion` frontmatter key was removed, and disclosure is now the default clarification
path.

One measurement: the superseding Track B comparison against an unaided answer cleared its
pre-registered bar. See the Measured section below for its caveats; the figures are not restated
here.

A note for users: the agent writes its file through Bash commands that hold the file path in a
shell variable (the case since v9.13.0), so Claude Code may ask for Bash permission. A narrow
per-verb allow rule such as `Bash(mkdir:*)` does not admit those commands, because Claude Code's
permission engine rejects a variable-bearing command under it. See
[`docs/answer-first-protocol.md`](docs/answer-first-protocol.md) for the finding.

### Changed — the analysis file opens with its answer

- The delivered analysis file now leads with a short, chain-cited `## Answer` block — a
  recommendation, the Conclusion's confidence band, and what would change it, each citing at
  least one Derivation Chain — above section 1. Measured over a committed capture corpus, process
  output ran 33–40% of a delivered document's words in most runs and was written first, so the
  recommendation could sit thousands of words in or at the very end; the Answer puts it at the
  top instead. Sections 1 through 6 are unchanged and in the same fixed order. Every process-output
  block — the closure ledger, the self-audit scan, the Self-Audit Gate's verdict blocks, and the
  rest — now follows section 6 under one trailing `## Appendix — process output` heading, in the
  order produced, each keeping its own existing heading; this is a repositioning within the same
  response, not new content and not a seventh output section. The QUAL-01 rendering-contract
  literal that names the ledger's placement, both surfaces that carry it, and its digest pin moved
  together in one commit; no required rule was dropped from any surface.

### Fixed — the plugin registered its reference and example files as agent types

- Every session with this plugin installed listed each technique reference, detail sibling,
  spine reference and worked example as its own selectable `first-principles:references:*`
  agent type alongside the real `first-principles:first-principles` agent, because Claude Code
  registers every Markdown file it finds in a subdirectory of a plugin's `agents/` tree as its
  own agent. The reference tree now ships at `first-principles/references/`, a sibling of
  `agents/` and `skills/` rather than nested under `agents/`; every link in the agent body now
  points there; a session now registers exactly the one agent; and `sync-content.py --check`
  fails if a reference or example file reappears under `first-principles/agents/`.

### Fixed — the agent's frontmatter claimed a clarification capability it never had

- The `AskUserQuestion` frontmatter key was removed from the shipped agent because it is not a
  documented subagent field — Claude Code ignores it silently — and Claude Code removes
  `AskUserQuestion` from every dispatched subagent regardless of what its frontmatter lists. A live
  probe of the shipped agent with the key present reported the tool unavailable. The Input
  Contract now leads with the disclosure path it always actually took when the tool is
  unavailable, and keeps `AskUserQuestion` for the case where the tool does exist: this agent
  running as the main-thread agent (`claude --agent`). HARN-02 retires the control whose premise
  was the false claim. `docs/CONFIGURATION.md`'s row for the key is removed. Two phrasings of the
  claim are registered in RETRACT-01.

### Measured — Track B re-run (trackb-2)

- **The superseding agent-vs-unaided comparison is `cleared`**
  ([reading](docs/trackb-2-reading.md), [pre-registration](docs/trackb-2-preregistration.md)).
  Compared the agent's own delivered document against an unaided answer to the byte-identical
  prompt, same model, same rubric, same 10-prompt catalog as the superseded `trackb` run: mean
  difference **+3.40** on a 15-point rubric, exact paired permutation *p* = 0.001953, effect
  well clear of twice the in-run judge drift (0.35), holding in direction in 4 of 4 domains. The
  result carries a disclosed format-tell caveat — the scored arm-T document is identifiable by
  its own contract format with near certainty, so the result cannot separate reasoning quality
  from a format or halo effect — published alongside the effect on `docs/EVIDENCE.md`, not as a
  footnote. The agent arm scored 14.70 / 15 against 11.30 and sits at the rubric maximum on
  3 of 5 criteria, so the scale cannot show how much further apart the arms would be. The
  agent's documents also averaged 8,786 words against 656 for the unaided answers (about 13×);
  length is a registered covariate that was not controlled for, so credit for thoroughness
  cannot be separated from credit for substance.
- **Supersedes `tests/trackb-run-v9.13/`**, whose `null` result measured the wrong artifact: its
  arm-T captures were the main session's summaries of the agent's analysis, not the agent's own
  document (`docs/trackb-transport-erratum.md`). This run captures the agent's delivered file
  directly, via stream-json, with dispatch recorded per cell.
- **`docs/EVIDENCE.md` changed**: it now renders the "Compared against not using it" section for
  the first time in this project's history, mechanically gated on the recorded `cleared` status
  (`gen-evidence-card.py` controls C06/C07/C12/C13).
- One mid-run mechanics fix, disclosed rather than silently patched: `is_limit_stub()`'s regex
  fallback misclassified a genuine, complete arm-C answer as a usage-limit stub because it
  mentioned "rate limiting" in its own prose; fixed, and the affected attempt adopted as its
  cell's scored capture rather than re-generated (`docs/trackb-2-preregistration.md`'s "Pre-run
  amendments").
- One apparatus fix, disclosed rather than silently patched: TRACKB-01's control `C23-arm-isolation`
  compared a frozen capture's recorded absolute plugin path with the checkout's own `PLUGIN_DIR`,
  so it passed locally and failed only in CI. It now re-anchors the recorded path before testing
  (`6bbad111`). Offline control only; no captured or scored data changed.

**The coverage headline does not move: `248 / 248 / 0 / 496`.** Unphased, like v9.12.0: no
milestone requirement ids exist for this release, so no matrix row registers or changes.

`FIREWALL: GREEN (29/29)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps.

## [9.14.0] — 2026-09-29

Unphased release: **v9.14.0 Regressions Resolved**. Two changes to the shipped plugin, both
found by re-running every worked example on v9.13.0: the agent body gains five rules that
resolve the re-run's four agent regressions, spread over Phase 1, the trade-off option set,
Phase 3, Phase 4 and Phase 5 Recompute, with each affected example passing its check in both of
two runs; and the `estimate-fermi` worked example no longer omits the turbine and generator from
its cost rebuild.

### Fixed — a shipped worked example taught a flawed cost comparison

- **`estimate-fermi` no longer concludes that molten-salt storage is cost-competitive with
  lithium-ion.** Its installed-cost rebuild priced the thermal store — tanks, salt, piping, pumps,
  heat exchanger — and, after converting to an electrical basis, compared it with lithium-ion's
  whole-system installed price, leaving out the turbine and generator that turn stored heat back
  into electricity. With the power block priced from NREL/TP-5500-57625 Table 1
  ($1,000–1,200/kW_e, read at source), the molten-salt system costs ~$279–384 per kWh_e at a
  four-hour duration against lithium-ion's $150–300, and breaks even only at ~3.7–18 hours. The
  example now carries a system-boundary step (Step 6b), a real abandoned path, and a revised
  conclusion; `decompose-irreducibility`'s cost verdict and the `estimate-detail.md` reference,
  which repeated the comparison, are corrected, and the reference gains the failure mode
  "comparing figures that price different scopes". Four retracted phrasings registered in
  RETRACT-01. Found by the v9.13.0 example re-run.

### Changed — the shipped agent: five rules from the example re-run's regressions

- **Phase 1:** a success criterion states what the answer must achieve, never its shape — it may
  not require the answer to be exactly one of the named options — and the exit criterion checks
  every criterion for that. When the question is a choice between options, a split or combination
  is tested before scoring.
- **Trade-off, step 1:** the option set includes at least one composite (part of one and part of
  another, or one now and another later), or says in one line why none can exist.
- **Phase 3:** ids keep their hyphen (`GT-1`, never `GT1`), and every figure is labelled measured,
  published design value, or estimate.
- **Phase 4:** two rates, returns or prices are put on the same basis — nominal or real, before or
  after tax, same scope — before they are compared; the estimate procedure's decision-resolution
  step checks the same.
- **Phase 5 Recompute** covers every intermediate figure a hop combines; a figure scaled up by a
  factor above one cannot come out below its base.

### Measured

- **The regressions are resolved: each affected example passed its check in both of two runs**
  ([reading](docs/regression-rerun-reading.md),
  [protocol](docs/regression-rerun-protocol.md)). The hybrid-option rule needed a second attempt:
  as first written it passed one run and failed the other, so it was revised and re-run under a
  new registration rather than re-scored. Two caveats are recorded, one per run: a Carnot
  ground truth still says "achieves" of a design figure, and one `software-systems-2` criterion
  now presupposes a split.

- **Every worked example re-run on v9.13.0 and compared with the shipped one**
  ([reading](docs/example-rerun-reading.md), [protocol](docs/example-rerun-protocol.md)). All
  14 delivered a complete file the caller read, with no cut-off. The re-runs are stronger on
  evidence — sources fetched and quoted, unverified inputs marked — and catch points the examples
  miss, including **a defect in the shipped `estimate-fermi` example**: its cost rebuild omits
  the turbine, generator and charging equipment, then compares with lithium-ion's installed-system
  price. The examples are cleaner on form (live defect rates 9% / 14% / 15%, near zero in the
  curated examples). Two re-runs contain real errors (an arithmetic slip in `science-engineering`;
  a missed hybrid option in `software-systems-2`), and `self-application`'s re-run is excluded as
  contaminated — it read the example it was compared against.

**The coverage headline does not move: `248 / 248 / 0 / 496`.** Unphased, like v9.12.0: no
milestone requirement ids exist for this release, so no matrix row registers or changes.

`FIREWALL: GREEN (29/29)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps.

## [9.13.0] — 2026-09-28

Unphased release: **v9.13.0 Delivered Whole**. Two changes to the shipped agent, both found by
measuring the agent's **own** output rather than a summary of it, and both confirmed by a
pre-registered live re-run before release:

- **It can no longer delegate to itself.** `disallowedTools` gains `Agent`, `SendMessage` and
  `ListAgents`; in 6 of 20 runs it had dispatched a copy of itself and lost the inner report.
- **It delivers its analysis as a file, written once.** The caller receives only the agent's
  final message, and a long analysis ran past the per-message output limit in 6 of 20 runs,
  losing its opening in 5. The agent now appends its deliverable to
  `.first-principles/analysis-<UTC>.md` one section per call and returns a short pointer; on the
  four prompts that lost sections, **0 of 12** runs then reached the caller incomplete.

The rest is measurement apparatus and the published record of what it measured — including three
fixes that did **not** work and are recorded as such.

### Changed — the shipped agent

- **The analysis is delivered as a file, written once.** The caller receives only the agent's
  final message, and in 5 of 20 runs a long analysis hit the 64,000-token per-message output limit
  — mostly reasoning — so the caller got only its tail ([reading](docs/delivery-reading.md)). Two
  instruction-only re-sends failed on fidelity: a document written a second time comes back
  condensed. The agent now appends its deliverable to `.first-principles/analysis-<UTC>.md` one
  section per Bash call, and its final message is a short pointer. Across 12 runs of the four
  affected prompts: **0 output-limit cut-offs**, and every run that used the file delivered a
  complete document the caller read. It is merged **despite missing its pre-registered bar**, by
  the maintainer's decision, because 2 of 12 runs ignored the rule — behaving exactly as the
  previous body did — while no run that followed it lost anything
  ([reading](docs/delivery-fix-3-reading.md)). `Write` and `Edit` stay disallowed; the file is
  written through Bash.
- **The delivery rule is now stated at the top of the body, and every run followed it.** With the
  rule moved before the Methodology, 12 of 12 runs of the same four prompts used the file — the
  prompt whose runs had ignored it went from 1 of 3 to 3 of 3 — and the prospective
  `delivery-fix-4b` registration scored **9 of 9 delivered**: a complete six-section file, read in
  full by the caller, every byte replaying from the agent's own recorded writes, including its
  in-place self-audit revisions. `delivery-fix-4` as first registered scored 11 of 12, failing one
  run on a replay-allowlist gap (`readlink`), and is reported as not operational
  ([reading](docs/delivery-fix-4-reading.md)). Against the starting point: the caller received an
  incomplete document in 5 of 20 runs before any fix, and in 0 of 12 after.
- **The agent can no longer delegate to itself.** `disallowedTools` widens from `[Write, Edit]`
  to `[Write, Edit, Agent, SendMessage, ListAgents]`. In 6 of 20 Phase 1 runs of the
  abandonment A/B, the analysis agent had dispatched `first-principles:first-principles` from
  inside itself, received the inner copy's report truncated to its tail, and tried
  `SendMessage`/`ListAgents` to recover it ([reading](docs/abandonment-phase1-reading.md)).
  GATE-01 now pins the exact list, and fails if any entry is removed or added. Verified live
  against a positive control: told to call `Agent` and `ListAgents`, the `v9.12.0`-body agent
  did both; the new agent reports neither exists. The body names no use for them; the trade-off
  is that no sub-agent of any type can be dispatched, and every observed dispatch was to itself.

### Fixed — a measurement that was reading the wrong artifact

- **Track B's arm T scored the orchestrator's summary, not the agent's document**
  ([`docs/trackb-transport-erratum.md`](docs/trackb-transport-erratum.md)). Under
  `--plugin-dir`, `claude -p` stdout is the main session's summary of the agent's analysis.
  All ten arm-T captures of the v9.13 run are summaries: **0 of 6 contract sections and 0
  `GT-N` identifiers across all ten**, against 6 of 6 and 947 identifiers when the same ten
  prompts are captured at the agent. The §7 extraction check could not see it — a summary
  carries no rubric text and runs 282–699 words, far above the 120-word floor. That check
  catches a *truncation*; this is a *substitution* of one well-formed document for another.
  The frozen run is left untouched and the erratum travels with it, carrying seven falsifiers.
- **A second, independent reason that run's arm T is unclear.** Plain `-p` records no tool
  use, so for **7 of its 10 cells it cannot be determined whether the agent ran at all**.
  Three cells prove dispatch by describing it; the rest are consistent with either a
  summarised document or an undelegated direct answer.

### Added — guards, so neither can recur unnoticed

- **`check-trackb-comparative.py` C18/C19** — `extraction_problems()` gains an opt-in
  `plugin_arm` check requiring the agent's output contract, and C19 re-runs it against the
  frozen captures, all ten of which must void. The check is **per arm and must stay so**: the
  control is unaided and never carries the contract, so applying it symmetrically would void
  every control cell. Both failure directions are mutation-verified. 17 → 19 controls.
- **`scripts/check-emission-stage-a.py`** — captures the subagent's own document via
  `--output-format stream-json`, reads it mechanically, and refuses a capture that is not the
  agent's. 16 controls, mutation-verified; deliberately registered in neither the battery nor
  CI, and [the findings](docs/emission-phase1-stage-a-findings.md) §6 records why.
- **`tests/emission-stage-a-v9.14/`** — the first captures of the agent's own document, frozen,
  with each orchestrator summary kept beside the document it was made from, and `TB-05`'s
  voided first attempt retained rather than tidied away.

### Measured

- **The agent already does what a proposed milestone was going to teach it to do.** Nine of ten
  prompts produce the full six-section contract, with locked weights, anchored scales,
  reconciled arithmetic and a sensitivity check. **No agent-body edit was made**, and the
  pre-registration forbids the follow-on stage on this reading.
- **Where the document goes.** Streamed into the session transcript in **9 of 10** runs; only
  1 of 10 arrives solely as a collapsed tool result. Print mode specifically is what discards
  it. This measures what the transport carries, never what a UI renders.
- **Dispatch failed once in eleven attempts.** Recorded, not acted on: `n=1` does not justify
  a routing change, and the routing battery read by aggregate K-of-N is the instrument that
  would settle it.

- **Whether v9.11/v9.12 changed chain or verdict hygiene: no difference detected at this N**
  ([`docs/w4-paired-reading.md`](docs/w4-paired-reading.md), pre-registered in
  [`docs/w4-paired-preregistration.md`](docs/w4-paired-preregistration.md)). The same five
  prompts, three repeats each, on the v9.0.0 and v9.12.0 bodies: documents with a malformed
  chain block 2/13 vs 2/14, with a nonconforming verdict cell 9/13 vs 8/14. Reported, not
  decided: contract abandonment 0/13 vs 3/17 dispatched attempts (p = 0.17), and six routing
  misses traced to the runner's working directory, not to either body.
- **A persisted hand-back was being read as its 2 KB preview.** Over about 50 KB the harness
  stores the Agent tool's result on disk; the w4-paired runner now rebuilds it from the
  orchestrator's read-back (pre-registration Amendment 1, fixed before any defect was read).

- **Contract abandonment: the pre-registered fix did not work, and was not shipped**
  ([`docs/abandonment-preregistration.md`](docs/abandonment-preregistration.md)). Phase 0,
  offline over 50 observable runs, found every abandonment was a one-shot run (zero tool calls)
  and published contract-emission reliability as a rate: v9.12.0 24/28, older bodies 22/22
  ([reading](docs/abandonment-phase0-reading.md)). Phase 1 tested F2, the six-section contract
  restated at the top of the body, against control: abandoned 4/10 vs 2/10, *no reduction
  detected* ([reading](docs/abandonment-phase1-reading.md)). No run in Phase 1 was one-shot;
  four of the six abandonments were delivery failures -- hand-backs carrying only the
  document's tail, or a run interrupted before writing -- which no body edit can reach.
  Phase 2 did not run.

- **What reaches the caller: an incomplete document in 5 of 20 runs, every one a length
  continuation** ([`docs/delivery-reading.md`](docs/delivery-reading.md), pre-registered in
  [`docs/delivery-preregistration.md`](docs/delivery-preregistration.md)). On the body with
  self-delegation blocked (0 delegation calls in 20), the main session receives exactly the
  agent's final text message; where the document ran over one message and continued in the
  next, the earlier part never arrived. The pre-registered figure, 0 of 20, measured streamed
  text the caller never receives; Amendment 1 corrects it, against the body. First captures to
  keep the agent's own transcript.

- **Keeping the analysis whole: three pre-registered fixes, none operational as registered, one
  that removes truncation where it is followed.** Two instruction-only re-sends failed on fidelity
  for one reason: a long document the agent writes again is regenerated, not copied (a re-send came
  back 15-47% shorter per section). The file handoff (branch `delivery-fix`, not merged) had **0
  output-limit cut-offs in 12 runs**, and every run that used it delivered a complete file the
  caller read; it missed its bar because 2 of 12 runs ignored the rule and 4 revised their file in
  place ([reading](docs/delivery-fix-3-reading.md)).

### Retracted — four claims of my own, corrected in place

- That the trade-off weight-locking prescription was present and ignored (registered in
  RETRACT-01; refuted on its own specimen).
- That the agent emits no URLs (registered; it emitted 14 on the specimen prompt).
- That the evidence on what a user sees pointed the wrong way (retracted by measurement:
  9 of 10 streamed).
- That the live verdict-cell reading improved from v9.0 to v9.14
  ([`docs/live-conformance-v9.14-reading.md`](docs/live-conformance-v9.14-reading.md),
  Correction; registered in RETRACT-01). `Q-P2` holds 31 of v9.0's 33 nonconforming cells;
  leaving out each corpus's largest contributor reverses the direction, 1.6% vs 9.7%, and so
  does counting per document, 3 of 8 vs 6 of 9.

**The coverage headline does not move: `248 / 248 / 0 / 496`.** No requirements matrix rows are
registered for this release, for the reason v9.12.0 gave: it is unphased work with no milestone
requirement ids, and inventing ids after the fact to make the number grow would be the defect
this project's gates exist to prevent. (An earlier draft of this entry said the release would
owe the rows; that was written before checking the v9.12.0 precedent, and is withdrawn.)

`FIREWALL: GREEN (29/29)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps.

## [9.12.0] — 2026-09-25

Unphased release: **v9.12.0 The Exemplars Audited**. Twenty-one backlog commits, no milestone
phases. Where v9.11.0 made the control loop's state visible in the artifact, this one turns the
same scrutiny on the **shipped worked examples** — and on the instruments that were supposed to
be reading them. Every exemplar defect fixed below sat in a file the whole battery passed, because
no gate asked the question that would have caught it — which is why half of this release is new
instruments rather than more prose.

### Fixed — the worked examples

- **The cold tank is not the heat sink** (999.166). The Carnot drill took the molten-salt cold
  tank (563 K) as its cold reservoir. That tank is part of the heat *source*; the steam cycle
  rejects to a condenser near ambient. The bound was on a machine that does not exist, and real
  hardware beat it on measured data — the tank pair permits at most 32.8%, while Solar Two, whose
  tanks sat at exactly those temperatures, measured 34.1% at full load. `T_cold` now comes from
  published design condenser pressures (316 K wet-cooled, 330 K air-cooled), the ceiling is
  ~61–62%, and the "conventional" tier is relabelled from a whole-plant solar-to-electric band to
  the thermal-to-electric design point it has to be to sit in the same bracket. **Irreducible
  fraction: zero** is retracted — reversible heat transfer needs infinite area or infinite time.
  Every replacement figure was read from its primary source in-session (OSTI 1035342, 1088078,
  1820100, 793226), not carried from the adjudication.
- **The unmeasured share is not a known share** (999.128, 999.129). Seven sentences written before
  Phase 46's rescope still spoke as though the per-stage split were measured, three of them
  asserting a stage ranking inside the same clause that declares the split unmeasured, and one
  citing GT-1 as the source of a dominance claim GT-1 explicitly declines to supply. Hedge
  propagation only: every arithmetic literal is byte-unchanged, verified by diffing the numeric
  multisets of both revisions.
- **Direction-neutral theoretical limits** (999.171). The prescription read as maximisation-only,
  so Example B — a *latency* bracket, where lower is better — labelled its 55.7 ms floor an
  "Ideal ceiling" and shipped two tiers where three are required. Ceiling and floor are now named
  as the two instantiations of one governing bound, the tier is "Ideal bound", a fix-the-direction
  step comes first, the missing middle tier is restored with a measured, dated, endpoint-named
  figure, and the instrument and matrix were widened to match. Two sentences addressed to whoever
  *writes* the example, transcribed from the execution plan, were removed from the shipped text.
- **Four ground-truth bookkeeping defects.** A duplicate `GT-3` naming two propositions split, the
  trajectory claim renumbered `GT-7?` (999.174); that `GT-7?` given the verification path D-07
  requires on its own confidence line, with its two causes made conjunctive (999.175);
  `estimate-fermi`'s `GT-7?` re-anchored on its primary source with every hop re-run — its
  provenance sentence had been false even before 999.166 (999.169); and a `GT-5?` mention
  adjudicated as characterising rather than consuming, on evidence internal to the document that
  the backlog entry had not weighed (999.170).
- **A rival that ruled out the wrong proposition** (999.156). C1 ends on a claim about *what
  evidence exists*; its stated rival was a claim about *which candidate is worth more*. Ruling out
  the second earned the endpoint nothing. The dead end's scope was overstated in the same
  sentence — it rules out one argument for the higher-value conclusion, not the conclusion.
- **Second-order's two lenses, at the point of use** (999.172). The actor/time lens vocabulary
  reached 1 of 15 live captures, and 0 of 5 on a prompt built around four plainly distinct actor
  groups where `second-order` was named in 4 of 5. Its anti-masking control proved the marker set
  fires when the lens is present, so the reading is real.

### Fixed — a gate that had been red for two releases

- **TRACE-03 `DELIV-PATH` is green in CI again.** It had failed since v9.10.0 and the cause was
  never read; two release runs went red here and shipped anyway. Three of the five dangling
  deliverable paths were registered exemptions, two were not — both under gitignored `.planning/`, which is
  exactly the class of gate that passes a local scan and fails only in a fresh clone.

### Added — instruments

- **PROV-ROLLUP is registered** (999.173). `scripts/check-provenance-rollup.py` shipped with a
  real failing check and its own falsifiability controls, registered in neither the battery nor
  CI — so the reading it produced gated nothing. That is how backlog 999.176's fourteen
  non-conforming exemplars shipped with the battery GREEN. Battery **24 → 25**, plus a matching CI
  job. The roll-up's enumeration is compared against the section 3 it summarises, so an emitted
  label cannot satisfy it, and a present roll-up over an empty section 3 is a failure, not a
  vacuous pass.
- **The claim-chain judge** (999.4). `untraced_claims` read a claim as traced by any of three
  citation routes; all three ask whether a citation is *present*, none opens the chain. A claim
  citing the wrong chain, a chain reaching a different conclusion, or a chain that contradicts it
  all read clean. The judge opens it. Its own first live reading over the frozen probe set found
  two defects in the instrument — claims arriving as hard-wrapped sentence *fragments*, and a loop
  read from one side only — both fixed here, neither touching a frozen detector.
- **A three-valued technique-adoption scorer and the v9.12 prompt catalog** (999.147). `n/a` /
  `absent` / `present`, because the 3-generation eval could not distinguish a technique that
  *declined* (correctly — an ethics problem has no governing physical bound) from one that fired
  and was ignored. Both previously scored 0/5.
- **Ten more barred literals** in RETRACT-01 (11 → 21): three for the unmeasured-share claims,
  four for the Carnot basis, one for the overstated dead end, two for the maximisation-only
  bracket. Each measured at 0 occurrences before registration using the module's own normaliser,
  and each mutation-tested — reintroduce, observe exit 1, restore, confirm the file's sha256 is
  unchanged. One deliberately *not* registered, with the reason recorded: the sentence was not
  false on its own, only in co-occurrence with a number, and a literal register cannot express a
  co-occurrence. Two of the three unmeasured-share entries are paraphrases of one claim,
  registered separately because that claim had already escaped a sweep that searched only for the
  wording it was filed under — 58-CR-01's shape exactly.

### Changed

- All 17 stamps `9.11.0` → `9.12.0`.

### Not claimed

**The coverage headline does not move: `248 / 248 / 0 / 496`.** No requirements matrix rows are
registered for this release, because it has no milestone requirement ids to register — it is
twenty-one backlog entries, not a phased milestone. Every prior release's headline movement came
from `_rows_v9NN()`; there is no `_rows_v912()`, and inventing ids after the fact to make the
number grow would be the defect this project spends most of its gates preventing.

`FIREWALL: GREEN (25/25)`; `sync-content.py --check` clean; VERSION-01 green on all 17 stamps.

## [9.11.0] — 2026-09-24

Milestone release: **v9.11.0 The Loop Sees Itself**. Six phases in three strictly sequential
waves, plus two follow-on fixes the milestone's own behavioural re-run produced. Where v9.10.0
hardened the techniques, this one makes the **control loop's state visible in the artifact it
produces** — and then measures whether any of it landed.

### Added

- **The self-audit scan records the run, not only the chains** (LOOP-01..05). Table 1 gains
  `Band`, `Act attempted?` and `Edges fired` per chain, and `Form conforming?` gains a third
  value, `unreached`, for a rule that binds where the mechanical check cannot reach. Recording
  `yes` there converts a disclosed limit into a clean bill of health, which is the defect the
  value exists to prevent.
- **One emission shape for the Self-Audit Gate** (EMIT-01..03): the six verdict blocks emit under
  a single prescribed top-level heading — they are one artifact, not six — the Verdict separator
  is an em-dash and never a colon, and the assumptions table's five columns are the whole table.
- **Reason-limb completeness** (REAS-01..04): the §6 pre-check's `head` includes any `GT-N?` the
  Conclusion rests on directly; rivals are prescribed for every intermediate chain, not only the
  headline; and `pre-mortem.md` finally names inversion, the technique it is selected against.

### Changed

- All 17 stamps `9.10.0` → `9.11.0`. Coverage `242/238/0/480` → `248/248/0/496`, ledger row 30.
- `_hop_arithmetic_defects` no longer evaluates an unspaced `A/B` (RATIO-01, backlog 999.167).

### Declined, with evidence

**Workstream B2 (999.133) is not paid, and the entry's premise is why.** The "parser-workaround
prose" it proposed relocating to `docs/` is R1–R13, the rendering rules. At most two of thirteen
are instrument-facing. Three measurements decided it: `docs/` is not in the shipped plugin, so
rules there are unreachable by the agent; the genuinely detector-facing prose is **four phrases in
11,094 words**; and two of those four are among the disclosed unreached positions this same
release made recordable. An unpaid debt honestly re-priced beats a paid one that quietly costs
measurement and reachability.

### Measured, not asserted

A **three-generation behavioural re-run** — one byte-identical prompt, N=5 per arm, 15 live runs
against v9.9.0 / +999.164 / this release:

- **Seven of eight newly prescribed behaviours reached 5/5 adoption, none regressed.** The loop
  columns went 0/5 → 5/5; trade-off knock-outs 0/5 → 5/5; pre-mortem tripwires 0/5 → 5/5.
- **999.161 is behaviourally closed** — gate emission placement was 2/5 in both prior arms and is
  5/5 now, the one finding in this milestone with a live before-reading to close against.
- **The Act-limb repair held** under two further milestones of prose change: the zero-fixpoint has
  not recurred in ten post-fix runs.
- **LOOP-01 is already doing its job**: 2 of 26 chain rows carry `HIGH` with `Act attempted? = no`
  — a conclusion reached without once trying to check it, a fact not recoverable from the output
  before this release.

**Six of sixteen rows are reproducible**, against zero in v9.10.0. The difference is subject, not
diligence: this milestone edited surfaces gates already owned — SCAN-GUARD's column anchor,
QUAL-01's cross-surface render-rule identity, a detector control — while v9.10.0 edited technique
prose no gate reads.

### What this release got wrong about itself

**A filing note of mine was wrong and the fix depended on catching it.** 999.167 was filed saying
`detect_defects`' extractors are CONTRACT-06-frozen and so the ratio defect was not patchable.
Only **three** functions carry a pinned digest — `_chain_block_well_formed`, `_conclusion_claims`,
`_slice_sections` — and `_hop_arithmetic_defects` is not among them. Checked before being acted
on, which is the only reason RATIO-01 exists.

**Guards caught the author repeatedly, and none of it was worked around.** SCAN-GUARD's
`_COLS_CHAIN` matches by substring, so appending columns passed until the anchor was updated —
whereupon it immediately failed on the rubric surface that had not moved. QUAL-01 rejected the R11
change twice. TRACE-03 rejected `rerun_by='ci'` on two rows because QUAL-01 has no CI job. The
containment ledger refused a new `16` a free ride on an existing entry. Each was fixed at the
cause; no pin was recomputed to make a failing check pass, and the R11 re-pin landed in the same
commit as the change it pins, with the previous value recorded rather than erased.

### Filed, not fixed

**999.168** — LOOP-04's `unreached` value went unused across 26 chain rows while one row disclosed
a reach limit in the neighbouring cell. Fixed on **direction** (the row scored a block conforming
on a rule it never checked) while **frequency remains unmeasured**, and the entry says so.


## [9.10.0] — 2026-09-24

Milestone release: **v9.10.0 Technique Hardening**. Eight phases, five backlog entries, one
subject — the techniques the composer *invokes*. v9.5.0–v9.9.0 hardened the composer itself
(the PRAOR limbs, the adversarial pass, the Report emission, the claim register). The
techniques were untouched, and the backlog's own evidence said they were the weaker surface:
999.139 shipped a thermal-vs-electrical `$/kWh` basis error in a worked exemplar, and 999.140
named the same class in its sibling — *the example demonstrating the error the technique exists
to prevent*.

### Added

- **theoretical-limit requires the tightest applicable bound** (TIGHT-01..06, backlog 999.140).
  A three-tier bracket — **ideal ceiling** (derived), **best demonstrated** (observed and
  cited), **conventional** — reporting **two gaps rather than one**, because headroom somebody
  has already demonstrated and headroom nobody has reached carry different risk. "Physical law"
  generalised to "governing hard constraint". A second, non-thermodynamic worked example: the
  speed-of-light latency floor, whose bracket returns the opposite lesson — *stop looking here*.
- **trade-off carries anchors, provenance and an unconditional flip test** (TRADE-01..07,
  backlog 999.142). Must-have knock-outs applied before scoring; stated 1-and-5 anchors; scores
  citing their GT-IDs, with a `GT-N?` capping the collapsed chain at MEDIUM per D-07; the
  smallest weight flip that changes the winner, reported **every time**; and the status quo
  always among the options.
- **Five per-technique rigour gaps closed** (TECH-01..06, backlog 999.143). five-whys: a
  counterfactual test, so a cause that fails it is recorded as a *contributing condition*.
  fishbone: a discriminating observation per prioritised cause. inversion: preconditions stated
  as claims that can be false, tagged `load-bearing`. pre-mortem: triage sorted by
  recoverability before plausibility, and a tripwire per fatal or costly cluster. second-order:
  actor and time lenses replacing the "at least three" quotas, plus a success-criteria
  contradiction check — contradictions with what is *wanted*, which no other step looked for.
- **Focused mode discloses its residual and knows when to escalate** (FOCUS-01..04, backlog
  999.144 and 999.145). A mandatory residual line every run, including after `satisfied`: this
  run opened no cited source, so a `?` claim is unverified rather than merely uncited. An
  escalation rule when a `?` proves load-bearing. A cheap per-technique semantic check across
  all eight techniques.

### Changed

- All 17 hand-maintained version stamps `9.9.0` → `9.10.0`; VERSION-01 green.
- `_rows_v910()` registers 23 requirements. Coverage headline `242/215/0/457` →
  `242/238/0/480`; ledger row 29 appended.

### What this release does not claim

**Every one of the 23 rows is audit-only, and that is a measurement rather than a concession.**
Mutate-run-restore probes spanning all four requirement families each deleted a requirement's
distinguishing literal from its `shared/` source, regenerated the tree and ran the full battery.
**Every probe returned `FIREWALL: GREEN (24/24)`.** No registered gate reads shipped methodology
prose: DUAL-04 asserts that `shared/` and the generated tree *agree*, which a regenerated
deletion satisfies by construction, and the remaining gates score structure, style and link
targets.

This is the same asymmetry backlog 999.91 measured on the output-template read imperative and
that v9.9.0 recorded as its own finding. It is stated rather than worked around: claiming a
reproducible tier for any of these rows would be the exact defect class RETRACT-01 and the
falsifier rule exist to stop. What does protect this milestone is a 90-falsifier suite run per
phase, asserting truth rather than presence — including one that recomputes every shipped
physics figure from its formula and fails if the file disagrees. Those are developer-run, not
registered gates, and the rows say so.

### What this release got wrong about itself

**999.140's own premise was partly false.** The entry proposed bracketing against
Curzon-Ahlborn as the tighter true bound. Targeted research found CA is **not a ceiling at
all** — it is the efficiency of an endoreversible engine *at maximum power*, and real plants
exceed it: modern USC coal ~47% (LHV) against a CA figure of 40.1% for the same reservoirs, and
the Siemens Keadby-2 CCGT world record (64.18%) against CA's 58–60%. Both stay below Carnot, as
the Second Law requires. **Implementing the entry as written would have shipped a third exemplar
defect after 999.118 and 999.139** — in the file whose entire subject is not doing that. The
middle tier therefore takes an *observed* figure, never a calculated one, and CA ships as the
worked cautionary case for the new "a model-dependent bound is not a ceiling" rule. Requirement
TIGHT-06, which anticipated exactly this, was written before the research ran.

**Two guards caught the author mid-release, and both are recorded rather than quietly fixed.**
HARN-03's `n3` anti-masking control rejected a Phase 67 draft that reused the pinned parity
literal `scope-proportionate`, leaving a decoy that would have let a later edit delete the real
token undetected — fixed by rewording, not by loosening the gate. Then CONF-13's standing
literal scanner rejected this release's own `CLAUDE.md` edit for stating a hand-maintained count
with no gate behind it; the count moved to `_rows_v910()` where it is adjudicated, and a stale
containment-ledger entry that had lapsed *as a consequence* recovered on its own once the real
cause was fixed.

### Filed, not fixed

**999.166** — the Carnot exemplar brackets a tank-to-tank reservoir pair while the
theoretical-limit detail file bracketed steam-to-condenser. Both are internally consistent and
both arithmetics check, so "two different questions" is as well supported as "a defect", and the
exemplar was never covered by 999.118's seven-exemplar adjudication. This release shipped the
rule that decides it and left the exemplar for adjudication against that rule, rather than
rewriting shipped content on one reading of the physics.

**999.165** — `detect_defects` judges a chain head malformed when a parenthetical carries a
digit immediately followed by `(`, i.e. a statutory sub-clause such as `121.8(a)(2)`. Filed
during 999.164; not patched, because the extractors are CONTRACT-06-frozen.


## [9.9.0] — 2026-09-23

Milestone release: **v9.9.0 Auditing the Auditor**. Nine commits, one subject — the
repository's factual claims **about itself**. A documentation drift audit found thirteen; the
two mechanisms v9.8.0 shipped to stop exactly this were themselves found holed; and several of
the false claims were written by the same session that then caught them.

### The defect class, and who kept producing it

v9.8.0 shipped RETRACT-01 and the falsifier rule against *a claim a review found false
reappearing*. This milestone tested both against the tree and against their own author.

The audit's own summary is the finding: **every single defect sat in prose no gate reads.** The
machine-checked layer was clean throughout — 24/24 battery, zero sync drift, 362 links resolving,
447 matrix rows reconciled. Verification is strong exactly where it is mechanical and unguarded
exactly where it is narrative.

### Added

- **LEDGER-CHAIN** (`DRIFT-01`, `LEDG-01` — both `reproducible`, `scripts/check-traceability.py`)
  — a named sentinel under TRACE-03 asserting the headline-history ledger's ordinal contiguity,
  from/to continuity, and that the last row's `to` equals the live headline, behind a
  non-vacuity floor. Five controls, each break-tested.

  It exists because **the v9.8.0 release corrupted v9.7.0's historical record.** The headline
  update hand-replaced the previous headline literal, which is by construction exactly what the
  last ledger row's `to`-cell contains. Row 26 was rewritten to claim v9.7.0 ended at
  `237/210/0/447`; it ended at `233/208/0/441`, as the row's own body text still said. v9.8.0 got
  no row at all. **HEADLINE-LOCK passed on the corrupted and the correct value alike** — the
  history table was never in its reach.

- **RETRACT-01's register grows 4 → 10** (`REG-01`, `RUN-01` — `reproducible`). Every literal was
  **measured against the live tree before registration**, which changed most of the choices: the
  obvious short forms collide with `docs/conformance-baseline.md` and `docs/data/conformance.json`,
  which record those very sites as detected count-literals. Long forms carrying zero exemptions
  were chosen instead.

### Fixed

- **`_normalise`'s blockquote blind spot** (`BQ-01`, `reproducible`). Whitespace-collapsing — the
  AP-01 fix — left the `>` continuation marker, so a literal wrapped across two blockquote lines
  stayed invisible. Now stripped where it *is* a marker: line-leading after optional whitespace,
  outside fenced blocks. Controls 10 → 14. Corpus diff over every registered literal × every
  scanned file: **zero differing rows**. No exemption count changed.

  Scope was held narrow deliberately. This gate blocks commits, so **a false positive is worse
  than the false negative being fixed** — arrows (`->`, `→`), comparisons, mid-line redirects and
  `>>> ` doctest prompts all survive byte-for-byte.

- **`docs/live-monitoring-runbook.md`'s carry-forward table** (`RUN-01`). Filed as stale ids; it
  was worse. S-P02 and S-P05 have *different fates*: S-P02's chain ends at RR-114-01, still live;
  **S-P05's terminates CLOSED** at RR-108-02 — closed 4/5 (v7.6), sustained **5/5** (v7.11). The
  runbook was telling an operator mid-incident to excuse a failure on a prompt whose last two
  readings were clean. Not staleness — **regression-masking**.

- **Nine false or stale claims on published surfaces** (`DRIFT-02..05`, all `audit-only`): the
  non-existent "HEADLINE-LOCK sweep" that licensed the ledger corruption; `CONTRIBUTING.md`
  pointing contributors at an archive-tier fixture (filed as WR-03 at **v9.0.0** with a
  replacement supplied, unfixed through eight milestones); `docs/DEVELOPMENT.md` and
  `docs/ONBOARDING.md` documenting two pre-commit gates when there are five — with `TESTING.md`,
  which had it right, routing readers to the stale one; six citations to files deleted in the
  2026-08-16 prune; and the canonical Step 0 baseline, named as v7.8 at two sites when
  `_BASELINE_VERSION` pins v8.5.

### Coverage

`237/210/0/447` → **`242/215/0/457`**. Ten requirements, **5 reproducible / 5 audit-only**. Every
tier derived by mutate-run-restore break test. The five audit-only rows are prose no registered
gate reads — `DRIFT-04` most sharply: its six citations are backticked plain text, not Markdown
links, which is precisely why VAL-03 never saw them. That is a coverage boundary, not a broken
gate.

### What this release got wrong about itself, stated plainly

The milestone's subject is unchecked claims, so its own are on the record:

- **The unpushed-tag claim.** Three files asserted v9.8.0 was tagged locally and unpushed, and the
  session reported that to the operator as fact. It was pushed. A v9.4.0-era sentence carried
  forward across closes without one `git ls-remote`.
- **The blockquote worked example was wrong.** Backlog 999.159 and RETRACT-01's own disclosed-bound
  comment both claimed `docs/requirements-traceability.md` states the sweep literal twice, the
  second hidden by wrapping. It does not: site 2 reads `), produced by`, missing the registered
  literal's leading `is `. A paraphrase the literal-not-semantic bound correctly misses. The defect
  was real; the illustration was not. **Four surfaces carried it; all four were corrected.**
- **Two proposed controls could not fail** — the AP-02 class, inside the fix for it. One placed the
  literal entirely on line 2 so the `>` never landed in it; the other used `>>> `, which the
  space-requiring regex spares with or without fence-awareness. Both replaced with fixtures that
  discriminate.
- **The ledger corruption recurred during this very release.** Moving the headline for v9.9.0
  re-ran the same blanket replace and overwrote row 27 — one milestone after fixing it, while
  shipping the gate for it. Caught by hand, restored, and disclosed in row 28.

### Costs this release does not pay

- **LEDGER-CHAIN cannot protect the newest row.** It checks continuity and that the last row's
  `to` equals the headline — so overwriting the last row's `to` *while* moving the headline keeps
  both invariants satisfied. A row is protected only once a successor exists. Disclosed in ledger
  row 28; this is how the recurrence above slipped past the gate that exists to stop it.
- **Four residual bounds in `_normalise`**, all measured at zero live occurrences: rewording;
  non-`>` line-leading Markdown syntax; a bare line-leading shell redirect on its own source line;
  and fence-delimiter-type mismatch (`~~~` inside a ```-fence closes it early), found by the
  verifier after the other three were written.
- **The third mechanism** — a fresh-context claim audit at plan time — remains unbuilt, on the
  written trigger v9.8.0 recorded.

## [9.8.0] — 2026-09-23

Milestone release: **v9.8.0 Retracted-Claim Register**. One gate and one rule, both aimed at a
single measured defect class.

### The defect this closes

v9.7.0 shipped **seven blocking product defects**. Every one was caught by code review, and every
one was caught *after* some verification step had passed the same area. Two were the **same claim
shipping twice**: 55-CR-01 retracted "each companion technique is owned by exactly one phase …
bounded at ≤ 8 lines", and 58-CR-01 found that identical retracted premise three phases later in
`docs/requirements-matrix.md` — because the requirement statement the matrix row is generated from
was never updated alongside the fix.

The diagnosis is narrower than "review harder". Every acceptance criterion in that milestone had
the shape `grep -c '<literal>' <file> == N` — a **presence check**. None asked whether the sentence
it pinned was *true*. A presence check and a falsifier look identical and do opposite work. Phase
57's criteria all passed while rows they guarded were false, and one of them pinned the literal
`no phase owns`, which was itself the false claim: enforcement that would have made the defect
durable.

### Added

- **RETRACT-01** (`reproducible` ×3, `scripts/check-retracted-claims.py`) — a registered claim may
  never reappear on a published surface. Literal, not semantic. Exemptions are (path, exact count)
  and fire in **both** directions: above the count a new occurrence crept in; below it, the erratum
  that justified the exemption was deleted. Matching is whitespace-normalised, so line-wrapping
  cannot hide a reappearance. The register file is the sole excluded path; control C10 pins that
  exclusion to a population of one. 10 falsifiability controls. Battery 23 → **24**; CI job
  `check-retracted-claims (RETRACT-01)`.
- **RETR-04** (`reproducible`, `scripts/check-registration.py`) — REG-GUARD's GATE-02 arm confirms
  the battery registration and the CI job agree.
- **RULE-01** (`audit-only`, `CLAUDE.md`) — the **Claims and falsifiers** rule, binding on any
  plan, plan-check or execution here: an acceptance criterion asserts truth, not presence.

### Confirmed against the defect it was built for

Run against the **tagged v9.7.0 release** (`c96610a`) in a sandboxed `git archive`, RETRACT-01
catches **both Phase 58 blocking defects** — 58-CR-01's retracted premise in
`docs/requirements-matrix.md` and `docs/data/matrix.json`, and 58-CR-02's false costs claim in
`CHANGELOG.md`. Both were found by code review only *after* the tag. This gate would have blocked
them at pre-commit. That is end-to-end evidence, not a self-test result.

### The rule's second clause was earned by failing

A first falsifier written for 55-CR-01 reported **"claim holds"** against the very commit where the
false claim shipped — because it encoded *invocation = `{{TOOL:}}` token*, the same wrong model of
the tree that produced the claim. `theoretical-limit` is invoked in prose at Phase 1 and `inversion`
via a `Read` link at Phase 5, and both were invisible to it. Hence: **a falsifier written by the
claim's author reproduces the author's blind spot.** Derive it from observed text; have the checker
derive its own.

### This gate shipped with three false claims of its own, and review caught all three

Stated plainly, because it is the strongest evidence for keeping review as the last word:

- **CR-01 (product, blocking)** — the gate asserted a retracted claim "may never reappear on a
  published surface" while `SCAN_GLOBS` omitted `CONTRIBUTING.md`, which `docs/PROCESS.md` §2 names
  as a product surface three times.
- **AP-01 (critical)** — substring matching was defeated by line-wrapping. Demonstrated live: the
  literal "no new registered gate asserts" had a substring count of **zero** in `CHANGELOG.md`
  while being present. The gate's pass on that entry was luck, not correctness.
- **AP-02 (critical)** — the self-test's roster check was **tautological**: it built a set *from*
  `_CONTROL_IDS` and compared its length to `_CONTROL_IDS`. A control that cannot fail, sitting
  inside the self-test written to prevent controls that cannot fail.

All three fixed at `e7b0c00` and break-tested.

### Costs this release does not pay

- **The fresh-context claim audit is not built.** It was the third recommended mechanism, gated on
  evidence that the first two leave family-A defects landing. No such evidence yet, so it stays
  unbuilt rather than speculatively added.
- **RETRACT-01 does not defeat rewording.** A retracted claim restated in different words remains
  invisible. The register is literal and always was; normalisation closed the line-wrap hole, not
  the semantic one.
- **The registry is not self-populating.** A retracted claim nobody registers is invisible. Growth
  is a human act, now required by RULE-01 in the same change as the fix.

### Coverage: this release adds 6 requirements, 4 reproducible and 2 audit-only

The headline moves `233 reproducible / 208 audit-only / 0 gap / 441 total` →
`237 reproducible / 210 audit-only / 0 gap / 447 total`. Unlike v9.5–v9.7, most of this
milestone's rows are gate-asserted — a gate is the deliverable, so its own self-test and live leg
assert it.

## [9.7.0] — 2026-09-22

Milestone release: **v9.7.0 PRAOR Report: Termination and the Named Loop**. The loop terminates
in a Report — the agent stops reasoning and reports, with degradation disclosed rather than the
Report withheld. Three phases: Phase 55 paid for the addition, Phase 56 reconciled termination and
turn discipline, Phase 57 named the control loop; this release phase (58) bumps, registers, and
ships.

### What shipped

- **TERM-01** (`audit-only`, `docs/FIVE-PHASE-FLOW.md`): the two statements that instructed an
  unbounded loop or withholding now carry the one-pass bound already stated in
  `SKILL-body.md:30-40`.
- **TERM-02** (`audit-only`, `shared/spine/references/validation-rubric.md`): the absolute "must
  be revised before conclusions are presented" clause carries the bound its own `:29` already
  states.
- **TERM-03** (`reproducible`, `shared/spine/SKILL-body.md`): the agent body states the Report
  emission invariant exactly once — every run emits a Report; when the turn budget or a failed
  criterion prevents completion, the Report ships degraded and labelled, never withheld.
- **TERM-04** (`audit-only`, `shared/spine/SKILL-body.md`): the four existing
  degradation-disclosure mechanisms are named as instances of one contract under TERM-03.
- **TERM-05** (`audit-only`, `shared/spine/SKILL-body.md`): no new rule was invented — every TERM
  change traces to an existing statement, named per edit.
- **TURN-01** (`audit-only`, `shared/spine/SKILL-body.md`): Turn discipline states an explicit
  priority order — Phase 1-4 artefacts, then the Act limb where a HIGH chain needs it, then the
  Self-Audit Gate, then React edges.
- **TURN-02** (`audit-only`, `shared/spine/SKILL-body.md`): on budget exhaustion the body
  prescribes partial artefacts plus an explicit `Observe incomplete — residual caveat`, never a
  silent truncation.
- **TURN-03** (`audit-only`, `shared/spine/SKILL-body.md`): TURN-01's order is reconciled with
  `SKILL-body.md:18-22`'s existing "the gate runs last" statement, not left standing beside it.
- **PAY-01** (`audit-only`, `shared/spine/SKILL-body.md`): Step 0's Phase-4 eight-technique
  enumeration is replaced by per-phase consideration, with a one-line `not applicable — reason`
  record for the rest; the replacement is ≤ 60 words.
- **PAY-02** — **WITHDRAWN**, not shipped. See below.
- **PAY-03** (`audit-only`, `docs/v9.7-payment-record.md`): the body-size figure is recorded as an
  observation, not held to a target — before/after `wc -w`, sign stated plainly, instrument scope
  stated. See below.
- **PAY-04** (`audit-only`, `docs/v9.7-payment-record.md`): the runtime saving PAY-01 delivers is
  argued structurally, not measured — the argument names itself as an argument.
- **LOOP-01** (`audit-only`, `shared/spine/SKILL-body.md`): the agent body names the five limbs —
  Perceive, Reason, Act, Observe, Report — and states that the run terminates in the Report.
- **LOOP-02** (`audit-only`, `shared/spine/SKILL-body.md`): React is named as the class of the
  four bounded re-entry edges HARN-02 already gates — an edge class, never a sixth limb and never
  the fifth.
- **LOOP-03** (`audit-only`, `shared/spine/SKILL-body.md`): the phases are named as the limbs'
  implementation, mapping Phase 1-5 onto the loop without leaving the body.
- **LOOP-04** (`audit-only`, `shared/spine/SKILL-body.md`): the loop-backlog drafts and backlog
  entry 999.132 are amended so none of them specifies shipping "React" as a limb name.
- **REL-27** (`audit-only`, `scripts/sync-content.py`): `sync-content.py --write` run, no drift,
  and the battery reaches `FIREWALL: GREEN` at its current tally.
- **REL-28** (`audit-only`, `scripts/check-traceability.py`): all 17 stamps read `9.7.0`
  (VERSION-01 green); this milestone's requirements are registered as matrix rows and the
  coverage headline moves.
- **REL-29** (`audit-only`, `CHANGELOG.md`): this entry.

**One row is reproducible by inheritance; the rest are audit-only.** TERM-03 is the exception:
SCAN-GUARD's `Body-15` control reads the live shipped agent body and asserts the reconciled
Report-emission-invariant sentence occurs exactly once, and it runs in CI and in the battery. That
coverage was not built by this milestone — Phase 56 (`c6648d9`) re-pointed the pin at TERM-03's
sentence while fixing something else, and nobody noticed until this release phase checked. A gate
acquired as a side effect of an unrelated edit is worth naming: it is coverage nobody designed and
nobody would find by reading the requirements alone.

### PAY-02: planned, checked twice, withdrawn (D-55-A)

A full amendment relocating five parser-workaround passages out of `shared/spine/SKILL-body.md`
was authored and plan-checked twice. The plan-checker judged the amendment itself honest and
legitimate — this was not a rejection of the mechanism. It was declined on the trade: ~170 body
words (1.4%) bought by permanently ending QUAL-01's body coverage of five rendering rules, against
`.planning/analysis-D10-phase5-word-cap.md`'s own finding that words in the body are not the cost
999.133 names — turns are. **999.133 is paid in runtime terms only**, via PAY-01's routing change.
The parser-workaround prose stays in the body, byte-unchanged, and the backlog item stays open.

### `scripts/` touched, and what stayed byte-unchanged

Phase 56 touched two files under `scripts/`: `check-selfaudit-scan.py` (the SCAN-GUARD pin,
mechanically forced by a `:378` edit) and `check-loop-closure.py` (a stale rationale comment).
D-55-A's literal commitment — the four contract pins in `scripts/check-quality-harness.py` — held
byte-unchanged for the whole milestone. The milestone's looser "no `scripts/`" shorthand did not.

### Five blocking product defects, shipped and fixed inside this milestone

| # | Defect | What had passed it first |
|---|---|---|
| 55-CR-01 | a table asserting each technique is invoked at exactly one phase (two are invoked at two) | the round-2 plan-checker verified that table |
| 56-CR-01 | a survival order ranking the gate's Fix/Repeat loop above "the bounded re-entry edges", which contain it | the verifier examined the adjacent seam and passed it |
| 56-CR-02 | the TERM-05 source map asserting a reconciliation that had not happened | — |
| 57-CR-01 | the Report row claiming "no phase owns" the output document, which is Phase 5's named artifact | — |
| 57-CR-02 | the Observe row claiming the whole Self-Audit Gate, after Phase 56 split it | — |

Each mechanism examined *the question it was asked* rather than *the claim itself*. The sharpest
instance: the orchestrator's response to Phase 57's plan-check blocker added a grep assertion
pinning the literal `no phase owns` to enforce a fact — and the fact was false, so the enforcement
would have made the defect durable. **Adding a gate does not make a claim true.** This milestone
ships mostly audit-only prose, so review is the only thing standing between a plausible sentence
and the shipped body, and this entry is the evidence for how often that matters.

### Costs this release does not pay

- **The body grew by 654 words, and nothing offsets that.** The emitted agent body moved from
  12240 words (`3e2f66f`, before this milestone's first `shared/` edit) to 12894 words (after the
  last one, the version-stamp bump). The instrument measures static shipped prose only and is
  blind to the runtime output PAY-01 reduces; the delta is not evidence for or against PAY-04's
  runtime argument in either direction. See `docs/v9.7-payment-record.md` for the full reading.
- **This release ships mostly audit-only rows — 18 of 19.** No gate was *built* for the
  termination semantics, the invariant or the limb vocabulary; that was a scope decision, recorded
  in `.planning/REQUIREMENTS.md` § Out of Scope, continuing the v9.5/v9.6 pattern. **But one gate
  was inherited, and this bullet first said otherwise.** As published, it read "no new registered
  gate asserts the termination semantics, the invariant, or the limb vocabulary" — which
  contradicted this same entry's own earlier paragraph naming TERM-03 reproducible via SCAN-GUARD's
  `Body-15`, and quoted an Out-of-Scope line that had already been corrected before release. A
  reader taking the costs section at face value would have concluded there is zero live enforcement
  of the invariant. There is: `Body-15` asserts the invariant sentence against the live shipped
  agent body, in CI and in the battery. Corrected post-release; the error is stated rather than
  quietly replaced, because a costs section that understates coverage is the same defect class as
  one that overstates it.

### Coverage: this release adds 19 requirements, 1 reproducible and 18 audit-only

The headline moves `232 reproducible / 190 audit-only / 0 gap / 422 total` →
`233 reproducible / 208 audit-only / 0 gap / 441 total`. Row count `422 → 441`. TERM-03 is the one
reproducible row, anchored at `scripts/check-selfaudit-scan.py` (a bare script path, not a
dispatch-checked anchor). PAY-02 registers as **withdrawn**, not shipped — recording it complete
would be a false claim in the exact surface this milestone has already produced five defects in.

## [9.6.0] — 2026-09-22

Milestone release: **v9.6.0 PRAOR Observe: Instrument and Method**. Closes the loop Phase 51
opened: BASE-01 (Phase 51) took the before-reading over the Phase 50 instrument columns; Phases
52 and 53 landed OBS-01..03; this milestone's own Phase 54 takes the after-reading (BASE-02) and
ships.

### What shipped

- **INSTR-01..04** (`reproducible`, `scripts/check-quality-harness.py`): the four instrument
  columns this milestone measures against — self-audit band-parse accounting with an
  off-vocabulary count (INSTR-01), per-capture HIGH-rated/`?`-marked-head/inversion counts
  (INSTR-02), a Criterion 5 entry in `_SELFAUDIT_CONTRADICTIONS` (INSTR-03), and a
  `reference_reads` census of whether a run opened the rubric, the output template, or any
  technique reference file (INSTR-04). Each is break-tested this phase: mutating the column's own
  computation turns `scripts/check-quality-harness.py --self-test` red; restoring returns it to a
  byte-identical, green tree.
- **BASE-01** (`audit-only`, `docs/v9.6-baseline-reading.md`): the before-reading, recorded at
  Phase 51, over the existing captures plus a fresh set, before any `shared/` edit this milestone.
- **OBS-01** (`audit-only`, `shared/spine/SKILL-body.md`): a confidence pre-check emitted
  immediately before every `**Confidence:**` line, with the D-09 wording deviation — the
  pre-check's final field reads `Inputs ceiling`, not "the band that licenses", because
  `output-template.md` states a cap never licenses a band on its own
  (`docs/v9.6-instrument-rederivation.md` §7.9).
- **OBS-02** (`audit-only`, `scripts/check-quality-harness.py`): the P2 composition case — a chain
  rated above the lowest-rated chain its head cites — is detected, not merely forbidden in prose.
  Discharged in part: INSTR-02 discharges the §4 chain-to-chain case in full; the §6 roll-up
  residue (`R-52-01`) is closed in part by `_rollup_inversion_defects`, with a disclosed bound (17
  of 59 measured §6 roll-ups unreached, remainder backlog **999.154**).
- **OBS-03** (`audit-only`, `shared/spine/references/validation-rubric.md`): Phase 5 prescribes
  recompute → sensitivity → rival conclusion → adversarial technique → falsification condition,
  and Criterion 4 carries a hop-validity and arithmetic limb that can fail a well-formed
  non-sequitur. Discharged in part: the Rival step prescribes and routes a rival for the headline
  conclusion (landed, prose); no step prompts a rival for an intermediate `Cn` and no code site
  checks that a rival was sought or resolved, remainder backlog **999.157**.

No audit-only requirement above is described as gated by this entry — INSTR-01..04 are the only
four rows this milestone's matrix registration tiers `reproducible`.

### Readings taken — observations, not gates

- **BASE-02, N = 5 per arm** (`docs/v9.6-rebaseline-reading.md`), the same five catalog prompts
  (`Q-P1`, `Q-P2`, `Q-P3`, `PR-P1`, `PR-P2`) dispatched fresh against the post-OBS-01..03 body and
  compared to `tests/baseline-reading-v9.6/`'s pre-OBS fresh set. INSTR-01's parse accounting and
  INSTR-04's reference-reads census are unchanged across both arms (30/30 bands parsed in both
  arms; all three reference-read booleans 5/5 true in both arms). INSTR-02's `high_conf_chains` sum
  moved `8 → 4` and INSTR-03's `selfaudit_disagreements` sum moved `1 → 0` — both single-capture
  movements at N=5. Per `docs/v8.7-constraint-teardown.md` §2 item 3 this reading gates nothing:
  at N=5 noise equals effect, and neither movement is attributed to any particular OBS change.
- **Existing-population instrument drift: one delta, named.** Re-scoring the unchanged existing
  population (N=32 scored, 33 censused — the same captures BASE-01 read, byte-unchanged) with
  today's shipped harness found exactly one drift:
  `live-conformance-v9.0/PR-P2`'s `selfaudit_disagreements` moved `0 → 1`, caused by the
  Phase-52 `rollup_inversions` column being newly wired into `_SELFAUDIT_CONTRADICTIONS[5]` and
  firing on a pre-existing, byte-unchanged capture's text — instrument drift, not agent change
  (`confidence_inversions`, INSTR-02's own column, stayed `0` on the same row in both readings).
  Reference-reads (INSTR-04) read byte-identical across the same population: zero diffs.

### Costs this release does not pay

- **999.133's turn-budget cost is unpaid again**, carrying over a second milestone. Phases 52 and
  53 each added Phase 5 prose under a phase-local word budget; paying it from Step 0's own padding
  remains out of scope.
- **OBS-03's Rivals-axis cheque is discharged in part.** The remainder — no step prompts a rival
  for an intermediate `Cn`, and no code site checks that one was sought or resolved — is filed as
  backlog **999.157**.
- **The pure non-sequitur arm is evidenced only by an N=3 model-graded observation**
  (`tests/hop-validity-v9.6/observation/`, `claude-opus-5`, six sequential single-turn calls, tools
  disabled), and no detector in this tree reaches it.
- **The Phase 53 review fixes that change scoring logic (WR-01, WR-02, WR-03, WR-05, WR-06,
  WR-07) are flagged for human verification** rather than treated as self-evidently correct because
  their own self-test passed.
- **The BASE-02 reading carries its N and gates nothing** — see "Readings taken" above.

### Coverage: this release adds 9 requirements, 4 reproducible and 5 audit-only

The headline moves `228 reproducible / 185 audit-only / 0 gap / 413 total` →
`232 reproducible / 190 audit-only / 0 gap / 422 total`. INSTR-01..04 are reproducible — each
break-tested this phase, anchored at `scripts/check-quality-harness.py#_selftest_defects` or
`#_selftest_reference_reads`, `rerun_by="battery-only"`. BASE-01, BASE-02, OBS-01, OBS-02 and
OBS-03 are audit-only: BASE-01/BASE-02 are readings barred from gating by the K-of-N discipline;
OBS-01's placement and wording clauses have zero `scripts/*.py` hits; OBS-02 and OBS-03 each
contain one break-tested-reproducible clause (`rollup_inversions`, `hop_arithmetic_mismatches`)
sitting beside one clause no registered gate reaches (the §6 roll-up residue, the Rival-step
gap) — one unchecked clause is sufficient to keep the row audit-only, per the same rule prior
milestones' rows state.

## [9.5.0] — 2026-09-20

Milestone release: **v9.5.0 PRAOR Adversarial Pass**. Phase 5 — the phase whose own text calls
itself *"the adversarial pass"* — now runs one, emits it in a contracted shape, and the Self-Audit
Gate can score it. Two phases: 47 registered and committed the wiring, 48 took the two readings it
left owing.

### The defect this closes

`{{TOOL:pre-mortem}}` appeared exactly twice in `shared/spine/SKILL-body.md` — the Step 0 routing
table, which routes *away* from the composer, and the Companion tools summary, which describes when
the technique would apply. No phase Operation, no exit criterion, no rubric criterion invoked it. So
Phase 5's adversarial pass was free-form weakest-link inspection by the same reasoning that built
the chains.

Measured before any edit, across 8 frozen live captures plus 2 root demos: **6/10 carried some
pre-mortem content and 3/10 satisfied all three shape columns**. A rigorous pre-mortem, a one-line
gesture and total silence scored identically, because Criterion 5's `Absent` band fires only when no
weak-link inspection happened at all — and a free-form paragraph satisfies it.

### Added

- **Phase 5 prescribes a structured adversarial technique**, chosen by what the conclusion is:
  pre-mortem for a plan or recommendation, headline inversion for a claim. The procedure is opened
  by a `${CLAUDE_PLUGIN_ROOT}`-anchored **Read**, not named through the `{{TOOL:}}` token — that
  token substitutes "the inlined pre-mortem procedure" and the procedure is not inlined, so the
  token would have instructed the agent to work from recollection, which is the defect being fixed.
- **A contracted adversarial-pass record** — past-tense premise, unfiltered cause list written
  before grouping, named clusters each citing the `Cn` or `GT-N` ids it bears on, and per cluster a
  named plan change or an explicitly accepted risk with a named mitigation. Emitted as process
  output before the Phase 5 verdict blocks, on the Assumption Audit scan table's precedent. **No
  seventh output section** — the fixed six-section shape is unchanged.
- **Criterion 5 can now band the three cases apart**: `Absent` when neither a record nor the
  `adversarial pass not applicable — [reason]` line appears, `Hand-wavy` when a record's clusters
  carry no disposition, `Rigorous` only when the record is complete. The `Absent` clause states in
  its own words that it is a *separate reading* from the existing stress-test clause, because a
  free-form weakest-link paragraph satisfies that one.
- **Phase 4 prescribes trade-off** when two or more viable options survive the ground truths,
  collapsing the result into a chain per `output-template.md` §4. Phase 4's exit criterion is
  deliberately unchanged — surviving options are conditional in a way an adversarial pass is not.
- **Three named viewpoints** required in cause generation, replacing pre-mortem step 3's
  group-facilitation question ("would I have suppressed this in a group?"), which costs a single
  model context and returns nothing.
- `scripts/measure-adversarial-pass.py` — an **unregistered** measurement tool. No battery `gate`
  line, no CI job; the battery stays at 23 by direct count.
- `tests/adversarial-firing-v9.5/` — five live captures of the wired body, with a provenance README.
  Deliberately **not** registered in `_FROZEN_PATHS` (D-20-C: registering before the readings are
  reviewed makes the first correction a frozen-evidence violation).

### Readings taken — observations, not gates

- **Firing rate, N = 5: present 5/5, shape-complete 5/5** over the five distinct plan-shaped
  catalog rows against the committed wired body. Per `docs/v8.7-constraint-teardown.md` §2 item 3
  this value gates nothing: at N=5 noise equals effect, evidenced by the S-P04 vector swinging
  2/5 → 0/5 → 2/5 with no source change. **Read it as "the prescription fired on every plan-shaped
  row in this sample", never as a rate that will hold.** It replaces an earlier N=1 result.
- **Routing-classifier drift: none** — all five classify `full-composer`. The predicted *outcome*
  held; the predicted *mechanism* did not. The CR-02 `_COMPOSER_FOCUS_CEILING` never had to act for
  pre-mortem, because `pre-mortem` does not fire as a technique at all: each capture matches 1 of
  its 9 markers, below `MIN_HEADER_HITS=2`. The barrier is that anti-masking constant. The ceiling
  *was* exercised, on `PR-P2`'s lone `fishbone` hit at 13 composer hits.

### Fixed

- The Phase 5 prescription's own citation claimed *"the two procedures state this same rule
  themselves"*. Only `inversion.md` does; `pre-mortem.md` contains zero occurrences of "inversion".
  A false claim about provenance, inside the clause asserting the rule was cited rather than
  authored. Corrected to name the one procedure that carries it. The residual it exposed —
  `pre-mortem.md` stating no inversion boundary while stating a trade-off and a five-whys one — is
  filed as backlog **999.130**, not fixed here.
- Three miscounts in this milestone's own evidence, each recorded as a dated erratum rather than
  silently patched: the capture population (`9` → `8`, with `PR-P1` double-counted), the cause-count
  list (seven values for six rows), and `PROJECT.md`'s self-contradictory "9 captures plus 2 demos"
  introducing a figure out of 10. All three were in *summaries* of tables that were themselves
  correct.
- The measurement instrument was corrected three times, the third found by the live reading rather
  than by inspection: `WINDOW_LINES = 30` produced a false negative on a fully compliant record
  whose dispositions began ~40 lines past the anchor, and in the other direction bled into output
  section 6 and counted its list items as causes. The window is now bounded by the next top-level
  heading — the boundary the output contract itself defines. The ten frozen baseline files still
  return **6/10 and 3/10** under it, unchanged across three differently-windowed instruments.

### Costs this release does not pay, and a ceiling it does not raise

Stated here rather than discovered later.

- **The turn budget is unpaid.** This release net-adds prescribed work to Phase 5, immediately
  upstream of the gate that `SKILL-body.md` says runs last and is therefore what gets dropped when
  the budget runs out. Backlog **B2/999.133** — cutting Step 0's "enumerate all eight" padding — is
  the intended payment and is deliberately out of scope. If gate truncation rises, B2 becomes a
  prerequisite rather than a neighbour.
- **Self-grading remains self-grading.** The same model runs the adversarial pass and scores it.
  This release raises the floor — the gate can now fail an omitted pass and a dispositionless one —
  and does **not** make the gate adversarial. No second grader was added.
- **Nothing here measures whether the pass produces useful findings when it fires.** Both readings
  measure whether it fires and whether an instrument still classifies correctly. Usefulness is not
  in this milestone's scope and no figure in it should be read as answering that.
- **Part of the no-drift result is luck.** The record is emitted under
  `## Adversarial pass (process output)`, which contains no literal "pre-mortem", so the heading
  marker never matches. A naming choice made for readability is doing load-bearing work it was not
  designed for, and renaming that heading could change the drift answer.

### Coverage: this release adds 18 requirements and zero reproducible rows

The headline moves `228 reproducible / 167 audit-only / 0 gap / 395 total` →
`228 reproducible / 185 audit-only / 0 gap / 413 total`. Every one of the 18 new rows is
**audit-only**. The reproducible count does not move at all, so the reproducible *fraction* falls
from 57.7% to 55.2%.

That is the honest state and it is worth naming rather than leaving in a tier column. Verified by
scanning every `scripts/*.py`: no registered gate asserts any of these 18 properties. The only hits
for their distinguishing literals are `check-traceability.py`, which merely quotes the requirement
text in the row itself, and `scripts/measure-adversarial-pass.py`, which is deliberately
unregistered — no battery entry, no CI job. HC-BOUND and HARN-01 read the Criterion 5 slice but
assert the Sound band's HIGH-confidence EXCEPT clauses, never the Absent and Hand-wavy bands this
release added. DUAL-04 enforces `shared/`↔generated byte-parity, never source-content correctness.

So the methodology change this release ships is guarded by **one-off audits, not by re-runnable
gates**. Phase 47 verified all 13 of its requirements by literal assertion against the emitted tree;
that is an audit, and it does not re-run. A future release that wanted these properties gated would
have to add controls for them — and this entry exists so that work is visible as outstanding rather
than assumed done.

### Accepted limitation

Two of the ten baseline files scored by the like-for-like check are untracked at the repository root
by a deliberate, committed decision (EVID-01, commit `707923c`). That reading therefore re-runs on a
tree holding them and **not on a fresh clone**. Recorded under D-48-C rather than closed, because
closing it would overturn a researched, cited and verified decision.

## [9.4.0] — 2026-09-20

Milestone release: **v9.4.0 Claim Correction and Gate Relaxation**. The milestone opened as
*Source-Literal Pinning* and was renamed at close. Its own pre-registered kill switch — PRE-2, the
marginal apparatus cost of a product edit, fixed at 6.8:1 at `c571ccf` before the first edit — read
**STOP** at the end of Phase 37, so Phase 38 (Anchor Derivation) never started and the verdict was
not re-taken to rescue it. Phase 39 was not started and returns to the backlog. The name now
describes what shipped rather than what was attempted; `docs/v9.4-source-literal-pin-relaxation.md`
holds the M3 record and its landing readings, including the STOP.

Phases 40–45 already shipped inside `[9.3.1]`, `[9.3.2]` and `[9.3.3]`. New in this release: Phase
46's exemplar corrections, and the Phase 36/37 apparatus work.

Closes backlog **999.124** and **999.126** as a **product change**: the shipped worked exemplars
(`shared/examples/*.md`, emitted to `first-principles/agents/references/examples/`) are brought
current and their Phase 44 gap-closure residuals corrected. Every figure was re-derived by hand
before it was written, and each restatement site moved with its origin.

Names the edited surfaces:

- [`self-application.md`](first-principles/agents/references/examples/self-application.md) — dated
  rather than re-authored (999.124). It now opens with an **As of this analysis** stamp naming
  2026-05-24 and commit `e5063b3`, disclosing that GT-6's wording was added later and describes a
  v8.17.3 tree, and closes with a re-measured Outcome postscript. All eighteen `878`-line sites and
  every chain are kept intact, so the analysis still reproduces against the tree it was written
  against; `git show e5063b3:first-principles/agents/first-principles.md | wc -l` returns 878, which
  makes the stamp's falsifiability offer real rather than decorative. Outcome check 2 states that
  both of its heading patterns matched **at `e5063b3`**, so its zero result against the current body
  reads as a measurement rather than a pattern that never matched; Outcome check 3 separates the
  seven live links from the one prose citation at body line 325 and publishes a second re-runnable
  command. GT-7's `.planning/REQUIREMENTS.md` citation is disclosed as never-trackable.
- [`software-systems.md`](first-principles/agents/references/examples/software-systems.md) — the
  runner reduction is bounded to its stated overhead, test-suite time is no longer called pipeline
  time, and the dead end and section 6 are made conditional (RF-05, RF-06, RF-10, RF-11). Section
  6's profiling precondition is separated from the branches it selects between, and the premise the
  5–10% runner cap silently assumed is named.
- [`estimate-fermi.md`](first-principles/agents/references/examples/estimate-fermi.md) — the
  "consistent with GT-5" claim is narrowed to what the figures support, the O&M reserve is
  propagated to every driver site, the installed-capital label is split from its O&M-inclusive
  figure, and the basis for widening the cycle-life bracket past its cited source is named
  (RF-07, RF-08, WR-01, WR-02, WR-04).
- [`science-engineering-2.md`](first-principles/agents/references/examples/science-engineering-2.md)
  — the 18 mm contact figure's actual origin is named instead of disclaimed, the figure is bound to
  its role in the GT-2? counter-figure, and the counter-figure sentence is unnested so its subject
  reaches its verb (RF-12, WR-06, IN-03).

**Apparatus.** `scripts/check-act-limb.py` now matches whitespace-flexibly throughout, and 21 of its
33 incidental sub-assertions are section-scoped rather than paragraph-scoped — every converted site's
originating defect proven to still fail by name, and the 11 sub-assertions that mutation testing
measured load-bearing kept on block scope. All 36 sub-assertions were classified by mutation
evidence, not judgement (25 incidental / 11 load-bearing), recorded in
`tests/pin-classification-v9.4/` and `tests/pin-conversion-v9.4/`. Refining the prose that carries
the methodology is correspondingly cheaper, though by how much is not claimed: PRE-2 read STOP.

The registered gate set is unchanged in this release — battery **23**, CI **19**, both by direct
count. The retirements that moved those totals from 26 and 23 shipped in `[9.3.1]`.

## [9.3.3] — 2026-09-18

Released as a patch ahead of milestone v9.4.0 (Source-Literal Pinning): it ships Phase 43 (backlog
999.54, 999.55, 999.58, 999.59, 999.60, 999.110, 999.114 and 999.122 IN-01) and Phase 44 (backlog
999.118) while Phases 36-39 remain open. Where the tree names "v9.4.0 Phase 43" or "v9.4.0 Phase
44", including the frozen artifact `tests/exemplar-rederivation-v9.4/`, that is the work's
provenance; it ships in this release. Phase 45 already shipped inside `[9.3.2]`.

Closes backlog **999.118** as a **product change**: the shipped worked exemplars
(`shared/examples/*.md`, emitted to `first-principles/agents/references/examples/`) are corrected
for hand-verified arithmetic, unit, basis and citation defects. Each corrected figure was
re-derived by hand, and every restatement site moved with its origin:

- `personal-general-2.md`: GT-6, both hops of chain C1 and chain C2 are corrected, the sensitivity
  claim is re-derived against the corrected gap, and §6 is re-banded to LOW.
- `personal-general.md`: the pre-tax/after-tax basis is disclosed, the percentage denominators are
  corrected, and the compensation figure is called "rent-adjusted" rather than "effective".
- `product-business.md`: GT-4 carries its `?` suffix, and the D-07 ceiling is applied to C1, C2 and
  §6. The break-even formula is annualised.
- `product-business-2.md`: the 41-of-240 distinct-account inference is stated as an upper bound.
- `software-systems.md`: the invalid "sufficient explanation" ground is replaced. The claim that the
  45-minute pipeline sets the two-deploys-a-day ceiling is withdrawn at every site that carried it
  (it contradicted the file's own corrected GT-3). The leadership quote and the fenced abandoned
  chain are kept.
- `science-engineering.md`: GT-2's derating is fixed narrowly. The four 1.8 kWh/day sites are split
  onto the two thresholds that actually govern them: 1.60 (battery-limited) and 1.76
  (panel-limited).
- `science-engineering-2.md`: the missing Hertz contact geometry is supplied and disclosed as
  back-solved, the circular confirmation is withdrawn, the counter-figure is narrowed to 0.208 mm
  at the stated 70 mm inner-race radius, and §6 is banded MEDIUM.
- `estimate-fermi.md`: the bracket is re-derived from its own stated $5-10/kWh O&M range.

`self-application.md` and the frozen `tests/adversarial-corpus-v9.0/` copies are byte-unchanged:
the corpus is frozen evidence, and `self-application.md`'s staleness is filed as backlog 999.124.
The hand re-derivations, with two dated append-only errata, are recorded in
`tests/exemplar-rederivation-v9.4/README.md`, now registered in `_FROZEN_PATHS`. CONF-GATE's two
D-08 mutation needles were re-transcribed from the corrected `personal-general.md` text. The
conformance baseline's `MEASUREMENT_DATE` is bumped so the published readings carry their own
date.

Closes the Phase 43 backlog entries as **product-tier prose corrections**, each a sentence on a
published surface that did not read true against the tree:

- `docs/README.md` no longer publishes a false matrix-row count for
  `whole-system-remeasure-verdict.md`; it points at the re-derivation instead (999.54, with the
  CONF-13 ledger re-pinned). The `[9.0.0]` CR-03 disclosure now names both occurrences (999.58).
- `[9.0.0]`'s citations of gitignored `.planning/` paths state that status (999.59). Its CR-01 and
  CR-02 bullets are past-tensed where a later phase falsified the live comparison, with dated
  correction notes.
- `CLAUDE.md` § Review protocol names the vendored reviewer's tool set as a dated reading rather
  than a standing fact, and drops the stale "this phase" framing (999.60). Its CR-05 counterexample
  names the `docs/` prose edit and the glob it defeats (999.55).
- `docs/requirements-traceability.md`: RR-114-01's two v8.0-era sites carry a dated annotation
  pointing at the v8.5 0/5 reading (999.110), and headline-history row 18 names `rerun_by` for
  RIGOR-06 (999.114).
- `scripts/report-conformance.py`'s two generated sentences agree in number, which regenerates
  `docs/conformance-baseline.md` (999.122 IN-01).

No gate was added or retired, and the battery and CI totals are unchanged; see
[`CLAUDE.md`](CLAUDE.md) § CI gates.

## [9.3.2] — 2026-09-16

Amended on 2026-09-17, before publication, to restate the confidence-line rule below; the heading
keeps the original release date.

Released as a patch ahead of milestone v9.4.0 (Source-Literal Pinning): it ships Phase 42
(backlog 999.119) and Phase 41 (backlog 999.120) while Phases 36-39 remain open. Where the tree
names "v9.4.0 Phase 41" or "v9.4.0 Phase 42" — including the record's own phase directories —
that is the work's provenance; it ships in this release.

Closes backlog **999.119** as a **product change**: a derivation chain is now rated no higher than
the lowest-rated chain its head cites — the unverified-input rule (D-07)'s new transitivity ceiling.
The comparison is against the stated confidence label of each chain named on the head line, the line
before the first `→`. The rule is a ceiling that bounds a rating from above; it is never a reason to
rate a chain HIGH. A chain rated MEDIUM under a validation-rubric exception still caps the chains
that cite it. A MEDIUM or LOW confidence line explains only its own chain's rating, so its validity
never depends on how far away a cap originates. It names each unverified ground truth with the
verification that would remove it as a cause of the downgrade, and names each chain on its head
rated below HIGH, which it need not re-explain, since the cited chain's own confidence line carries
the explanation. For each downgrade cause belonging to the chain itself, such as a weak inference
step or an absent-fails derivation, the line says what would remove it as a cause of the downgrade
or gives a reason no verification path exists: for an absent-fails derivation, the rubric's
absent-fails exception, or an explicit account of why no available evidence settles that cause. The
absent-fails exception is the only exception that can stand in for a verification path, and
"speculative" is never such a reason. A speculative chain that another chain cites is load-bearing,
so the rubric's speculative-chain exception no longer covers it and the cited chain's own confidence
line states its verification path; a speculative chain with no verification path is not cited on
another chain's head, and stays speculative or moves to the Abandoned Reasoning section.

Names the edited surfaces:
- [`output-template.md`](first-principles/agents/references/output-template.md), the
  unverified-input rule (D-07), the §4 confidence placeholder, the §5 list of abandonment reasons
  and the §6 Conclusion confidence note;
- [`validation-rubric.md`](first-principles/agents/references/validation-rubric.md), Validate
  criterion and its exceptions summary: the ceiling in the Rigorous band and new banded violations
  in the Sound band; Rigorous requires, and Sound bands the omission of, naming each cited chain
  rated below HIGH; Sound also bands a confidence line that omits a downgrade cause of its own
  chain, or gives one with neither what would remove it nor a permitted no-path reason, and a
  chain that cites a speculative chain with no verification path; and the speculative-chain
  exception is narrowed, so a cited chain no longer carries it and a speculative chain with no
  verification path is not cited;
- the agent body's unverified-input notation, which gains the ceiling, now asks for the
  verification that would remove an unverified input as a cause of the downgrade, and deliberately
  keeps its existing "depending on" wording while saying that the explanation belongs on the line
  that rests on the unverified input directly, which a citing chain names and need not re-explain,
  with the template carrying the full statement, and its self-audit template-read paragraph, which
  now says the naming requirement covers inherited chains;
- the `/reason-upward` skill, which now states the unverified-input rule (D-07) inline where it
  previously only named it, defining in place the absent-fails exception, the only exception that
  can stand in for a verification path there.

The agent's reference tree carries no separate `reason-upward` file of its own, so the agent
reaches the rule through its body and the `output-template.md` link the body already carries — not
through a second generated reference sibling.

Evidence, reported as an observation:
[`tests/confidence-transitivity-v9.4/`](tests/confidence-transitivity-v9.4/README.md) holds five
live captures of one purpose-built prompt taken before the change and five after. A qualifying
chain — one whose head cites only MEDIUM chains and no unverified ground truth — was rated MEDIUM
or lower in K_before=0 of the Q_before=0 before-leg captures that contained one, and in K_after=0
of the Q_after=0 after-leg captures that contained one; every one of the five captures in each leg
contained no qualifying chain. The frozen v9.2.1 triage capture's single inversion (a HIGH decision
chain over three MEDIUM chains) stays the standing before-reading. Neither leg reproduced the
qualifying shape across five fresh generations, so this after-leg reading has no non-zero
before-leg base to compare against and no ratio comparison is possible in either direction. The
finding is scoped to what five fresh generations per side did not reproduce, and it neither
confirms nor refutes the ceiling clause's live effect. Captures on both sides name inherited MEDIUM
chains in their confidence lines, so that behaviour does not distinguish them. Separately,
`detect_defects` flags the triage capture's decision chain as a confidence inversion — the
violation the new clause describes — which checks the instrument against that fixture and says
nothing about the clause. This is a recorded observation at five captures per leg, not a gate.

The broader measure moved: `confidence_inversions` read nonzero in 2/5 captures before the change
and 0/5 after, each before-side case a MEDIUM chain citing a LOW chain — a shape the
qualifying-chain count excludes by design. That movement is an observation at N=5, where noise can
equal effect; it is not a gate, and it cannot be attributed to the change with confidence.

The after-side captures were taken before the wording-agreement edits that also ship in this
release. The Validate criterion's Rigorous band requires, and its Sound band bands the omission of,
naming each cited chain rated below HIGH, and the agent body's template-read paragraph now says the
template's naming requirement covers inherited chains. Each confidence line explains only its own
chain's rating: a cited chain is named there and explained on its own line, and each downgrade cause
of the chain itself gets what would remove it or a reason no verification path exists. That reason
is, for an absent-fails derivation, the absent-fails exception, which the template and the rubric's
Rigorous band name as the rubric's absent-fails clause and `/reason-upward`, which carries no
rubric, defines in place, or an explicit account of why no available evidence settles that cause. No
other exception can stand in for a verification path: the rubric's speculative-chain exception no
longer covers a chain that another chain cites, and a speculative chain with no verification path is
not cited. Those edits were not live-captured. The fixture README carries a dated erratum correcting
its own account of the readings.

No gate was added or registered. See [`CLAUDE.md`](CLAUDE.md) § CI gates for the current battery,
CI and coverage-headline totals — none of them moved and none is restated here.

Closes backlog **999.120** as an **apparatus change**: `detect_defects`
(`scripts/check-quality-harness.py`) gains a confidence dimension and a self-audit band census.
The claim-audience is the measurement instrument, not a plugin user.

`detect_defects` reads a chain block's own confidence label in exactly three shapes: on the
heading line, a parenthetical opening with a band word (for example `*(HIGH)*` or
`*(Confidence: HIGH — gloss)*`); on the heading line, a `Confidence:` label carrying the band
word, whether inside a parenthetical, inside the bold heading span, or after it; or, failing
both, a trailing line beginning `**Confidence:**`. These are the shapes found in the frozen live
captures and the shipped worked examples. A label in any other shape — a blockquoted marker
line or a list-item marker line, for example — is counted under `confidence_unparsed` rather than
read; `docs/data/conformance.json`'s `live_conformance.rows` carries the per-run reading. A
hyphenated compound label such as `Medium-high` is currently read by its first word.
`detect_defects` reports the reading across the new `high_conf_chains`,
`high_conf_unverified_head`, `confidence_inversions` and `confidence_unparsed` columns. An
unparsable label is counted under its own column rather than read as a clean zero.
`_SELFAUDIT_CONTRADICTIONS` gains an entry for the Validate criterion: a Rigorous self-report next
to a nonzero confidence-defect reading now counts as a self-audit disagreement, the same way it
already does for the Challenge Assumptions, Reason Upward and Conclusion-to-Ground-Truth
Traceability criteria. The new `selfaudit_bands_parsed` and `selfaudit_offvocab_bands` columns
make a `selfaudit_disagreements` zero readable — distinguishing "no criterion band was even
parsed" and "a band word outside the vocabulary was reported as its own finding" from genuine
agreement, over a widened set of the band-heading shapes the shipped analyses actually emit. A
leading acronym or ground-truth id in the prose right after a criterion heading is not read as a
band word.

`scripts/report-conformance.py` classifies `detect_defects`' provenance and measured-schema
columns by name rather than by position, so this widening did not require a second, parallel
positional literal to stay in sync by hand.

The after-leg evidence is a newly frozen fixture,
[`tests/reference-reads-v9.2.2/`](tests/reference-reads-v9.2.2/README.md), captured from a live
run and read against a pre-registered table of expected readings before any of this widening
existed.

Claim-surface correction: `detect_defects`' previously-pinned extractors are unchanged, but its
own column set is not "unmodified" — prose across the repository that called the detector
unmodified without qualification has been corrected to name the distinction.

No gate was added or registered; the work stays inside the existing self-test. No frozen TSV was
rewritten. See [`CLAUDE.md`](CLAUDE.md) § CI gates for the current battery, CI and
coverage-headline totals — none of them moved and none is restated here.

## [9.3.1] — 2026-09-16

Released as a patch ahead of milestone v9.4.0 (Source-Literal Pinning): this is that milestone's
Phase 40, shipped on its own while Phases 36–39 remain open. Where the tree names "v9.4.0
Phase 40" — including the record's own filename, `docs/v9.4-gate-retirement.md` — that is the
work's provenance; it ships in this release.

Closes backlog **999.104**, **999.105**, **999.106**, **999.107**, **999.108** and **999.109**,
each re-run against its own named check in its post-phase form at phase close, and resolves
**999.71** as moot. See
[`docs/v9.4-gate-retirement.md`](docs/v9.4-gate-retirement.md) for the measured evidence behind
every item and [`CLAUDE.md`](CLAUDE.md) § CI gates for the current battery, CI and coverage-headline
totals — neither is restated here.

This is an **apparatus change**: VAL-04 (4-gram trigger-collision scan), VAL-05 (2,000-character
description budget) and COLLIDE-01 (dual-install name-collision scan) are retired outright;
PROV-GUARD is relaxed from a CI job plus a battery live leg to a battery-only self-test;
`scripts/check-body-budget.py` and `scripts/census-delta-vectors.py` are deleted, neither having
ever been a registered gate. Each retirement's own measured mutation evidence — that the retired
check could not fail for a real reason — is in the record above; none of it changes what the agent
does.

Product-tier corrections landed alongside the apparatus change: `README.md`'s pre-commit hook
sentence, the skill-listing description-ceiling sentences in `CLAUDE.md` and
`docs/DEVELOPMENT.md`, the name-invariant enforcement row in `docs/CONFIGURATION.md`, and
PROV-GUARD's stated scope in `docs/requirements-traceability.md` all now describe what the shipped
apparatus actually does rather than a claim it never enforced.

REG-GUARD gains a new `disable-model-invocation` value assertion — an assertion inside an existing,
already-registered gate, not a new one — succeeding VAL-04's retired proxy check.

The counting rule (D-D) is amended: a battery or CI total may now fall for a gate a successor
retirement record names by name, rather than staying pinned to a fixed pair of digits. See
`docs/v9.4-gate-retirement.md` §4.

The phase's code review returned five product-tier findings (CR-01, CR-02, WR-01..WR-03) and one
apparatus-tier warning (WR-04), all fixed before release in `404dd69`, `e6faa31`, `8dd2442`,
`41f13ee`, `00dc8a2` and `1774596`: stale battery totals in `CLAUDE.md` and `docs/README.md` now
point at the generated total; `docs/ARCHITECTURE.md`'s battery chain gains VAL-05's missing
`24 → 23` step (with two added "NOT A COUNT CLAIM" exemption-ledger entries, its bound raised from
20 to 22); `docs/CONFIGURATION.md` lists all five pre-commit gates; the retirement record's
`_skill_io` importer count is corrected in place; and REG-GUARD's new assertion accepts only the
literal spelling `true`.

## [9.3.0] — 2026-09-14

Closes backlog **999.93** through **999.100** (the Trace Atlas milestone's own eight entries),
**999.101** (folded in as REL-24, D-01) and **999.102** (already resolved earlier in this
milestone by Phase 32.1, `eaf221b`) — each determination re-run against that entry's own named
check at `522c873`, and all ten read closed (999.100 with the residual disclosed under Known
limitations below). Five further entries carrying a same-window resolved
date — **999.36, 999.39, 999.56, 999.67, 999.78** — were confirmed closed by commits from earlier
milestones (v9.0.0/v9.2.1); named here only for completeness of the date-window search, none is
this milestone's own work.

This is an **apparatus milestone**, taken ahead of the apparatus-cost pivot (now v9.4.0): all
eight entries land in the matrix schema and its checking scripts, not in methodology text an agent
reads. **REL-24 is the one exception and this release's one change to what the agent is told** —
two sentences in `shared/spine/SKILL-body.md`'s failure-path prose, corrected under backlog
999.101.

Requirement groups, by ID: schema and statements (**SCHEMA-01, SCHEMA-02, STMT-01, STMT-02**,
999.96/999.100); row registration and residuals (**ROWS-01..05, RESID-01, RESID-02**,
999.93/999.94/999.95); reproducible-tier honesty and anchors (**TIER-01..04, ANCH-01, ANCH-02**,
999.97/999.98/999.99); release (**REL-19..REL-24**).

The coverage headline moved `239/132/0/371` (239 reproducible / 132 audit-only / 0 gap / 371 total)
to `244/151/0/395` (244 reproducible / 151 audit-only / 0 gap / 395 total) — 24 new rows registered
through `_rows_v93()`, swept across every covered surface by `HEADLINE-LOCK`'s mechanism, never by
hand — then to `243/152/0/395` (243 reproducible / 152 audit-only / 0 gap / 395 total) when the
phase's code review re-tiered TIER-03 audit-only (relabelling a live/manual row `battery-only`
stays green at every gate), in a second swept move — and to `240/155/0/395` (240 reproducible /
155 audit-only / 0 gap / 395 total) when the same review re-tiered SCHEMA-01, STMT-01 and ANCH-01
audit-only (each statement carries a clause no registered gate re-runs), in a third.

The battery registration count and the CI job count are unchanged from this milestone's own
baseline: by direct count through `scripts/check-registration.py`'s own parser, both at `fda29cc`
(the pre-registered milestone base) and at this phase's own base `3c0fed0`, and again after every
commit in between. Read the current totals from `CLAUDE.md`'s generated gate-table sentence
rather than from a digit restated here.

`[9.2.3]`, `[9.2.4]` and `[9.3.0]` were none of them published on their own — all three reach an
installed session together, whenever that install happens; this entry assumes no date for it.

A surfaces value, a battery-only marker and a live/manual label are hand-assigned classifications the matrix states, not measurements it proves.

### Added

- **Matrix schema — surfaces and statements (SCHEMA-01, SCHEMA-02, STMT-01, STMT-02; 999.96,
  999.100).** `MatrixRow` carries a `surfaces` field (skill slugs, `agent`, or `apparatus`),
  back-filled across every `_rows_v*()` batch and emitted into `docs/data/matrix.json`;
  `docs/requirements-matrix.md` carries a generated per-skill row count, with all 14 shipped skill
  slugs named by at least one row or recorded under its generated `### Uncovered` heading. Every
  row carries a non-empty one-line statement or the literal marker `statement unrecoverable`, and
  every one of the 395 rows now does. **Disclosed limits —** a fabricated but well-formed
  archive-sourced statement stays green at every gate that could plausibly read it (confirmed by a
  live break test this phase); archive fidelity is locally re-readable, never CI-checked.
- **Row registration and residuals (ROWS-01..05, RESID-01, RESID-02; 999.93, 999.94, 999.95).**
  Every v8.19, v8.20 and v8.21 requirement is now a matrix row (`_rows_v819()`, `_rows_v820()`,
  `_rows_v821()`), no registered gate's row count reads zero, and the two ACCEPTED-FINAL Step 0
  residuals (RR-108-04, RR-108-05) carry `residual/` rows. **Disclosed limits —** the
  every-registered-gate-is-cited claim, the docstring tier-justification prose, and a
  milestone-naming edit to the headline-history table are none of them re-run by any registered
  gate — each confirmed by a live mutate-and-restore break test, not merely asserted: re-pointing
  GATE-01's two citing rows away from `scripts/check-agent.py` (its citation count reads zero),
  deleting the HC-04 audit-only justification paragraph from `_rows_v819()`'s docstring, and
  redacting v8.19/v8.20/v8.21 from headline-history row 17 each left
  `scripts/check-traceability.py --self-test` green.
- **Release mechanics (REL-19..REL-23).** All 17 version stamps bumped to `9.3.0` in one commit
  (`51b3830`) carrying the body fix (`9e582cb`) to installed copies; `_rows_v93()` registered and
  wired into `build_matrix_rows()` (`522c873`), sweeping the headline in the same commit. No new
  `-ROWS` sentinel was added for `_rows_v93()` — a **LEVEL** determination, written into the
  function's own docstring: the batch stays inside TRACE-03's existing ROW-FIELDS and
  HEADLINE-LOCK legs, matching the standing pattern Phase 33 already declined a sentinel under.
  **Disclosed limits —** a tier swap between two `v9.3` rows that holds the tier counts constant,
  or a statement edit `emit` then regenerates, would pass both legs — a named residual, not closed.

### Changed

- **Reproducible-tier honesty and self-test anchors (TIER-01..04, ANCH-01, ANCH-02; 999.97,
  999.98, 999.99).** Every non-gate-artifact reproducible row now carries an explicit
  `rerun_by="live-manual"` label, and every row evidenced by `scripts/check-quality-harness.py`
  carries `rerun_by="battery-only"` — **999.97 is a re-point-and-label, not a tier split (D-T3):
  the headline's reproducible/audit-only shape is unchanged by this move.** Self-test anchors,
  read at `fda29cc` → phase base `3c0fed0` → `522c873`: anchored 35 of 229 → 52 of 239 → 55 of 244
  reproducible rows, call-checked 25 of 229 → 40 of 239 → 43 of 244. This phase's own movement is
  therefore 52 → 55 anchored and 40 → 43 call-checked; after the code review's re-tiers
  (`67c4cbe`) the two counts read 53 and 41 of 240. The anchor work spans three renamed scripts
  (`check-loop-closure.py`, `check-act-limb.py`, `check-registration.py`). **Disclosed limits —** a `rerun_by` label is a
  hand-assigned classification the matrix states, not a measurement it proves; a row could carry
  `live-manual` or `battery-only` incorrectly and no gate would catch it.

### Fixed

- **REL-24 — the agent body's failure-path prose, and this CHANGELOG (999.101, IN-01..IN-03).**
  The backstop in `shared/spine/SKILL-body.md` no longer tells a reader to assemble a document
  from "the section summaries below" — no such section summary exists at that position. It now
  names the six sections under `## Output format` by their own heading, and its incomplete-step
  clause names each of the closure ledger, the self-audit scan and the Self-Audit Gate
  individually, pairing each with a real cause (turns exhausted, or a named reference that could
  not be read), rather than a singular "which one." The developer selected the wider of two
  drafted scopes (**option-all**): all three mapped `section summaries` sites are fixed, not only
  the two IN-01/IN-02 sentences 999.101 originally named, taking the whitespace-flexible count to
  0 in both `shared/spine/SKILL-body.md` and the generated agent body. The third site is the
  template-read justification that `[9.2.4]`'s WR-05 (`38dcfbe`) last narrowed to what the body
  lacks: option-all re-points its phantom referent at the six-section document assembled without
  the template read, and carries WR-05's narrowed claim — the trailing `**Confidence:**` field and
  D-07's naming requirement are absent, the rating floor is not — over unchanged. Separately (IN-03), the
  released `[9.2.2]`, `[9.2.3]` and `[9.2.4]` entries above are corrected in place: each pointer at
  a local-only, git-ignored planning record is replaced by its own verbatim claim or dropped and
  named by backlog ID only, every remaining line-number citation is anchored to the release commit
  that carries it, and every battery/CI tally is anchored the same way — the count of such pointers
  across those three entries now reads 0, down from 5. **Disclosed limits —** obedience to either failure-path
  sentence stays with backlog 999.89; presence is checkable, obedience is not.

### Known limitations

- **999.100's statement-fidelity residual.** All 24 new `v9.3` rows classify `"archive"` and cite
  an archive file (`v9.3.0-REQUIREMENTS.md`) that does not exist until `/bm:complete-milestone`
  runs; the fidelity reading (`statements matching no cited source text`) will read 24, not 0,
  until that archive is created. Expected and time-bound, not a defect (Phase 32.1 D-02).
- **The older `[9.0.0]`–`[9.1.0]` CHANGELOG pointers are not swept.** Four lines citing an
  untracked, local-only planning path stay byte-identical, anchored at `3c0fed0`: lines 462, 578,
  591, 1339 (D-03 scopes IN-03's fix to `[9.2.2]`/`[9.2.3]`/`[9.2.4]` only).
- **`[9.2.3]` (`154644e`) and `[9.2.4]` (`fda29cc`) are released but untagged.** Retro-tagging both
  is left to `/bm:complete-milestone`.
- **REL-23, recurrence not compliance.** Reading 1 of all eight `rederive.py` subcommands was
  taken after `522c873` (the last commit touching `scripts/check-traceability.py` at the time);
  every difference from the phase-base reading was explained, none filed to backlog. Reading 2 is
  taken after this entry's own commit and published, whatever it reads, in the dated release
  readings section of the requirements traceability document, by the record-only commit that
  follows this one.

## [9.2.4] — 2026-09-12

Closes the five product-tier warnings (**WR-01..WR-05**) that 999.92's phase code review raised
against `[9.2.3]`. `[9.2.3]` was never published on its own; both releases reach an installed
session together. No file under `scripts/` or `tests/` changed and no pinned body sentence was
edited, so the coverage headline and the gate totals are unchanged — read them from `CLAUDE.md`'s
generated gate-table sentence rather than from a digit restated here.

### Fixed

- **WR-01 — Phase 5 Operation no longer orders the criteria applied at that step**
  (`28113d1`). `[9.2.3]` deferred the rubric *read* to the Self-Audit Gate but left "apply them"
  in place, so the only compliant reading was to score from recollection — the failure the rubric
  imperative names. The sentence now defers the *application* as well: the rubric is opened once,
  and its criteria applied once, at the Self-Audit Gate, immediately after that read.
- **WR-02 — the failed-rubric-read case is carved out of the six-verdict-block imperative**
  (`4084e4e`). "Emit the Self-Audit Gate's six verdict blocks … regardless of what other scoring
  instrument the analysis contains" followed the new "emit no verdict blocks" failure clause with no
  exception. It now ends: unless the rubric read failed, in which case no verdict block is emitted,
  neither the Validate/Fix/Repeat loop nor any Absent-verdict route runs, and the failed read is
  disclosed.
- **WR-05 — the template imperative's justification narrowed to what the body lacks**
  (`38dcfbe`). The paragraph claimed the body did not carry the D-07 rating floor; the unverified
  input notation does. It now names only what is actually absent: the trailing `**Confidence:**`
  field and D-07's requirement that a MEDIUM or LOW line name the `GT-N?` input behind it. This
  adds one line, so every later body line moves down by one — the line numbers in `[9.2.3]`
  describe `154644e`.
- **WR-03, WR-04 — `[9.2.3]` corrected in place** (`31ccb64`, `c442975`). Its claim that
  verdict-block vocabulary "can only have come from an actual read" was false: three other linked
  references carry those tokens, so only a `Read` of `references/validation-rubric.md` is evidence
  of the rubric read. Its "confirmed referents" list named an earlier draft's referents, not the
  shipped sentence's. The same evidence bound is recorded on backlog 999.89, whose census it
  constrains.

### Known limitations

- **WR-01, WR-02 and WR-05 change what the agent is instructed to do.** Gates confirm the text is
  present and well-formed; they cannot confirm a run obeys it. The *after* reading remains backlog
  **999.89**. Presence is checkable, obedience is not.
- **The review's three info findings are not addressed by this release:** "the section summaries
  below" has no section summary below it (IN-01); the backstop names which step did not complete
  but not why, so a failed rubric read reads like turn exhaustion (IN-02); and `[9.2.3]` pointed
  readers at a local-only, git-ignored planning record for its enumerations (IN-03) — corrected in
  place by `[9.3.0]`.

## [9.2.3] — 2026-09-12

Closes backlog **999.92** (Priority-order #1, the Self-Audit Gate half of R1) and 999.88 review
**WR-01**. The Self-Audit Gate's scoring vocabulary — the five tokens `Rigorous`, `Sound`,
`Hand-wavy`, `Band:` and `Quoted span` — is the larger half of R1's finding: nothing instructed the
agent to open `validation-rubric.md`, so every verdict block was scored against criteria the agent
re-authored from recollection. This release makes that read fire, and closes the failure-disclosure
gap WR-01 found in 999.88's own template imperative. No matrix rows are registered by this release
(no requirement IDs are mapped to this phase), so the coverage headline is unchanged at `229
reproducible / 116 audit-only / 0 gap / 345 total`, and the firewall battery tally and CI job
count are unchanged at **26/26** (24 `gate`/`gate_prereq` call sites plus 2 inline checks) and
**23** respectively — both established by direct count through `scripts/check-registration.py`'s
own parser at `154644e`.

**The bound this release ships under, now covering two read imperatives.** It shows both
imperatives are *present*. It shows nothing about a run *obeying* either of them. The *after*
reading for both is backlog **999.89**, whose census must also count `Read` of
`references/validation-rubric.md` now — that dependency is recorded against backlog 999.89, not
built here. Restated verbatim, on one line:
**presence is checkable, obedience is not.**

### Added

- **Read imperative for the Self-Audit Gate's rubric — 999.92** (`7c31c886d2bc0d673fd2173865b0941f931a7712`).
  One paragraph in `shared/spine/SKILL-body.md` (line 311), emitted through `sync-content.py` to
  `first-principles/agents/first-principles.md` (line 358). It names `Read`; fires once, after the
  self-audit scan is emitted and before the first verdict block — the rubric's own text states the
  scan itself "is not performed here", so the read governs scoring, not the scan's construction. Its
  failure sentence, paired in the same commit: "If that read fails, do not score from recollection:
  emit no verdict blocks, and disclose that the Self-Audit Gate did not run under the rule that
  closes this section." The Phase 5 Operation site (`shared/spine/SKILL-body.md:175`, emitted
  `:222`) gained a tool-free pointer sentence deferring to this read, so the imperative still fires
  exactly once per analysis. This phase deliberately declined 999.88's own precedent of naming its
  template's tokens: the five rubric-only tokens still read **0** in the body on both surfaces.
  That zero bounds what the body itself supplies, and nothing more: three other references the
  body links carry the same vocabulary — `examples/ishikawa-fishbone.md` all five tokens,
  `examples/composed-inversion-second-order.md` every token but `Quoted span`, and
  `assumption-taxonomy.md` `Hand-wavy` — so a verdict-block token in a live run's output is not
  evidence of the rubric read; only a `Read` `tool_use` of `references/validation-rubric.md` is.
  Every referent the shipped justification sentence cites resolves in
  `shared/spine/references/validation-rubric.md`: the scoring scale (`## Scoring Model`), the
  Absent verdict (that section's **Absent** level and its **Gate:** rule), the two conditions that
  clear the gate (`## How to Apply This Gate`'s two numbered conditions, restated as the **Pass:**
  line under `## Scoring Model`), and the fields a verdict block carries (`## Verdict Block
  Format`). This list was re-confirmed at the phase's code review (WR-04), which found that the
  record first published here named an earlier draft's referents instead.

### Fixed

- **WR-01 — the template imperative's failure-disclosure clause; the backstop widened**
  (`8d2ffb44b0b86d498b2fe517f7556076937196da`). 999.88's own `output-template.md` imperative
  (`shared/spine/SKILL-body.md:194`) shipped with no paired failure clause. It now carries one:
  "If that read fails, still assemble the document from the section summaries below, and disclose
  the failed template read under the rule that closes 'Before presenting conclusions'." The shared
  backstop sentence following the pinned `_BODY_DONOTPRESENT_AMENDED` sentence was widened in the
  same commit from its stale two-item "either" (a leftover from a two-item pre-amendment form) to
  cover all three pinned items plus a failed template read, naming that failure distinctly as "a
  document assembled from the section summaries alone" so a reader can tell a skipped gate from a
  skipped template read. The pinned sentence itself stayed byte-intact throughout.

### Changed

- **Read-imperative census, both surfaces.** Read imperatives in the agent body directed at a
  file, each naming its tool: **2 at `da59f3e`, 3 at `154644e`**, on both
  `shared/spine/SKILL-body.md` (lines 145, 194, 311, all at `154644e`) and
  `first-principles/agents/first-principles.md` (lines 192, 241, 358, all at `154644e`). A bare
  integer does not satisfy this by the agent body's own Phase 3 rule; each of the six qualifying
  sentences names its tool (`Read`) explicitly at the cited line, confirmed by direct read of both
  files at `154644e`.

### Known limitations

- **The new imperative has no paired failure-disclosure clause** (`[9.2.2]`'s Known limitations)
  is **closed by this release** — both this phase's rubric imperative and 999.88's template
  imperative now carry one, and the shared backstop covers both plus the ledger/scan/gate triad.
- **Nothing pins any of five unpinned product spans** shipped by this phase (the rubric imperative,
  its failure clause, the site-2 pointer, the WR-01 clause, and the widened backstop). The
  REACH-or-LEVEL determination — REACH, permitted, declined — is recorded against backlog 999.91
  (widened by this release rather than filing a new sibling entry). A skipped Self-Audit Gate's
  conclusions are still presented, under the top-of-response
  disclosure that they are unaudited — no confidence cap is introduced by this release.
- **No emitted artifact can only be produced by having opened `output-template.md`**, unchanged.
  Filed as backlog **999.90**, product tier.
- **No live run was taken by this release**, so obedience is unverified. Backlog **999.89** owns
  the *after* reading for both this phase's rubric imperative and 999.88's template imperative; its
  goal is amended, not yet built.

## [9.2.2] — 2026-09-12

Closes backlog **999.88**: the agent body referenced `output-template.md` four times and
instructed nobody to open it. The template now carries a read imperative in Phase 3's voice —
naming its tool, placed ahead of the emission rather than beside it — and the run's *before*
reading is frozen as tracked evidence first. No matrix rows are registered by this release: all
three plans carry `requirements: []`, so the coverage headline is unchanged at `229 reproducible /
116 audit-only / 0 gap / 345 total`. The firewall battery tally is unchanged at **26/26** and the
CI job count unchanged at **23**, both established by direct count through
`scripts/check-registration.py`'s own parser at `da59f3e`, rather than the battery's `GREEN` line.

**The bound this release ships under, stated rather than implied.** It shows the imperative is
*present*. It shows nothing about a run *obeying* it. The *after* reading — a `reference_reads`
census over a live capture — is filed as backlog **999.89** and is not in this release. Restated
verbatim, on one line: **presence is checkable, obedience is not.**

### Added

- **Read imperative for the output template — 999.88** (`956d033`). One paragraph in
  `shared/spine/SKILL-body.md` (line 194), emitted through `sync-content.py` to
  `first-principles/agents/first-principles.md` (line 241). It names `Read`, fires once
  immediately before emission, and justifies itself by what the body's own inlined section
  summaries *omit*: the `**Confidence:**` field the template requires at the end of every
  Derivation Chain's conclusion block (§4) and again at the end of the Conclusion section (§6),
  and the `Unverified input rule (D-07)` (§4) that forces that field to MEDIUM or LOW whenever a
  chain rests on a `GT-N?` input. Both referents were confirmed present in
  `shared/spine/references/output-template.md` (lines 332-335 and 369) and confirmed absent from
  the body's summaries, before the wording was fixed. The body's `### Turn discipline` rule —
  *"Spend turns on what advances a named artifact"* — is resolved by placement plus an in-sentence
  carve-out naming the signed-off analysis as that artifact, not by exempting the new instruction
  from the rule.
- **Frozen capture fixture — 999.88** (`4bd08ee`). `tests/reference-reads-v9.2.1/` — six files:
  the prompt catalog, the raw `DEMO-TRIAGE.jsonl` capture, the extracted analysis, two detector
  readings, and a chain-of-custody README — registered as the 24th `_FROZEN_PATHS` entry. The
  five copied files are proven byte-identical to their session-scratchpad originals by `cmp` and
  `sha256sum`. The `tool_use` census re-derived from the *frozen* copy, not the scratchpad, reads
  **WebFetch 3, Agent 1, Skill 1, ToolSearch 1, Bash 1, and zero `Read`/`Grep`/`Glob` calls** —
  the reading that made 999.88 a real defect rather than a suspected one. The directory keeps its
  `v9.2.1` name: it is named for the plugin version at freeze time, and `FROZEN-EVIDENCE` blocks
  renaming it. **Disclosed limits —** the `_FROZEN_PATHS` registration is not a new gate. It
  extends an existing inline check's array, which increments the battery tally once regardless of
  array length; the README states this in writing so the registration is not later mistaken for
  coverage.

### Changed

- **Read-imperative census, both surfaces.** Read imperatives in the agent body directed at a
  file, each naming its tool: **1 at `3c3ed42`, 2 at `da59f3e`**, on both
  `shared/spine/SKILL-body.md` (lines 145, 194, both at `da59f3e`) and
  `first-principles/agents/first-principles.md` (lines 192, 241, both at `da59f3e`). The baseline
  was re-derived at review from `git show 3c3ed42:shared/spine/SKILL-body.md`, not carried forward
  from a plan's claim. A bare integer does not satisfy this by the agent body's own Phase 3 rule;
  each of the four qualifying sentences names its tool (`Read`) explicitly at the cited line,
  confirmed by direct read of both files at `da59f3e`.

### Known limitations

- **The new imperative has no paired failure-disclosure clause** (product tier, warning, 0
  blocking — phase-999.88 review WR-01). The body's *other* file-directed read imperative (Phase
  3's) pairs with an explicit failure record and a no-silent-fallback clause; the *Before
  presenting conclusions* section carries its own "reference file unavailable" backstop. This one
  carries neither, so a failed `Read` is not required to be disclosed — the silent-omission shape
  the rest of the document repeatedly warns against. Open, not closed by this release.
- **Priority-order #1 is still open.** R1 names both `output-template.md` and the Phase 5 rubric;
  this release closes only the first. Closing one of a pair reads as closing the pair, so the
  pairing bound is published rather than left implied, and the countable exit criterion is
  recorded as 1 to 2 — the unpaired scope — not 1 to 3.
- **No emitted artifact can only be produced by having opened the template**, so the read's
  absence stays invisible to any offline check. Filed as backlog **999.90**, product tier.
- **Nothing pins the new imperative's literal**, so a prose edit can dissolve it without failing
  a gate. Filed as backlog **999.91**, apparatus tier.

## [9.2.1] — 2026-09-12

Closes backlog **999.78**: v9.2.0 gave all 13 focused stubs one byte-identical handoff tail that
hands their output to the main agent as unclassified candidates for Phase 2; three of them —
`identify-essence` (Phase 1), `reason-upward` (Phase 4), `validate` (Phase 5) — do not emit
Phase-2-shaped output, so each stub's closing handoff now hands its output to the phase its own
declared type belongs to. Covers **handoff shapes** (HAND-01 through HAND-05) and **release**
(REL-14 through REL-18). The coverage headline moves `225 reproducible / 110 audit-only / 0 gap /
335 total` to `229 reproducible / 116 audit-only / 0 gap / 345 total` (10 requirements registered
as matrix rows via `_rows_v921()`, 4 reproducible + 6 audit-only — HAND-01/02/03 were published as
`reproducible` at milestone close and re-tiered `audit-only` at the phase-31 review, CR-01, because
`check-focused-parity.py` pins no per-routed-stub destination literal; see
`docs/requirements-traceability.md` headline-history row 16). The firewall battery tally is
unchanged at **26/26** and the CI job count unchanged at **23** this milestone — the unchanged
totals are established by direct count at both `PHASE_BASE` (`c571ccf`) and this release. Backlog
**999.16**, open since Phase 11, is carried forward to **v9.3.0** by this release, not closed:
D-29-B's recorded answer ("no — focused surfaces are parity-enforced, not contract-registered")
stands as a decision of record, but ships only once its two remaining requirements land.

### Changed

- **Handoff shapes — 999.78** (HAND-01 through HAND-05). `identify-essence`'s closing handoff now
  routes its Essence Statement into the Input Contract's Problem statement and Key constraints
  fields as a framing, naming both fields and stating that a framing is not a candidate fact for
  Phase 2 (**D-29-A**). `reason-upward`'s closing handoff routes its Derivation Chains to Phase 5
  validation, with the ground truths those chains cite entering Phase 2 as candidates the run did
  not verify (**D-29-A**). `validate`'s closing handoff routes its findings as the Phase 5 verdict
  to act on, naming no re-entry edge that does not already exist (**D-29-A**). The remaining ten
  unclassified-facts stubs keep the v9.2.0 tail byte-unchanged. **D-29-C** records, as a decision
  of record, that Stub-13's remaining phase-of-origin classes are best distinguished by four
  groups derived from each stub's own declared phase — that re-partition itself did not ship in
  this release. **Disclosed limits —** `check-focused-parity.py --self-test` (the gate backlog
  999.78's own entry names as the one a prose-only edit could break) exits 0, and the type-mismatch
  reading is 0 at final HEAD, down from 3 at `1dc0892` — but the narrowing this release shipped is
  one-directional: re-adding the superseded Phase-2 tail to a routed stub still passes both legs
  (tracked as backlog **999.80**), and the narrowed population carries no floor of its own (tracked
  as backlog **999.79**). Both are open, apparatus tier; the remaining re-partition work moves to
  **v9.3.0**.

### Added

- **Release** (REL-14 through REL-18). Every hand-maintained version stamp reads `9.2.1` (17,
  `VERSION-01` green); 10 matrix rows registered via `_rows_v921()` (4 reproducible + 6
  audit-only) and the coverage headline moved by `HEADLINE-LOCK`'s sweep. The recurrence reading,
  stated as a frozen literal: the pre-registered type-mismatch pattern set, fixed before the first
  content edit and stated here rather than referenced — **R18-DEFECT**, the count of
  `shared/skills/*/SKILL.md` files whose frontmatter matches `Slash-only Phase (1|4|5) stub` and
  whose body contains `candidate inputs for Phase 2`; **R18-POP**, the count of those same files
  NOT matching `Slash-only Phase (2|3) stub` that contain that same tail (its population includes
  the eight correctly-unclassified no-declared-phase stubs by construction, so its target is 8, not
  0); and **R18-BARE**, the whole-tree count of files containing `candidate inputs for Phase 2`
  across `shared/` and `first-principles/`, via `/usr/bin/grep -rl … | wc -l`. That set read
  `0 / 8 / 20` at `PHASE_BASE` (`c571ccf`), `0 / 8 / 20` after this release's last commit touching
  either tree (`9bbcbc4`), and `0 / 8 / 20` re-confirmed after this entry's own commit — each by
  direct count over the three patterns above, never by reading the battery's own verdict line. The
  pre-registration baseline the same three patterns read before the routing edit was
  `3 / 11 / 26`. `tests/step0-captures-v7.11/` is byte-unchanged. Restated verbatim,
  on one line: **presence is checkable, obedience is not.** **Disclosed limits —** R18-POP's
  non-zero reading (`8`) is the correctly-unclassified no-declared-phase stub floor, not a
  residual defect; the standing-limit sentence proves each class's tail is present and the
  superseded tail is absent, never that a run obeys the routing it describes.

### Fixed

- **Input Contract — phase-28 review CR-01** (`1dc0892`). Bullet 4 of the shipped Input Contract
  claimed "Supplying a fact raises its priority for the Phase 3 verification step; it does not
  discharge that step." No such rule exists in the methodology — Phase 3's read-trigger is
  HIGH-confidence-chain membership alone, and Phase 2's stakes-escalation rule keys on the stakes
  of the conclusion; neither distinguishes a supplied fact from a discovered one. The bullet now
  states only what is implemented: **supplying a fact does not discharge Phase 3 verification for
  it.** The candidate-entry semantics, both provenance labels and `HARN-02`'s literals are
  untouched. This overturns the fourth sentence of **D-28-01**'s locked wording, by explicit
  developer decision at the phase-28 review gate. It reaches an installed session for the first
  time at `9.2.1`, because the stamps still read `9.2.0` when it landed — by this file's own
  preamble, a body edit without a bump never reaches an installed session. Recorded here at the
  phase-31 review (CR-02), which found it named in neither the `[9.2.0]` nor the `[9.2.1]` entry.
- **Matrix deliverable paths — 999.67** (`7dfd75f`). Four `deliverable_path` values in
  `_rows_*()` carried a trailing slash; dropped, and `docs/requirements-matrix.md` and
  `docs/data/matrix.json` regenerated. Same unrecorded window as the entry above, lower weight.

## [9.2.0] — 2026-09-12

Closes backlog **999.50** and **999.51**: a fact the user supplies — or a focused run hands over —
enters the main analysis as a candidate that Phase 2 classifies and Phase 3 verifies, never as a
ground truth exempt from challenge. Covers **supplied inputs** (SUP-01, SUP-02), **focused
handoff** (SUP-03, SUP-04), **guards** (GUARD-01 through GUARD-03), and **release** (REL-09
through REL-13). The coverage headline moves `217 reproducible / 106 audit-only / 0 gap / 323
total` to `225 reproducible / 110 audit-only / 0 gap / 335 total` (12 requirements registered as
matrix rows via `_rows_v92()`, 8 reproducible + 4 audit-only). The firewall battery tally is
unchanged at **26/26** and the CI job count unchanged at **23** this milestone — the unchanged
totals are themselves the success criterion (REL-10), established by direct count at both
`PHASE_BASE` (`1ccc90e`) and this release.

### Changed

- **Supplied inputs — 999.50** (SUP-01, SUP-02). Input Contract bullet 4 told the agent to treat a
  supplied fact as a "fixed starting point rather than assumptions to challenge," contradicting the
  mid-run paragraph in the same file that says an input "does not become a ground truth by virtue
  of arriving from the user." The bullet now routes each supplied fact into Phase 2 as a candidate,
  names the label it enters with (`reported-by-delegate` if it names a source, `unverified` if
  not), and points at the Phase 3 verification step without restating it. **D-B:** the label is
  carried by a pointer in the bullet; the three `reported-by-delegate` enumerations
  (`SKILL-body.md`, `output-template.md`, `validation-rubric.md`) were not widened, and widening is
  a later, separate change only if the pointer reads wrong in practice. **Disclosed limits —** a
  user's own first-hand observation names no source, so it enters `unverified` and carries `?`; an
  over-flagged ground truth costs a confidence caveat (D-28-03). The slot keeps its name, `Known
  ground truths` (D-28-05).
- **Focused handoff — 999.51** (SUP-03, SUP-04). Every focused stub's closing handoff now hands its
  output to the main agent as candidate inputs for Phase 2 and states at the handoff that the run
  opened no cited source, carrying its `?` marks forward; the re-derived population is 13 stubs
  (the `first-principles-analysis` launcher carries none). **Disclosed limits —** the tail is
  hand-copied into each stub source rather than generated from one token; HARN-03's per-stub
  assertion is the drift guard.

### Added

- **Guards** (GUARD-01, GUARD-02, GUARD-03). HARN-02 and HARN-03 each gained one presence literal
  and one absence literal inside an existing check, each with its own negative control; each
  extension's REACH-or-LEVEL determination is written on its gate page — see
  `docs/gates/HARN-02.md` § "REACH-or-LEVEL determination" and `docs/gates/HARN-03.md` §
  "REACH-or-LEVEL determination." The standing limit, in plain words:
  **presence is checkable, obedience is not.**
  These checks prove the new wording is present; no gate proves that a run
  obeys it. **Disclosed limits —** the absence literals match the exact superseded
  wording only; HARN-02 reads the `shared/` source, not the emitted agent body (DUAL-04 covers that
  agreement); HARN-02's and HARN-03's gate pages were promoted into `NARRATIVE_ENTRIES` to host the
  determinations, which turns off spelled-out-number containment on those two pages — the new
  prose was held to the stricter standard before it landed.
- **Release** (REL-09 through REL-13). Every hand-maintained version stamp at `9.2.0` (17,
  `VERSION-01` green); 12 matrix rows registered and the headline moved by `HEADLINE-LOCK`'s sweep
  (see `docs/gates/CONF-SURFACE.md` bound (14) for the two surfaces that sweep verifies but does
  not write). The recurrence reading, stated as a frozen literal: the exemption-shape pattern set —
  seven phrases, "rather than assumptions to challenge," "fixed starting point," "as/into/to/in
  (the) Known ground truths," "already verified," "exempt from challenge/classification/Phase,"
  "not challenged," and "without being challenged" — was fixed before the Input Contract was
  edited, and read `32` across `shared/` and `first-principles/` at `1ccc90e`. The reading of
  record, taken after this release's last commit touching either tree and re-confirmed after this
  entry's own commit, via `/usr/bin/grep -rzoiE` over that pattern set: **0**.
  `tests/step0-captures-v7.11/` is byte-unchanged. **Disclosed limits —** the reading is a pattern
  match, not a semantic proof: a reworded exemption in a shape outside the seven patterns would not
  be seen. The quantity-shaped sites the v9.1 recurrence reading recorded were deliberately left
  untouched so the next milestone's root replan (backlog 999.77) measures against this release
  unchanged. Nothing mechanical joins `_rows_v92()` to the requirement roster; it was checked by
  hand. One deviation was recorded during this release: plan 28-04 reworded a `CLAUDE.md`
  delta-chain hop's line wrapping before writing it to disk, after an in-process literal scan
  caught that the first draft would have introduced a new hand-maintained count literal that did
  not exist before the edit.

## [9.1.0] — 2026-09-11

Ships the milestone that names the mechanism behind the class [8.26.0] and [9.0.0] both shipped
live instances of — a hand-written prose claim whose truth is a digit no gate can dispute — and
lets the known-wrong sentences fall out of that answer rather than being fixed one at a time: the
**diagnosis** (PROSE-01 through PROSE-04), **containment reach** (CONTAIN-01 through CONTAIN-04),
the **generalized digit-narrowing rule and generated narrative regions** (NARR-01, NARR-02), the
**ratchets** (RATCHET-01 through RATCHET-04), and the **release act itself** (REL-05 through
REL-08). The coverage headline moves `208 reproducible / 97 audit-only / 0 gap / 305 total` to
`217 reproducible / 106 audit-only / 0 gap / 323 total` (18 requirements registered as matrix rows
via a new `_rows_v91()`, 9 reproducible + 9 audit-only), and the firewall battery tally is
unchanged at **26/26** this milestone — the unchanged total is itself a success criterion (D-D),
never an incidental fact.

### Added

- **Diagnosis** (PROSE-01 through PROSE-04). Named the mechanism: containment's `N → M`
  delta-exemption class strips the whole vector including its terminus, so a chain whose final
  value has gone stale reads as exempt rather than as a hit, indistinguishable to the checker from
  one that is current. A sibling site (`CLAUDE.md`'s own Review protocol paragraph, CR-02 below)
  was named before any fix was written. States in writing that the answer covers the
  **quantity-shaped** class only — a claim whose truth is a digit corroborable against a generated
  fence — and that the **consistency-shaped** class (one rule stated two contradictory ways, no
  digit to check) is out of scope, filed as backlog 999.50 and 999.51. Each of v9.0.0's carried
  findings now carries a recorded disposition: **CR-01** closed at Phase 25's chain-terminus arm,
  demonstrated failing-before and passing-after by mutation on a disposable scratch copy; **CR-02**
  dispositioned by routing rather than by fix — it states no digit, so nothing in this milestone's
  quantity-shaped scope can corroborate or contradict it — filed as backlog 999.55; **CR-03**
  remains accepted with its original bound, since `docs/README.md` carries no recognised generated
  fence for anything to compare its claim against, filed as backlog 999.54; **P-CR-01** (found by a
  post-`[9.0.0]`-entry review, never named in that entry) closed by the fix already shipped under
  it, commit `b661281`. **Disclosed limits —** `docs/v9.1-claim-containment-diagnosis.md` § 3 is a
  dated record of these dispositions as they stood at diagnosis time (2026-09-09); CR-01's own
  closure happened afterward, in Phase 25, and is stated here rather than on that page, which this
  milestone does not reopen as a region host.
- **Containment reach** (CONTAIN-01 through CONTAIN-04). `CONF-SURFACE`'s containment check now
  reaches `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/TESTING.md` and `docs/gates/*.md`, floored by
  a set-equality roster rather than a subset check; a chain-terminus arm
  (`chain_terminus_problems`) watches an `N → M` delta chain's own final value against its live
  source, the falsifiable closing point for CR-01 above; every REACH-or-LEVEL determination behind
  a containment change is written before the mechanism exists, not after. The deferred-literal and
  deferred-containment ledgers are both reconciled against a live re-adjudication of every entry —
  their growth-only/size-only bound (RATCHET-02, below) and the reconciliation deltas themselves
  are stated in `docs/gates/CONF-SURFACE.md`'s own disclosed-bounds section rather than restated
  here. **Disclosed limits —** the cannot-reach residue behind the reach above is its own count,
  never absorbed into it: `tests/premise-rejection-catalog.md`'s second G3 demonstration target
  carries no generated region at all, and `docs/COMPONENT-DIAGRAM.md`'s Mermaid node label sits
  inside a fenced code block a non-fenced marker line cannot bracket — both named individually in
  `docs/gates/CONF-SURFACE.md`'s disclosed bounds rather than fixed. This release's own act added
  a fresh entry to the deferred-containment ledger — a currently-correct digit with no
  corroborating generated field, the same raw shape this milestone's mechanism targets — tracked
  by the same growth-only bound rather than hidden; see that page for the entry.
- **The generalized rule and generated narrative regions** (NARR-01, NARR-02). `docs/PROCESS.md`
  section 2's digit-narrowing rule is generalized from the gate-battery count to every restated
  moving count on a product surface, pointing at `docs/gates/CONF-SURFACE.md`'s own generated
  `registered_surfaces` figure rather than stating a population as a digit. Two generated narrative
  regions (`CLAUDE.md`, `docs/README.md`, `docs/MEASUREMENT-MAP.md` — a third host added beyond the
  two originally scoped) now render their own coverage-headline sentence from the live harvested
  fact, wired into `scripts/gen-gate-docs.py --check`'s drift check alongside the pre-existing
  literal scanner. Filtering a fresh literal scan to the surfaces this migration reaches finds
  **zero** non-exempt hits, out of 80 total, all exempt. **Disclosed limits —** that zero is
  narrowed-scope, not tree-wide: the two cannot-reach residues named above
  (`tests/premise-rejection-catalog.md`, `docs/COMPONENT-DIAGRAM.md`) sit outside every region a
  narrative-region mechanism could bracket, named as a published, counted residue rather than
  silently absorbed into the zero.
- **The ratchets** (RATCHET-01 through RATCHET-04). `scripts/gen-gate-docs.py --check` runs the
  narrative-restatement census unconditionally on every commit (RATCHET-01), demonstrated by a
  four-arm mutation proof (two independent host surfaces plus the census arm each fail with a
  named file and line; the unmutated arm passes). The deferred-literal ledger carries a
  non-increase assertion with a growth-only/size-only bound restricted to `_CONTAINMENT_LEDGER_MAX`
  and `_DEFERRED_LEDGER_MAX` moving in one direction only, at a size a human re-adjudicates
  (RATCHET-02). A diff-review scan flagging a removed literal replaced by a hedge word was
  **dropped** rather than shipped: RATCHET-03 is discharged by a recorded verdict citing the
  meta-guard-regress argument its own proposer raised, not by a shipped scan — no new gate,
  holding D-D. Every one of RATCHET-01 through RATCHET-03's mechanism changes carries a written
  REACH-or-LEVEL determination made before the mechanism existed (RATCHET-04). **Disclosed
  limits —** none beyond what CONTAIN-04's bullet above already states; RATCHET-02's bound is
  cited there rather than restated twice.
- **The release act itself** (REL-05 through REL-08). All 17 hand-maintained version stamps read
  `9.1.0`, `VERSION-01` green, `sync-content.py --check` clean, `VERSION-01`'s PASS proven
  non-vacuous by mutation on a scratch copy (REL-05). The firewall battery tally is unchanged at
  **26/26** — established by a direct count of gate and inline-check registrations at both the
  phase's base commit and this release's own HEAD, with the battery's own printed tally cited only
  as corroboration (REL-06). This milestone's 18 requirements are registered as matrix rows behind
  a live-derived `V91-ROWS` equality sentinel (9 reproducible + 9 audit-only), and the
  coverage-headline move above is produced by `HEADLINE-LOCK`'s sweep across every
  `COVERED_HEADLINE_SURFACES` member plus both tracked matrix artifacts, never a hand edit
  (REL-07). Verification for this entry itself is measured against **product recurrence** — does
  this milestone's own defect class recur, counted the way `docs/PROCESS.md` counted its four
  prior recurrences — never against whether the new convention was followed; both instruments'
  readings (a frozen-scanner arm and an independent two-reader prose arm), at both the pre-release
  and post-release timing, are published unreconciled in `docs/conformance-baseline.md`'s
  `recurrence-reading` section rather than restated here (REL-08). **Disclosed limits —**
  `HEADLINE-LOCK` verifies every `COVERED_HEADLINE_SURFACES` member, but `gen-gate-docs.py --write`
  produces only the narrower, `_NarrativeRegion`-backed subset of three; the remaining two members
  (`docs/requirements-traceability.md`, `docs/COMPONENT-DIAGRAM.md`) require a manual edit on every
  headline move that `HEADLINE-LOCK` then verifies rather than produces — named in full in
  `docs/gates/CONF-SURFACE.md`'s disclosed bounds. Separately, nothing mechanical joins the 18
  matrix rows `_rows_v91()` registers to the requirement roster in `.planning/REQUIREMENTS.md`
  (gitignored, and since archived as `.planning/milestones/v9.1.0-REQUIREMENTS.md`, so a reader of
  the published repo can open neither; the rows themselves are tracked, in
  `docs/requirements-matrix.md`); the correspondence was checked by hand this phase, and a
  stronger, roster-derived equality check was considered and rejected as out of this phase's own
  scope.

**Addendum 2026-09-11, recurrence reading:** `docs/PROCESS.md`'s same-class trip, the rework
limit that halts a phase when a defect class it closed recurs, fired on this release's
post-release recurrence reading, read milestone-scoped as the ship phase's own context decided
before any reading was taken. The ship phase therefore closed halted for a root replan while this
release shipped in full; the halt is a statement about rework and changes no requirement's
verdict. The trip rests on sites both independent prose readers recorded at both timings, among
them `README.md:143`, `docs/CONFIGURATION.md:148`, `docs/DEVELOPMENT.md:171`,
`docs/ONBOARDING.md:113`, `docs/TESTING.md:117` and `docs/TESTING.md:118`; no firing site is
disputed. The reading also found sites made stale during the release block itself, true before
the release acts and false after them because the matrix-row registration moved their live
value: `CLAUDE.md:334`, `docs/README.md:27`, `docs/README.md:157` and, recorded by a single reader
only and so disputed, `docs/README.md:36`. The reach map of every site the scanner arm could not
see, grouped by why, is carried to planning-backlog entry 999.77, with dated pointers on 999.54,
999.57 and 999.58 for the sites those entries already own. The figures are in
`docs/conformance-baseline.md`'s `recurrence-reading` section and are not restated here. This
milestone shipped with its own goal measurably unmet: the quantity-shaped defect class it set out
to contain still recurs in prose its mechanism does not reach.

## [9.0.0] — 2026-09-09

Ships the milestone that measures and closes the exemplar-conformance gap [8.26.0] disclosed: the
**conformance baseline** (CONF-01, CONF-02), **exemplar conformance and the `CONF-GATE` ratchet**
(CONF-03 through CONF-06), the **adversarial corpus and its published false-negative rate**
(CONF-07, CONF-08), **live conformance** (CONF-09, CONF-10), the **generated claim surface**
(CONF-11 through CONF-13), the **depth rule with the review protocol and rework cap** (CONF-14,
CONF-15), and the **release act itself** (REL-01 through REL-04). The coverage headline moves
`192 reproducible / 94 audit-only / 0 gap / 286 total` to `208 reproducible / 97 audit-only / 0 gap
/ 305 total` (19 requirements registered as matrix rows via a new `_rows_v9()`, 16 reproducible +
3 audit-only), and the firewall battery tally moves **24/24** to **26/26** this milestone —
`CONF-GATE` (Phase 18) moved it 24 → 25, `CONF-SURFACE` (Phase 21) moved it 25 → 26.

### Added

- **Conformance baseline** (CONF-01, CONF-02). `docs/conformance-baseline.md` and
  `docs/data/conformance.json` report every `_DEFECT_RECORD_FIELDS` reading for all 14
  `shared/examples/*.md` files and separately for `shared/spine/references/output-template.md`,
  naming files the detector cannot read rather than skipping them; `--check` reproduces the
  committed artifacts byte for byte and exits 1 on drift. **Disclosed limits —** the file states
  no target and blocks no gate; its numbers are dated, a measurement rather than a contract.
- **Exemplar conformance and the `CONF-GATE` ratchet** (CONF-03 through CONF-06). All 14 shipped
  worked examples now resolve into six template sections (`0 of 14` unreadable, both
  shared-examples and generated-twin); `0` of 77 §2 verdict cells are non-conforming; `0` of 31
  chain blocks are malformed; §6 untraced claims read `2` (both marked, `0` silent), with the
  marked-claim residual pinned by `scripts/check-conf-gate.py`'s `_MARKED_RATCHET = 4` — a ratchet
  that may fall, never rise. `CONF-GATE` is a standing battery gate moving the tally 24 → 25.
  **Disclosed limits —** `heading_malformed_blocks == 0` proves conformance to
  `_chain_block_well_formed`'s measured reach (the head and first hop only), not to R7 as
  published; the `untraced_claims` reading does not reach zero by design — a marked caveat still
  scores untraced (`R-CLAIM-CAVEAT-MARKED`), and driving it to zero would mean inventing
  citations; `shared/spine/references/output-template.md`'s §4 worked examples are measured but
  not gated, because they deliberately include non-conforming forms as labelled teaching
  contrasts; and the closure-ledger citation route (`- "quoted claim" → chain Cn`) has zero
  shipped exemplars.
- **Adversarial corpus and its false-negative rate** (CONF-07, CONF-08). `tests/adversarial-corpus-v9.0/`
  ships 13 analyses that pass every form check while being substantively wrong, each with a
  written statement of what is false about it and which rule ought to have caught it; every item
  is filed with a named disposition — fix, accept-with-reason, or defer-with-owner. **Disclosed
  limits —** the published false-negative rate is **10 of 13**: the unmodified, CONTRACT-06-frozen
  `detect_defects` did not catch the catalogued falsehood in 10 of the 13 items (Stratum A 2 of 5,
  Stratum B1 1 of 1, Stratum B2 7 of 7). Stratum B2 (7 of the 13) is reachable by nothing this
  project ships.
- **Live conformance** (CONF-09, CONF-10). 8 live runs are captured on the shipped v8.26.0 body
  across the fixture set, each committed under `tests/live-conformance-v9.0/` with its full
  `detect_defects` reading; a live conformance rate is published in `docs/conformance-baseline.md`
  as an observation with its N stated, never a gate. **Disclosed limits —** the published rate is
  **5 of 8** (primary and secondary conditional rate agree; all 8 attempted runs completed),
  subject to the K-of-5 governing record's noise discipline (`docs/v8.7-constraint-teardown.md`
  §2 item 3: at N=5, noise equals effect). On this surface `heading_malformed_blocks`'s own
  denominator is nearly empty — the `### Conclusion` heading sweep found 6 blocks total across the
  8 resolved runs and none at all in 7 of them — so a quarter of the clean verdict's four counts is
  carried by a single run, not by all of them.
- **Generated claim surface** (CONF-11 through CONF-13). Every registered gate script supports
  `--describe`, emitting its own documentation row from its live constants; `CLAUDE.md`'s CI-gate
  table and `docs/ARCHITECTURE.md`'s inventory are generated from those emissions, with per-gate
  detail on `docs/gates/<GATE-ID>.md` and a gate failing when committed text no longer matches
  emitted text; a standing scanner drives hand-maintained branch-count literals in prose to **0**
  non-exempt. **Disclosed limits —** the scanner's `headline-provenance-delta` exemption class
  strips the entire `N → M` delta run, including its terminus, so a chain whose final value has
  gone stale is indistinguishable from one that is current and reads as exempt rather than as a
  hit — stated here as the requirement's own measured bound (D-11), not discovered by a reader.
- **Depth rule, review protocol and rework cap** (CONF-14, CONF-15). `docs/PROCESS.md` states the
  depth rule — "a guard guards the product; a guard is not itself guarded" — with the
  `999.27 → 999.28 → 999.30` chain cited as its measured justification; `CLAUDE.md`'s "Review
  protocol" section states the product/apparatus tier cut, the `/bm:code-review` output shape, and
  the block-on-product-findings-only rule. **Disclosed limits —** neither is enforced by any
  script, control, or CI job; `CLAUDE.md` states this plainly in its own words.
- **19 new traceability-matrix rows** (16 reproducible + 3 audit-only) via a new `_rows_v9()`,
  moving the coverage headline `192/94/0/286` → `208/97/0/305`. **Disclosed limits —** of the 16
  reproducible rows, only REL-03 carries a `_self_test_*`-prefixed anchor that `_resolve_artifact()`
  dispatch-checks; the other 15 carry a bare script path, because none of those five scripts
  (`report-conformance.py`, `check-conf-gate.py`, `check-firewall-battery.sh`, `gen-gate-docs.py`,
  `check-version-stamps.py`) defines a `_selftest_`/`_self_test_`-prefixed symbol — each script's
  own `--self-test`/`--check` CLI surface supplies that guarantee instead.

**Exemplar-conformance disclosure closed (SHIP-05).** `[8.26.0]` measured, with the unmodified
frozen detectors (`_slice_sections`, `_verdict_conforms`, `_conclusion_claims`,
`_chain_block_well_formed`), that the 14 shipped worked examples in `shared/examples/` violated
R1 through R12 at 68-100%: **4 of 14** unreadable by `_slice_sections`; **69/69** section-2 verdict
cells non-conforming; **56/58** section-6 claims untraced, with **0** carrying the
`no chain — flagged assumption only` marker; **19/28** chain blocks malformed. Re-derived
2026-09-09 with the same unmodified detectors: **0 of 14** unreadable, on both the shared-examples
and generated-twin columns; **0 of 77** section-2 verdict cells non-conforming — the denominator
moved **69 → 77** because CONF-03 made the four previously-unreadable files readable, exposing
verdict cells the detector had never been able to count; **2 of 77** section-6 claims untraced,
both marked and **0** silent — the denominator moved **58 → 77** for the same reason, and this
reading does not reach zero by design: a marked caveat still scores untraced
(`R-CLAIM-CAVEAT-MARKED`), and driving it to zero would mean inventing citations, not closing a
gap; **0 of 31** chain blocks malformed — the denominator moved **28 → 31** for the same reason.
Stating that these three denominators moved is the honest reading of this pair; pairing the old
`69/69` against the new `0/77` as though they shared one denominator would not be.

**Three accepted findings ship live and uncorrected.** Per decision D-14
(`.planning/phases/23-ship-v9-0-0/23-CONTEXT.md` — gitignored, and since relocated under
`.planning/milestones/v9.0.0-phases/`, so a reader of the published repo cannot open it; the
decision it records — to disclose all three findings by name, superseding D-09's no-disclosure
clause, with the citable path for each — is enacted in the three bullets below, while D-14's own
reasoning for that supersession is not restated here), this release discloses three findings
that `docs/v9.1-claim-containment-diagnosis.md` § 3 accepted with a stated,
falsifiable bound apiece — the disposition of record for all three below. None of the three
sentences is corrected, deleted, or reworded by this release; each ships exactly as found.

**Correction, dated 2026-09-17 (v9.4.0 Phase 43):** as published, the D-14 citation above and the
CR-02 citation below named `.planning/` paths bare — the decision authorising this disclosure, and
the source record behind one of the findings — neither openable by a reader of the published repo
(backlog 999.59); the gitignore disclosure and the tracked-surface pointer are added by this note,
and the findings, dispositions and bounds themselves are unchanged. The disposition of record for
all three findings is `docs/v9.1-claim-containment-diagnosis.md` § 3, which is tracked, and no
finding's disposition rested on a `.planning/` path.

- **CR-01** — as published, `docs/gates/CONF-SURFACE.md` § "Disclosed bounds", bound (6) narrated
  the deferred-literal ledger's growth history and **stated** a most-recent hop of `182 → 184`,
  while the live `_DEFERRED_LEDGER_MAX` in `scripts/gen-gate-docs.py` then **read** `181`. The
  standing scanner's `N → M`-shaped exemption class strips the whole delta vector including its
  terminus, so a stale terminus and a current one are indistinguishable to it. Disposition:
  accepted, closing at Phase 25's chain-terminus arm (CONTAIN-02). See
  `docs/v9.1-claim-containment-diagnosis.md` § 3.

  **Correction, dated 2026-09-17 (v9.4.0 Phase 43):** both figures in that comparison have moved
  since v9.0.0 shipped — bound (6)'s hop chain has been extended several times and the ledger pin
  lowered with it — so this bullet's original present tense no longer described either surface and
  is restated in the past tense: what v9.0.0 shipped, not what the two surfaces read today. Read
  the live value from `literal_scan_ledger_max` in `docs/gates/CONF-SURFACE.md`'s generated Facts
  fence, which is where bound (6)'s own chain terminus now sends the reader rather than restating
  it; the two v9.0.0-era figures above are kept as the frozen record of the finding.
- **CR-02** — as published, `CLAUDE.md` § "Review protocol" **cited** CR-05 as "an edit made in
  `scripts/` that produced a product-tier defect," but CR-05's own `File:` field names only `docs/`
  prose (`docs/README.md`, `docs/MEASUREMENT-MAP.md`, `docs/COMPONENT-DIAGRAM.md`). That field
  lives in `.planning/phases/21-generate-the-claim-surface/21-REVIEW.md`, which is gitignored and
  since relocated, so it is unreadable from the published tree; it is reproduced verbatim in
  `docs/v9.1-claim-containment-diagnosis.md` § 3, which is tracked — read the claim there.
  Disposition: accepted, dispositioned by routing rather than by fix, filed as backlog 999.55. See
  `docs/v9.1-claim-containment-diagnosis.md` § 3.

  **Correction, dated 2026-09-17 (v9.4.0 Phase 43):** that `CLAUDE.md` sentence was corrected in
  this same phase under backlog 999.55 — it now names the `docs/` files CR-05's `File:` field
  names — so this bullet's original present tense no longer described the live page and is
  restated in the past tense: what v9.0.0 shipped, not what `CLAUDE.md` says today. The dated
  transcript in `docs/v9.1-claim-containment-diagnosis.md` § 3's CR-02 subsection no longer
  reproduces either, and carries the same note.
- **CR-03** — `docs/README.md` **stated, in two places**, that `whole-system-remeasure-verdict.md`
  is cited by 13 matrix rows — the § "Standing of the nine milestone documents" row for that
  document, and its § "Reference & history" row — against a live distinct-row count in
  `docs/data/matrix.json` of 12, a raw substring count over-counting one row that cites the
  document twice. Disposition: accepted, with the bound that nothing this milestone reaches it —
  `docs/README.md` carries no recognised generated fence to compare the claim against — filed as
  backlog 999.54. See `docs/v9.1-claim-containment-diagnosis.md` § 3.

  **Correction, dated 2026-09-17 (v9.4.0 Phase 43):** this bullet named only the first of the
  two occurrences while the introducing paragraph above frames the three findings as the
  disposition of record shipping "exactly as found", which read as complete coverage of a defect
  it covered half of (backlog 999.58); the second occurrence is named above as of this note. Both
  occurrences were also reworded off the count in the same phase under backlog 999.54, so this
  bullet's original present tense no longer described the live page and is restated in the past
  tense — what v9.0.0 shipped, not what `docs/README.md` says today.

## [8.26.0] — 2026-09-04

Ships three deliverables that make the emission rendering contract's own claims checkable: the
**chain-head grammar** (Phase 13, CHAINHEAD-01..07), the **closure-ledger claim inventory**
(Phase 14, LEDGER-01..04), and the **self-audit scan** (Phase 15, SCAN-01..04). `output-template.md`
section 4 now states the head-line grammar prescriptively — consumed inputs are `GT-N` or `Cn`
identifiers, each optionally glossed in parentheses, joined by `+`, with the first arrow closing
the head — byte-identical across four canonical surfaces, with a conforming and a non-conforming
worked example scored by the unmodified `_chain_block_well_formed` and a sha256 pin freezing it.
The section 6 → section 4 closure ledger's claim-extraction rule (R11) and caveat rule (R12) are
stated on all three contract surfaces, with the 2026-09-02 PR-P1 analysis committed as
`tests/quality-ledger-v8.26/` and pinned at its measured reading. Phase 5 now emits a chain-form
and claim-inventory scan as process output; Criteria 4 and 6 quote that scan as their evidence
rather than asserting a band, and SCAN-GUARD asserts the scan's presence, placement and coherence
in the emitted tree. The coverage headline moves `175 reproducible / 91 audit-only / 0 gap / 266
total` to `192 reproducible / 94 audit-only / 0 gap / 286 total` (20 requirements registered as
matrix rows via a new `_rows_v826()`), and the firewall battery tally stays **24/24** — SCAN-GUARD
was registered at Phase 15 and already moved it 23 to 24; this milestone registers no new gate.

### Added

- **Chain-head grammar** (`output-template.md` §4, CHAINHEAD-01..07). The head-line grammar is
  stated prescriptively with a conforming and a non-conforming worked example (including the
  possessive/prose form, `C2's threshold`, that the 2026-09-02 run actually emitted), registered
  byte-identical across four canonical surfaces in QUAL-01's cross-surface literal set, and frozen
  under a sha256 digest pin (`_selftest_chain_detector_pin`) over `_chain_block_well_formed`'s own
  source. **Disclosed limits — POSITIONAL, not universal:** R7's, R9's and R10's bounds are
  measured properties of the frozen form check, not of the grammar itself. R7/R9 bind the rule in
  every input position, but the mechanical check reaches only the head and the first hop, so it
  under-detects the same violation later in a chain; R10 discloses the mirror-image bound — a head
  or first hop that closes its own sentence before the next arrow is scored malformed even though
  it violates none of R1-R9, and that over-rejection is itself positional.
- **Closure-ledger claim inventory** (LEDGER-01..04). R11 (claim extraction) and R12 (caveat) are
  now stated on all three contract surfaces, matching what `_conclusion_claims` extracts; the
  2026-09-02 analysis is registered as a fixture asserting its measured reading (one untraced
  claim, the trade-offs paragraph). **Disclosed limits:** a bare bold lead-in alone on its line is
  a section-intro label and escapes the claim obligation; a bold span whose closing `**` does not
  immediately follow a colon is never matched; a short unpunctuated list item is under the
  assertiveness floor; and a caveat carrying the `no chain — flagged assumption only` marker still
  scores untraced BY DESIGN — the marker discloses the gap, it does not discharge the claim.
  `_slice_sections`' section 6 now stops at the first ATX heading not inside a fenced code block,
  and never later than the Self-Audit Gate (the Gate cap); an unterminated fence in section 6
  returns nothing, per CommonMark.
- **Self-audit scan** (SCAN-01..04). Phase 5 emits a chain-form and claim-inventory scan as
  process output, one row per chain block and one per section-6 claim; Criteria 4 and 6 quote that
  scan as their evidence rather than asserting a band; SCAN-GUARD asserts the scan's presence,
  placement and internal coherence on both the agent and skill-stub surfaces. **Disclosed limits:**
  SCAN-GUARD does not assert that a scan row's content is correct, and does not assert that a live
  run complied with the prescription (that needs 999.12/999.13). No focused-mode skill stub carries
  Criterion 4 or 6 at all (backlog 999.16 remains open), and the SCAN-04 emission-cost comparison
  (2,288 vs. an independent 1,381-character reconstruction) is disclosed as unfalsifiable rather
  than settled.
- **20 new traceability-matrix rows** (17 reproducible + 3 audit-only) via a new `_rows_v826()`,
  moving the coverage headline `175/91/0/266` → `192/94/0/286`. The SCAN-01..03 anchor entries are
  not dispatch-checked by `_resolve_artifact()` — `check-selfaudit-scan.py` has no
  `_selftest_*`-prefixed symbol — so a call-site census in `V826-ROWS` covers them instead; that
  census counts source text without observing behaviour.

**Exemplar-conformance disclosure (SHIP-05).** Re-derived at execution time (2026-09-04) with the
unmodified frozen detectors (`_slice_sections`, `_verdict_conforms`, `_conclusion_claims`,
`_chain_block_well_formed`) over the 14 shipped worked examples in `shared/examples/`: **4 of 14**
are unreadable by `_slice_sections`; **69/69** section-2 verdict cells are non-conforming; **56/58**
section-6 claims are untraced, with **0** carrying the `no chain — flagged assumption only` marker;
**19/28** chain blocks are malformed. This release adds R7 through R12 while shipping exemplars
that violate R1 through R12 at 68-100%. Publishing the rules while omitting that number is the one
option inconsistent with this project's own disclosure discipline. **v9.0.0** is the milestone
that closes this gap.

## [8.25.0] — 2026-09-01

Widens `HEADLINE-LOCK` from one current-fact surface to five — `CLAUDE.md`, `docs/README.md`,
`docs/MEASUREMENT-MAP.md`, `docs/COMPONENT-DIAGRAM.md`, plus the pre-existing
`docs/requirements-traceability.md` — recognising both the prose and compact-slash renderings
and distinguishing historical/delta statements from current-fact claims (Phase 10,
HEADLINE-01..05); and makes the emission rendering contract in `output-template.md` §4/§6 and
`SKILL-body.md` prescriptive enough to be mechanically checked — chain hop wrapping, citation
form, and the verdict-expiry worked example (Phase 11, CONTRACT-01..06). The coverage headline
moves `161/91/0/252 → 174/92/0/266`. No new gate was registered this milestone — the firewall
battery tally stays **23/23**.

### Added

- **`HEADLINE-LOCK` widened to five `COVERED_HEADLINE_SURFACES` members.** `CLAUDE.md`,
  `docs/README.md`, `docs/MEASUREMENT-MAP.md`, and `docs/COMPONENT-DIAGRAM.md` now carry the
  same self-test-asserted, non-vacuity-controlled headline check that previously covered only
  `docs/requirements-traceability.md`. Both the prose form
  (`N reproducible / M audit-only / 0 gap / T total`) and the compact slash form (`N/M/0/T`) are
  recognized as the same claim; a two-layer history classifier (whole-file membership plus a
  figure-adjacent arrow layer) exempts genuine historical/delta statements — such as
  `docs/v8.0-final-closure.md`'s frozen v8.0 count and the traceability ledger's move-history
  rows — from tripping the gate, without exempting a stale current-fact line on the same surface.
- **Emission rendering contract made mechanically checkable.** `output-template.md` §4 states
  the chain-hop no-wrap and brevity rules with conforming and non-conforming worked examples;
  §6 states the citation form to the same standard; the Verdict Vocabulary section carries a
  worked `current constraint` expiry example. `SKILL-body.md` restates the identical no-wrap,
  brevity, citation, and head-form rules as shared verbatim literals. QUAL-01 Item 24 extracts
  all eight worked examples from the shipped canonical bytes and scores them with the unmodified
  detectors (`_chain_block_well_formed`, `_verdict_conforms`, `_claim_is_traced`), plus
  cross-surface literal reconciliation and a registry lock.

## [8.24.0] — 2026-08-31

Ships capture-based provenance verification: the generation `.jsonl` capture is now retained
beside the extracted analysis, a real capture fixture is committed, and PROV-GUARD — the first
check in the stack that can falsify a `*Provenance: read-at-source*` label against what the run
actually fetched — is registered in CI and the firewall battery. Records fact, not form. New
gate PROV-GUARD; the firewall battery moves **22/22 → 23/23**.

### Added

- **PROV-GUARD**, a new offline gate (`scripts/check-provenance.py`), registered as a CI job
  (`check-provenance (PROV-GUARD)`) and a battery `gate` call, both running `--self-test` and the
  live leg. It parses an analysis's section 3 ground truths and provenance labels, joins every
  `read-at-source` GT to the real `WebFetch`/`Read` call in the run's stored `.jsonl` capture that
  fetched its cited source, and requires every numeric/currency literal the GT states to appear
  verbatim in that source's retrieved text. Live result:
  `7/7 sources matched, 35/35 literals located`. **What it does not assert:** it does not verify a stated number means what the
  analysis says it means, nor that the citing chain is valid inference (backlog `999.4`); the
  literal regex also matches digit tails of identifiers (`x86` yields `86`), which is expected
  behaviour, not a parser bug; whole-span bold/quoted matching was measured and rejected
  (4/11 bold spans, 4/8 quoted spans located); PROV-04's no-network control blocks `socket` but
  does not cover a `subprocess` shell-out.
- **Capture retention and a committed fixture.** `--probe` and `--single` now persist the
  extracted analysis beside its source `.jsonl`, closing the standing blocker on verifying those
  paths after the run ends. `tests/quality-provenance-v8.24/` is committed and registered as a
  whole-directory entry in the battery's FROZEN-EVIDENCE path list.
- **Provenance findings as named `_DEFECT_RECORD_FIELDS` columns**, not audit-only underscore
  fields, so a fabricated or mislocated literal reaches the emitted TSV alongside every other
  defect.
- **15 traceability-matrix rows** for the milestone's requirements, via a new `_rows_v824()`
  locked by a V824-ROWS count sentinel. The coverage headline moves
  `147/90/0/237 → 161/91/0/252`.
- **Gate-count tallies corrected** across `scripts/check-firewall-battery.sh`'s header (stale
  since v8.21.0, omitting REG-GUARD), `CLAUDE.md`, and `docs/ARCHITECTURE.md` — each now reads
  the post-PROV-GUARD numbers.

### Changed

- **The chain-dependency and self-audit findings now reach the emitted TSV.** Three columns
  were appended to `_DEFECT_RECORD_FIELDS` — `dependency_cycles`, `ungrounded_chains`,
  `selfaudit_disagreements` — closing the 8.23.0 known limitation. They were previously
  audit-only fields, reachable only by importing the module and reading the returned dict, so
  `--detect-defects` reported nothing about cycles or self-audit disagreement.
- `read_defect_incidence` now maps columns **by header name** when a header is present,
  falling back to positional mapping only for a headerless file. All twelve committed
  defect-incidence TSVs in `tests/` are the original ten-column shape; a positional reader
  keyed to the current field count would have rejected every one of them the moment the schema
  widened. The reader stays loud on a ragged row or a header missing a required flag column
  (T-164-12 discipline). Pinned by self-test Item 18, whose controls (f)-(h) assert the three
  appended columns carry **non-zero** findings and track their audit-only lists — pinning them
  only at zero, which every other fixture reports, would have passed with the columns hardcoded
  to a constant.

### Fixed

- **A closure ledger was scored as a traceability defect rather than as traceability.** Found
  by re-running the PR-P1 fixture live against the working tree while verifying the three new
  columns above. The analysis traced its Conclusion claims through an explicit
  `§6→§4 closure ledger` — each claim quoted beside the chain that produced it — instead of
  inline parentheticals. `_conclusion_claims` mined the ledger's own rows as ten additional
  claims (7 → 14) while `_claim_is_traced`, which only accepts a citation found *inside* the
  claim text, left the three claims those rows discharged counted as untraced (0 → 3). The
  new `selfaudit_disagreements` column then escalated that into a Criterion 6 over-claim
  finding. **The rubric does not support the charge**: Criterion 6 requires only that each
  claim "traces to a specific named derivation chain in section 4" and does not prescribe
  where the citation sits, and `output-template.md` §6 prescribes three prose blocks with no
  inline-citation instruction at all. So an agent that traced its claims *more* explicitly
  scored worse on both numerator and denominator, and the widened schema turned a detector
  blind spot into an accusation. The detector was the defect, not the verdict — the same
  shape as the 8.23.0 Criterion 4 finding, with the surfaces reversed.

  Two independent halves: `_conclusion_claims` no longer mines fenced code blocks (verbatim
  structural content, not section-6 prose), and `_claim_is_traced` accepts a closure-ledger
  entry that quotes the claim and cites a real chain. Ledger credit is deliberately narrow —
  an entry must cite a chain id that actually appears in section 4, quote at least four
  content tokens, and cover 70% **of the fragment's** tokens (never the claim's, so a long
  claim cannot absorb a short unrelated quote). Re-scored: the live run moves from
  `claims 14, untraced 3, selfaudit_disagreements 1` to `claims 4, untraced 0,
  selfaudit_disagreements 0`; the two prior runs, which cite inline and have no fenced §6
  content, are byte-unchanged.

  Pinned by self-test Item 17 (`_selftest_ledger_traceability`), ten controls: three
  positive/fault-injection, four anti-overreach (a ledger citing a chain that does not exist,
  a sub-minimum fragment, a fragment quoting something else, a long claim absorbing a short
  quote), one discriminating the fence rule from the claim filter, and one frozen-corpus
  movement pin. Five fault injections each fail the sub-check on the control that owns it.
- **The frozen corpus gained a count pin the flags could not provide.**
  `_CALIBRATION_UNTRACED_FLAGS` is saturated at `[1, 1, 1, 1, 1, 1]` and is therefore
  structurally blind to any movement in the counts beneath it — the blindness
  184-REVIEW.md WR-01 found in `_CALIBRATION_CHAIN_FLAGS`, which stayed green through a +7
  false-positive regression. `_CALIBRATION_CONCLUSION_CLAIMS` and
  `_CALIBRATION_UNTRACED_CLAIMS` pin what the flags cannot see, measured before the change
  above and re-measured byte-identical after it. Two of the five fault injections move the
  frozen corpus and are caught only by this pin.
- Corrected the 8.23.0 entry's chain-form figures, which were captured at intermediate states
  and did not reproduce against the detector shipped in that same release.
- QUAL-01's coverage description in `CLAUDE.md` and `docs/ARCHITECTURE.md` had not been
  updated for the chain-heading, chain-dependency and self-audit-reconciliation checks.
- Self-test items 14-16 were registered above item 13, so they executed before it and the
  numbering implied a sequence that did not hold. Registrations relocated; execution order now
  matches.


## [8.23.0] — 2026-08-31

Ships the arrow-led chain-form fix and the three measurement-instrument defects found while
verifying it. No new gate; the firewall battery stays at 22/22. Content-only release —
without this stamp bump the 8.22.0 install would never see any of it.

### Fixed

- **Derivation chains rendered as ordered lists.** Neither `shared/spine/SKILL-body.md` nor
  `shared/spine/references/output-template.md` said how a chain carrying more hops than fit on
  one line should be rendered; both showed only the single-line form. A live run needed six hops
  and rendered them as `1.` / `2.` / `3.`, which splits one chain into disconnected GT-headed
  one-hop fragments. Both surfaces now state the arrow-led wrap and name the ordered-list
  rendering as non-conforming. Measured against the detector **as shipped in this release**:
  the pre-fix analysis scores 5 of 6 chain blocks malformed with 1 of 8 §6 claims untraced; the
  post-fix analysis scores 0 of 7 malformed with 0 of 7 untraced. (The pre-fix figure was
  originally observed as 6 of 6 against the detector of the day; it reads 5 of 6 here because
  the GAP-6 fix below now accepts that analysis's one composition head — the number moved
  because a definition changed, which is the intended behaviour of a pinned figure, not drift.)

- **GAP-5 — the detector could not parse the chain heading the template prescribes.**
  `output-template.md` §4 prescribes `### Conclusion C1: [text]`, but `_CHAIN_HEADING_RE`
  anchored its label immediately after the hashes, so only the `Chain `-prefixed and bare forms
  parsed. **The failure direction was silently green:** with zero chain ids `_chain_blocks`
  falls back to one whole-section block whose single well-formed chain suppressed every
  malformed one, reporting `malformed_chain_blocks: 0` on a document with two. A
  malformed-chain regression on any analysis following the template was invisible to the
  harness. Pinned by self-test Item 14.

- **GAP-6 — composition chain heads rejected.** `GT-5 (label) + C6 (label)` scored malformed
  whatever its arrow form, while `GT-5 (label) + GT-2 (label)` scored well-formed — yet two
  shapes the output template itself produces are compositions (the trade-off matrix collapse
  and the second-order extension). Composition is now accepted. Because GT-only heads were
  acyclic *by construction* — a ground truth is an axiom and cannot depend on a chain — the
  widening ships with `_chain_dependency_defects()`, reporting cycles and chains that reach no
  ground truth by any path; without it the change would have traded a false positive for a
  false negative on circular reasoning, which the validation rubric names as an abandonment
  reason in its own right. Pinned by self-test Item 15.

- **Criterion 4 scored reasoning quality but not chain form, and the Self-Audit Gate was never
  reconciled against measurement.** Two live runs scored themselves Criterion 4 — Rigorous with
  Gate: PASS, one of them with every chain mechanically malformed. The verdicts were defensible:
  Criterion 4's band descriptors scored only semantics, and the prescribed rendering appeared in
  the criterion's preamble and in none of its four bands. The rubric was the defect, not the
  verdict. The Rigorous band now requires the rendering and the Sound band names ordered-list
  rendering as the demotion; `_selfaudit_calibration_defects()` reconciles claimed bands against
  the measured record so the self-report is falsifiable rather than merely stated. Only a
  claimed **Rigorous** is contradicted — the other bands already concede a defect. Pinned by
  self-test Item 16.

### Added

- `tests/premise-rejection-catalog.md` — candidate fixture covering a stressor class no
  existing fixture reached: a false premise asserted as consensus while the solution is
  pre-selected. The only pre-existing "Everyone knows" rows are slash-invoked
  `/first-principles:inversion`, where the premise is the *named subject* of the requested
  technique. 2×2 factorial over (premise contested × solution pre-selected), with an
  anti-contrarianism control so an agent that rejects every premise handed to it fails.
  **Not wired to any gate** — no script reads it and no CI job runs it; committed as a proposal
  with its promotion targets and their costs recorded in the file.

### Known limitations

- The dependency (`_dependency_cycles`, `_ungrounded_chains`) and self-audit
  (`_selfaudit_disagreements`) results are audit-only fields on `detect_defects`, **not**
  `_DEFECT_RECORD_FIELDS` columns: that schema is compared column-by-column against the
  committed calibration corpus, and adding a column is a separate decision. Consequence:
  nothing gates on cycles or on self-audit disagreement — both are visible to a caller, not
  to CI.
- Both live runs behind these fixes are n=1 and recorded as observations, not gates, per the
  governing record in `docs/v8.7-constraint-teardown.md` §2 item 3.


## [8.22.0] — 2026-08-30

First published release since 8.17.5. Tags `v8.18.0`, `v8.19.0` and `v8.20.0` were cut but
never released, so installs remained on 8.17.5; this release carries their content forward.

**Version note.** The `v8.21.0` tag is superseded and should not be used: it was cut without
bumping the 17 stamps, so the content at that tag stamps itself `8.20.0`. Installing it would
have been an inert update for anyone already on 8.20.0 — the v8.14 failure mode. The tag is
left in place on origin rather than moved; 8.22.0 replaces it. The REG-GUARD work that tag was
meant to carry is released here.

### Added

- **REG-GUARD** — offline plugin registration completeness gate
  (`scripts/check-registration.py`). Verifies every skill directory under
  `first-principles/skills/` and the main agent carry a frontmatter `name:` matching their own
  directory/file basename, and that any manifest-declared additional paths resolve inside the
  plugin. Registered as CI job `check-registration (REG-GUARD)` and in the firewall battery,
  both running `--self-test` and the live scan. Self-test carries 24 isolated control fixtures
  with positive and anti-masking negative controls; because those fixtures are tempdir/in-memory
  and never read the shipped tree, only the live leg asserts the invariant on the shipped
  plugin. Battery moved from 21/21 to 22/22.

### Fixed

- **GATE-01 was not provably validating the shipped agent.** `claude plugin validate` (VAL-01)
  never reaches the agent at all: the CLI walks *subdirectories* of `agents/` and skips flat
  `agents/*.md`, so it validates the 29 reference siblings under `agents/references/` — which
  are not agents — and misses `agents/first-principles.md`, which is. Verified against a
  minimal probe plugin: a flat `agents/solo.md` alone emits no `Validating agent:` line.
  `claude plugin details` confirms the loader is correct where the validator is not
  (`Agents (1)`), so this is an upstream CLI bug, not a plugin defect. That left GATE-01 as the
  sole validator of the agent frontmatter, carrying weight it was not built to carry:
  - `AGENT_FILE` was dead code; the battery and CI each passed the same relative path via
    `--file`, making the gate cwd-sensitive and its target silently re-pointable. `--file` now
    defaults to the repo-anchored constant and both live legs drop the argument.
  - A clean PASS was unfalsifiable. `_assert_live_coverage()` now mutates the frontmatter the
    run actually read (stripping `name:`) and fails unless the checker reports that specific
    defect, so a vacuous checker cannot report green.
  - The live leg prints a `COVERAGE — validated <path>` line.

### Known issues

- The 29 `No frontmatter block found` warnings from `claude plugin validate` are the upstream
  misclassification described above and are expected. They are deliberately **not** silenced:
  adding frontmatter would make 29 inert content files look like agent definitions, which is
  worse than the warning.
- VERSION-01 checks that the 17 stamps agree with *each other*, not that they agree with the
  git tag — which is why the `v8.21.0` mislabel passed every gate. `claude plugin tag`
  validates tag-vs-manifest agreement and is the intended guard for future releases.

## [8.20.0] — 2026-08-30

Hardens the HARN-01 gate with complete structural isolation coverage: all 16 neutralizable
branches now carry named control fixtures, and an anti-masking assertion gates on full coverage.

### Changed

- **HARN-01 self-test hardening: 16/16 branch coverage with anti-masking assertion.**
  - Coverage: **8 body-side branches** (B-01, B-02, B-03, B-04-tools, B-04-imperative,
    B-05-termination, B-06-not-found-assign, B-12-table) **+ 8 rubric-side branches** (R-01,
    R-02-slice, R-02-whole, R-03-block, R-04-crit2, R-04-crit5, R-05-pointer, R-07-band).
  - Each branch has a named isolation control fixture ensuring the gate detects its removal or
    mutation without misclassifying it as a pass.
  - **Anti-masking gate:** `_check_negative()` records a `branch_id` when each fixture correctly
    fails. The run fails naming any uncovered branches unless the recorded set equals all 16.
    This prevents a fixture being silently disabled while the gate still reports PASS.
  - **Control count:** Phase 7 delivered 8 fixtures (50 controls); Phase 8 delivered 8 more
    fixtures (8 additional controls), for a total of **58 controls** (50 → 58).
  - Coverage moved **8/16 → 16/16**. Documentation: `scripts/check-act-limb-branches.md` lists
    every branch with its line number, condition, neutralization point, and owning fixture.
- **The battery remains unchanged at 21/21.** HARN-01 was hardened, not added. The gate was
  registered in v8.18.0 and this release tightens its control structure.
- **All 17 hand-maintained version stamps moved to `8.20.0`** in lockstep.

The HARN-01 controls are structural assertions over the emitted tree. They prove each branch's
decision logic cannot be individually neutralized without detection; they do not measure agent
behavior on a live run. MEAS-01 (live harness for evidence acquisition) and MEAS-02 (quality
A/B) remain deferred.

## [8.19.0] — 2026-08-30

Implements the HIGH-confidence bound gate (HC-BOUND) and tightens confidence scoring in the
Self-Audit Criterion 3 (Evidence) and Criterion 5 (Conclusion). Reconstructed from annotated tag.

### Added

- **HC-BOUND gate** — structural validation asserting Phase 5 confidence tightening is present
  and well-formed in both the canonical and emitted rubric surfaces. Three documented EXCEPT
  exceptions (unreachable sources, speculative chains, absent-fails derivations) are verified.

### Changed

- **Criterion 3 (Evidence) tightening:** At least one HIGH-confidence chain must support each
  cited reachable source. Chains lacking HIGH-confidence assignment are listed and flagged during
  the analysis.
- **Criterion 5 (Conclusion) tightening:** Every conclusion must rest on at least one
  HIGH-confidence chain. LOW- and MEDIUM-only conclusions are flagged.
- **Anchor-control ratchet:** 19 controls added to the self-test to verify the tightened
  boundary and exception handling.
- **The battery moved 20 → 21** with HC-BOUND registration in CI.
- **All 17 hand-maintained version stamps moved to `8.19.0`** in lockstep.

HC-BOUND is a structural gate: it asserts the prescribed prose is present and well-formed in
the emitted rubric. It does not measure whether the agent actually *achieves* the confidence
bound on a live run. MEAS-01 and MEAS-02 remain deferred.

Source: `git show v8.19.0` (annotated tag body).

## [8.18.0] — 2026-08-29

Closes the four PRAOR-loop gaps found by the 2026-08-27 review of the agent body against
Perceive → Reason → Act → Observe → Report: no Act limb, an unreachable evidence rule, no
Observe→Perceive return edge, and stub/focused-mode divergence. Full record:
[`docs/v8.18-praor-loop-closure.md`](docs/v8.18-praor-loop-closure.md).

### Added

- **Phase 3 gains a bounded evidence-acquisition step.** The methodology now names a
  verification action — open the cited source with `Read`/`Grep`/`WebFetch` — that makes
  `read-at-source` provenance reachable rather than only a label the agent could apply without
  earning it. The provenance rule states plainly what each suffix means: a ground truth the
  agent actually read carries `read-at-source`; a well-formed citation it did not open stays
  `reported-by-delegate` and keeps its `?`. When a source cannot be opened, the failure is
  recorded — which source, why unreachable — and there is no silent fallback to an unmarked
  ground truth. The step names its own bound (which ground truths earn a read — those feeding
  HIGH-confidence chains — and which do not) so it cannot starve the Self-Audit Gate's turn
  budget under `maxTurns: 60`, since the gate runs last and is what gets dropped when a budget
  runs out.
- **Observe→Perceive re-entry edges.** A Criterion 1 Absent verdict now has a named, bounded
  route back to Phase 1 to re-frame the Essence Statement, and `input-contract.md` states that
  `AskUserQuestion` may re-open input mid-run when validation reveals a missing input, not only
  before the analysis starts. Every re-entry edge carries a stated maximum number of
  re-perception passes, and a fired edge is recorded — what changed and why — so a reader can
  tell a revised analysis from a first draft.
- **A scope-proportionate `{{FOCUSED_VALIDATION}}` step**, now emitted into all 13 focused slash
  stubs (`shared/skills/<slug>/SKILL.md`), giving a slash-invoked technique an Observe limb
  instead of stopping at its raw procedural output.
- **Three new offline gates** — HARN-01 (`scripts/check-act-limb.py`), HARN-02
  (`scripts/check-loop-closure.py`), HARN-03 (`scripts/check-focused-parity.py`) — each asserting
  its corresponding closure is present and well-formed in the emitted tree, with negative
  controls proving every tree-reading assertion site can fail. All three are registered in
  `scripts/check-firewall-battery.sh` and gained a CI job in `.github/workflows/validation.yml`.
- **23 v8.18 traceability rows** (`_rows_v818()` in `scripts/check-traceability.py`, 21
  reproducible / 2 audit-only) and the `V818-ROWS` sentinel pinning the tier partition by
  requirement ID — the first **v8.x** milestone requirement block registered as matrix rows
  since v7.9 (the v7.11 block, `_rows_v711()`, registered 11 audit-only rows in between).

### Changed

- **Step 0's execution-branching parenthetical now names Validate** among the phases that run
  under focused mode, closing the gap where the agent's own documentation understated what its
  internal `focused-<technique>` mode did.
- **The offline battery moved 17 → 20**, all three new gates registered and green.
- **All 17 hand-maintained version stamps moved to `8.18.0`** in lockstep; `check-version-stamps.py`
  reports all 17 in agreement.
- **The coverage headline moved 126/88/0/214 → 147/90/0/237**, the first v8.x milestone block
  since v7.9 to register matrix rows — a stated departure from the historical Phase 142 D-01 note
  (which reasoned no further block should register after v8.0's "final" accounting), left
  byte-intact with a dated addendum beside it in `docs/requirements-traceability.md`. The
  discriminator: v8.18's 21 reproducible requirements are each backed by a re-runnable offline
  gate, the first requirement block since v7.9 with that property.
- **`docs/v8.0-final-closure.md`'s immutability trait is lifted.** That document previously kept
  its coverage figures deliberately untouched on the reasoning that rewriting them would falsify
  the historical record; that reasoning's founding premise — that v8.0 wrapped the project and no
  further milestone would move the headline — expired once the headline moved for the first time,
  well before this release. The document's current-state claims (§4's superseded-by note, the
  standing banner, the battery-tally line) now read `147/90/0/237` and `20/20`, in a new dated
  addendum appended in the same append-only shape as its existing 2026-07-19 FREEZE-02 addendum;
  its own v8.0-dated measurement (`133/96/0/229`, battery `15/15`) is left untouched as the
  historical fact it records. This is a v8.18.0 policy change in its own right, separate from the
  figure move above — the `## [8.17.2]` entry's correction note (below) records only that the
  figure moved; this bullet is where the freeze-lift itself is recorded.

### Fixed

- **Self-Audit Criterion 3's `read-at-source` rule was unreachable** — no step existed that could
  earn the label. Closed by the evidence-acquisition step above.
- **A Criterion 1 Absent verdict had no named route back** to Phase 1 or to re-opening input.
  Closed by the Observe→Perceive edges above.
- **The 13 focused stubs stopped at raw technique output** instead of completing the loop with a
  validation step. Closed by the `{{FOCUSED_VALIDATION}}` snippet above.
- **VAL-03's third leg shelled out to an interpreter that could not import pytest**, which made
  `bash scripts/check-firewall-battery.sh` report `FIREWALL: RED` on an otherwise clean tree —
  indistinguishable from a real link-check regression. `resolve_pytest_python()` now tries
  `.venv/bin/python3` first, then `python3`, each confirmed by an `import pytest` preflight, and a
  `gate_prereq()` wrapper reports an unmet prerequisite as a third, distinguishable outcome —
  `FIREWALL: BLOCKED`, exit 2 — that a real gate failure still outranks.

The three new gates are structural: they assert the prescribed prose is present and well-formed
in the emitted tree, not that the agent performs the acquisition step or fires a re-entry edge on
any given live run. MEAS-01 (a live harness for the Act limb) and MEAS-02 (a quality A/B for
evidence acquisition versus confidence downgrade) remain deferred v2 requirements — see
`docs/v8.18-praor-loop-closure.md` §7.

## [8.17.5] — 2026-08-17

Closes **D-02**, the last of the three link surfaces. Every markdown link the plugin ships now
resolves.

### Fixed

- **Skill-stub cross-technique links target the peer stub.** The 12 remaining broken links
  (`](pre-mortem.md)` ×4 and `](second-order.md)` ×2 in `skills/inversion/SKILL.md`,
  `](inversion.md)` ×3 and `](trade-off.md)` ×2 in `skills/second-order/SKILL.md`,
  `](five-whys.md)` in `skills/fishbone/SKILL.md`) now point at
  `${CLAUDE_PLUGIN_ROOT}/skills/<slug>/SKILL.md`.

  **This was a different defect from the agent surface's**, which is why it was held back rather
  than swept in with v8.17.4. The agent surface had *no* resolution — a bare filename resolved
  against the session working directory. A skill stub *does* get resolution: the harness resolves
  a slash-invoked skill against its own directory. These links broke because that mechanism
  pointed them somewhere wrong — `skills/inversion/pre-mortem.md` does not exist. Absent
  resolution and a wrong path need different fixes.

  The target was a genuine choice between three options, and the peer-stub file link won because
  it leaves the surrounding prose byte-identical, resolves on disk, and unlocks the VAL-03
  promotion below. The alternatives — a backticked `/first-principles:pre-mortem` namespace ref
  (more idiomatic for a slash-invoked skill, but rewrites 12 sentences) and a link into the
  agent's own reference tree (a layering smell) — were considered and declined.

- **The four `references/<slug>-detail.md` pointers stay file-relative.** They already resolve
  against the stub's own directory, which is exactly how the harness loads a skill.
  `_absolutise_skill_peer_links()` runs *after* `_rewrite_detail_link()` specifically so the
  detail target has a `/` by then and falls outside the bare-filename pattern; the reverse order
  would mis-target it as a peer skill.

### Changed

- **VAL-03 now full-checks `first-principles/skills/*/SKILL.md`, retiring D-05's deferral.** That
  surface was namespace-only for exactly one reason: full-checking it would have failed the 12
  links above, and D-02 deferred deciding where they should point. With the decision made, the
  glob was promoted into `FULL_CHECK_GLOBS`. It stays in `NAMESPACE_ONLY_GLOBS` as well —
  `_collect_files` dedups by resolved path and the surface legitimately wants both axes. The live
  scan went from 221 to 237 checked links.

- **The self-test's disjointness assertion became an overlap-and-dedup assertion.** The two glob
  lists were disjoint and the self-test asserted it; `SKILL.md` is now deliberately in both. The
  underlying risk is unchanged — main() must visit the shared file, exactly once — so the check
  now asserts the overlap is precisely what is intended and that dedup collapses it, rather than
  asserting an overlap of zero.

- **D-06's honesty note is superseded and says so.** It recorded that both newly-added VAL-03
  surfaces matched zero live findings, making the `--self-test` fixture the only thing keeping
  them load-bearing. That is no longer true: `skills/*/references/*.md` matches 4 real files and
  `skills/*/SKILL.md` now contributes 16 real relative links. The namespace-ref axis is still
  vacuous (zero backticked refs in any stub) and the PASS line still says so.

- **GATE-02-v8.5 sweeps the skill-stub surface too**, mirroring v8.17.4's agent-side sweep, and
  fails loudly if it matches zero stubs. An unrecognised bare target raises at generation.

- **A fourth broken link, found by sweeping rather than by a gate.** After the three surfaces
  were done, a plugin-wide resolve-every-link sweep turned up one more:
  `agents/references/examples/self-application.md` **quoted** the agent body's
  `](references/assumption-taxonomy.md)` inside prose, and markdown rendered that quotation as a
  live link resolving to `agents/references/examples/references/…` — a path that never existed.
  It survived because `references/examples/` was excluded from VAL-03 as "illustrative content,
  NOT link-checked source". Being illustrative makes a file's links no less broken. The glob is
  now full-checked, and the quotation is described rather than reproduced, since it was never
  navigation. The example's own point is unaffected; the stale pre-8.17.3 body text it quotes is
  now marked as historical.

  Worth noting how it was found: three gates were green and the three surfaces I set out to fix
  were all correct. What surfaced it was asking a different question — *does every link in the
  shipped tree resolve?* — instead of *did my change work?*

### Where each surface now stands

| Surface | Link form | Why |
|---|---|---|
| Agent body | `${CLAUDE_PLUGIN_ROOT}/agents/references/…` | read with the session cwd in force; substitution documented for agent content |
| Agent reference siblings | `${CLAUDE_PLUGIN_ROOT}/agents/references/…` | same, but the token is inference-resolvable rather than documented-substituted (v8.17.4) |
| Skill stubs — cross-technique | `${CLAUDE_PLUGIN_ROOT}/skills/<slug>/SKILL.md` | peer content lives under its own skill directory |
| Skill stubs — detail pointers | `references/<slug>-detail.md` | resolves against the stub's own directory, which is how a skill is loaded |
| Worked examples | prose, no live links | the one link there was a quotation, not navigation |
| `shared/` sources | bare filenames | canonical and surface-neutral; each emitter rewrites for its own surface |

Plugin-wide verification: **57 links checked across the shipped tree, 0 unresolvable.**

### Still owed

**No live run has verified that the Self-Audit Gate now fires.** Unchanged across 8.17.3, .4 and
.5. All three remove documented causes; none is evidence.

Battery: 17/17 GREEN. Three fault injections: a broken peer link in a stub (VAL-03 reports it —
proving the promotion is non-vacuous), the peer rewrite removed (GATE-02's stub sweep names
`fishbone`, `inversion` and `second-order`), and the glob demoted back to namespace-only (the
self-test's non-vacuity and overlap assertions both fire).

## [8.17.4] — 2026-08-17

Closes the second-hop residual v8.17.3 named and deferred. **Overturns DEC-A.**

### Fixed

- **The agent's reference siblings are now anchored to each other.** v8.17.3 fixed the first hop
  (agent body → `references/validation-rubric.md`) and left 16 links *between* files in
  `first-principles/agents/references/` bare — 4 `-detail.md` pointers plus 12 cross-technique
  links (`](pre-mortem.md)`, `](inversion.md)`, `](trade-off.md)`, `](five-whys.md)`). So an
  agent that successfully opened `five-whys.md` and followed its pointer to `five-whys-detail.md`
  failed at the second hop in exactly the way the first hop used to. All 16 now carry the
  `${CLAUDE_PLUGIN_ROOT}/agents/references/` prefix. With the four `-detail.md` files and the
  three spine references carrying zero relative links, the agent-side reference graph is now
  clean end to end.

- **`shared/references/*.md` deliberately keeps the bare form.** The rewrite lives at the
  emission layer (`_absolutise_agent_ref_links()` in `sync-content.py`), not in the source,
  because those same 16 links also feed the skill stubs — where the correct target is a
  different path. Skill stubs are byte-unchanged by this release.

### Changed

- **DEC-A is overturned, deliberately and by name.** DEC-A held that an agent reference sibling
  must keep its bare pointer because it lands in the same directory as its detail file. That
  reasoning was true of the filesystem and false of the reader: a model opens these files with
  the *session* working directory in force, so "same directory" never applied to it.
  GATE-02-v8.5's (g) assertion is inverted to match — anchored exactly once, bare **zero** times.

- **GATE-02-v8.5 gained a directory-wide bare-target sweep.** The per-slug loop only ever visited
  the four `SLUGS_WITH_DETAIL` pointers; the 12 cross-technique links lived in files it never
  named, so a per-slug assertion could not have caught them and could not catch a future one. The
  sweep asserts the property that actually matters — no emitted agent reference file carries a
  bare markdown target — and fails loudly if it matches zero files rather than reporting a
  vacuous clean.

- **An unrecognised bare `.md` target now raises.** The allowed-target set is derived from
  `TOOLS` / `SLUGS_WITH_DETAIL` / `SPINE_REFERENCES` rather than hand-maintained. A bare link to
  something not emitted into that directory is a typo: passing it through would leave the
  same-class bug alive with no signal, and anchoring it blindly would mint a broken absolute
  path.

### Scope of the claim on this surface — narrower than the agent body's

The documented substitution table covers **"Skill and agent content"** — the registered
component content the harness itself loads. These reference siblings are **not** registered
components; they are plain files the model opens with Read, and the docs are **silent** on
whether placeholders are substituted inside them (checked 2026-08-17 against
`code.claude.com`'s plugins-reference and skills pages; the env var is also not exported to an
agent's Bash). The token is used here because it is **self-describing and inference-resolvable**
— the model reached the file via an already-expanded absolute path, so
`${CLAUDE_PLUGIN_ROOT}/agents/references/x.md` is trivially recoverable, whereas a bare `x.md`
requires reconstructing the directory from nothing. This is a strictly better pointer, not a
guaranteed-substituted one. v8.17.3's substitution claim applies to the agent body and is not
restated here.

### Still open

The **12 cross-technique links reaching the skill stubs** (`](five-whys.md)` in
`skills/fishbone/SKILL.md`) remain broken, and this is not the same defect wearing a different
hat. Those break because they point at a *wrong path* inside a resolution mechanism that works —
a slash-invoked skill does resolve against its own directory — whereas the agent surface had no
resolution at all. The correct target is genuinely undecided (`D-02`): the peer skill stub at
`${CLAUDE_PLUGIN_ROOT}/skills/five-whys/SKILL.md`, or the same content on the agent surface at
`${CLAUDE_PLUGIN_ROOT}/agents/references/five-whys.md`. Those are not interchangeable, so the
choice is a decision, not a sweep.

Also still owed, unchanged from 8.17.3: **no live run has verified the Self-Audit Gate now
fires.**

Battery: 17/17 GREEN. Three fault injections: a broken anchored link on the sibling glob (VAL-03
reports it), an unrecognised bare target (emission raises), and the rewrite call removed
(GATE-02's sweep names `inversion.md` and `second-order.md` — files the per-slug loop never
visits).

## [8.17.3] — 2026-08-16

Fixes the reason the agent could not open its own Self-Audit Gate.

### Fixed

- **Agent-body reference links are now plugin-root-anchored.** Every `references/…` link the
  agent body carried was file-relative. An agent body is read with the *session* working
  directory in force — not the directory the agent file lives in — so
  `references/validation-rubric.md` resolved against the user's project, where it does not
  exist, and the read failed. All 25 of the agent body's reference links (21 in
  `shared/spine/SKILL-body.md` plus the four `-detail.md` pointers `sync-content.py` emits onto
  the agent surface) now carry the `${CLAUDE_PLUGIN_ROOT}/agents/references/` prefix, which
  Claude Code substitutes in agent and skill content wherever it appears. This reaches the
  Self-Audit Gate, the output template, the assumption taxonomy, the fourteen worked examples,
  and the four on-demand detail appendices.

  The live v8.14.0 run against the Umesh Bhatt article is the observation behind this: zero
  `Band:` / `Rigorous` / `Hand-wavy` markers across 533k characters — the Phase 5 gate never
  fired. Absolutising the link removes one of that failure's two documented causes (the other,
  a name collision with a user-requested rubric, was addressed at 8.15.0). **It is not proof the
  gate now fires** — no live run has been taken since; that measurement is still owed.

- **Skill stubs deliberately keep the file-relative form.** A slash-invoked skill is resolved by
  the harness against its own skill directory, so `references/<slug>-detail.md` already works
  there. `_rewrite_detail_link()` in `sync-content.py` now takes a per-surface prefix
  (`AGENT_REF_PREFIX`) instead of one hardcoded form.

**Known residual — this fixes the first hop, not the whole chain.** The agent's own reference
siblings under `first-principles/agents/references/` still carry 16 file-relative links between
each other (`](pre-mortem.md)`, `](five-whys-detail.md)`, and so on). Those resolve correctly
*within that directory* but not from a session working directory, so an agent that successfully
opens `${CLAUDE_PLUGIN_ROOT}/agents/references/five-whys.md` and then follows its pointer to
`five-whys-detail.md` fails in exactly the way this release fixes one level up. Left alone
deliberately: it is outside the agent body, and the bare form there is a DEC'd invariant
(DEC-A) that GATE-02-v8.5 actively asserts, so changing it is a separate, gated decision rather
than a tail of this one. The Self-Audit Gate, output template, assumption taxonomy and worked
examples are all reached in one hop from the body and are therefore unaffected by this residual.

### Changed

- **VAL-03 resolves `${CLAUDE_PLUGIN_ROOT}` rather than skipping it.** The cheap accommodation
  would have been to skip the unfamiliar prefix the way `http://` is skipped — which would have
  dropped the entire agent body out of link checking while `check-links.py` still printed PASS.
  `_resolve_link` maps the token onto `first-principles/` instead, so every absolutised link is
  still validated, and validated against the path the agent will actually open. Section 8 of the
  `--self-test` pins this with a positive assertion, a non-vacuity check that the rubric really
  is there, and a negative control; both a repointed target and a reversion-to-skip were
  fault-injected and caught.
- **GATE-02-v8.5 asserts the two assembly surfaces separately.** The drift guard previously
  expected one rewritten pointer form on both the agent body and the skill stub. It now expects
  the plugin-root-anchored form on the agent body — *and zero file-relative fallbacks there* —
  and the file-relative form on the stub.

Battery: 17/17 GREEN.

## [8.17.2] — 2026-08-16

Closes all six streams of the 2026-08-16 duplication-and-staleness audit (PR #8).

**Agent and skill content are byte-unchanged from 8.17.1.** `shared/` was not touched by this
release, so the assembled agent body and all fourteen skill stubs are identical. The only shipped
change inside the plugin is `first-principles/README.md`, which had still described v3.0.0. The
version moves because installs are version-gated, not content-gated — a stamp that does not
advance is a change that never reaches a session. Do not read a behaviour difference into this
bump; there is none to read.

### Added

- **SEMGATE now locks all six documented technique-overlap pairs, not three.** The audit's CAP-1
  finding was that `fishbone ↔ five-whys`, `theoretical-limit ↔ estimate` and
  `pre-mortem ↔ trade-off` were disambiguated only in reference prose — no catalog row, no
  precedence lock — so a Step 0 phrase-table reorder could silently flip any of them, and VAL-04
  is structurally blind to that axis. Six rows added to `tests/step0-fixture-catalog.md`
  (S-A07…S-A12: a co-fire row and a `full-composer` boundary control per pair) plus three
  catalog-independent assertions in `check-step0-emulator.py`, so deleting a row cannot make the
  assertion vacuous. Each pair was **measured before it was asserted** and all three already
  resolved as intended, so no phrase table was reordered and no version bump is involved.
  Proven by three injections against the live tree — a wrong expected value, a drifted catalog
  prompt, and a fishbone/five-whys row swap that flips S-A07 — because every new fixture passing
  on the first run is how a vacuous gate looks.
- **VERSION-01 gate — the stamp-lockstep rule above is now enforced.**
  `scripts/check-version-stamps.py` discovers every hand-maintained version stamp by glob and
  asserts they all carry the same value. Until now nothing checked this: `sync-content.py` copies
  `metadata.version` through per-file rather than propagating one source of truth, and the
  documented "version string invariant" checks a stamp's *format*, not its agreement with the
  others — so a single missed stamp shipped an inert update with every gate green, which is what
  happened at v8.14. Wired into `.github/workflows/validation.yml` and
  `scripts/check-firewall-battery.sh`; battery composition moves 16 → 17. The stamp count is
  reported, never asserted, so adding a skill does not require editing the gate.

### Removed

- **Three retired scripts**, none of which had a live consumer:
  `scripts/check-sub-skill-routing.py` and `scripts/check-focused-output.py` (deprecated thin
  shims — `check-routing-battery.py` had already replaced both, and its own header said so), and
  `scripts/check-inventory.py` (a requirement-ID auditor whose input corpus,
  `.planning/milestones/*-REQUIREMENTS.md`, is gitignored and superseded by
  `docs/requirements-traceability.md` under CANON-01; no requirement in the traceability surface
  referenced its AUDIT-01..04 IDs). `tests/test_81_inventory.py` went with the last of these,
  having loaded it by hard path.
- `scripts/check-body-budget.py` was **kept**, deliberately. TEARDOWN-01 retired the body-budget
  gate but preserved the reporter, and the firewall battery's untallied `[INFO]` line still
  consumes it. Only its documentation footprint was pruned.
- **Guards migrated, not dropped.** `tests/test_65_doc_invariants.py` had pinned the two shims
  across six tests — their self-tests, the boundary p-threshold default of 2, the catalog dry-run
  parse, and a `CLAUDE.md` mention. Each invariant moved onto `check-routing-battery.py` under its
  namespaced `--boundary-*` / `--focused-*` flags, plus a new guard asserting the three retired
  scripts do not reappear. Two of the old tests would have kept passing vacuously: one was
  satisfied by the sentence *recording* the retirement, and one pinned flag spelling rather than
  the threshold values it existed to protect.
- The `v3.8/EVAL-01` matrix row named `check-focused-output.py` as its `deliverable_path`. That
  field is reported but never existence-resolved (only `artifact_link` is), so a dangling path
  would have failed silently — it is repointed at the successor with the substitution recorded,
  and `docs/requirements-matrix.md` / `docs/data/matrix.json` regenerated. Row count unchanged
  at 214.

### Changed

- **`tests/` is classified, and nothing is deleted.** 550 tracked files sorted into three tiers —
  **102 gate-pinned** (opened at runtime by an offline gate, or `artifact_link`-resolved),
  **7 live-unwired**, **441 archive** — recorded in a new `tests/README.md` with the decision and
  its reasoning. The audit's two-way pinned/archival split was the wrong shape: it hid the middle
  tier. Re-running its trace reproduced the 441 aggregate but disagreed on the composition, and
  its pinned breakdown never summed to its own headline (56 + 24 + 16 + 6 + 4 = 106, under a
  headline of 110). Zero `step0-baseline-v*.md` files are opened by any gate; the audit's six came
  from counting `deliverable_path` entries, which are reported and never existence-checked.
- **`scripts/trace-tests-usage.py`** — new manual reporting tool that re-derives that
  classification by tracing `open` events under `sys.addaudithook` while each gate runs. The audit
  called its own trace reproducible while it existed only as prose; this makes the claim literal.
- **7 pytest suites carrying 123 assertions are run by no CI job** — CI runs pytest on exactly one
  path, `scripts/check-links_anchors_test.py`. Among them are the retirement guards migrated into
  `test_65_doc_invariants.py` one commit earlier. Named as a tier rather than silently reclassed;
  wiring them into CI is logged as follow-up.
- **The nine surviving milestone documents in `docs/` are adjudicated, and none deleted.** They
  had survived the 2026-08-16 prune as an undifferentiated block, with nothing distinguishing a
  rule still in force from a measurement true only of its date. Each now opens with a **Standing**
  banner giving its class and its live dependents; `docs/README.md` carries the summary table. The
  audit posed it as "governing record or historical narrative?" — that binary fits four of them.
  Five are neither: *frozen evidence*, cited for provenance by live artifacts while asserting
  nothing current. A third class covers `gen-01-rearch-milestone.md`, the only one of the nine a
  gate resolves (TRACE-03 fixture (9) deep-resolves its `artifact_link`; verified by removing the
  file and watching `--self-test` exit 1). "Gate-pinned" first had to be disentangled from an
  index artefact: removing *any* of the nine fails VAL-03 because `docs/README.md` links all
  nine, which measures the index rather than the document. The verdicts live in the documents rather than only in
  an index because the failure being closed — `v8.0-final-closure.md` calling a moved figure
  "final" — persisted exactly because its warning sat in `CLAUDE.md` instead.
- **`v8.14-delivery-verification.md` is the case against pruning by reference count.** Fewest
  inbound references of the nine, and least prunable on merit: it is the published form of a
  pre-registered STOP still governing Phases 189–191 and GREENMEAN-01's WON'T-DO scope.
- **`first-principles/README.md` rewritten.** The shipped plugin README still described v3.0.0 —
  a "plugin contents removed" banner, six companion tools, six worked examples, and no mention of
  the `skills/` directory. It now describes what the plugin actually ships (8 technique references
  with 4 detail siblings, 3 spine references, 14 worked examples, 14 slash-invocable skills), each
  count verified against the tree. Its outbound links stay absolute, and the file now says why, so
  the v8.17.1 defect is not reintroduced by a later tidy-up. **This is shipped content: it reaches
  installed users only on the next version bump.**
- Repo documentation consolidated onto one owner per topic, and a set of stale claims corrected
  along the way — including a mechanism that six documents had backwards (`{{TOOL:slug}}`
  substitutes a *name*, not a procedure, so the technique procedures are not inlined into the
  agent body). Full record in
  [`docs/audit-2026-08-16-duplication-staleness.md`](docs/audit-2026-08-16-duplication-staleness.md).
- **The Self-Audit Gate rename reached the user-facing docs.** 8.15.0 renamed the Validation
  Rubric to the Self-Audit Gate because two instruments shared one name, but the change stopped at
  the agent surface: `README.md` (×4), `docs/ARCHITECTURE.md` and `docs/METHODOLOGY-CHEATSHEET.md`
  kept the old name — the exact collision the rename existed to remove. The file is still
  `validation-rubric.md`. One occurrence remains in shipped content
  (`shared/skills/first-principles-analysis/SKILL.md`) and is logged as follow-up, since changing
  it requires a regen and a version bump.
- The coverage headline now has one authoritative home. Three surfaces asserted the superseded
  v8.0 figure (133/96/0/229) as current against the real 147/90/0/237;
  `docs/requirements-traceability.md` is the single source, and `docs/v8.0-final-closure.md` keeps
  its numbers unedited with a superseded-by note, since it is the record of what v8.0 measured.

  > **Correction (v8.18.0, 2026-08-29).** This entry originally quoted the real figure as
  > `126/88/0/214` — accurate when 8.17.2 shipped, now superseded by the v8.18 matrix-row
  > registration (`147/90/0/237`, see `docs/requirements-traceability.md` headline-history row 8).
  > Separately, `docs/v8.0-final-closure.md`'s "keeps its numbers unedited" policy described above
  > was itself **lifted at v8.18.0** — its premise (that v8.0 had wrapped the project) expired when
  > the project resumed. See the `## [8.18.0]` entry below.

## [8.17.1] - 2026-08-16

### Fixed

- **Links in shipped plugin content escaped the plugin root.** Four relative links pointed
  above `first-principles/` with `../` — one in the agent body
  (`agents/first-principles.md` → `../../docs/testing-agents-headlessly.md`) and three in
  `first-principles/README.md` (→ `../README.md`, `../CHANGELOG.md` ×2). Inside the repo they
  resolved, so no gate caught them: `check-links.py` validates the repo tree, where the
  targets exist. For anyone who installs the plugin standalone — the normal case, since
  `docs/` and the repo root are never delivered — all four were dead. Each is now an absolute
  URL into the GitHub repo, which resolves from either surface. The agent body carries no
  other outbound link, and no `../` link remains anywhere in `shared/` or `first-principles/`.

A patch release, not a minor: this fixes a defect and opens no milestone. It is the project's
first patch version — every prior release was milestone-numbered `X.Y.0`. All 17 version
stamps moved in lockstep per the note above, because without the bump the fix would never
reach an installed session.

Non-shipping change in the same window: `docs/` was pruned of 34 historical milestone
documents (61 tracked entries → 27, −898 KB). Removed files remain in git history; see the
**Retrieving removed documents** note at the top of `docs/README.md`.

## [8.17.0] - 2026-08-16

Fixes the defect recorded below: the `?`-count is now **enumerated by ID** rather than asserted
as an integer, and the Self-Audit Gate checks the enumeration against the Ground Truths list
instead of quoting it.

### Changed

- **Phase 3 exit criterion now requires an enumeration, not a count** (`shared/spine/SKILL-body.md`).
  Write `?-marked: GT-2, GT-5, GT-9, GT-14 (4 of 22)` — the list, not the number. **A stated
  integer no longer satisfies the criterion**, on the grounds that an integer cannot be checked
  against the list it summarizes and an enumeration can, by inspection. Where a count accompanies
  an enumeration and the two disagree, **the enumeration governs.**
- **Output template's provenance summary** updated to the same form, with a worked example
  (`shared/spine/references/output-template.md` §3).
- **Self-Audit Gate Criterion 3 now verifies rather than quotes** (`shared/spine/references/validation-rubric.md`).
  Explicit instruction added: *"Check the enumeration, do not quote it."* Quoting the analysis's
  own provenance summary as the satisfying span does not discharge the criterion — that verifies a
  summary was written, not that it is correct. The gate must read the Ground Truths list, collect
  the IDs actually carrying `?`, compare, and cite the comparison.
- **Band ladder retightened for this criterion.** A bare count with otherwise-correct suffixes now
  bands **Sound** rather than Rigorous. **An enumeration that disagrees with the list bands
  Hand-wavy** — a mismatch understates unverified inputs in the direction that flatters the
  analysis, and unlike a bare count it was checkable, so it is a stronger failure than never
  enumerating at all.

### Known defect (fixed above; retained for the record)

The defect this release fixes, as originally recorded:

#### The `?`-count exit criterion was satisfied in form and failed in substance

v8.16.0's Phase 3 exit criterion requires the count of `?`-marked ground truths to be stated
explicitly. **Across every draft observed in post-release testing, a count was stated and none
was correct.** Three runs against the same prompt — two turn budgets, both agent versions:

| Draft | Stated | Actual |
|---|---|---|
| full-composer, `maxTurns: 60`, base | 24 of 41 | **31 of 41** |
| same run, consolidated after revision | 17 of 45 *(while enumerating 20 IDs)* | **21 of 57** |
| full-composer, `maxTurns: 30` | 17 of 22 *("the unsuffixed five")* | **15 of 22** *(seven unsuffixed)* |

The consolidated draft is the sharpest case: it reports the same quantity **three different ways
inside one document** — a header figure, an enumeration of a different length, and an actual
suffix count that matches neither.

**Self-Audit Gate Criterion 3 passes all three.** It quotes the stated count as its satisfying
span rather than recomputing it, so the gate verifies *that a count was stated*, not *that it is
correct*. In the `maxTurns: 30` draft the Gate quotes `"Count of ?-marked ground truths: 17 of
22"` verbatim and bands the criterion **Sound**.

**Why this one is worth fixing before the others.** Every other Gate criterion is a judgement
call — whether an essence statement is specific enough, whether a chain has a genuine
intermediate. This one is arithmetic over a document the agent has already written, and it is
the criterion the provenance discipline leans on hardest: the count is the summary statistic a
reader uses to calibrate the whole analysis. A wrong count understates unverified inputs by up
to seven ground truths, in the direction that flatters the analysis.

**Fix, implemented in this release:** derive the count rather than assert it — the `?`-marked IDs
are enumerated, and the Gate checks the enumeration against the Ground Truths list rather than
quoting the stated number. An enumeration is checkable by inspection; a bare integer is not.

*Not a regression: the criterion was new in 8.16.0 and never reported a correct figure in the
one release it shipped in.*

## [8.16.0] - 2026-08-16

Source-provenance discipline for ground truths. Both changes come from the same observed
failure: a fabricated figure carried a well-formed citation to a real paper that did not
contain it, propagated into a HIGH-confidence derivation chain, and reached the conclusion.
A citation being *present* passed every check the agent had.

### Added

- **Source-provenance labels on every ground truth** (Phase 3, `shared/spine/SKILL-body.md`).
  One test decides the label: *did this analysis read the asserted figure or wording in the
  cited source?* Three values — `read-at-source` (no suffix), `reported-by-delegate` (`?`
  required), `unverified` (`?` required). Provenance is scored on what the analysis did, never
  on who supplied the claim: a well-formed citation from a capable sub-agent is
  `reported-by-delegate` until someone opens the source.
- **Delegate-reported ground-truth form** in `shared/spine/references/output-template.md` §3,
  alongside the existing verified and unverified forms, plus a required provenance summary.
- **Provenance check** prepended to Criterion 3 of the Self-Audit Gate, applied before banding.

### Changed

- **The `?` suffix is now the default rather than the exception.** It is dropped only when a
  read-at-source location can be named. A delegate report counts as read-at-source only when it
  quotes the source's own wording and that quote was checked.
- **Phase 3 exit criterion** now requires the count of `?`-marked ground truths to be stated
  *and* every unsuffixed ground truth feeding a HIGH-confidence chain to name where its figure
  was read. A bare count of zero no longer satisfies the criterion — the named read-locations
  are the auditable part.
- **Self-Audit Gate Criterion 3 band ladder retightened.** An unsuffixed, unread ground truth
  feeding a HIGH-confidence chain now bands at **Hand-wavy**; it previously banded at **Sound**,
  which is precisely the defect above passing at a tolerated level. The MEDIUM/LOW-confidence
  case stays at Sound, so the ladder still discriminates.

### Note

The binary `GT-N` / `GT-N?` notation is deliberately unchanged. Provenance layers on top of it
rather than introducing a third symbol, so D-07, the exact-tie tiebreak, the MEDIUM/LOW
confidence rule, and all four Criterion 3 bands keep working without re-verification.

## [8.15.0] - 2026-08-16

Findings from the first real-world audit of the shipped agent — a full-composer run against a
Medium article, reconstructed from the raw subagent transcript rather than from the written
output.

### Added

- **"Turn discipline" section** in the agent body, placed before Step 0. Prescriptive rather
  than prohibitive on purpose: the observed run reached for `Monitor` first and fell back to
  `sleep` loops anyway, so the text names the alternative — dispatched work notifies on
  completion, so stop and wait for the notification rather than polling.
- **Carry-forward rule for regenerated analyses.** The observed run emitted three complete
  full-length analyses and each rewrite silently lost artifacts: the Essence Statement was
  present in drafts 1 and 2 and absent from the deliverable, and `GT-N?` marks decayed 13 → 2 →
  0 while a fabricated figure's usage rose 0 → 6 → 8. A rewrite is now a revision — confirm
  every named artifact survives or is explicitly retired.
- **Honest-failure clause.** If the closure ledger or the gate could not run, say so at the top
  of the response, naming which. A stated omission is recoverable; a silent one is not.

### Changed

- **`maxTurns` raised 30 → 60.** The observed run used 32 assistant turns against a cap of 30,
  with roughly 9 spent on tool-schema fetches and seven consecutive busy-wait loops polling for
  dispatched sub-agents. The Fix/Repeat loop runs last and is therefore what gets dropped when
  the budget runs out — and it was.
- **The Validation Rubric is renamed the Self-Audit Gate.** The request asked for "a validation
  rubric scoring the article's argument"; the agent produced one and let it stand in for its own
  gate, which never ran. Two different instruments shared a name. The disambiguation lives in
  `SKILL-body.md`, not only in the reference file, because the whole failure was that the linked
  file never got opened: the gate scores *this analysis's* structure, a subject-matter rubric is
  a separate deliverable, and both must appear.
- `docs/CONFIGURATION.md` and `docs/FIVE-PHASE-FLOW.md` updated in the same commit so no tracked
  prose asserts the old value or the old name. `docs/CONFIGURATION.md` also carried a
  pre-existing stale `metadata.version` of `"8.0.0"`.

### Note

The file path `references/validation-rubric.md` is deliberately unchanged despite the rename —
`check-quality-harness.py` copies it *by name* into the QUAL-01 frozen packet and asserts on the
entry list, `check-traceability.py` pins it as a `deliverable_path`, and `sync-content.py` keys
its INLINE list on the slug. The frozen quality baseline records the rubric by path only, so
retitling does not affect pre/post comparability.

## Earlier releases (1.0 – 8.14)

This changelog was not maintained between 3.8.0 and 8.15.0. The entries below are
**reconstructed from the annotated git tags** and carry only each release's headline — no
Added/Changed/Fixed decomposition, because that detail was never recorded here and inventing it
would misrepresent the record. **For any release below, the annotated tag body is the
authoritative account** (`git show <tag>`). Releases **3.0.0 through 3.8.0 are omitted from this
table** — they already carry full hand-written entries further down.

Note also that the repository history was rewritten on 2026-07-28 (removal of `docs/history/`
and 237 raw test captures), so commit SHAs referenced in material predating that date are stale;
tag names remain valid.

| Tag | Date | Headline |
|---|---|---|
| `v8.14-greenmean` | 2026-07-29 | v8.14 GREENMEAN-01 — the milestone that stopped itself |
| `v8.14` | 2026-07-29 | Builder Retirement & Traceability Reconciliation |
| `v8.13` | 2026-07-28 | DETECTFIX-01 — Correct the Inverted D-18 Defect Checks |
| `v8.12` | 2026-07-26 | REALREAD-01 — First Read of Real Work Output |
| `v8.11` | 2026-07-24 | DEFROBUST-01 — D-03 Definition-Robustness Test |
| `v8.10` | 2026-07-24 | CORRECTGATE-01 — A Correctness Instrument for the DIVERGE Class |
| `v8.9` | 2026-07-24 | DIAGNOSE-01 — Diagnose the Failed §6→§4 Contract Fix |
| `v8.8` | 2026-07-23 | Technical-Debt Clean-Up & Framing Correction |
| `v8.7` | 2026-07-23 | Analysis Correctness, Constraint Teardown & Output-Contract Integrity |
| `v8.6` | 2026-07-21 | Agent-Body Procedure Compression |
| `v8.5` | 2026-07-20 | Context Optimization: Execute the Reference-File Split |
| `v8.4` | 2026-07-19 | Implementation-Readiness Evaluation |
| `v8.3` | 2026-07-18 | Technique & Context-Length Optimization Evaluation |
| `v8.2` | 2026-07-18 | Deep Investigation of the 19 Not-Approved Grok Items |
| `v8.1` | 2026-07-16 | Grok Recommendations Review & Selective Implementation |
| `v8.0` | 2026-07-06 | Final Release (project wrapped) |
| `v7.13` | 2026-07-02 | Live Re-Measure — RR-130-01 Fix + Step 0 Residuals |
| `v7.12` | 2026-06-30 | Diagnose & Fix RR-130-01 (Main-Routing Inline-Answering Regression) |
| `v7.11` | 2026-06-30 | Live Re-Measure of the Whole System |
| `v7.10` | 2026-06-28 | Evaluate Gaps & Technical Debt Misaligning Agent Goals |
| `v7.9` | 2026-06-27 | Close the 5-Fix Over-Routing Fishbone (Fix #3 / Fix #4 / Fix #5) |
| `v7.8` | 2026-06-25 | Step 0 Over-Routing Precision — Negative-Match Guard & Stay-in-Composer Default |
| `v7.7` | 2026-06-24 | Fix the S-P01/S-P03 Step 0 Under-Routing Regressions |
| `v7.6` | 2026-06-23 | Validate the Merge — Live 8-Technique Step 0 Re-Baseline |
| `v7.5` | 2026-06-21 | Execute the decompose→five-whys Merge |
| `v7.4` | 2026-06-20 | Measure the Expansion — Live 9-Technique Step 0 Re-Baseline |
| `v7.3` | 2026-06-20 | Introduce Tier-1 Rigor — the theoretical-limit Skill |
| `v7.2` | 2026-06-19 | Introduce Tier-1 Rigor — the estimate Skill |
| `v7.1` | 2026-06-19 | Introduce Tier-1 Rigor — the decompose Skill |
| `v7.0` | 2026-06-18 | Documentation Refresh & System-Connection Docs |
| `v6.4` | 2026-06-17 | Resolve v6.3 Carry-Forward Residuals (RR-92-01 / RR-92-02) |
| `v6.3` | 2026-06-16 | GEN-01 Step 0 Classifier Rearchitecture |
| `v6.2` | 2026-06-15 | Close the Last Two Documented Gaps |
| `v6.1` | 2026-06-15 | Close Actionable Traceability Gaps |
| `v6.0` | 2026-06-14 | Requirements & Traceability Alignment |
| `v5.3` | 2026-06-14 | Live S-P Routing — Close Remaining Detector Residuals |
| `v5.2` | 2026-06-13 | Live S-P Routing Fix |
| `v5.1` | 2026-06-12 | Step 0 Live Detector Closure |
| `v5.0` | 2026-06-12 | Step 0 Measurement Harness |
| `v4.3` | 2026-06-11 | Unified Routing/Output Battery |
| `v4.2` | 2026-06-10 | Sub-Skill Battery Fixture Correction |
| `v4.1` | 2026-06-06 | Builder Auto-Install Flag |
| `v4.0` | 2026-06-04 | Programmatic Skill/Agent Builder |
| `v3.13` | 2026-06-03 | Routing Catalog v3.2 Content Coverage |
| `v3.12` | 2026-05-30 | Phase-Level Slash Commands |
| `v3.11` | 2026-05-29 | P8 Routing Forward Monitoring |
| `v3.10` | 2026-05-29 | Phase 46 Convention Closure |
| `v3.9` | 2026-05-29 | P8 Routing Fix + Phase 45 Convention Restoration |
| `v2.0` | 2026-05-22 | Collection-of-Skills Plugin |
| `v2.0.0` | 2026-05-21 | Collection-of-Skills Plugin (dual-publish) |
| `v1.2` | 2026-05-20 | Forward Consequence-Tracing Tools (Inversion + Second-Order Thinking) |
| `v1.1` | 2026-05-19 | Ishikawa (Fishbone) Diagram Tool |
| `v1.0` | 2026-05-18 | Enhanced Skill |

---

The 3.0.0 – 3.8.0 entries below are the original hand-written records, kept verbatim.

## [3.8.0] - 2026-05-28

### Added

- `scripts/check-focused-output.py` — verifies that agent analysis outputs stay focused on first-principles methodology (not off-topic delegation); includes `--self-test` fixture battery and a LOAD-BEARING Probe 3 sanity feed.
- `scripts/check-sub-skill-routing.py` — verifies that companion-tool invocations (`/first-principles:fishbone` etc.) are correctly routed to the named sub-skill rather than delegated to the main agent.
- Sub-skill routing catalog at `tests/sub-skill-routing-catalog.md` (P12, P24, N1, N2 prompts).
- Sub-skill routing baseline at `tests/sub-skill-routing-baseline-v3.8.md`.
- Focused-output baseline at `tests/focused-output-baseline-v3.8.md`.
- Six namespaced companion-tool skills under `first-principles/skills/{five-whys,fishbone,inversion,pre-mortem,trade-off,second-order}/` — standalone slash-only skills (`/first-principles:<name>`) for direct invocation of individual techniques without triggering the full agent. Each has `disable-model-invocation: true`.
- `generate_skill_stub` in `scripts/sync-content.py` with six corresponding `shared/skills/` sources; skill stubs are now generated alongside the agent surface.
- `GENERATED` marker prepended to every byte-identical emission in the generated agent tree so code reviewers can skip the `shared/`↔`first-principles/` mirror.
- `.reviewignore` at repo root declaring the generated mirror as review-skippable.

### Fixed

- Signal A routing-envelope override now takes priority over composer-structure cardinality classifier, fixing false sub-skill delegation on routing prompts that carry both signals.
- `_extract_assistant_text` tightened to top-level assistant entries only, preventing nested tool-result text from inflating detection scores.
- Sibling-shared boilerplate in six technique-skill descriptions reworded to eliminate ~60 false-positive 4-gram collisions that blocked `check-trigger-collisions.py` on CI push.
- `sync-content.py` docstrings on three verbatim-copy generators corrected — they previously claimed "NO marker expansion, NO edits" after the GENERATED marker prepend was added.
- Agent marker's primary canonical source now named as a navigable path (`shared/spine/SKILL-body.md`) instead of freeform prose.

## [3.7.0] - 2026-05-27

### Added

- Mandatory Assumption Audit protocol in the validation rubric (`shared/spine/references/validation-rubric.md`): exhaustive enumeration of assumptions by scanning each derivation-chain step, replacing the prior opportunistic-listing approach.
- `[Assumes: X]` annotations on derivation-chain steps in `science-engineering-2.md` worked example.
- Assumption Audit section in `software-systems.md` worked example.
- Routing baseline v3.7 at `tests/routing-baseline-v3.7.md` — BATTERY PASS: P 10/10, N 17/17.

### Changed

- Validation rubric Criteria 1, 2, and 4 Rigorous descriptors rewritten with structural/observable tests instead of subjective phrases ("withstand inspection by a skeptic").
- Validation rubric Criteria 5 and 6 Rigorous descriptors: modal verbs removed; compliance is now detectable from output structure alone.

## [3.6.0] - 2026-05-26

### Added

- Two new routing catalog prompts: P9 (chemistry/first-principles of reaction kinetics) and P10 (earth science/continental drift).
- Two new N-case catalog rows: N16 and N17 (science-lookup questions that should NOT delegate).
- Routing mini-catalog v3.6 fixture at `tests/routing-mini-catalog-v3.6.md` (P9, P10, N16, N17).
- Routing baseline v3.6 at `tests/routing-baseline-v3.6.md` — BATTERY PASS: P 8/10, N 17/17.

### Changed

- Battery thresholds rescaled to P ≥ 8/10 and N ≥ 15/17 to match the expanded 10P/17N catalog.

## [3.5.0] - 2026-05-25

### Added

- P3+P7 mini-battery catalog fixture at `tests/routing-mini-catalog-p3p7.md` for fast-iteration confirmation before running the full battery.
- P7-targeted paraphrases added to agent description: question-form (`"Is our reasoning sound..."`), back-reference (`"evaluate whether a claim..."`), and evaluate-whether variants.
- Routing baseline v3.5 at `tests/routing-baseline-v3.5.md` — BATTERY PASS: P 6/8, N 15/15.

### Fixed

- P3 routing fragility: prompt mid-sentence rewritten to eliminate structural embedding that suppressed delegation.
- P7 routing fragility: vocabulary gap closed — agent description now covers the "evaluate whether" and question-form trigger shapes that P7 exercises.

## [3.4.0] - 2026-05-25

### Added

- `--repeat` and `--min-pass` flags on `check-routing.py` enabling K-of-N aggregation: run each prompt N times, require K passes — reduces false FAIL/PASS verdicts from single-run non-determinism.
- K>N guard and K-of-N self-test fixtures in the battery runner.
- Rerun-to-stability methodology documented in `docs/testing-agents-headlessly.md` (Section 10).
- Routing baseline v3.4 at `tests/routing-baseline-v3.4.md` — canonical best-of-3: P 6/8, N 15/15.

## [3.3.0] - 2026-05-25

### Added

- `scripts/check-body-budget.py` — checks generated agent body against the ~500-line target; includes `--self-test`.
- `scripts/git-hooks/pre-commit` — combined body-budget + sync-drift gate; blocks commits that would push the agent body over budget or leave `shared/` and the generated agent tree out of sync.
- `scripts/install-hooks.sh` — idempotent installer that symlinks the above hook into `.git/hooks/pre-commit` (preserves any existing hook as `.bak` on first run).
- `scripts/smoke-test-hook.sh` — end-to-end smoke test for the pre-commit hook.
- `.githooks/pre-commit` extended with body-budget gate (for contributors using the `core.hooksPath` opt-in path).
- Contributor setup documentation in README.md for both hook opt-in paths.

## [3.2.0] - 2026-05-24

### Added

- `shared/spine/references/assumption-taxonomy.md` — canonical classification guide for the five assumption types used in Phase 2 (physical law, engineering constraint, current constraint, convention, untested belief); emitted to `first-principles/agents/references/assumption-taxonomy.md`.
- Phase 2 cross-reference from assumption-taxonomy to the agent body.
- Self-application worked example (`shared/examples/self-application.md`) — first-principles analysis applied to a live design decision about the agent itself (body length vs. scope).
- Four second-pass worked examples covering distinct reasoning shapes not present in the original six:
  - `software-systems-2.md` — Build vs. Buy (authentication service); capability-cost-risk trade-off shape.
  - `product-business-2.md` — Feature prioritization under a binding engineering-capacity constraint.
  - `personal-general-2.md` — Mortgage paydown vs. index investment; quantitative expected-value chain.
  - `science-engineering-2.md` — In-service mechanical component failure analysis; diagnostic/backward-reasoning shape.
- Worked Examples navigation subsection added to the agent spine.
- All five new examples synced to the generated agent surface.

### Changed

- Spine appendices (assumption taxonomy, output template, validation rubric) extracted out of the inlined agent body into on-demand reference files, reducing recurring token cost per invocation.

## [3.1.0] - 2026-05-23

### Added

- `scripts/check-routing.py` — headless routing battery: issues each catalog prompt through `claude -p --output-format stream-json`, scores DELEGATE / NO-DELEGATE from the event stream, and exits non-zero if P-case or N-case thresholds are not met.
- `tests/routing-catalog.md` — initial routing test catalog: 8 P-cases (should delegate) and 15 N-cases (should NOT delegate), with per-prompt annotations and pass thresholds.
- `docs/testing-agents-headlessly.md` — documents the stream-json methodology, two-signal detection rule, jq extraction strategies, and `--permission-mode bypassPermissions` requirement for reproducible headless agent testing.
- Routing baseline v3.1 recorded in `tests/routing-catalog.md`.

### Fixed

- Agent description scope-line tightened to explicitly exclude performance optimization, debugging, and general Q&A — closes a class of false-positive delegations where the agent was invoked for routine coding tasks.

## [3.0.0] - 2026-05-23

### Removed

- Standalone monolith skill at `first-principles-thinking/`. Users who copied this to `~/.claude/skills/` should remove that local copy manually:
  `rm -rf ~/.claude/skills/first-principles-thinking`
- 7 namespaced plugin skills at `first-principles/skills/{thinking,five-whys,pre-mortem,trade-off,fishbone,inversion,second-order}/`. The Phase 26 forwarding language ("still installable") is superseded — these surfaces no longer exist.

### Added

- First-principles agent surface at `first-principles/agents/first-principles.md` (initially shipped Phase 23 in the v3.0-alpha series; now the sole installable interface).
- 6 on-demand companion-tool reference siblings under `first-principles/agents/references/{five-whys,fishbone,inversion,pre-mortem,trade-off,second-order}.md`.
- 6 worked-example siblings under `first-principles/agents/references/examples/` (migrated from the deleted monolith examples directory).

### Upgrade path

- Install: `claude --plugin-dir ./first-principles` for dev, or via the marketplace (`/plugin marketplace add chrisdavidson/first-principles-skill` then `/plugin install first-principles@first-principles-skill`).
- Invoke: `@agent-first-principles:first-principles` (auto-routing) or `/first-principles:first-principles` (explicit).
- If you previously copied `first-principles-thinking/` into `~/.claude/skills/`, delete that local copy manually — Claude Code does not auto-remove it.

### Reference

- Per-technique deep procedures now ship as agent-loaded reference files (`first-principles/agents/references/`).
- The 5-phase methodology text formerly carried by the monolith body is inlined in the agent body itself.
