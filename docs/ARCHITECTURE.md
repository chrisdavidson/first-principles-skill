<!-- generated-by: gsd-doc-writer -->
# Architecture

This document describes the source-of-truth layout, the generation pipeline, plugin registration, the five-phase agent methodology, the measurement subsystem (inventory), and the canonical CI and pre-commit gate inventory for the first-principles-skills plugin.

## Overview

The plugin ships a single orchestrating agent (`first-principles:first-principles`) plus the thirteen slash-only companion skills, the `first-principles-analysis` launcher, and the `persona` reader-view companion. The deliverable is Markdown except for the `SubagentStop` delivery guard in `first-principles/hooks/` (`hooks.json` plus `delivery-guard.py`), the only executable code in the plugin tree: it refuses the agent's stop, at most twice per run, until the analysis file is assembled and the reader report exists, and it fails open if `python3` is missing or it errors (backlog 999.196, gated by DELIVERY-GUARD). A Python generation script (`scripts/sync-content.py`) assembles the generated tree from canonical source files in `shared/`.

```
shared/           ← canonical source (edit here)
first-principles/ ← generated plugin (committed, never hand-edited)
scripts/          ← generation, validation, and measurement-battery scripts
tests/            ← routing catalog fixtures and step 0 capture files
```

## Source-of-truth vs. generated surface

**Edit `shared/` only. Never edit the generated tree directly.**

| Area | Path | Role |
|------|------|------|
| Agent body template | `shared/spine/SKILL-body.md` | Assembled agent body; contains `{{TOOL:slug}}` tokens |
| Agent frontmatter | `shared/spine/SKILL.meta.yml` | Frontmatter fields emitted to the generated agent |
| Token → name map | `shared/spine/tool-map.yml` | Slug → inline name mapping for `{{TOOL:slug}}` substitution |
| Output template | `shared/spine/references/output-template.md` | Emitted as an agent reference sibling; **not** inlined |
| Validation rubric | `shared/spine/references/validation-rubric.md` | Emitted as an agent reference sibling; **not** inlined |
| Phase procedures | `shared/agent/` | Phase fragments stitched into the agent body |
| Companion references | `shared/references/` | Five Whys, fishbone, inversion, pre-mortem, trade-off, second-order, estimate, theoretical-limit, identify-essence, challenge-assumptions, ground-truths, reason-upward, validate |
| Worked examples | `shared/examples/` | Fourteen domain-spread example files |
| Persona examples | `shared/persona-examples/` | Persona views of worked examples, produced by real persona-skill runs and shipped verbatim; outside the `shared/examples/` glob |
| Focused-mode skills | `shared/skills/<slug>/SKILL.md` | Source for each slash-only companion skill |

Generated output tree:

| Path | Role |
|------|------|
| `first-principles/agents/first-principles.md` | Assembled agent (sync-content.py output) |
| `first-principles/references/` | Verbatim copies of `shared/references/` + spine refs |
| `first-principles/references/examples/` | Verbatim copies of `shared/examples/` |
| `first-principles/references/persona-examples/` | Verbatim copies of `shared/persona-examples/` |
| `first-principles/skills/<slug>/SKILL.md` | Generated stubs from `shared/skills/<slug>/SKILL.md` |
| `first-principles/README.md` | Plugin README |
| `first-principles/LICENSE` | MIT license |

## Generation pipeline

`scripts/sync-content.py --write` reads `shared/` and regenerates the entire `first-principles/` tree. Every generated file is stamped with a `<!-- GENERATED — DO NOT EDIT -->` marker.

**Assembly steps:**

1. Read `shared/spine/SKILL.meta.yml` — emit frontmatter to `first-principles/agents/first-principles.md`
2. Read `shared/spine/SKILL-body.md` — resolve `{{TOOL:slug}}` tokens
3. For each `{{TOOL:slug}}`: substitute the phrase held under that slug's `agent` key in `shared/spine/tool-map.yml` (`_expand()`), e.g. `{{TOOL:fishbone}}` → "the inlined fishbone procedure"
4. Nothing from `shared/spine/references/` is inlined at this point. `output-template.md` and `validation-rubric.md` were inlined into the body until Phase 34-02 (Path B); they now ship as sibling reference files only, and the body reaches them through `${CLAUDE_PLUGIN_ROOT}/references/…` links. Do not reintroduce an inlining step here — `sync-content.py` carries a standing NOTE against it.
5. Stitch phase fragments from `shared/agent/` in order
6. Copy `shared/references/*.md`, `shared/examples/*.md` and `shared/persona-examples/*.md` verbatim to `first-principles/references/`, and `shared/spine/references/*.md` to the same directory via `generate_agent_spine_references()`
7. For each `shared/skills/<slug>/SKILL.md`: resolve `{{PROCEDURE:slug}}` tokens (replaced by the full body of `shared/references/<slug>.md` from `## When to reach for this` onward) and write to `first-principles/skills/<slug>/SKILL.md`

**Drift detection:** `scripts/sync-content.py --check` verifies that `shared/` and the generated tree are in sync. Exit code 1 on any drift. This runs as a pre-commit gate and as CI gate DUAL-04.

## Token substitution

Two token types are used in source files. They do **different** things, and the difference is
easy to get backwards:

| Token | Used in | Replaced by | Kind |
|-------|---------|-------------|------|
| `{{TOOL:slug}}` | `shared/spine/SKILL-body.md` | The phrase under that slug's `agent` key in `shared/spine/tool-map.yml` — e.g. `{{TOOL:fishbone}}` → "the inlined fishbone procedure" | **naming**, not content |
| `{{PROCEDURE:slug}}` | `shared/skills/<slug>/SKILL.md` | Full body of `shared/references/<slug>.md` from `## When to reach for this` onward | **content** |

`{{TOOL:slug}}` substitutes a short human-readable *name*, nothing more. It appears twice over
in the spine body: inline in phase prose ("use `{{TOOL:fishbone}}` to brainstorm causes by
category") and as the bold label of that technique's entry in the agent's `## Companion tools`
summary. Those summaries are hand-written in `shared/spine/SKILL-body.md`; they are not
extracted from anything.

**The procedures reach the agent body by a different route, not through the token.** That the
token carries no content does not mean the body carries none: `generate_agent()` in
`scripts/sync-content.py` appends a `## Companion Techniques` section holding every companion
technique's `## Procedure` block, copied verbatim by `_extract_procedure()`, one per slug in
`TOOLS`. The substituted phrase "the inlined … procedure" is therefore accurate. The same files
*also* ship whole as reference siblings under `first-principles/references/<slug>.md`, for the
skill-stub surface and for on-demand re-reading. What stays out of the body is the rest of each
reference file, the `-detail.md` appendices, `output-template.md` and `validation-rubric.md`.
Falsifier: `grep -c '^## Procedure' first-principles/agents/first-principles.md` equals the
number of slugs in `TOOLS`.

`shared/spine/tool-map.yml` holds one entry per companion-tool slug, keyed by surface (today the
only surface is `agent`). The eight registered slugs are `five-whys`, `fishbone`, `inversion`,
`pre-mortem`, `trade-off`, `second-order`, `estimate`, `theoretical-limit`. `_expand()`
distinguishes an unknown slug from a known slug missing the current surface key, so a
contributor sees which of the two mistakes they made.

## Plugin layout and registration

The plugin root is `first-principles/`. Install for development:

```bash
claude --plugin-dir ./first-principles
```

The agent is registered at `first-principles/agents/first-principles.md`. Fifteen skill directories live under `first-principles/skills/<slug>/SKILL.md` — the thirteen companion skills, the `first-principles-analysis` launcher, and the `persona` reader-view companion — all registered with `disable-model-invocation: true`; slash-only, the orchestrator never auto-routes to them. The launcher and the persona companion each carry a version stamp like the companion skills, so `shared/skills/*/SKILL.md` holds a stamp per skill directory.

**Companion skill slugs:** `challenge-assumptions`, `estimate`, `fishbone`, `five-whys`, `ground-truths`, `identify-essence`, `inversion`, `pre-mortem`, `reason-upward`, `second-order`, `theoretical-limit`, `trade-off`, `validate`

## Five-phase methodology

The agent applies a five-phase procedure. Each phase produces a named artifact that is the entry condition for the next phase:

| Phase | Name | Artifact produced |
|-------|------|-------------------|
| 1 | Identify Essence | Essence Statement |
| 2 | Challenge Assumptions | Classified Assumptions Table |
| 3 | Establish Ground Truths | Ground Truths list (GT-N IDs) |
| 4 | Reason Upward | Derivation Chains (`GT-N + GT-M → conclusion`) |
| 5 | Validate | Signed-off analysis with a Self-Audit Gate pass |

Eight of these companion techniques (Five Whys, fishbone, inversion, pre-mortem, trade-off, second-order thinking, estimate, theoretical-limit) are *named* in the agent body via `{{TOOL:slug}}` tokens — each with a hand-written summary in the body's `## Companion tools` section — and their full `## Procedure` blocks are **inlined verbatim into the agent body** under `## Companion Techniques`, one per slug in `TOOLS` (`_extract_procedure()` in `scripts/sync-content.py`); the same procedures also ship as reference siblings for the focused-mode skills. Corrected 2026-09-26 — this sentence previously claimed the procedures were NOT in the body, which is false against the shipped artifact; the literal is registered in `RETRACT-01`. What genuinely reaches the agent only on demand is `output-template.md`, `validation-rubric.md` and the `<slug>-detail.md` appendices (see [Token substitution](#token-substitution)). All thirteen companion skills — these eight techniques plus the five phase skills (identify-essence, challenge-assumptions, ground-truths, reason-upward, validate) — are additionally registered as standalone, slash-only skills (`disable-model-invocation: true`).

## CI and pre-commit gate inventory

<!-- GENERATED — DO NOT EDIT. Source: scripts/_gate_registry.py. Regenerate via: scripts/gen-gate-docs.py --write. -->
Both surfaces render the same population and the same columns from `scripts/_gate_registry.py`, emitted by `scripts/gen-gate-docs.py --write`, so the two cannot diverge; `CLAUDE.md` keeps the full gate list visible without opening `docs/`, and per-gate detail lives in `docs/gates/<GATE-ID>.md`.

| Gate | Job / Mechanism | Script | What it checks |
|------|-----------------|--------|-----------------|
| VAL-01 | `plugin-validate` (CI) | `claude plugin validate` | Plugin manifest schema validity via `claude plugin validate`. Spends zero model tokens. Does NOT validate the agent frontmatter — the CLI walks subdirectories of `agents/` and never inspects a flat `agents/*.md`, so GATE-01 is the sole validator of agent frontmatter. That same walk is a runtime fact, not just a validator quirk: at session start Claude Code registers every Markdown file it finds in a subdirectory of a plugin's `agents/` tree as its own selectable agent type, which is why the reference tree ships at `first-principles/references/` rather than nested under `agents/`, and why `sync-content.py --check` fails on any stray file reappearing under `first-principles/agents/`. See [`docs/gates/VAL-01.md`](gates/VAL-01.md). |
| VAL-02 | `markdownlint` (CI) | `markdownlint-cli2` | MD style across `first-principles/**/*.md` via `markdownlint-cli2`. See [`docs/gates/VAL-02.md`](gates/VAL-02.md). |
| VAL-03 | `check-links` (CI) | `scripts/check-links.py --self-test` | Relative Markdown link validity across the plugin, `shared/`, `docs/` and root-level `README.md`/`CONTRIBUTING.md`/`CLAUDE.md`; `docs/` and root anchors validated with a github-slugger rule. Three legs: self-test, a live scan, and a pytest run of `check-links_anchors_test.py`. The third leg needs a pytest-capable interpreter — when none is found the battery still runs legs 1-2 through `gate_prereq` and reports [PREREQ]/BLOCKED rather than [PASS]/GREEN. (scan_globs=4 entries; locked_constants=2 entries) See [`docs/gates/VAL-03.md`](gates/VAL-03.md). |
| VERSION-01 | `check-version-stamps` (CI) | `scripts/check-version-stamps.py --self-test` | Every hand-maintained version stamp carries the same value. Runs the live scan as well as the self-test — the invariant is a property of the working tree, not of the script's own fixtures. (derived_counts=1 entries; registered_surfaces=4) See [`docs/gates/VERSION-01.md`](gates/VERSION-01.md). |
| REG-GUARD | `check-registration` (CI) | `scripts/check-registration.py --self-test` | Registration completeness over two surfaces: (a) every skill directory and the main agent carry a frontmatter `name:` matching their own basename, and every skill stub's `disable-model-invocation` is `true` -- the property VAL-04's 4-gram collision scan was a proxy for (999.104); (b) every gate this file's own battery registers has a matching `name: <job> (<GATE-ID>)` job in `.github/workflows/validation.yml`, the gates named in `BATTERY_ONLY_GATE_IDS` exempt. This module's D-01 floor deliberately reuses `check-registration.py`'s `_BATTERY_GATE_RE` parsing semantics rather than inventing a second grammar over the same file. (control_ids=32; control_count=32; registered_surfaces=2; checked_files=4; locked_constants=2 entries) See [`docs/gates/REG-GUARD.md`](gates/REG-GUARD.md). |
| DUAL-04 | `sync-check` (CI) | `scripts/sync-content.py --check` | `shared/` and the generated `first-principles/` tree are in sync. (derived_counts=1 entries; registered_surfaces=4; locked_constants=1 entries; control_ids=14; control_count=14) See [`docs/gates/DUAL-04.md`](gates/DUAL-04.md). |
| GATE-02-v8.5 | `GATE-02-v8.5` | `scripts/sync-content.py --self-test` | Pointer drift-guard: each of the four split core reference files' extracted Procedure slice carries exactly one well-formed link to its own `-detail.md` sibling. Proves the pointer exists and is well-formed, NOT that it is followed. Same script as DUAL-04, a different flag — the D-03 case for a flat `--describe` namespace rather than a per-gate id argument. See [`docs/gates/GATE-02-v8.5.md`](gates/GATE-02-v8.5.md). |
| GATE-01 | `check-agent` (CI) | `scripts/check-agent.py --self-test` | Agent structural checks — 8 frontmatter/body assertions on the shipped agent, including the exact `maxTurns` value (90) and the exact `disallowedTools` list, not merely their presence. The live leg targets the repo-anchored `AGENT_FILE` constant, so the gate is cwd-independent and cannot be silently re-pointed. (branch_roster=8; branch_count=8; scoped_branches=4; locked_constants=4 entries; checked_files=1; disclosed_bounds_anchors=1) See [`docs/gates/GATE-01.md`](gates/GATE-01.md). |
| BATT-06 | `check-routing-battery` (CI) | `scripts/check-routing-battery.py --self-test` | Offline merged dual-signal routing-battery self-test (boundary + focused-output); owns the honest-state and anti-masking sentinels. (locked_constants=4 entries; disclosed_bounds_anchors=11; derived_counts=1 entries; checked_files=1) See [`docs/gates/BATT-06.md`](gates/BATT-06.md). |
| STEP0-08 | `check-step0-emulator` (CI) | `scripts/check-step0-emulator.py --self-test` | Offline Step 0 phrase-detection classifier self-test. (locked_constants=1 entries; derived_counts=2 entries; disclosed_bounds_anchors=6; checked_files=2) See [`docs/gates/STEP0-08.md`](gates/STEP0-08.md). |
| STEP0-06 | `check-step0-live` (CI) | `scripts/check-step0-live.py --self-test` | Offline Step 0 live-harness scoring/parsing logic self-test. (locked_constants=2 entries; checked_files=2; control_ids=25; control_count=25) See [`docs/gates/STEP0-06.md`](gates/STEP0-06.md). |
| TRACE-03 | `check-traceability` (CI) | `scripts/check-traceability.py --self-test` | Offline traceability gate self-test — capability/tier schema, artifact resolution, a live row-field leg checking every matrix row's surfaces value against the shipped-skill vocabulary and every row's statement for presence and marker/citation form, every row's re-run field (`rerun_by`) for vocabulary, tier consistency and, for `ci`, a CI-job registry entry (`battery-only`, `pre-commit-only` and `live-manual` are checked for vocabulary and tier consistency only, never against a registry, so a row can overstate one of those runners and stay green; archive-era wording is not re-read in CI or by any tracked tool), re-reading any tracked-surface citation, plus the HEADLINE-LOCK sentinel asserting the published coverage headline against five named current-fact surfaces and both tracked matrix artifacts. (`docs/*.md`, `CLAUDE.md`, `CHANGELOG.md`, `README.md`; registered_surfaces=5; branch_roster=19; branch_count=19; locked_constants=4 entries; coverage_headline=2 entries) See [`docs/gates/TRACE-03.md`](gates/TRACE-03.md). |
| CONF-DRIFT | battery only (inline) | `scripts/report-conformance.py --check` | `docs/conformance-baseline.md` and `docs/data/conformance.json` reproduce byte-for-byte a fresh `report-conformance.py` run. Regardless of regeneration it also fails when the caught adversarial-corpus set moves against `_CORPUS_TARGET_CAUGHT_LOCK` (`TARGET CAUGHT-SET DRIFT`) or when a corpus or live-conformance floor fails, so regenerating the two artifacts does not clear it. Run inline by the offline battery — no CI job, and no pre-commit hook since Phase 89 D-01; registered in the battery at Phase 90 (backlog 999.38), after a stretch in which it ran nowhere. (registered_surfaces=5; checked_files=2; locked_constants=1 entries) See [`docs/gates/CONF-DRIFT.md`](gates/CONF-DRIFT.md). |
| QUAL-01 | battery only — not a CI job | `scripts/check-quality-harness.py --self-test` | Offline blind A/B quality-measurement harness self-test — extraction guardrails, scoreline parsing, blinding, tabulation, baseline-fixture integrity, the mechanical defect detector, and the emission rendering contract's six legs. One of the named battery-only CI exemptions in REG-GUARD's `BATTERY_ONLY_GATE_IDS`. (control_ids=27; control_count=27; registered_surfaces=4; disclosed_bounds_anchors=30; derived_counts=4 entries; locked_constants=3 entries; contract_pins=3 entries) See [`docs/gates/QUAL-01.md`](gates/QUAL-01.md). |
| PROV-GUARD | battery only — not a CI job | `scripts/check-provenance.py --self-test` | The self-test is an offline regression test of the verifier's own parsing, join and literal-location logic (D-16 positive/negative/anti-masking controls), not a product guard. Its only live input was the frozen `tests/quality-provenance-v8.24/` fixture (7/7 sources matched, 35/35 literals located), now outside the battery and CI — relaxed to battery-only under 999.107 option B (`docs/v9.4-gate-retirement.md` §2.4). One of the named battery-only CI exemptions in REG-GUARD's `BATTERY_ONLY_GATE_IDS`. (control_ids=33; control_count=33; registered_surfaces=2; locked_constants=1 entries) See [`docs/gates/PROV-GUARD.md`](gates/PROV-GUARD.md). |
| HARN-01 | `check-act-limb` (CI) | `scripts/check-act-limb.py --self-test` | Offline Act-limb gate: the Phase 3 verification step and the Criterion 3 Fix note are present, correctly placed, and internally coherent in the emitted tree. (branch_roster=17; branch_count=17; control_ids=87; control_count=87; checked_files=2; disclosed_bounds_anchors=4) See [`docs/gates/HARN-01.md`](gates/HARN-01.md). |
| HARN-02 | `check-loop-closure` (CI) | `scripts/check-loop-closure.py --self-test` | Observe->Perceive re-entry edges: a Criterion 1 Absent verdict routes back to Phase 1, every re-entry edge is bounded to one re-perception pass, and a fired edge is recorded. (checked_files=3; control_ids=38; control_count=38) See [`docs/gates/HARN-02.md`](gates/HARN-02.md). |
| HARN-03 | `check-focused-parity` (CI) | `scripts/check-focused-parity.py --self-test` | Focused-mode parity: stub surface, agent surface and cross-surface parity-token set equality, with the D-12 anchor-control ratchet. A named non-technique exemption set (`NON_TECHNIQUE_SLUGS`) excludes non-technique skills from the technique checks, and its must-fail control fails if any technique slug is added to it. (locked_constants=3 entries; registered_surfaces=3; disclosed_bounds_anchors=1) See [`docs/gates/HARN-03.md`](gates/HARN-03.md). |
| SCAN-GUARD | `check-selfaudit-scan` (CI) | `scripts/check-selfaudit-scan.py --self-test` | Self-audit scan structural gate: the Phase 15 self-audit scan prescription, its rubric verify block, and the Criterion-2-widened Verdict Block Format admission are present, correctly placed and internally coherent in the emitted tree, with one hundred clause-level named branches floored by an independent transcription (`_BRANCH_ROSTER_LOCK`). (branch_roster=100; branch_count=100; registered_surfaces=2; call_site_census=4 entries; control_ids=12; control_count=12; locked_constants=1 entries) See [`docs/gates/SCAN-GUARD.md`](gates/SCAN-GUARD.md). |
| HC-BOUND | `check-high-confidence-bound` (CI) | `scripts/check-high-confidence-bound.py --self-test` | Structural validation gate: Phase 5 tightening of Criterion 3 (Evidence) and Criterion 5 (Conclusion) HIGH-confidence bound is present and well-formed on both rubric surfaces, and all three documented EXCEPT exceptions are present. (registered_surfaces=2; derived_counts=1 entries; disclosed_bounds_anchors=3) See [`docs/gates/HC-BOUND.md`](gates/HC-BOUND.md). |
| CONF-GATE | `check-conf-gate` (CI) | `scripts/check-conf-gate.py --self-test` | Standing exemplar-conformance comparator: the four conformance counts on both gated example surfaces against source-literal targets, a 14-entry claim floor locked by equality to the live-discovered `shared-examples` ids, the D-03 prescribed-lead-in rule, and the marked-claim ratchet (may fall, never rise). (registered_surfaces=2; population_floors=2 entries; call_site_census=8 entries; control_ids=48; control_count=48; locked_constants=2 entries) See [`docs/gates/CONF-GATE.md`](gates/CONF-GATE.md). |
| INVARIANT-CHECK | battery only (inline) | — | Anti-masking constants still hold in `scripts/_battery_core.py`: pre-mortem=9 fishbone=7 inversion=13 trade-off=10 MIN_HEADER_HITS=2. A direct value-grep double-check of what BATT-06 and STEP0-08 already assert internally. See [`docs/gates/INVARIANT-CHECK.md`](gates/INVARIANT-CHECK.md). |
| FROZEN-EVIDENCE | battery only (inline) | — | Frozen baselines and captures are unmodified relative to HEAD, plus an untracked-files sweep over the same paths. `_FROZEN_PATHS` grows over time; this inline check increments the battery tally once regardless of array length. See [`docs/gates/FROZEN-EVIDENCE.md`](gates/FROZEN-EVIDENCE.md). |
| — | sync-drift gate (pre-commit) | `scripts/sync-content.py --check` | `shared/` and the generated tree are in sync — the same check as DUAL-04, fired before commit rather than in CI/battery. See [`docs/gates/PRECOMMIT-sync-drift-gate.md`](gates/PRECOMMIT-sync-drift-gate.md). |
| — | conformance generator self-test (pre-commit) | `scripts/report-conformance.py --self-test` | Blocks if `scripts/report-conformance.py --self-test` fails: runs the generator's own falsifiability controls at commit time (WR-05). It does not compare the committed baseline against a fresh run; that comparison (`report-conformance.py --check`) no longer runs in the hooks and runs in the offline battery as inline check CONF-DRIFT. (control_ids=113; control_count=113) See [`docs/gates/PRECOMMIT-conformance-generator-self-test.md`](gates/PRECOMMIT-conformance-generator-self-test.md). |
| — | claim-surface generator self-test (pre-commit) | `scripts/gen-gate-docs.py --self-test` | Blocks if `scripts/gen-gate-docs.py --self-test` fails: runs the generator's own controls at commit time (WR-05). Two of them (`check-dispatch-wired`, `nondeterminism-exit-2`) drive `main(["--check"])` against the working tree, so the claim-surface drift comparison runs inside this self-test, not after it, and stale generated surfaces block a commit even under the `SKIP_DRIFT_CHECK` fast path. The standalone `--check` runs in the battery and CI as CONF-SURFACE. See [`docs/gates/PRECOMMIT-claim-surface-generator-self-test.md`](gates/PRECOMMIT-claim-surface-generator-self-test.md). |
| CONF-SURFACE | `gen-gate-docs` (CI) | `scripts/gen-gate-docs.py --self-test` | The claim-surface drift gate itself: regenerates `CLAUDE.md`'s and docs/ARCHITECTURE.md's gate tables and docs/gates/<ID>.md pages from this registry's ENTRIES and every gate's --describe emission, and fails on drift. Registered in the battery, with a matching `gen-gate-docs (CONF-SURFACE)` CI job and both pre-commit hooks (plan 21-11, D-21-C). (registered_surfaces=48; checked_files=85; derived_counts=38 entries; disclosed_bounds_anchors=14; control_ids=116; control_count=116; locked_constants=2 entries) See [`docs/gates/CONF-SURFACE.md`](gates/CONF-SURFACE.md). |
| RETRACT-01 | `check-retracted-claims` (CI) | `scripts/check-retracted-claims.py --self-test` | A claim a code review found false may never reappear on a published surface. Literal, not semantic: it bars the registered literals, never a reworded restatement, and a retracted claim nobody registers is invisible to it. Exemptions are (path, exact count) and fire in both directions — above the count a new occurrence crept in, below it the erratum that justified the exemption was deleted. `scripts/check-retracted-claims.py` is the sole excluded path, since the registry necessarily contains every literal it bars; control C10 pins that exclusion to a population of one. Added after v9.7.0 shipped seven blocking product defects, two of which were the same claim shipping twice: 55-CR-01 retracted the one-phase-per-technique premise and 58-CR-01 found it again three phases later in the requirements matrix, because the requirement statement generating that row was never updated alongside the fix. (registered_surfaces=9; derived_counts=2 entries; control_ids=14; control_count=14) See [`docs/gates/RETRACT-01.md`](gates/RETRACT-01.md). |
| PROV-ROLLUP | `check-provenance-rollup` (CI) | `scripts/check-provenance-rollup.py --self-test` | The provenance roll-up's enumeration must agree with the section 3 it summarises. Not a presence check: the enumerated ids are compared against the document's own ground-truth population, so an emitted label cannot satisfy it, and the template's enumeration-governs rule — *where a count and its enumeration disagree, the enumeration governs* — is what makes the comparison decidable. A present roll-up over an empty section 3 is a FAILURE, never a pass: every enumeration agrees vacuously with an empty set, so that guard is what stops check 2 passing on everything. Line-format presence (check 1) and read-at-source coverage (check 3) are report-only by design and cannot fail — on live documents the line-format rate is a K-of-N live reading, barred from gating by `docs/v8.7-constraint-teardown.md` §2 item 3, and check 3 was downgraded on measurement because 17 of 19 observations named their location in the ground truth's own section-3 entry rather than on the roll-up line, which is a question the template does not settle. The locator reads only the template's line format, never the agent body's backticked prescription of the same content, so its presence count is a lower bound on content emission, not a measure of it. The self-test separately pins that line-format reading capture by capture on ten frozen corpora, as a regression pin of the locator on unchanged bytes, not a gate on any live rate. Whether a run opened the template is read directly from its transcript (the harness's reference-reads census, pinned capture by capture on two frozen corpora) rather than inferred from the roll-up's scarcity; the tripwire that keeps the template's line format — a line-anchored `?-marked:` — out of the agent body and the companion references stays. That tripwire reads line form only: the agent body already prescribes the roll-up's content, at its Phase 3 exit criterion, as a mid-line quotation the tripwire does not match. The shipped worked exemplars are fixed files rather than a live reading, so the self-test requires every one to carry a roll-up that passes check 2; live documents stay report-only. Added at backlog 999.173's registration residual: the checker shipped registered nowhere, so its reading gated nothing and 999.176's fourteen non-conforming exemplars shipped with the battery green. (registered_surfaces=2; `shared/references/*.md`; locked_constants=3 entries; derived_counts=10 entries; disclosed_bounds_anchors=14; control_ids=22; control_count=22) See [`docs/gates/PROV-ROLLUP.md`](gates/PROV-ROLLUP.md). |
| CHAIN-JUDGE | `check-claim-chain-judge` (CI) | `scripts/check-claim-chain-judge.py --self-test` | The offline control suite of the only instrument in this tree that judges whether a conclusion's claim is SEMANTICALLY supported by the chain it cites, rather than merely citing it. Control groups plus anti-masking injections (counts in the table above are derived, never typed here), a scripted judge, no `claude` call. **What is registered is the `--self-test` only, and the distinction is the point.** The live semantic reading stays a manual measurement and is deliberately NOT gated: two passes over byte-identical input agreed on 7 of 13 documents and each reached 6 of 10 catalogued targets but not the same 6, and no precision figure exists by design (blocked on 999.118, whose exemplars must be re-derived first because the obvious negative class is not clean). Gating a reading that disagrees with itself would manufacture exactly the false confidence this instrument exists to detect. Registered at W2 2026-09-27 because it had shipped in no battery entry, no CI job and no registry record — the same state 999.173's residual was in when 999.176's fourteen non-conforming exemplars shipped with the battery green. (control_ids=7; control_count=7; registered_surfaces=1; disclosed_bounds_anchors=5) See [`docs/gates/CHAIN-JUDGE.md`](gates/CHAIN-JUDGE.md). |
| EMIT-STAGE-A | `check-emission-stage-a` (CI) | `scripts/check-emission-stage-a.py --self-test` | Offline controls for the capture protocol that reads the AGENT'S OWN document rather than the main session's summary of it. C18/C19's sibling on the capture side: under `--plugin-dir`, `claude -p` stdout is the orchestrator's summary, and all ten arm-T captures of the v9.13 run were summaries carrying 0 of 6 contract sections and 0 ground-truth identifiers (`docs/trackb-transport-erratum.md`). Controls cover subagent extraction, multi-block joins, re-emitted documents, hand-back de-framing, and the delivery-route reading. Two of them exist because they caught real bugs in this script before it was trusted: C11 (keeping only the last text block lost 3 of 6 sections) and C12 (concatenating a re-emission double-counted every reading). C07 fails if the derivation detector is silently improved, because its published 1-of-2 sensitivity would then be stale. Offline and deterministic; the live capture run is manual and separate. (control_ids=21; control_count=21; registered_surfaces=2; checked_files=2; locked_constants=4 entries; disclosed_bounds_anchors=2) See [`docs/gates/EMIT-STAGE-A.md`](gates/EMIT-STAGE-A.md). |
| EVIDENCE-01 | `gen-evidence-card` (CI) | `scripts/gen-evidence-card.py --self-test` | Every figure published on `docs/EVIDENCE.md` — the project's public, general-audience measurement record — is re-read from its cited source at generation time, and the committed page must reproduce a fresh render byte-for-byte. The pinned-literal mechanism is what makes the page falsifiable rather than merely typed: edit a source so it no longer says what the card claims and generation FAILS instead of publishing a stale number (verified by mutation, not assumed). This is a product-surface guard by `docs/PROCESS.md` §2's claim-audience cut — the card asserts measured facts to a reader outside the build loop — so a stale figure there is a product defect, not an apparatus one. The card publishes no composite quality score by construction (control C11 asserts it), because `docs/v8.7-correctness-spot-check.md` measured that rubric conformance does not predict correctness; a score assembled from conformance readings would look like quality and demonstrably is not. The comparative Track B section renders only on a `cleared` pre-registered result (C06/C07): a null or inconclusive run publishes nothing, enforced mechanically so it cannot be relitigated against a disappointing number afterwards. (registered_surfaces=1; checked_files=6; population_floors=1 entries; control_ids=16; control_count=16) See [`docs/gates/EVIDENCE-01.md`](gates/EVIDENCE-01.md). |
| TRACKB-01 | `check-trackb-comparative` (CI) | `scripts/check-trackb-comparative.py --self-test` | Offline controls for the pre-registered agent-vs-unaided comparative harness — the project's first measurement against NOT using its own agent, every prior 'A/B' here having contrasted two versions of the same agent body. Two controls carry the integrity of the whole design. C01 fails if `docs/trackb-neutral-rubric.md` ever acquires a format token: scoring against the agent's own output contract would mark the control arm `Absent` for not being in the agent's format, producing a large and meaningless result, so rubric neutrality is the comparison's integrity rather than a stylistic preference. C13 asserts this script's pinned protocol constants still agree with the pre-registration's own stated text — a pre-registration whose executable form has drifted from it is not a pre-registration, and no other gate in this tree can see that drift. C08/C09/C10 are the threshold's own falsifiability set: a noise-sized effect must NOT clear, a run with no drift-control arm must NOT clear, and a real effect MUST clear, so the bar is reachable in both directions. Offline and deterministic; it never invokes `claude` and the live run is manual and separate. (registered_surfaces=4; control_ids=27; control_count=27) See [`docs/gates/TRACKB-01.md`](gates/TRACKB-01.md). |
| SUMM-BLOCK | `check-summary-block` (CI) | `scripts/check-summary-block.py --self-test` | Finds exactly one structured-summary block at the end of a report's appendix, validates it against `shared/spine/references/summary-schema.json` with a stdlib validator driven by that file, and cross-checks every id and value against the report's own prose. Its must-fail controls are the parser failures agent-router's worked-example rerun recorded — a re-entry read from a Derivation Chains sentence, a Fix/Repeat disclosure missed, a rewritten first scoring pass, and a recommendation cut at the colon that introduces its list — rebuilt in-tree from the real reports, each required to fail for its own finding code while the same report with a correct block passes. Re-entry is read only from the Self-Audit Gate's fixed lines and the top-of-file disclosure. Also runs in exemplar mode over both worked-example surfaces, the source tree and its generated twin, so a later edit drifting an example's prose from its block does not stay silent — a field a legacy example cannot source is null exactly when its own section is absent. Reading live agent reports stays a recorded measurement, never a gate, and a live shortfall is reported, never absorbed by loosening the checker. It also compares the **Pre-check:** line directly above each section 4 Confidence line with that chain's head line, the bands it cites and the ceiling those imply, and section 6's with `conclusion.rests_on`, with section 4 for the bands it cites and with the ceiling those imply; it does not check that section 6's head names every chain the Conclusion rests on. A pre-check line anywhere else is never field-compared: in exemplar mode it fails, as does a Confidence line with no pre-check directly above it, and in live mode neither the misplacement nor the absence is reported. A band raised to its ceiling stays invisible to it. (control_ids=56; control_count=56; registered_surfaces=4; checked_files=4; locked_constants=3 entries; derived_counts=2 entries; disclosed_bounds_anchors=15) See [`docs/gates/SUMM-BLOCK.md`](gates/SUMM-BLOCK.md). |
| FIG-GATE | `check-report-figures` (CI) | `scripts/check-report-figures.py --self-test` | Renders both figures of the typst library in `shared/spine/references/report-figures.md` (the shipped source) against the real-analysis fixture, a two-digit-id worst-case fixture and every worked example's structured-summary block, and asserts through `typst eval 'query(...)'` that drawn edges equal the total of every chain `rests_on` entry, conclusion edges equal `conclusion.rests_on`, the matrix total equals the assumption count, no label overflows its box and every SVG fits the text column. Must-fail controls — a dropped edge, a miscounted cell, a shrunk node, an edge dropped from a fixture — each fail for their own finding code alone. Counts come from the library's own metadata, not SVG geometry; legibility is checked by inspection, not by this gate. It also compiles the PDF page template in `shared/spine/references/report-layout.md` through the agent's own pandoc and typst pipeline over a worked example and the reading guide, and requires a real PDF from each; the template frozen from commit 45f6244a, which typst 0.15 cannot compile and which broke every reader-report PDF while the battery stayed green, must fail, as must a content-valued `document(author:)`. That proves the template compiles, not that the page looks right. It also typesets a worst-case Executive Summary — every lead-in, five findings, five steps, over the 400-word cap, under a wrapping title — and requires, from typst's own heading locations, that the next section starts exactly one page after it; with the template's page break removed that must fail. That proves one fixture fits one page, not that every live summary will. typst or pandoc absent means BLOCKED, never PASS. (control_ids=18; control_count=18; registered_surfaces=4; checked_files=6; locked_constants=3 entries; derived_counts=3 entries; disclosed_bounds_anchors=9) See [`docs/gates/FIG-GATE.md`](gates/FIG-GATE.md). |
| PERSONA-GATE | `check-persona-view` (CI) | `scripts/check-persona-view.py --self-test` | Checks a reader-persona view against the analysis it was derived from and the contract in `shared/spine/references/persona-views.md` — the memo header (To, Re, Basis, Band) and provenance sentence, the band against section 6, the role's word band, that every sentence carries a citation, that every cited chain, ground-truth (with matching `?` marking), assumption and dead-end id resolves in the source, that every number appears in the source, that the body is a memo — an In brief paragraph, then one paragraph per fixed question with no bullet, no label and no printed question (it counts paragraphs and cannot prove each answers its question), and that a lexical voice check (PV-DIRECTIVE) flags a denylisted imperative opener, second-person address, a verdict on the reader, or a six-word run of §6's recommended approach, over-reporting by design and never judging meaning. Must-fail controls — an invented id, an invented number, an uncited sentence, a wrong band, a missing header, an over-length body, among others — each fail for their own finding code alone, and stubbing id resolution turns the self-test red. It also checks the reading guide's names against the output template and its word ceiling. It proves a citation resolves, never that it supports its sentence, and its fixtures are hand-written memo views of shipped worked examples plus one frozen pre-87 example. (control_ids=42; control_count=42; registered_surfaces=3; checked_files=13; locked_constants=9 entries; derived_counts=4 entries; disclosed_bounds_anchors=10) See [`docs/gates/PERSONA-GATE.md`](gates/PERSONA-GATE.md). |
| DELIVERY-GUARD | `check-delivery-guard` (CI) | `scripts/check-delivery-guard.py --self-test` | The plugin's one piece of executable code — the SubagentStop delivery guard in `first-principles/hooks/` that refuses the agent's stop, at most twice, until its analysis file is assembled and its reader report exists (backlog 999.196) — is wired and decides right. Wiring: exactly one SubagentStop entry, its matcher the plugin name joined to the agent name read from `shared/spine/SKILL.meta.yml`, its command the shipped guard, which exists. Decisions: the guard's own `--self-test` passes, and on every current-body capture in `tests/pointer-fix/`, `tests/example-rerun-2/` and the `new` arm of `tests/skip-paired/` its verdict equals an independently transcribed table — every recorded skip blocked, every delivered run passed — above a capture floor. Must-fail controls rename the matcher, drop the guard file, duplicate the entry, and stub the guard to always allow and to always block; each turns the gate red. Whether a blocked agent then delivers is a live reading, never gated here. (control_ids=9; control_count=9; registered_surfaces=2; disclosed_bounds_anchors=3) See [`docs/gates/DELIVERY-GUARD.md`](gates/DELIVERY-GUARD.md). |
| CORRECT-01 | `check-correctness-set` (CI) | `scripts/check-correctness-set.py --self-test` | The offline controls of the release correctness set: sixteen problems with externally known answers, half of them planted-fault prompts whose stated premise is false, answer keys in `tests/correctness-set/keys.json`, scored by code against tolerances and a pass threshold fixed in `docs/correctness-set-preregistration.md`. Every key is re-derived from its recorded inputs, and the scorer's constants and both set files' sha256 must equal the pre-registration's locked block. The central must-fail control plants each key's known-wrong answer and requires the set to score below the threshold; a roster control turns the self-test red if that control is removed, and stubbing the threshold check turns it red too. Other controls cover tolerance edges, the 12-of-16 / 13-of-16 boundary, conflicting markers, markers outside the read regions, the named-rater adjudication rules, real earlier analyses credited with nothing, and the live driver end to end against a stub `claude`. The live run itself is manual and never gated: whether a release clears the threshold is a recorded reading, and a right number reached by unsound reasoning still scores correct. (control_ids=17; control_count=17; registered_surfaces=3; population_floors=2 entries; disclosed_bounds_anchors=4) See [`docs/gates/CORRECT-01.md`](gates/CORRECT-01.md). |

Gates run on three surfaces: **30 in CI** (`.github/workflows/validation.yml`, on push/PR to master), **35 tallied in the offline battery** (`bash scripts/check-firewall-battery.sh`), and **3 pre-commit gates** (2 hook mechanisms run the identical set in the identical order). The battery is a strict superset of CI: all 30 CI gates plus 2 battery-only gates plus 3 inline checks. That is 30 + 2 + 3 = 35.
<!-- END GENERATED -->

HARN-01, HARN-02 and HARN-03 were registered under HARN-04 at v8.18.0 — each has a CI job plus a
single `--self-test`-only battery `gate` call, and each is counted in the battery total above. HC-BOUND
was registered at v8.19.0 under Phase 6 (HC-04) — it also has a CI job plus a single `--self-test`-only
battery `gate` call, and is counted in the battery total above. REG-GUARD was registered at v8.21.0
under Phase 3 (REG-03) — it has a CI job plus a battery `gate` call that runs both `--self-test` **and**
the live scan, matching VERSION-01 and GATE-01, and is counted in the battery total above.
PROV-GUARD was registered at v8.24.0 under Phase 6 (GATE-02/GATE-03) — a CI job plus a battery `gate`
call running both `--self-test` **and** the live leg, matching VERSION-01, GATE-01 and
REG-GUARD — and is counted in the battery total above; its CI job and live leg were retired at
v9.4.0 Phase 40, leaving a battery-only `--self-test` call
([`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md)). SCAN-GUARD was registered at v8.26.0
under Phase 15 — a CI job plus a battery `gate` call running both `--self-test` **and** the live leg
(plan 15-09, closing `15-VERIFICATION.md` gap 2's WR-05 finding), matching REG-GUARD's shape (and
PROV-GUARD's, until v9.4.0 Phase 40) rather than HARN-01/02/03's and HC-BOUND's `--self-test`-only
shape.
SCAN-GUARD is counted in the battery total above. CONF-GATE was registered at v9.0.0 under
Phase 18 — a CI job plus a battery `gate` call running both `--self-test` **and** the live
leg, matching SCAN-GUARD's shape (and PROV-GUARD's, until v9.4.0 Phase 40), and is counted in the
battery total above.
CONF-SURFACE was registered at v9.0.0 under Phase 21 (D-21-C, plan 21-11) — a CI job plus a
battery `gate` call running `gen-gate-docs.py --self-test` then `--check`, and both pre-commit
hooks (five gates each, up from three) — and is counted in the battery total above: this is the
`25 → 26` move produced by CONF-SURFACE itself, not hand-swept. COLLIDE-01 was retired at v9.4.0
under Phase 40 ([`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md) §2.1) — its own live scan
compared the plugin's names against a second, monolith install surface removed at v3.0.0, so it
could never fail for any product reason; the name-versus-directory property it was believed to
enforce is, and was already, owned by REG-GUARD and GATE-01. This is the `26 → 25` move produced by
COLLIDE-01's removal, and is reflected in the battery total above. VAL-04 was retired at v9.4.0
under the same phase ([`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md) §2.2) — with every
shipped skill stub slash-only (`disable-model-invocation: true`), only one routing description
remains in the model's context, and a 4-gram collision needs two competing descriptions; the scan
could not fail for any reason that affects routing. The property it was a proxy for is now asserted
inside REG-GUARD's existing entry rather than a new registered gate. This is the `25 → 24` move
produced by VAL-04's removal, and is reflected in the battery total above. VAL-05 was retired at
v9.4.0 under the same phase ([`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md) §2.3) — the
platform documents no skill-listing character ceiling of the kind the gate enforced, and every
shipped skill stub is slash-only, so the one listing truncation the platform does state never
renders for any of them. This is the `24 → 23` move produced by VAL-05's removal, and is reflected
in the battery total above.

**`GATE-02-v8.5` is the v8.5 pointer drift-guard** (`sync-content.py --self-test`). The `-v8.5`
suffix once distinguished it from an unrelated, differently-shaped gate that also carried the
bare `GATE-02` name — the v3.0 trigger-collision scanner, `VAL-04 / GATE-02` — retired at v9.4.0
under Phase 40 ([`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md) §2.2). With that gate
gone, the suffix now disambiguates from history rather than from a live gate.

The body-budget gate that used to appear in this table (blocking a commit that pushed the
agent body past a line-count budget) was retired under TEARDOWN-01
(`docs/v8.7-constraint-teardown.md`, the standing record). Its report-only reporter script and
the battery's untallied `[INFO]` line were themselves retired under
[`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md) §2.5 — nothing reports or gates the
agent body's line count anymore; run `wc -l first-principles/agents/first-principles.md` to
read it.

For operational run-detail — how to invoke each gate locally, `--self-test` modes, and what the pre-commit hook checks — see [docs/TESTING.md](TESTING.md).

## Measurement subsystem

The following scripts form the measurement subsystem. They sit alongside the validation scripts in `scripts/` and are named here at inventory altitude. For anti-masking invariants, constant values, and the full inter-layer wiring detail see [docs/TESTING.md](TESTING.md).

| Component | Script | Role |
|-----------|--------|------|
| Step 0 emulator | `scripts/check-step0-emulator.py` | Offline phrase-detection classifier; reads the `**Phrase detection rules**` table from `shared/spine/SKILL-body.md` and classifies a prompt to `MODE` (STEP0-08) |
| Step 0 live harness | `scripts/check-step0-live.py` | Live MODE classification via the approach-② bypass channel against a running `claude` session (STEP0-06 offline self-test) |
| Routing battery | `scripts/check-routing-battery.py` | Merged dual-signal battery: boundary-discipline + focused-output signals scored together (BATT-06 `--self-test`) |
| Routing battery (developer tool) | `scripts/check-routing.py` | Main-agent DELEGATE / NO-DELEGATE routing battery; developer tool, not wired into CI |
| Battery core | `scripts/_battery_core.py` | Shared battery logic; home of the anti-masking invariant constants and the `self_test_boundary()` sentinels |
| Traceability matrix | `scripts/check-traceability.py` | Capability → requirement → test traceability matrix; `emit` generates the matrix, `--self-test` is TRACE-03 |

The two deprecated shims that used to wrap this battery (`check-sub-skill-routing.py`, `check-focused-output.py`) and the unwired requirement-ID auditor `check-inventory.py` were retired at the 2026-08-16 audit; `check-routing-battery.py` is the only entry point, and its threshold flags are namespaced per signal.

## Key invariants

The canonical list — each invariant paired with the gate that would actually catch a violation —
is in [CONFIGURATION.md#key-invariants](CONFIGURATION.md#key-invariants).

Two are architectural rather than cosmetic, and are the ones this document's structure depends on:

- **Edit `shared/` only.** The generated tree is an output, and DUAL-04 fails any commit where
  the two disagree.
- **Reference file links are one level deep**, never nested `a.md → b.md → c.md`. The agent
  loads references on demand; a chain would make the depth of a load unbounded.
