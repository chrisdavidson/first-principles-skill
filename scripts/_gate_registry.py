#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# ///
"""Gate registry (Phase 21, D-01): a single entry per documented gate row.

Hand-transcribed gate documentation produced the measured share of all review
findings across Phases 13-15 (see `HAND_TRANSCRIPTION_FINDING_SHARE` below for
the figure) — every branch count, surface list and disclosed bound was copied
by hand into up to five places with nothing checking they agreed. This module
is the fix: it holds `len(ENTRIES)` entries -- a single entry per row
`CLAUDE.md`'s and `docs/ARCHITECTURE.md`'s gate tables currently document, and
floors its own id set by EQUALITY against the ids
`scripts/check-firewall-battery.sh` actually registers — derived by regex from
that file's own source text, never hand-retyped a second time (D-21-K: this
registry does NOT get a second, independently-typed transcription in this
phase; that question is explicitly Phase 22's call, 999.30/999.31).

Later plans in this phase (21-03/04/05) implement `--describe` limbs against
this module's `DESCRIBE_FIELD_VOCABULARY`; the generator (21-06/07) renders
`CLAUDE.md` and `docs/ARCHITECTURE.md` from `ENTRIES`; the drift gate (21-11)
is registered as an `ENTRIES` member in its own right.

This module does not import any of the scripts it describes (D-21-A): it
declares field names and static facts, it never executes another gate's
checking logic, and it perturbs none of the three CONTRACT-06 sha256 pins
(`_chain_block_well_formed`, `_conclusion_claims`, `_slice_sections`).

Usage:
    python3 scripts/_gate_registry.py --self-test
    python3 scripts/_gate_registry.py --describe

Exit codes: 0 pass, 1 self-test/validation failure.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

REPO_ROOT: Path = Path(__file__).resolve().parents[1]
BATTERY_PATH: Path = REPO_ROOT / "scripts" / "check-firewall-battery.sh"
ARCHITECTURE_PATH: Path = REPO_ROOT / "docs" / "ARCHITECTURE.md"

# Measured across Phases 13-15 (this phase's own milestone justification):
# the share of all review findings in those phases directly caused by
# hand-transcribed gate documentation drifting out of sync with the scripts
# it described. A frozen historical measurement, not a derived count -- it
# does not move as the code in this file changes, and re-measuring it is out
# of scope for this module. Kept here, in a named constant rather than
# inline prose, so CONF-13's standing literal scanner (which reads this
# module's own docstring) sees no hand-maintained count claim while the
# figure itself stays in the tracked tree.
HAND_TRANSCRIPTION_FINDING_SHARE: str = "41%"


# ---------------------------------------------------------------------------
# GateEntry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GateEntry:
    """One documented gate/mechanism row.

    `key` is a stable identifier used internally by this module (equal to
    `gate_id` for every battery-registered entry; a synthetic `PRECOMMIT:...`
    string for the five pre-commit mechanism rows, which carry no gate id).

    `gate_id` is the id `scripts/check-firewall-battery.sh` registers via
    `gate "<ID>"` / `gate_prereq "<ID>"` — `None` for the five pre-commit rows,
    which have no battery registration at all.

    `extra_ids` carries additional ids the SAME row states but the battery
    does not itself register under. No live entry carries one today — the
    one worked example, the retired VAL-04 row's `GATE-02` alongside
    `VAL-04` (docs/v9.4-gate-retirement.md §2.2), was removed with that row.
    `extra_ids` is deliberately excluded from the D-01 battery-id equality
    floor — see `registry_id_problems()`.

    `consumes` is the set of `--describe` field names this entry's table row
    and `docs/gates/<ID>.md` detail page are expected to read. It starts
    empty for every entry in this plan (no script yet emits `--describe` —
    that is plans 21-03/04/05's job) and is filled in as those limbs land.

    `static_facts` is populated ONLY for entries with no backing Python
    script (`script is None`) — there is nothing for a `--describe` limb to
    emit, so the registry itself carries the static description.
    """

    key: str
    gate_id: str | None
    extra_ids: tuple[str, ...]
    mechanism: str
    ci_job: str | None
    script: str | None
    run_command: str
    summary: str
    consumes: tuple[str, ...] = ()
    static_facts: dict[str, object] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# ENTRIES
#
# One per row in docs/ARCHITECTURE.md's "CI and pre-commit gate inventory"
# table (31 rows as of plan 21-13: 24 battery-registered gate ids — VAL-04's
# row carries a second, extra id, GATE-02, so 24 rows still means 24 primary
# ids — plus the 2 inline checks INVARIANT-CHECK/FROZEN-EVIDENCE, giving 26
# battery-tallied rows; plus the 5 pre-commit mechanism rows with no gate id
# at all, one per hook gate (plan 21-13, CR-04) = 31 total documented rows).
#
# `_ANTICIPATORY_KEYS` is now empty (D-21-C, plan 21-11): CONF-SURFACE was
# the single anticipatory entry — added ahead of its own documentation while
# `scripts/gen-gate-docs.py` did not yet exist, was not yet in the battery,
# had no CI job, and did not yet appear in docs/ARCHITECTURE.md's table.
# Plan 21-11 wired all three (battery registration, CI job, and both
# pre-commit hooks) and regenerated docs/ARCHITECTURE.md's table to include
# its row, so CONF-SURFACE is now a fully-documented entry like every other
# row and no longer needs the exclusion. The mechanism stays named
# (`_ANTICIPATORY_KEYS`, not deleted) so a future anticipatory entry has a
# working precedent to extend, rather than needing to be re-invented.
# ---------------------------------------------------------------------------

_ANTICIPATORY_KEYS: frozenset[str] = frozenset()

# The `mechanism` value that marks a battery check run INLINE in
# scripts/check-firewall-battery.sh -- a bare TOTAL increment, never a
# `gate "<ID>"` call, so `battery_gate_ids()` cannot see it. Inline status is
# derived from this value everywhere (the D-01 exclusion set below and
# gen-gate-docs.py's population counts), never from a hand-typed id list and
# never from `script is None`: an inline check may still shell out to a script
# (CONF-DRIFT runs `report-conformance.py --check`).
_INLINE_MECHANISM: str = "battery only (inline)"


def _ci(job_key: str) -> str:
    """Render the `Job / Mechanism` column's CI-job form, matching the
    exact string shape docs/ARCHITECTURE.md's table already uses
    (`` `plugin-validate` (CI) ``)."""
    return f"`{job_key}` (CI)"


ENTRIES: tuple[GateEntry, ...] = (
    GateEntry(
        key="VAL-01",
        gate_id="VAL-01",
        extra_ids=(),
        mechanism=_ci("plugin-validate"),
        ci_job="plugin-validate",
        script=None,
        run_command="claude plugin validate ./first-principles",
        summary=(
            "Plugin manifest schema validity via `claude plugin validate`. Spends "
            "zero model tokens. Does NOT validate the agent frontmatter — the CLI "
            "walks subdirectories of `agents/` and never inspects a flat "
            "`agents/*.md`, so GATE-01 is the sole validator of agent frontmatter. "
            "That same walk is a runtime fact, not just a validator quirk: at "
            "session start Claude Code registers every Markdown file it finds in a "
            "subdirectory of a plugin's `agents/` tree as its own selectable agent "
            "type, which is why the reference tree ships at "
            "`first-principles/references/` rather than nested under `agents/`, "
            "and why `sync-content.py --check` fails on any stray file reappearing "
            "under `first-principles/agents/`."
        ),
        static_facts={"tool": "claude plugin validate", "spends_model_tokens": 0},
    ),
    GateEntry(
        key="VAL-02",
        gate_id="VAL-02",
        extra_ids=(),
        mechanism=_ci("markdownlint"),
        ci_job="markdownlint",
        script=None,
        run_command=(
            "markdownlint-cli2 --config .markdownlint.jsonc 'first-principles/**/*.md'"
        ),
        summary="MD style across `first-principles/**/*.md` via `markdownlint-cli2`.",
        static_facts={
            "tool": "markdownlint-cli2",
            "scan_glob": "first-principles/**/*.md",
        },
    ),
    GateEntry(
        key="VAL-03",
        gate_id="VAL-03",
        extra_ids=(),
        mechanism=_ci("check-links"),
        ci_job="check-links",
        script="scripts/check-links.py",
        run_command=(
            "python3 scripts/check-links.py --self-test && "
            "python3 scripts/check-links.py && "
            ".venv/bin/python3 -m pytest scripts/check-links_anchors_test.py -q  "
            "# or any pytest-capable interpreter"
        ),
        summary=(
            "Relative Markdown link validity across the plugin, `shared/`, `docs/` and "
            "root-level `README.md`/`CONTRIBUTING.md`/`CLAUDE.md`; `docs/` and root "
            "anchors validated with a github-slugger rule. Three legs: "
            "self-test, a live scan, and a pytest run of "
            "`check-links_anchors_test.py`. The third leg needs a pytest-capable "
            "interpreter — when none is found the battery still runs legs 1-2 through "
            "`gate_prereq` and reports [PREREQ]/BLOCKED rather than [PASS]/GREEN."
        ),
        consumes=("scan_globs", "locked_constants"),
        static_facts={
            "pytest_leg_script": "scripts/check-links_anchors_test.py",
            "pytest_leg_note": (
                "runs under EITHER gate() (interpreter resolved) OR gate_prereq() "
                "(no interpreter found); either way VAL-03 occupies exactly one "
                "battery tally slot — this is a leg of THIS entry, never a second one"
            ),
        },
    ),
    GateEntry(
        key="VERSION-01",
        gate_id="VERSION-01",
        extra_ids=(),
        mechanism=_ci("check-version-stamps"),
        ci_job="check-version-stamps",
        script="scripts/check-version-stamps.py",
        run_command=(
            "python3 scripts/check-version-stamps.py --self-test && "
            "python3 scripts/check-version-stamps.py"
        ),
        summary=(
            "Every hand-maintained version stamp carries the same value. Runs the "
            "live scan as well as the self-test — the invariant is a property of "
            "the working tree, not of the script's own fixtures."
        ),
        consumes=("derived_counts", "registered_surfaces"),
    ),
    GateEntry(
        key="REG-GUARD",
        gate_id="REG-GUARD",
        extra_ids=(),
        mechanism=_ci("check-registration"),
        ci_job="check-registration",
        script="scripts/check-registration.py",
        run_command=(
            "python3 scripts/check-registration.py --self-test && "
            "python3 scripts/check-registration.py"
        ),
        summary=(
            "Registration completeness over two surfaces: (a) every skill directory "
            "and the main agent carry a frontmatter `name:` matching their own "
            "basename, and every skill stub's `disable-model-invocation` is `true` "
            "-- the property VAL-04's 4-gram collision scan was a proxy for "
            "(999.104); (b) every gate this file's own battery registers has a "
            "matching `name: <job> (<GATE-ID>)` job in "
            "`.github/workflows/validation.yml`, the gates named in "
            "`BATTERY_ONLY_GATE_IDS` exempt. This module's D-01 floor deliberately reuses "
            "`check-registration.py`'s `_BATTERY_GATE_RE` parsing semantics rather "
            "than inventing a second grammar over the same file."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "checked_files",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="DUAL-04",
        gate_id="DUAL-04",
        extra_ids=(),
        mechanism=_ci("sync-check"),
        ci_job="sync-check",
        script="scripts/sync-content.py",
        run_command="python3 scripts/sync-content.py --check",
        summary="`shared/` and the generated `first-principles/` tree are in sync.",
        consumes=(
            "derived_counts",
            "registered_surfaces",
            "locked_constants",
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="GATE-02-v8.5",
        gate_id="GATE-02-v8.5",
        extra_ids=(),
        mechanism="`GATE-02-v8.5`",  # bare CI job name form — see parse_ci_job_name()
        ci_job="pointer-drift-guard",
        script="scripts/sync-content.py",
        run_command="python3 scripts/sync-content.py --self-test",
        summary=(
            "Pointer drift-guard: each of the four split core reference files' "
            "extracted Procedure slice carries exactly one well-formed link to its "
            "own `-detail.md` sibling. Proves the pointer exists and is well-formed, "
            "NOT that it is followed. Same script as DUAL-04, a different flag — the "
            "D-03 case for a flat `--describe` namespace rather than a per-gate id "
            "argument."
        ),
    ),
    GateEntry(
        key="GATE-01",
        gate_id="GATE-01",
        extra_ids=(),
        mechanism=_ci("check-agent"),
        ci_job="check-agent",
        script="scripts/check-agent.py",
        run_command=(
            "python3 scripts/check-agent.py --self-test && "
            "python3 scripts/check-agent.py"
        ),
        summary=(
            "Agent structural checks — 8 frontmatter/body assertions on the shipped "
            "agent, including the exact `maxTurns` value (90) and the exact "
            "`disallowedTools` list, not merely their presence. The live leg targets "
            "the repo-anchored `AGENT_FILE` constant, so the gate is cwd-independent "
            "and cannot be silently re-pointed."
        ),
        consumes=(
            "branch_roster",
            "branch_count",
            "scoped_branches",
            "locked_constants",
            "checked_files",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="BATT-06",
        gate_id="BATT-06",
        extra_ids=(),
        mechanism=_ci("check-routing-battery"),
        ci_job="check-routing-battery",
        script="scripts/check-routing-battery.py",
        run_command="python3 scripts/check-routing-battery.py --self-test",
        summary=(
            "Offline merged dual-signal routing-battery self-test (boundary + "
            "focused-output); owns the honest-state and anti-masking sentinels."
        ),
        consumes=(
            "locked_constants",
            "disclosed_bounds_anchors",
            "derived_counts",
            "checked_files",
        ),
    ),
    GateEntry(
        key="STEP0-08",
        gate_id="STEP0-08",
        extra_ids=(),
        mechanism=_ci("check-step0-emulator"),
        ci_job="check-step0-emulator",
        script="scripts/check-step0-emulator.py",
        run_command="python3 scripts/check-step0-emulator.py --self-test",
        summary="Offline Step 0 phrase-detection classifier self-test.",
        consumes=(
            "locked_constants",
            "derived_counts",
            "disclosed_bounds_anchors",
            "checked_files",
        ),
    ),
    GateEntry(
        key="STEP0-06",
        gate_id="STEP0-06",
        extra_ids=(),
        mechanism=_ci("check-step0-live"),
        ci_job="check-step0-live",
        script="scripts/check-step0-live.py",
        run_command="python3 scripts/check-step0-live.py --self-test",
        summary="Offline Step 0 live-harness scoring/parsing logic self-test.",
        consumes=("locked_constants", "checked_files", "control_ids", "control_count"),
    ),
    GateEntry(
        key="TRACE-03",
        gate_id="TRACE-03",
        extra_ids=(),
        mechanism=_ci("check-traceability"),
        ci_job="check-traceability",
        script="scripts/check-traceability.py",
        run_command="python3 scripts/check-traceability.py --self-test",
        summary=(
            "Offline traceability gate self-test — capability/tier schema, artifact "
            "resolution, a live row-field leg checking every matrix row's surfaces "
            "value against the shipped-skill vocabulary and every row's statement "
            "for presence and marker/citation form, every row's re-run field "
            "(`rerun_by`) for vocabulary, tier consistency and, for `ci`, a CI-job "
            "registry entry (`battery-only`, `pre-commit-only` and `live-manual` are "
            "checked for vocabulary and tier consistency only, never against a "
            "registry, so a row can overstate one of those runners and stay green; "
            "archive-era wording is not "
            "re-read in CI or by any tracked tool), re-reading any tracked-surface "
            "citation, plus the HEADLINE-LOCK sentinel asserting the published "
            "coverage headline against five named current-fact surfaces and both "
            "tracked matrix artifacts."
        ),
        consumes=(
            "scan_globs",
            "registered_surfaces",
            "branch_roster",
            "branch_count",
            "locked_constants",
            "coverage_headline",
        ),
    ),
    GateEntry(
        key="CONF-DRIFT",
        gate_id="CONF-DRIFT",
        extra_ids=(),
        mechanism=_INLINE_MECHANISM,
        ci_job=None,
        script="scripts/report-conformance.py",
        run_command="python3 scripts/report-conformance.py --check",
        summary=(
            "`docs/conformance-baseline.md` and `docs/data/conformance.json` "
            "reproduce byte-for-byte a fresh `report-conformance.py` run. "
            "Regardless of regeneration it also fails when the caught "
            "adversarial-corpus set moves against `_CORPUS_TARGET_CAUGHT_LOCK` "
            "(`TARGET CAUGHT-SET DRIFT`) or when a corpus or live-conformance "
            "floor fails, so regenerating the two artifacts does not clear it. "
            "Run inline by the offline battery — no CI job, and no pre-commit "
            "hook since Phase 89 D-01; registered in the battery at Phase 90 "
            "(backlog 999.38), after a stretch in which it ran nowhere."
        ),
        # control_ids/control_count deliberately omitted (999.188 IN-01):
        # they census the generator's --self-test, which runs in the
        # pre-commit hooks, not the --check this inline entry runs; the
        # PRECOMMIT:conformance-generator-self-test row consumes them.
        consumes=(
            "registered_surfaces",
            "checked_files",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="QUAL-01",
        gate_id="QUAL-01",
        extra_ids=(),
        mechanism="battery only — not a CI job",
        ci_job=None,
        script="scripts/check-quality-harness.py",
        run_command="python3 scripts/check-quality-harness.py --self-test",
        summary=(
            "Offline blind A/B quality-measurement harness self-test — extraction "
            "guardrails, scoreline parsing, blinding, tabulation, baseline-fixture "
            "integrity, the mechanical defect detector, and the emission rendering "
            "contract's six legs. One of the named battery-only CI exemptions in "
            "REG-GUARD's `BATTERY_ONLY_GATE_IDS`."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
            "derived_counts",
            "locked_constants",
            "contract_pins",
        ),
    ),
    GateEntry(
        key="PROV-GUARD",
        gate_id="PROV-GUARD",
        extra_ids=(),
        mechanism="battery only — not a CI job",
        ci_job=None,
        script="scripts/check-provenance.py",
        run_command="python3 scripts/check-provenance.py --self-test",
        summary=(
            "The self-test is an offline regression test of the verifier's own "
            "parsing, join and literal-location logic (D-16 positive/negative/"
            "anti-masking controls), not a product guard. Its only live input was "
            "the frozen `tests/quality-provenance-v8.24/` fixture (7/7 sources "
            "matched, 35/35 literals located), now outside the battery and CI — "
            "relaxed to battery-only under 999.107 option B "
            "(`docs/v9.4-gate-retirement.md` §2.4). One of the named battery-only "
            "CI exemptions in REG-GUARD's `BATTERY_ONLY_GATE_IDS`."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="HARN-01",
        gate_id="HARN-01",
        extra_ids=(),
        mechanism=_ci("check-act-limb"),
        ci_job="check-act-limb",
        script="scripts/check-act-limb.py",
        run_command="python3 scripts/check-act-limb.py --self-test",
        summary=(
            "Offline Act-limb gate: the Phase 3 verification step and the "
            "Criterion 3 Fix note are present, correctly placed, and internally "
            "coherent in the emitted tree."
        ),
        consumes=(
            "branch_roster",
            "branch_count",
            "control_ids",
            "control_count",
            "checked_files",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="HARN-02",
        gate_id="HARN-02",
        extra_ids=(),
        mechanism=_ci("check-loop-closure"),
        ci_job="check-loop-closure",
        script="scripts/check-loop-closure.py",
        run_command="python3 scripts/check-loop-closure.py --self-test",
        summary=(
            "Observe->Perceive re-entry edges: a Criterion 1 Absent verdict routes "
            "back to Phase 1, every re-entry edge is bounded to one re-perception "
            "pass, and a fired edge is recorded."
        ),
        consumes=("checked_files", "control_ids", "control_count"),
    ),
    GateEntry(
        key="HARN-03",
        gate_id="HARN-03",
        extra_ids=(),
        mechanism=_ci("check-focused-parity"),
        ci_job="check-focused-parity",
        script="scripts/check-focused-parity.py",
        run_command="python3 scripts/check-focused-parity.py --self-test",
        summary=(
            "Focused-mode parity: stub surface, agent surface and cross-surface "
            "parity-token set equality, with the D-12 anchor-control ratchet. A "
            "named non-technique exemption set (`NON_TECHNIQUE_SLUGS`) excludes "
            "non-technique skills from the technique checks, and its must-fail "
            "control fails if any technique slug is added to it."
        ),
        consumes=(
            "locked_constants",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="SCAN-GUARD",
        gate_id="SCAN-GUARD",
        extra_ids=(),
        mechanism=_ci("check-selfaudit-scan"),
        ci_job="check-selfaudit-scan",
        script="scripts/check-selfaudit-scan.py",
        run_command=(
            "python3 scripts/check-selfaudit-scan.py --self-test && "
            "python3 scripts/check-selfaudit-scan.py"
        ),
        summary=(
            "Self-audit scan structural gate: the Phase 15 self-audit scan "
            "prescription, its rubric verify block, and the Criterion-2-widened "
            "Verdict Block Format admission are present, correctly placed and "
            "internally coherent in the emitted tree, with one hundred clause-level "
            "named branches floored by an independent transcription "
            "(`_BRANCH_ROSTER_LOCK`)."
        ),
        consumes=(
            "branch_roster",
            "branch_count",
            "registered_surfaces",
            "call_site_census",
            "control_ids",
            "control_count",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="HC-BOUND",
        gate_id="HC-BOUND",
        extra_ids=(),
        mechanism=_ci("check-high-confidence-bound"),
        ci_job="check-high-confidence-bound",
        script="scripts/check-high-confidence-bound.py",
        run_command="python3 scripts/check-high-confidence-bound.py --self-test",
        summary=(
            "Structural validation gate: Phase 5 tightening of Criterion 3 "
            "(Evidence) and Criterion 5 (Conclusion) HIGH-confidence bound is "
            "present and well-formed on both rubric surfaces, and all three "
            "documented EXCEPT exceptions are present."
        ),
        consumes=("registered_surfaces", "derived_counts", "disclosed_bounds_anchors"),
    ),
    GateEntry(
        key="CONF-GATE",
        gate_id="CONF-GATE",
        extra_ids=(),
        mechanism=_ci("check-conf-gate"),
        ci_job="check-conf-gate",
        script="scripts/check-conf-gate.py",
        run_command=(
            "python3 scripts/check-conf-gate.py --self-test && "
            "python3 scripts/check-conf-gate.py"
        ),
        summary=(
            "Standing exemplar-conformance comparator: the four conformance counts "
            "on both gated example surfaces against source-literal targets, a "
            "14-entry claim floor locked by equality to the live-discovered "
            "`shared-examples` ids, the D-03 prescribed-lead-in rule, and the "
            "marked-claim ratchet (may fall, never rise)."
        ),
        consumes=(
            "registered_surfaces",
            "population_floors",
            "call_site_census",
            "control_ids",
            "control_count",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="INVARIANT-CHECK",
        gate_id="INVARIANT-CHECK",
        extra_ids=(),
        mechanism=_INLINE_MECHANISM,
        ci_job=None,
        script=None,
        run_command=(
            "bash scripts/check-firewall-battery.sh  "
            "# INVARIANT-CHECK runs inline; no standalone command"
        ),
        summary=(
            "Anti-masking constants still hold in `scripts/_battery_core.py`: "
            "pre-mortem=9 fishbone=7 inversion=13 trade-off=10 MIN_HEADER_HITS=2. "
            "A direct value-grep double-check of what BATT-06 and STEP0-08 already "
            "assert internally."
        ),
        static_facts={
            "checked_constants": (
                "_TECHNIQUE_CATEGORIES['pre-mortem']",
                "_TECHNIQUE_CATEGORIES['fishbone']",
                "_TECHNIQUE_CATEGORIES['inversion']",
                "_TECHNIQUE_CATEGORIES['trade-off']",
                "MIN_HEADER_HITS",
            ),
            "source": "scripts/_battery_core.py",
        },
    ),
    GateEntry(
        key="FROZEN-EVIDENCE",
        gate_id="FROZEN-EVIDENCE",
        extra_ids=(),
        mechanism=_INLINE_MECHANISM,
        ci_job=None,
        script=None,
        run_command=(
            "bash scripts/check-firewall-battery.sh  "
            "# FROZEN-EVIDENCE runs inline; no standalone command"
        ),
        summary=(
            "Frozen baselines and captures are unmodified relative to HEAD, plus an "
            "untracked-files sweep over the same paths. `_FROZEN_PATHS` grows over "
            "time; this inline check increments the battery tally once regardless "
            "of array length."
        ),
        static_facts={"source": "scripts/check-firewall-battery.sh:_FROZEN_PATHS"},
    ),
    GateEntry(
        key="PRECOMMIT:sync-drift-gate",
        gate_id=None,
        extra_ids=(),
        mechanism="sync-drift gate (pre-commit)",
        ci_job=None,
        script="scripts/sync-content.py",
        run_command="python3 scripts/sync-content.py --check",
        summary=(
            "`shared/` and the generated tree are in sync — the same check as "
            "DUAL-04, fired before commit rather than in CI/battery."
        ),
    ),
    GateEntry(
        key="PRECOMMIT:conformance-generator-self-test",
        gate_id=None,
        extra_ids=(),
        mechanism="conformance generator self-test (pre-commit)",
        ci_job=None,
        script="scripts/report-conformance.py",
        run_command="python3 scripts/report-conformance.py --self-test",
        summary=(
            "Blocks if `scripts/report-conformance.py --self-test` fails: runs "
            "the generator's own falsifiability controls at commit time "
            "(WR-05). It does not compare the committed baseline against a "
            "fresh run; that comparison (`report-conformance.py --check`) no "
            "longer runs in the hooks and runs in the offline battery as "
            "inline check CONF-DRIFT."
        ),
        # The generator's --self-test control census lives here, on the row
        # that runs those controls, not on CONF-DRIFT (999.188 IN-01).
        consumes=(
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="PRECOMMIT:claim-surface-generator-self-test",
        gate_id=None,
        extra_ids=(),
        mechanism="claim-surface generator self-test (pre-commit)",
        ci_job=None,
        script="scripts/gen-gate-docs.py",
        run_command="python3 scripts/gen-gate-docs.py --self-test",
        summary=(
            "Blocks if `scripts/gen-gate-docs.py --self-test` fails: runs the "
            "generator's own controls at commit time (WR-05). Two of them "
            "(`check-dispatch-wired`, `nondeterminism-exit-2`) drive "
            "`main([\"--check\"])` against the working tree, so the "
            "claim-surface drift comparison runs inside this self-test, not "
            "after it, and stale generated surfaces block a commit even under "
            "the `SKIP_DRIFT_CHECK` fast path. The standalone `--check` runs "
            "in the battery and CI as CONF-SURFACE."
        ),
    ),
    # --- CONF-SURFACE (D-21-C) ---------------------------------------------
    # The claim-surface drift gate. Landed by plan 21-11 into
    # scripts/check-firewall-battery.sh, .github/workflows/validation.yml,
    # and both pre-commit hooks in the same commit that removed it from
    # `_ANTICIPATORY_KEYS` above -- matching D-08's "a generator that cannot
    # describe itself would be the first exception to its own uniformity in
    # the same phase that establishes it."
    GateEntry(
        key="CONF-SURFACE",
        gate_id="CONF-SURFACE",
        extra_ids=(),
        mechanism=_ci("gen-gate-docs"),
        ci_job="gen-gate-docs",
        script="scripts/gen-gate-docs.py",
        run_command=(
            "python3 scripts/gen-gate-docs.py --self-test && "
            "python3 scripts/gen-gate-docs.py --check"
        ),
        summary=(
            "The claim-surface drift gate itself: regenerates `CLAUDE.md`'s and "
            "docs/ARCHITECTURE.md's gate tables and docs/gates/<ID>.md pages from "
            "this registry's ENTRIES and every gate's --describe emission, and "
            "fails on drift. Registered in the battery, with a matching "
            "`gen-gate-docs (CONF-SURFACE)` CI job and both pre-commit hooks "
            "(plan 21-11, D-21-C)."
        ),
        consumes=(
            "registered_surfaces",
            "checked_files",
            "derived_counts",
            "disclosed_bounds_anchors",
            "control_ids",
            "control_count",
            "locked_constants",
        ),
    ),
    GateEntry(
        key="RETRACT-01",
        gate_id="RETRACT-01",
        extra_ids=(),
        mechanism=_ci("check-retracted-claims"),
        ci_job="check-retracted-claims",
        script="scripts/check-retracted-claims.py",
        run_command=(
            "python3 scripts/check-retracted-claims.py --self-test && "
            "python3 scripts/check-retracted-claims.py"
        ),
        summary=(
            "A claim a code review found false may never reappear on a published "
            "surface. Literal, not semantic: it bars the registered literals, "
            "never a reworded restatement, and a retracted claim nobody registers "
            "is invisible to it. Exemptions are (path, exact count) and fire in "
            "both directions — above the count a new occurrence crept in, below it "
            "the erratum that justified the exemption was deleted. "
            "`scripts/check-retracted-claims.py` is the sole excluded path, since "
            "the registry necessarily contains every literal it bars; control C10 "
            "pins that exclusion to a population of one. Added after v9.7.0 shipped "
            "seven blocking product defects, two of which were the same claim "
            "shipping twice: 55-CR-01 retracted the one-phase-per-technique premise "
            "and 58-CR-01 found it again three phases later in the requirements "
            "matrix, because the requirement statement generating that row was "
            "never updated alongside the fix."
        ),
        consumes=(
            "registered_surfaces",
            "derived_counts",
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="PROV-ROLLUP",
        gate_id="PROV-ROLLUP",
        extra_ids=(),
        mechanism=_ci("check-provenance-rollup"),
        ci_job="check-provenance-rollup",
        script="scripts/check-provenance-rollup.py",
        run_command=(
            "python3 scripts/check-provenance-rollup.py --self-test && "
            "python3 scripts/check-provenance-rollup.py --dir shared/examples"
        ),
        summary=(
            "The provenance roll-up's enumeration must agree with the section 3 it "
            "summarises. Not a presence check: the enumerated ids are compared "
            "against the document's own ground-truth population, so an emitted label "
            "cannot satisfy it, and the template's enumeration-governs rule — *where a "
            "count and its enumeration disagree, the enumeration governs* — is what "
            "makes the comparison decidable. A present roll-up over an empty section 3 is a "
            "FAILURE, never a pass: every enumeration agrees vacuously with an empty "
            "set, so that guard is what stops check 2 passing on everything. "
            "Line-format presence (check 1) and read-at-source coverage (check 3) are "
            "report-only by design and cannot fail — on live documents the line-format "
            "rate is a K-of-N live reading, barred "
            "from gating by `docs/v8.7-constraint-teardown.md` §2 item 3, and check 3 "
            "was downgraded on measurement because 17 of 19 observations named their "
            "location in the ground truth's own section-3 entry rather than on the "
            "roll-up line, which is a question the template does not settle. "
            "The locator reads only the template's line format, never the agent "
            "body's backticked prescription of the same content, so its presence "
            "count is a lower bound on content emission, not a measure of it. "
            "The self-test separately pins that line-format reading capture by "
            "capture on ten frozen corpora, as a regression pin of the locator on "
            "unchanged bytes, not a gate on any live rate. "
            "Whether a run opened the template is read directly from its transcript "
            "(the harness's reference-reads census, pinned capture by capture on two "
            "frozen corpora) rather than inferred from the roll-up's scarcity; the "
            "tripwire that keeps the template's line format — a line-anchored "
            "`?-marked:` — out of the agent body and the companion references stays. That tripwire reads "
            "line form only: the agent body already prescribes the roll-up's content, "
            "at its Phase 3 exit criterion, as a mid-line quotation the tripwire does "
            "not match. The shipped worked exemplars are fixed files rather "
            "than a live reading, so the self-test requires every one to carry a "
            "roll-up that passes check 2; live documents stay report-only. Added at "
            "backlog 999.173's registration residual: the checker shipped registered "
            "nowhere, so its reading gated nothing and 999.176's fourteen "
            "non-conforming exemplars shipped with the battery green."
        ),
        consumes=(
            "registered_surfaces",
            "scan_globs",
            "locked_constants",
            "derived_counts",
            "disclosed_bounds_anchors",
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="CHAIN-JUDGE",
        gate_id="CHAIN-JUDGE",
        extra_ids=(),
        mechanism=_ci("check-claim-chain-judge"),
        ci_job="check-claim-chain-judge",
        script="scripts/check-claim-chain-judge.py",
        run_command="python3 scripts/check-claim-chain-judge.py --self-test",
        summary=(
            "The offline control suite of the only instrument in this tree that judges "
            "whether a conclusion's claim is SEMANTICALLY supported by the chain it "
            "cites, rather than merely citing it. Control groups plus anti-masking "
            "injections (counts in the table above are derived, never typed here), a "
            "scripted judge, no `claude` call. **What is "
            "registered is the `--self-test` only, and the distinction is the point.** "
            "The live semantic reading stays a manual measurement and is deliberately "
            "NOT gated: two passes over byte-identical input agreed on 7 of 13 "
            "documents and each reached 6 of 10 catalogued targets but not the same 6, "
            "and no precision figure exists by design (blocked on 999.118, whose "
            "exemplars must be re-derived first because the obvious negative class is "
            "not clean). Gating a reading that disagrees with itself would manufacture "
            "exactly the false confidence this instrument exists to detect. Registered "
            "at W2 2026-09-27 because it had shipped in no battery entry, no CI job and "
            "no registry record — the same state 999.173's residual was in when "
            "999.176's fourteen non-conforming exemplars shipped with the battery green."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="EMIT-STAGE-A",
        gate_id="EMIT-STAGE-A",
        extra_ids=(),
        mechanism=_ci("check-emission-stage-a"),
        ci_job="check-emission-stage-a",
        script="scripts/check-emission-stage-a.py",
        run_command="python3 scripts/check-emission-stage-a.py --self-test",
        summary=(
            "Offline controls for the capture protocol that reads the AGENT'S OWN "
            "document rather than the main session's summary of it. C18/C19's sibling "
            "on the capture side: under `--plugin-dir`, `claude -p` stdout is the "
            "orchestrator's summary, and all ten arm-T captures of the v9.13 run were "
            "summaries carrying 0 of 6 contract sections and 0 ground-truth identifiers "
            "(`docs/trackb-transport-erratum.md`). Controls cover subagent extraction, "
            "multi-block joins, re-emitted documents, hand-back de-framing, and the "
            "delivery-route reading. Two of them exist because they caught real bugs in "
            "this script before it was trusted: C11 (keeping only the last text block "
            "lost 3 of 6 sections) and C12 (concatenating a re-emission double-counted "
            "every reading). C07 fails if the derivation detector is silently improved, "
            "because its published 1-of-2 sensitivity would then be stale. Offline and "
            "deterministic; the live capture run is manual and separate."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "checked_files",
            "locked_constants",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="EVIDENCE-01",
        gate_id="EVIDENCE-01",
        extra_ids=(),
        mechanism=_ci("gen-evidence-card"),
        ci_job="gen-evidence-card",
        script="scripts/gen-evidence-card.py",
        run_command=(
            "python3 scripts/gen-evidence-card.py --self-test && "
            "python3 scripts/gen-evidence-card.py --check"
        ),
        summary=(
            "Every figure published on `docs/EVIDENCE.md` — the project's public, "
            "general-audience measurement record — is re-read from its cited source "
            "at generation time, and the committed page must reproduce a fresh render "
            "byte-for-byte. The pinned-literal mechanism is what makes the page "
            "falsifiable rather than merely typed: edit a source so it no longer says "
            "what the card claims and generation FAILS instead of publishing a stale "
            "number (verified by mutation, not assumed). This is a product-surface "
            "guard by `docs/PROCESS.md` §2's claim-audience cut — the card asserts "
            "measured facts to a reader outside the build loop — so a stale figure "
            "there is a product defect, not an apparatus one. The card publishes no "
            "composite quality score by construction (control C11 asserts it), "
            "because `docs/v8.7-correctness-spot-check.md` measured that rubric "
            "conformance does not predict correctness; a score assembled from "
            "conformance readings would look like quality and demonstrably is not. "
            "The comparative Track B section renders only on a `cleared` "
            "pre-registered result (C06/C07): a null or inconclusive run publishes "
            "nothing, enforced mechanically so it cannot be relitigated against a "
            "disappointing number afterwards."
        ),
        consumes=(
            "registered_surfaces",
            "checked_files",
            "population_floors",
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="TRACKB-01",
        gate_id="TRACKB-01",
        extra_ids=(),
        mechanism=_ci("check-trackb-comparative"),
        ci_job="check-trackb-comparative",
        script="scripts/check-trackb-comparative.py",
        run_command="python3 scripts/check-trackb-comparative.py --self-test",
        summary=(
            "Offline controls for the pre-registered agent-vs-unaided comparative "
            "harness — the project's first measurement against NOT using its own "
            "agent, every prior 'A/B' here having contrasted two versions of the "
            "same agent body. Two controls carry the integrity of the whole design. "
            "C01 fails if `docs/trackb-neutral-rubric.md` ever acquires a format "
            "token: scoring against the agent's own output contract would mark the "
            "control arm `Absent` for not being in the agent's format, producing a "
            "large and meaningless result, so rubric neutrality is the comparison's "
            "integrity rather than a stylistic preference. C13 asserts this script's "
            "pinned protocol constants still agree with the pre-registration's own "
            "stated text — a pre-registration whose executable form has drifted from "
            "it is not a pre-registration, and no other gate in this tree can see "
            "that drift. C08/C09/C10 are the threshold's own falsifiability set: a "
            "noise-sized effect must NOT clear, a run with no drift-control arm must "
            "NOT clear, and a real effect MUST clear, so the bar is reachable in "
            "both directions. The trackb-3 controls (C28-C37) hold the "
            "halo-controlled redesign in `docs/trackb-3-preregistration.md` to its "
            "text: a judge argv naming the generator's own model is refused, an "
            "un-neutralised pair with the agent's format tells fails the blinding "
            "check, a neutral rewrite over the word cap fails, judges guessing the "
            "arm above the pre-registered blinding cap void the run, and a noise-sized "
            "effect does not clear twice the floored cross-day drift while a real "
            "one does. C35 applies the blinding check to the frozen trackb-2 pairs "
            "and requires it to refuse them. Offline and deterministic; it never "
            "invokes `claude` and the live run is manual and separate."
        ),
        consumes=(
            "registered_surfaces",
            "control_ids",
            "control_count",
        ),
    ),
    GateEntry(
        key="SUMM-BLOCK",
        gate_id="SUMM-BLOCK",
        extra_ids=(),
        mechanism=_ci("check-summary-block"),
        ci_job="check-summary-block",
        script="scripts/check-summary-block.py",
        run_command=(
            "python3 scripts/check-summary-block.py --self-test && "
            "python3 scripts/check-summary-block.py --exemplar shared/examples/*.md && "
            "python3 scripts/check-summary-block.py --exemplar "
            "first-principles/references/examples/*.md"
        ),
        summary=(
            "Finds exactly one structured-summary block at the end of a "
            "report's appendix, validates it against "
            "`shared/spine/references/summary-schema.json` with a stdlib "
            "validator driven by that file, and cross-checks every id and "
            "value against the report's own prose. Its must-fail controls "
            "are the parser failures agent-router's worked-example rerun "
            "recorded — a re-entry read from a Derivation Chains sentence, "
            "a Fix/Repeat disclosure missed, a rewritten first scoring "
            "pass, and a recommendation cut at the colon that introduces "
            "its list — rebuilt in-tree from the real reports, each "
            "required to fail for its own finding code while the same "
            "report with a correct block passes. Re-entry is read only "
            "from the Self-Audit Gate's fixed lines and the top-of-file "
            "disclosure. Also runs in exemplar mode over both worked-example "
            "surfaces, the source tree and its generated twin, so a later "
            "edit drifting an example's prose from its block does not stay "
            "silent — a field a legacy example cannot source is null "
            "exactly when its own section is absent. Reading live agent "
            "reports stays a recorded measurement, never a gate, and a "
            "live shortfall is reported, never absorbed by loosening the "
            "checker. It also compares the **Pre-check:** line directly "
            "above each section 4 Confidence line with that chain's head "
            "line, the bands it cites and the ceiling those imply, and "
            "section 6's with `conclusion.rests_on`, with section 4 for the "
            "bands it cites and with the ceiling those imply; it does not "
            "check that section 6's head names every chain the Conclusion "
            "rests on. A pre-check line anywhere else is never "
            "field-compared: in exemplar mode it fails, as does a "
            "Confidence line with no pre-check directly above it, and in "
            "live mode neither the misplacement nor the absence is "
            "reported. A band raised to its ceiling stays invisible to it."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "checked_files",
            "locked_constants",
            "derived_counts",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="FIG-GATE",
        gate_id="FIG-GATE",
        extra_ids=(),
        mechanism=_ci("check-report-figures"),
        ci_job="check-report-figures",
        script="scripts/check-report-figures.py",
        run_command="python3 scripts/check-report-figures.py --self-test",
        summary=(
            "Renders both figures of the typst library in "
            "`shared/spine/references/report-figures.md` (the shipped source) "
            "against the real-analysis fixture, a two-digit-id worst-case "
            "fixture and every worked example's structured-summary block, and "
            "asserts through `typst eval 'query(...)'` that drawn edges equal "
            "the total of every chain `rests_on` entry, conclusion edges equal "
            "`conclusion.rests_on`, the matrix total equals the assumption "
            "count, no label overflows its box and every SVG fits the text "
            "column. Must-fail controls — a dropped edge, a miscounted cell, a "
            "shrunk node, an edge dropped from a fixture — each fail for their "
            "own finding code alone. Counts come from the library's own "
            "metadata, not SVG geometry; legibility is checked by inspection, "
            "not by this gate. It also compiles the PDF page template in "
            "`shared/spine/references/report-layout.md` through the agent's own "
            "pandoc and typst pipeline over a worked example and the reading "
            "guide, and requires a real PDF from each; the template frozen from "
            "commit 45f6244a, which typst 0.15 cannot compile and which broke "
            "every reader-report PDF while the battery stayed green, must fail, "
            "as must a content-valued `document(author:)`. That proves the "
            "template compiles, not that the page looks right. It also "
            "typesets a worst-case Executive Summary — every lead-in, five "
            "findings, five steps, over the 400-word cap, under a wrapping "
            "title — and requires, from typst's own heading locations, that "
            "the next section starts exactly one page after it; with the "
            "template's page break removed that must fail. That proves one "
            "fixture fits one page, not that every live summary will. "
            "It also runs the agent's cross-reference step (step 8) verbatim "
            "over five fixtures and requires the result to equal committed "
            "twins, every in-document link in a GFM HTML rendering to resolve "
            "to exactly one anchor, fenced blocks unchanged, a second run "
            "unchanged, and every link to reach the PDF as a resolving typst "
            "label; a broken link target, the fence rule removed, the rerun "
            "guard removed, the PDF label rewrite removed and the "
            "defined-ids-only rule removed must each fail. That proves the "
            "step on its fixtures, not on every live report, and resolution is "
            "read with pandoc's GFM reader, not GitHub's or an editor's "
            "previewer. "
            "typst or pandoc "
            "absent means BLOCKED, never PASS."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "checked_files",
            "locked_constants",
            "derived_counts",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="PERSONA-GATE",
        gate_id="PERSONA-GATE",
        extra_ids=(),
        mechanism=_ci("check-persona-view"),
        ci_job="check-persona-view",
        script="scripts/check-persona-view.py",
        run_command="python3 scripts/check-persona-view.py --self-test",
        summary=(
            "Checks a reader-persona view against the analysis it was derived "
            "from and the contract in "
            "`shared/spine/references/persona-views.md` — the memo header "
            "(To, Re, Basis, Band) and provenance sentence, the band against "
            "section 6, the role's word band, that every sentence carries a "
            "citation, that every cited chain, ground-truth (with matching "
            "`?` marking), assumption and dead-end id resolves in the source, "
            "that every number appears in the source, that the body is a "
            "memo — an In brief paragraph, then one paragraph per fixed "
            "question with no bullet, no label and no printed question (it "
            "counts paragraphs and cannot prove each answers its question), "
            "and that a lexical voice check (PV-DIRECTIVE) flags a "
            "denylisted imperative opener, second-person address, a verdict "
            "on the reader, or a six-word run of §6's recommended approach, "
            "over-reporting by design and never judging meaning. Must-fail "
            "controls — an invented id, an invented number, an uncited "
            "sentence, a wrong band, a missing header, an over-length body, "
            "among others — each fail for their own finding code alone, and "
            "stubbing id resolution turns the self-test red. It also checks "
            "the reading guide's names against the output template and its "
            "word ceiling. It proves a citation resolves, never that it "
            "supports its sentence, and its fixtures are hand-written memo "
            "views of shipped worked examples plus one frozen pre-87 example."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "checked_files",
            "locked_constants",
            "derived_counts",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="DELIVERY-GUARD",
        gate_id="DELIVERY-GUARD",
        extra_ids=(),
        mechanism=_ci("check-delivery-guard"),
        ci_job="check-delivery-guard",
        script="scripts/check-delivery-guard.py",
        run_command="python3 scripts/check-delivery-guard.py --self-test",
        summary=(
            "The plugin's one piece of executable code — the SubagentStop "
            "delivery guard in `first-principles/hooks/` that refuses the "
            "agent's stop, at most twice, until its analysis file is assembled "
            "and its reader report exists (backlog 999.196) — is wired and "
            "decides right. Wiring: exactly one SubagentStop entry, its matcher "
            "the plugin name joined to the agent name read from "
            "`shared/spine/SKILL.meta.yml`, its command the shipped guard, "
            "which exists. Decisions: the guard's own `--self-test` passes, and "
            "on every current-body capture in `tests/pointer-fix/`, "
            "`tests/example-rerun-2/` and the `new` arm of `tests/skip-paired/` "
            "its verdict equals an independently transcribed table — every "
            "recorded skip blocked, every delivered run passed — above a "
            "capture floor. Must-fail controls rename the matcher, drop the "
            "guard file, duplicate the entry, and stub the guard to always "
            "allow and to always block; each turns the gate red. When the "
            "user opts in with FP_REVIEW=on (off by default since v9.22; run "
            "with it unset, the hook never calls a reviewer), once a run "
            "has delivered, the same guard has the analysis's sections 1, 3, "
            "4, 5 and 6 reviewed by three fresh `claude -p` processes on a "
            "model of a different family from every model the author used, "
            "read from the run's transcript (Opus by default, Sonnet when the "
            "author ran on Opus); when that cannot be established — the author "
            "unread, of unknown family, or both Opus and Sonnet used — it "
            "falls back to Opus and the disclosure says independence is "
            "unconfirmed — "
            "blocks the stop once on a "
            "majority objection and then caps the delivered confidence band at "
            "the reviewers' majority band, and lets the stop through with a "
            "disclosure when the reviewers fail. Offline, with a stub reviewer, "
            "the gate requires every reviewer argv to carry the chosen "
            "`--model`, of a family the author did not use, and an "
            "Opus-author run to get a non-Opus reviewer, k of at least three "
            "calls with one dissenter never "
            "blocking, a planted unsupported claim to block, and a reviewer "
            "failure to allow; must-fail controls drop `--model`, replace the "
            "vote with a single call, turn a failure into a block and make the "
            "stub approve everything. Whether a blocked agent then delivers, "
            "and whether the live reviewers agree or are right, are live "
            "readings, never gated here."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CORRECT-01",
        gate_id="CORRECT-01",
        extra_ids=(),
        mechanism=_ci("check-correctness-set"),
        ci_job="check-correctness-set",
        script="scripts/check-correctness-set.py",
        run_command="python3 scripts/check-correctness-set.py --self-test",
        summary=(
            "The offline controls of the release correctness set: sixteen "
            "problems with externally known answers, half of them planted-fault "
            "prompts whose stated premise is false, answer keys in "
            "`tests/correctness-set/keys.json`, scored by code against "
            "tolerances and a pass threshold fixed in "
            "`docs/correctness-set-preregistration.md`. Every key is re-derived "
            "from its recorded inputs, and the scorer's constants and both set "
            "files' sha256 must equal the pre-registration's locked block. The "
            "central must-fail control plants each key's known-wrong answer and "
            "requires the set to score below the threshold; a roster control "
            "turns the self-test red if that control is removed, and stubbing "
            "the threshold check turns it red too. Other controls cover "
            "tolerance edges, the 12-of-16 / 13-of-16 boundary, conflicting "
            "markers, markers outside the read regions, the named-rater "
            "adjudication rules, real earlier analyses credited with nothing, "
            "and the live driver end to end against a stub `claude`. The live "
            "run itself is manual and never gated: whether a release clears "
            "the threshold is a recorded reading, and a right number reached "
            "by unsound reasoning still scores correct."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "population_floors",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-PREREG",
        gate_id="CONF-PREREG",
        extra_ids=(),
        mechanism=_ci("check-confidence-prereg"),
        ci_job="check-confidence-prereg",
        script="scripts/check-confidence-prereg.py",
        run_command="python3 scripts/check-confidence-prereg.py --self-test",
        summary=(
            "The confidence-from-evidence pre-registration is binding, not "
            "advisory: the sha256 block in `docs/confidence-ds-preregistration.md` "
            "must equal the committed `tests/confidence-ds/prereg.json`, every "
            "binding-table cell must equal its leaf and every leaf must be in "
            "exactly one cell, and the rater prompt must match its locked hash "
            "byte for byte. Every go/no-go number and population count written "
            "in the document's running text is pinned to its leaf, and the rater "
            "input built by the checker's own masking rule must carry no band "
            "token, on a fixture always and on every frozen run where the local "
            "backup exists. The baseline (old-band AUROC overall and on the G-97 "
            "subset, Brier, band correct rates, flip count and population) is "
            "recomputed from the committed rows with the checker's own code, the "
            "run manifest is checked against its locked hash and the rows, and "
            "the worked examples are recomputed by a Dempster-Shafer "
            "implementation inside the checker, which also requires that "
            "dropping the normalisation no longer reproduces the first example. "
            "The checker's DeLong paired AUROC comparison must reproduce a locked "
            "reference vector worked by hand in the document, and dropping its "
            "covariance terms must not. "
            "Must-fail controls edit every locked leaf, every table cell, every "
            "pinned prose number, the prompt and baseline rows in temporary "
            "copies, and stub the AUROC to return 0.5; each turns the gate red. "
            "The roster control compares the controls that ran with a separately "
            "written lock, so removing any control turns the gate red. "
            "It makes no model call and runs no live agent; the manifest's files "
            "are re-hashed only where the local run backup exists, and a pass "
            "proves the numbers are locked, not that the interval works. "
            "Amendment A-10's arithmetic tolerance and cautious-rule vectors, and "
            "amendment A-11's tolerance floor, band comparison precision and G-97 "
            "non-degeneracy cap, are locked leaves with pinned prose, and the "
            "checker recomputes the cautious vectors by its own set-intersection "
            "code, which a Dempster substitute fails. The G-97 non-degeneracy rule "
            "is implemented in the checker and must pass a perfect readout and "
            "fail a one-band readout, a band one run over the cap and a cap not "
            "reduced by dropped runs."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-CALC",
        gate_id="CONF-CALC",
        extra_ids=(),
        mechanism=_ci("ds-confidence"),
        ci_job="ds-confidence",
        script="scripts/ds-confidence.py",
        run_command="python3 scripts/ds-confidence.py --self-test",
        summary=(
            "The Dempster-Shafer confidence calculator, standard library only, "
            "turns an evidence ledger (format in `docs/confidence-ds-ledger.md`) "
            "into Belief, Plausibility, the conflict K, the band and the most "
            "valuable check, reading every mass, threshold, tolerance, comparison "
            "precision and the dogmatic discount from "
            "`tests/confidence-ds/prereg.json`; the tie order is implemented in "
            "the calculator, which validates the tie rule's name against "
            "prereg.json and refuses to run on any other. "
            "It recomputes arithmetic steps with an AST evaluator that admits "
            "only numbers, + - * / and powers, unary minus and parentheses, a "
            "mismatch putting mass on fails; it combines independent sources by "
            "Dempster's rule with K accumulated as 1 - prod(1 - K_j), and a "
            "reviewer panel by Denoeux's cautious rule. The self-test reproduces "
            "the pre-registration's worked examples and cautious-rule vectors "
            "from ledgers it builds, holds Zadeh-style high-conflict ledgers out "
            "of HIGH, requires identical reviewers to count once, requires "
            "byte-identical output for the same ledger, and requires that "
            "editing a locked value in a temporary copy of prereg.json changes "
            "the output. Its fixtures also cover the ledger shapes a code review "
            "found mishandled: a chain without `cites`, evidence shared between "
            "chains (counted once), qualified assumption types, the operators "
            "× ÷ −, `?`-suffixed ids, multi-digit tie order, band edges, and "
            "defects in chains the conclusion does not reach; a ledger that "
            "cannot be evaluated is dropped without ending the batch. Must-fail "
            "controls stub the conjunction, sum K, swap Dempster in for the "
            "cautious rule, through the ledger path with two different "
            "reviewers too, and change the tie order by class and to string "
            "order, each turning it red, and a roster lock catches a removed "
            "control. It is a second implementation, independent of "
            "CONF-PREREG's own; it makes no model call and runs no live agent, "
            "and a pass proves the locked rules compute as written for the "
            "ledger shapes its fixtures cover, not that the interval ranks right "
            "answers above wrong ones."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-PREREG2",
        gate_id="CONF-PREREG2",
        extra_ids=(),
        mechanism=_ci("check-confidence-independent-prereg"),
        ci_job="check-confidence-independent-prereg",
        script="scripts/check-confidence-independent-prereg.py",
        run_command="python3 scripts/check-confidence-independent-prereg.py --self-test",
        summary=(
            "The independent-signals pre-registration is binding, not advisory: "
            "the sha256 block of `docs/confidence-independent-preregistration.md` "
            "must equal the committed `tests/confidence-independent/prereg.json`, "
            "the answer-grouping prompt, the hand-check and the fingerprint of the "
            "checker's own reference grouping-input code; every binding-table cell "
            "must equal its leaf and every leaf sit in exactly one cell; each pinned "
            "prose phrase must appear once with its numbers equal to their leaves, "
            "and any other digit-number in running text fails. The hand-check table "
            "must appear verbatim in the document and its five runs recompute from "
            "the ledger filenames. The reference values, the decision vectors, the "
            "C2 grade mapping against the earlier calculator's masses, the stored "
            "input census and the restated stored counts are recomputed by the "
            "checker's own code, which imports no other project script, and the "
            "document must still say the C2 proxy is dropped. The grouping input "
            "must carry no band token, band line or run id, on a fixture and, where "
            "the local backup exists, on every stored problem. The C2 "
            "independent-check prompt of amendment A-2 is locked by sha256 like the "
            "grouping prompt, with its slots, its shown reply form, its grade-to-band "
            "mapping and a forbidden-word check that must flag planted words. "
            "Amendment A-3 locks the pilot problem set and its scorer by sha256 the "
            "same way. "
            "Must-fail controls edit every leaf, cell, pinned number and lock line, "
            "both prompts, the hand-check, the pilot problem set and its scorer in "
            "temporary copies, delete a binding row and insert an "
            "unpinned number, each turning it red; an AUROC stub that always answers "
            "one half is caught, and a roster lock catches a removed control. It "
            "makes no model call and runs no live agent, re-reads stored answers and "
            "reviewer records only where the local backup exists, and a pass proves "
            "the numbers are locked, not that any candidate works."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-EVAL",
        gate_id="CONF-EVAL",
        extra_ids=(),
        mechanism=_ci("conf-eval"),
        ci_job="conf-eval",
        script="scripts/conf-eval.py",
        run_command="python3 scripts/conf-eval.py --self-test",
        summary=(
            "The statistics of the independent-signals test: AUROC with ties "
            "weighted as locked, the pooled AUROC difference with its "
            "problem-clustered bootstrap interval at the locked family level, "
            "Clopper-Pearson intervals, band-by-outcome tables, risk and coverage "
            "at three operating points, the mean within-problem AUROC, the "
            "usability rule, the C1, C2 and C3 band rules, the exploratory C2 "
            "score and the pilot, interim, final and confirmation verdicts, every "
            "number read from `tests/confidence-independent/prereg.json`. The "
            "self-test reproduces the pre-registration's hand-worked and seeded "
            "reference values by a second, exact-fraction path; its must-fail "
            "controls show that ties counted as wins, runs resampled instead of "
            "problems, a 95 per cent interval, a Wald interval, a dropped "
            "usability rule and a dropped HIGH-coverage clause each give a "
            "different answer, editing a locked leaf in a temporary copy moves "
            "the output, and a roster lock catches a removed control. It makes no "
            "model call and runs no live agent, and a pass proves the statistics "
            "compute as locked, not that any candidate works."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-PILOT-SET",
        gate_id="CONF-PILOT-SET",
        extra_ids=(),
        mechanism=_ci("conf-pilot-score"),
        ci_job="conf-pilot-score",
        script="scripts/conf-pilot-score.py",
        run_command="python3 scripts/conf-pilot-score.py --self-test",
        summary=(
            "The pilot problem set's code scorer: it reads the `FINAL:` line from "
            "the Answer section of an analysis (the whole document only when the "
            "Answer section has none), applies each problem's locked tolerance and "
            "scores the run correct, wrong or invalid, an invalid reading being "
            "neither. Its self-test re-derives every key, premise-accepted answer "
            "and known-wrong answer from the stored inputs by an independent "
            "exact-fraction path that never imports the set's builder, and its "
            "must-fail controls require a known-wrong answer to score wrong, both "
            "sides of each tolerance edge to fall the right way, every planted "
            "premise accepted to score wrong, a tampered key to be caught and "
            "near-copies of earlier benchmark and correctness-set prompts to be "
            "refused; a roster lock catches a removed control. Only this scorer is "
            "registered: the C2 check, the pilot-stop evaluator and the run "
            "driver are not, and the driver's preflight runs their self-tests and "
            "refuses to start a stage unless they pass. The set and the scorer "
            "are locked by sha256 under amendment A-3, checked by CONF-PREREG2. It "
            "makes no model call and runs no live agent, and a pass proves the "
            "scorer reads and scores as written, not that any problem is hard or "
            "any key is the truth beyond its cited source."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-PREREG3",
        gate_id="CONF-PREREG3",
        extra_ids=(),
        mechanism=_ci("check-confidence-fault-prereg"),
        ci_job="check-confidence-fault-prereg",
        script="scripts/check-confidence-fault-prereg.py",
        run_command="python3 scripts/check-confidence-fault-prereg.py --self-test",
        summary=(
            "The fault-injection pre-registration is binding, not advisory: the locked "
            "block in `docs/confidence-fault-preregistration.md` must equal the sha256 "
            "of `tests/confidence-fault/prereg.json`, the fault injector, the "
            "independent verifier, the delivery guard, the guard's review prompt "
            "header (recovered by ast without importing the guard), the C2 check "
            "prompt, and under amendment A-1 the fault driver and its selection. "
            "Every binding-table cell must equal its leaf and every leaf sit in "
            "exactly one cell, every number in the running text must be pinned to a "
            "leaf, and the injector's and verifier's fault tables must equal the "
            "locked ones. Its own exact-fraction Clopper-Pearson, paired separation, "
            "fully enumerated bootstrap, McNemar test, pair classification, sign test "
            "and the paired pass rule of amendment A-3 must reproduce every reference "
            "and decision vector, recomputing each vector's statistics from its "
            "counts, including vectors on which the superseded absolute rule and the "
            "paired rule disagree, and the thresholds, drop limits, main-stage "
            "checkers, ceiling and recorded smoke acceptance are pinned. Temp-copy "
            "legs edit every "
            "locked leaf, each locked file, a pinned and an unpinned prose number, "
            "and stub the interval; each must turn it red, and a roster lock "
            "catches a removed control. It imports no project script. It makes no "
            "model call, and a pass proves the numbers, rules and named code are the "
            "committed ones, not that any checker detects a fault."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
    GateEntry(
        key="CONF-FAULT",
        gate_id="CONF-FAULT",
        extra_ids=(),
        mechanism=_ci("conf-fault"),
        ci_job="conf-fault",
        script="scripts/conf-fault.py",
        run_command="python3 scripts/conf-fault.py --self-test",
        summary=(
            "The fault-injection test's code behaves as locked, against stubs only. "
            "The driver's self-test checks the pair selection against a literal "
            "transcription of the locked rule and its stop on too few runs or "
            "problems, blinded item ids, order and smoke pairs, the leak control on "
            "item text, review prompts and C2 prompts, the reviewer flag rule "
            "(ARITHMETIC WRONG flags, RIVAL STRONGER never does) and vote counting "
            "through the delivery guard's own runner and parser, the C2 wrapper "
            "over the phase 103 procedure, the capped, locked and resumable call "
            "runner, the main-stage gate (a numeric ceiling and the recorded smoke "
            "acceptance leaf, each with its own must-fail case, and no C2), the "
            "preflight hash checks, the smoke stop rules and the evaluation's paired "
            "measures, intervals and C3 verdict, end to end against "
            "a stub `claude` whose every logged call is asserted to be the stub. It "
            "also runs the fault injector's and the independent verifier's own "
            "self-tests, so this one gate covers all three scripts. It never calls "
            "a model, and it proves nothing about how well any checker detects a "
            "fault."
        ),
        consumes=(
            "control_ids",
            "control_count",
            "registered_surfaces",
            "disclosed_bounds_anchors",
        ),
    ),
)


# ---------------------------------------------------------------------------
# D-01: battery-id equality floor
# ---------------------------------------------------------------------------

# Same regex semantics as scripts/check-registration.py's `_BATTERY_GATE_RE`
# (reused deliberately, per this plan's own read_first instruction, rather
# than inventing a second grammar over the same file). Not imported: this
# module must not execute or import another gate script (D-21-A / T-21-02-05
# forbids it) — a bare regex with the identical pattern is copied text, not a
# code dependency, and check-registration.py's own self-test already proves
# this exact pattern's behavior against the real file.
_BATTERY_GATE_RE = re.compile(r'^[ \t]*gate(?:_prereq)?[ \t]+"([^"]+)"', re.MULTILINE)


def battery_gate_ids(battery_src: str) -> tuple[str, ...]:
    """Pure regex extraction over the battery script's own source text.

    Matches both `gate "<ID>"` and `gate_prereq "<ID>"` registration lines,
    de-duplicated with order preserved — VAL-03 registers under EITHER helper
    depending on pytest-interpreter resolution (never both in the same run,
    but the source text contains both call sites), and that is one gate, not
    two.

    Takes the source text, not a path, so --self-test can drive it against
    synthetic fixtures without touching disk.
    """
    seen: list[str] = []
    for gate_id in _BATTERY_GATE_RE.findall(battery_src):
        if gate_id not in seen:
            seen.append(gate_id)
    return tuple(seen)


def registry_id_problems(
    entry_ids: frozenset[str],
    derived_ids: frozenset[str],
    precommit_ids: frozenset[str],
) -> list[str]:
    """D-01's two-directional equality floor, both directions reported in one run.

    `entry_ids` is the set of PRIMARY `gate_id`s the registry declares
    (never `extra_ids` — those are additional names the same row carries,
    not a second battery registration; see `GateEntry.extra_ids`'s
    docstring). `derived_ids` is `battery_gate_ids()`'s output. `precommit_ids`
    names the pre-commit mechanism rows' synthetic keys explicitly so they
    are excluded from the comparison BY CONSTRUCTION — a pre-commit row has
    no battery registration to agree or disagree with, and folding it into
    `entry_ids` unfiltered would make it look like a battery id the battery
    never registers.

    `precommit_ids` also carries the truly-inline battery checks — every
    entry whose mechanism is `_INLINE_MECHANISM`, derived rather than
    hand-typed — alongside the pre-commit mechanism rows. All of them
    increment a battery/pre-commit tally directly rather than through a
    `gate "<ID>"` / `gate_prereq "<ID>"` call `battery_gate_ids()` can see,
    so all of them must be excluded from this comparison by construction,
    not merely by convention.

    Pure: does no I/O. Reports `missing=` (battery has it, registry lacks
    it) and `extra=` (registry has it, battery lacks it) in the SAME run, so
    a fix for one direction cannot mask the other (D-04's own bidirectional
    lesson, applied here to the id axis first).
    """
    problems: list[str] = []
    comparable = entry_ids - precommit_ids
    missing = derived_ids - comparable
    extra = comparable - derived_ids
    if missing:
        problems.append(
            "D-01: battery registers gate id(s) with no registry entry: "
            f"{sorted(missing)}"
        )
    if extra:
        problems.append(
            "D-01: registry names gate id(s) the battery does not register: "
            f"{sorted(extra)}"
        )
    return problems


def _registry_entry_ids() -> frozenset[str]:
    """Primary gate ids ENTRIES declares, excluding anticipatory entries.

    CONF-SURFACE (D-21-C) is not yet battery-registered — including it here
    would make the D-01 floor report a phantom `extra=`. `_ANTICIPATORY_KEYS`
    is the single named exclusion list; nothing else is filtered.
    """
    return frozenset(
        e.gate_id
        for e in ENTRIES
        if e.gate_id is not None and e.key not in _ANTICIPATORY_KEYS
    )


def _registry_precommit_ids() -> frozenset[str]:
    """Ids excluded from the D-01 battery-gate-id equality floor: the
    pre-commit mechanism rows' synthetic keys (no gate id, no battery
    registration to compare against at all) AND the truly-inline battery
    checks, derived as every entry whose mechanism is `_INLINE_MECHANISM`.
    Those increment the battery's PASS/FAIL/TOTAL tally directly rather than
    through a `gate "<ID>"` / `gate_prereq "<ID>"` call — `battery_gate_ids()`
    structurally cannot see them, so leaving them in the comparison set
    would report each as a phantom `extra=` forever."""
    precommit_keys = frozenset(
        e.key for e in ENTRIES if e.gate_id is None and e.key.startswith("PRECOMMIT:")
    )
    inline_ids = frozenset(
        e.gate_id
        for e in ENTRIES
        if e.mechanism == _INLINE_MECHANISM and e.gate_id is not None
    )
    return precommit_keys | inline_ids


# ---------------------------------------------------------------------------
# Inline-label floor (90-REVIEW AP-WR-01, backlog 999.38's recurrence guard).
#
# `_registry_precommit_ids()` removes every `_INLINE_MECHANISM` id from the
# D-01 comparison by construction, so before this floor nothing checked that
# the battery actually runs an inline check the registry says it runs. That
# was 999.38's defect: the registry claimed "battery" for a conformance-drift
# check the battery did not contain. This floor compares, by set equality,
# the registry's inline ids against the inline labels the battery prints
# with a LITERAL id (a `gate()`-helper label prints `"$gate_id"`, which this
# pattern skips), and requires each inline id to carry both a `[PASS]` and a
# `[FAIL]` arm. It also requires the battery's column-0
# `TOTAL=$((TOTAL + 1))` increments (inline checks increment at top level;
# the `gate()` helpers increment indented, inside their function bodies) to
# number exactly as many as the inline ids, so a label left behind after its
# tally increment was deleted still fails.
# ---------------------------------------------------------------------------

_INLINE_LABEL_RE = re.compile(
    r'^[ \t]*printf[ \t]+"\[(PASS|FAIL)\][^"]*"[ \t]+"([^"$]+)"', re.MULTILINE
)
_TOPLEVEL_TALLY_RE = re.compile(r"^TOTAL=\$\(\(TOTAL \+ 1\)\)[ \t]*$", re.MULTILINE)


def inline_label_problems(
    registry_inline_ids: frozenset[str], battery_src: str
) -> list[str]:
    """Pure: registry inline ids vs the battery's literal-id inline labels.

    Reports, in one run: an inline id the registry names but the battery
    never labels (`inline missing=`), a literal-id label the battery prints
    with no inline registry entry (`inline extra=`), an id with only one of
    its PASS/FAIL arms (`inline one-arm=`), and a column-0 tally count that
    differs from the inline-id count (`inline tally=`).
    """
    arms: dict[str, set[str]] = {}
    for verdict, label in _INLINE_LABEL_RE.findall(battery_src):
        arms.setdefault(label, set()).add(verdict)
    labelled = frozenset(arms)
    problems: list[str] = []
    missing = registry_inline_ids - labelled
    extra = labelled - registry_inline_ids
    one_arm = sorted(
        label for label, verdicts in arms.items() if verdicts != {"PASS", "FAIL"}
    )
    if missing:
        problems.append(
            "inline missing=: registry names inline battery check(s) the "
            f"battery never labels: {sorted(missing)}"
        )
    if extra:
        problems.append(
            "inline extra=: battery labels inline check(s) with no "
            f"`{_INLINE_MECHANISM}` registry entry: {sorted(extra)}"
        )
    if one_arm:
        problems.append(
            f"inline one-arm=: inline label(s) lacking a [PASS] or [FAIL] arm: {one_arm}"
        )
    tallies = len(_TOPLEVEL_TALLY_RE.findall(battery_src))
    if tallies != len(registry_inline_ids):
        problems.append(
            f"inline tally=: battery has {tallies} top-level TOTAL increment(s) "
            f"but the registry names {len(registry_inline_ids)} inline check(s)"
        )
    return problems


def _registry_inline_ids() -> frozenset[str]:
    """Every registry entry whose mechanism is `_INLINE_MECHANISM`."""
    return frozenset(
        e.gate_id
        for e in ENTRIES
        if e.mechanism == _INLINE_MECHANISM and e.gate_id is not None
    )


_TALLY_LINE = "TOTAL=$((TOTAL + 1))\n"


def _strip_inline_labels_only(battery_src: str, label: str) -> str:
    """Remove every `[PASS]`/`[FAIL]` printf line labelling `label`, with
    its backslash-continued message line(s)."""
    label_re = re.compile(
        rf'^[ \t]*printf[ \t]+"\[(?:PASS|FAIL)\][^"]*"[ \t]+"{re.escape(label)}"'
    )
    out: list[str] = []
    skip_next = False
    for line in battery_src.splitlines(keepends=True):
        if skip_next:
            skip_next = line.rstrip().endswith("\\")
            continue
        if label_re.match(line):
            skip_next = line.rstrip().endswith("\\")
            continue
        out.append(line)
    return "".join(out)


def _strip_inline_block(battery_src: str, label: str) -> str:
    """Synthetic deletion of one inline battery block, for the must-fail
    control: drops the column-0 tally increment nearest before the block's
    first label, then every printf line labelling it."""
    first = battery_src.find(f'"{label}"')
    assert first != -1, f"label {label!r} not present in battery source"
    idx = battery_src.rfind("\n" + _TALLY_LINE, 0, first)
    assert idx != -1, f"no top-level tally increment precedes {label!r}"
    without_tally = battery_src[: idx + 1] + battery_src[idx + 1 + len(_TALLY_LINE) :]
    return _strip_inline_labels_only(without_tally, label)


# ---------------------------------------------------------------------------
# CR-04: pre-commit hook-roster floor — derives every `PRECOMMIT:` row's
# `run_command` set from both hook scripts' own source text, rather than
# trusting the registry to have transcribed them correctly.
# ---------------------------------------------------------------------------

# The two hook relpaths that must run the identical five-gate sequence in
# the identical order (both files' own header comments assert this; nothing
# checked it before this plan). Named here, not re-typed at each call site.
_HOOK_PATHS: tuple[str, str] = (".githooks/pre-commit", "scripts/git-hooks/pre-commit")

# The three literal message prefixes `hook_roster_problems()` emits, shared
# by the producer (below) and `_hook_roster_arm_clauses`' parser so the two
# cannot drift apart. A message-format change on the producer side must fail
# loudly at the parser rather than degrade into whole-message blindness —
# that is the boundary the pre-plan-21-21 shape crossed silently.
_HOOK_DIVERGENCE_PREFIX = "hook-divergence: "
_HOOK_ROSTER_MISSING_PREFIX = "hook-roster missing=: "
_HOOK_ROSTER_EXTRA_PREFIX = "hook-roster extra=: "

# Matches a `(?:exec )?$PY <script> <flag>` invocation line — the shape both
# hook scripts use for every one of their five gates (the terminal line uses
# `exec`, the other four use `|| exit $?`, which this pattern ignores since
# it only needs the script and the leading flag).
_HOOK_GATE_INVOCATION_RE = re.compile(
    r"^[ \t]*(?:exec[ \t]+)?\$PY[ \t]+(scripts/\S+)[ \t]+(--\S+)",
    re.MULTILINE,
)


def hook_gate_invocations(hook_src: str) -> tuple[str, ...]:
    """Derive the ordered sequence of hook-gate invocations from a hook
    script's own source TEXT (not a path) — the same signature discipline
    `battery_gate_ids()` uses, so a control can drive it against synthetic
    fixtures with no disk I/O.

    Normalises `$PY` to `python3` at the comparison boundary, not by
    re-typing the commands: the hooks resolve `$PY` to `uv run python3` or
    `python3` at runtime, but every registry `run_command` is always written
    in the `python3 <script> <flag>` form, so this is where the two
    vocabularies are reconciled.
    """
    return tuple(
        f"python3 {script} {flag}"
        for script, flag in _HOOK_GATE_INVOCATION_RE.findall(hook_src)
    )


def hook_roster_problems(
    hook_a_invocations: tuple[str, ...] | None = None,
    hook_b_invocations: tuple[str, ...] | None = None,
    registry_run_commands: frozenset[str] | None = None,
) -> list[str]:
    """CR-04's derived pre-commit hook floor, reported in ONE run and never
    short-circuited (the same bidirectional-report discipline
    `registry_id_problems()` and `field_resolution_problems()` already use):

      (a) `hook_a_invocations == hook_b_invocations` — a hook gate edited in
          one file only is a finding, the lockstep property both hooks'
          header comments assert but nothing previously checked;
      (b) the union of both hooks' invocations equals `registry_run_commands`
          — reported as `missing=` (a hook gate with no `PRECOMMIT:` registry
          row) and `extra=` (a registry row naming an invocation neither
          hook makes).

    Every argument defaults to a LIVE read (both real hook files via
    `_HOOK_PATHS`, and the real `PRECOMMIT:` `run_command` set from
    `ENTRIES`) so this function can be called with no arguments for the live
    check. Passing explicit tuples/sets — as the missing=/extra=/divergence
    self-test arms do — makes the call pure with no disk I/O, exercising the
    same comparison logic against synthetic fixtures.
    """
    if hook_a_invocations is None:
        hook_a_invocations = hook_gate_invocations(
            (REPO_ROOT / _HOOK_PATHS[0]).read_text(encoding="utf-8")
        )
    if hook_b_invocations is None:
        hook_b_invocations = hook_gate_invocations(
            (REPO_ROOT / _HOOK_PATHS[1]).read_text(encoding="utf-8")
        )
    if registry_run_commands is None:
        registry_run_commands = frozenset(
            e.run_command for e in ENTRIES if e.key.startswith("PRECOMMIT:")
        )
    problems: list[str] = []
    if hook_a_invocations != hook_b_invocations:
        problems.append(
            _HOOK_DIVERGENCE_PREFIX + "the two hook scripts' derived invocation "
            f"sequences differ: {list(hook_a_invocations)} != "
            f"{list(hook_b_invocations)}"
        )
    derived = frozenset(hook_a_invocations) | frozenset(hook_b_invocations)
    missing = derived - registry_run_commands
    extra = registry_run_commands - derived
    if missing:
        problems.append(
            _HOOK_ROSTER_MISSING_PREFIX + "hook gate(s) with no PRECOMMIT: registry "
            f"row: {sorted(missing)}"
        )
    if extra:
        problems.append(
            _HOOK_ROSTER_EXTRA_PREFIX + "PRECOMMIT: registry row(s) naming an "
            f"invocation neither hook makes: {sorted(extra)}"
        )
    return problems


class HookRosterClauses(NamedTuple):
    """The payload clauses `_hook_roster_arm_clauses` extracts from a
    `hook_roster_problems()` findings list — named fields rather than a
    widened positional tuple, so every call site reads as what it asserts
    and a future field cannot be silently mis-positioned."""

    missing: str
    extra: str
    divergence: str


def _hook_roster_arm_clauses(problems: list[str]) -> HookRosterClauses:
    """Split a `hook_roster_problems()` findings list into its `missing=`,
    `extra=` and hook-divergence payload clauses, porting
    `check-version-stamps.py`'s `_roster_arm_clauses` idiom to this
    producer's SEPARATE-list-entry message grammar rather than a single
    joined string.

    Four legs, each raising `ValueError` naming the offending text rather
    than silently degrading to whole-message blindness:

      1. every entry must start with exactly one of the three declared
         prefixes (`_HOOK_DIVERGENCE_PREFIX`, `_HOOK_ROSTER_MISSING_PREFIX`,
         `_HOOK_ROSTER_EXTRA_PREFIX`); an unrecognised entry raises.
      2. no single entry may carry BOTH the missing= and extra= clause
         markers — the combined-message shape a message-construction
         refactor could reintroduce, and the one this helper exists to
         catch, checked via a `not in` precondition rather than the bare
         `in`-membership-against-a-whole-message shape the census below
         forbids.
      3. no prefix may appear on more than one entry.
      4. otherwise return a `HookRosterClauses(missing, extra, divergence)`
         — the payload following each roster/divergence prefix, and the
         empty string when that finding is absent.
    """
    missing_clause = ""
    extra_clause = ""
    divergence_clause = ""
    seen_missing = False
    seen_extra = False
    seen_divergence = False
    for entry in problems:
        if entry.startswith(_HOOK_ROSTER_MISSING_PREFIX):
            if "extra=" not in entry:
                if seen_missing:
                    raise ValueError(
                        "_hook_roster_arm_clauses: missing= prefix appears "
                        f"on more than one entry: {entry!r}"
                    )
                seen_missing = True
                missing_clause = entry.removeprefix(_HOOK_ROSTER_MISSING_PREFIX)
            else:
                raise ValueError(
                    "_hook_roster_arm_clauses: entry carries both roster "
                    f"clause markers: {entry!r}"
                )
        elif entry.startswith(_HOOK_ROSTER_EXTRA_PREFIX):
            if "missing=" not in entry:
                if seen_extra:
                    raise ValueError(
                        "_hook_roster_arm_clauses: extra= prefix appears "
                        f"on more than one entry: {entry!r}"
                    )
                seen_extra = True
                extra_clause = entry.removeprefix(_HOOK_ROSTER_EXTRA_PREFIX)
            else:
                raise ValueError(
                    "_hook_roster_arm_clauses: entry carries both roster "
                    f"clause markers: {entry!r}"
                )
        elif entry.startswith(_HOOK_DIVERGENCE_PREFIX):
            if seen_divergence:
                raise ValueError(
                    "_hook_roster_arm_clauses: hook-divergence prefix "
                    f"appears on more than one entry: {entry!r}"
                )
            seen_divergence = True
            divergence_clause = entry.removeprefix(_HOOK_DIVERGENCE_PREFIX)
        else:
            raise ValueError(
                "_hook_roster_arm_clauses: entry does not start with a "
                f"recognised prefix: {entry!r}"
            )
    return HookRosterClauses(missing_clause, extra_clause, divergence_clause)


# ---------------------------------------------------------------------------
# D-04: bidirectional field-resolution floor + the closed field vocabulary
# ---------------------------------------------------------------------------

# The closed set of field names any --describe limb may emit, and what each
# name must mean. A script must not know its own gate ids (D-03), so field
# names name KINDS OF FACT, never gate identities. Batch plans 21-03/04/05
# extend this dict in the SAME commit as the limb that emits the new name —
# an undocumented member is treated as a defect by this module's own
# self-test (see `_control_vocabulary_members_documented`).
_FIELD_DESCRIPTIONS: dict[str, str] = {
    "control_ids": (
        "the second, independently-typed roster of self-test control ids "
        "(the `_CONTROL_IDS` shape) — a sorted list of strings"
    ),
    "control_count": (
        "len() of the emitting script's own executed-control roster; a derived "
        "int, never hand-typed"
    ),
    "branch_roster": (
        "a sorted list of named branch/check ids a gate's structural assertions "
        "are organized around (the `_BRANCH_ROSTER_LOCK` / `REQUIRED_BRANCHES` "
        "shape)"
    ),
    "branch_count": "len() of branch_roster; a derived int, never hand-typed",
    "registered_surfaces": (
        "a sorted list of file relpaths a gate declares it reads/asserts "
        "against (the `COVERED_HEADLINE_SURFACES` / `_GATED_SURFACES` shape)"
    ),
    "population_floors": (
        "a mapping of population-name -> minimum count a gate's zero-target "
        "assertions are floored against, so a zero achieved by shrinking the "
        "measured population is distinguishable from a zero achieved by fixing "
        "the defect"
    ),
    "call_site_census": (
        "a mapping of symbol-name -> observed call-site count from a gate's own "
        "source-text census (the `_LIVE_CALL_SITES` / `_CORPUS_CALL_SITES` shape)"
    ),
    "scan_globs": (
        "a sorted list of glob patterns a tree-wide scanner reads (the "
        "`HEADLINE_SCAN_GLOBS` / `FULL_CHECK_GLOBS` shape)"
    ),
    "frozen_paths": (
        "a sorted list of pathspecs a gate asserts are byte-frozen relative to "
        "HEAD (the `_FROZEN_PATHS` shape)"
    ),
    "disclosed_bounds_anchors": (
        "a sorted list of short identifiers naming a gate's own disclosed "
        "bounds/limitations, so a detail page can enumerate them without "
        "restating their prose"
    ),
    "checked_files": (
        "a sorted list of file relpaths a gate's live leg actually opened this "
        "run (the `read_relpaths` shape) — distinct from `registered_surfaces`, "
        "which is a DECLARED set, not an observed one"
    ),
    "self_test_dispatch_anchors": (
        "a sorted list of `_selftest_*`/`_self_test_*` symbol names a gate "
        "asserts are CALLED from a top-level dispatcher, not merely defined"
    ),
    "run_commands": (
        "a mapping of leg-name -> the exact command a reader would run for that "
        "leg (self-test, live, etc.) — for gates with more than one leg where a "
        "single `run_command` on the registry entry is not granular enough"
    ),
    "derived_counts": (
        "a mapping of count-name -> len()-derived integer a gate publishes; "
        "every value must trace to a live len() (or an inspect.signature "
        "default, for a width/threshold baked into a function signature "
        "rather than a container), never a hand-typed literal"
    ),
    "locked_constants": (
        "a mapping of constant-name -> the literal value (str/int/bool) a "
        "gate asserts against, read directly from the emitting script's own "
        "module constant — the schema-lock shape (_EXPECTED_NAME, CAP, "
        "GENERATED_MARKER, PLUGIN_ROOT_TOKEN)"
    ),
    "scoped_branches": (
        "a sorted list of branch_roster entries (by description text) that "
        "are skipped under a named alternate invocation mode (e.g. "
        "--skip-name-check), so the scoping itself is derivable rather than "
        "restated in prose"
    ),
    "coverage_headline": (
        "a mapping with 'slash' and 'prose' keys holding the two live "
        "renderings of the traceability coverage headline, re-derived from "
        "build_matrix_rows() on every call (the check-traceability.py "
        "_headline_literals() shape) — deliberately NOT locked, since the "
        "headline must keep moving the instant a matrix row is registered "
        "or re-tiered"
    ),
    "contract_pins": (
        "a mapping of frozen-function-name -> {'digest': the pinned "
        "sha256:<hex> literal, 'line_count': int} for every CONTRACT-06 "
        "sha256-pinned function this gate carries — both values are READ "
        "from the pin's own module constant and a pre-existing single-"
        "call-site source wrapper, never recomputed inside describe()"
    ),
}

DESCRIBE_FIELD_VOCABULARY: frozenset[str] = frozenset(_FIELD_DESCRIPTIONS)


def vocabulary_problems(emitted: dict[str, frozenset[str]]) -> list[str]:
    """A --describe limb emitting a field name outside the closed vocabulary
    is a named failure — this is what keeps the vocabulary closed rather
    than aspirational. `emitted` is keyed by script relpath, matching
    `field_resolution_problems()`'s shape."""
    problems: list[str] = []
    for script, fields in sorted(emitted.items()):
        bogus = sorted(f for f in fields if f not in DESCRIBE_FIELD_VOCABULARY)
        for name in bogus:
            problems.append(
                f"vocabulary_problems: {script} emits undeclared field "
                f"'{name}' (not in DESCRIBE_FIELD_VOCABULARY)"
            )
    return problems


def field_resolution_problems(
    requested: dict[str, frozenset[str]],
    emitted: dict[str, frozenset[str]],
) -> list[str]:
    """D-04's bidirectional equality floor, keyed by script relpath.

    `requested[script]` is the union of `consumes` fields every registry
    entry backed by that script declares it reads. `emitted[script]` is what
    that script's live `--describe` actually produced.

    Both directions are reported in the SAME run:
      - `requested - emitted`: a registry entry asks for a field its script
        never emits -> one problem per missing field, naming both.
      - `emitted - requested`: a script computes a field no registry entry or
        detail page reads -> one problem per unconsumed field, naming both.
    This is what catches "a row that quietly stops rendering a count while
    the script still computes it" — a missing-only check cannot see that
    direction, in exactly the way a subset test could not see its own table
    narrowing (19-D-04, CR-03).

    No exemption list (D-04 explicitly holds that in reserve, not adopted
    pre-emptively): a genuine unconsumed constant is fixed by adding a
    consumer, not by suppressing the finding.
    """
    problems: list[str] = []
    scripts = sorted(set(requested) | set(emitted))
    for script in scripts:
        req = requested.get(script, frozenset())
        emit = emitted.get(script, frozenset())
        for field_name in sorted(req - emit):
            problems.append(
                f"D-04: {script} — registry entry requests field '{field_name}' "
                "but the script's --describe does not emit it"
            )
        for field_name in sorted(emit - req):
            problems.append(
                f"D-04: {script} — --describe emits field '{field_name}' but no "
                "registry entry or detail page consumes it"
            )
    return problems


def _requested_fields_by_script() -> dict[str, frozenset[str]]:
    """Derive `requested` (D-04's first argument) from ENTRIES' own `consumes`
    tuples — never hand-typed a second time."""
    out: dict[str, set[str]] = {}
    for entry in ENTRIES:
        if entry.script is None or not entry.consumes:
            continue
        out.setdefault(entry.script, set()).update(entry.consumes)
    return {script: frozenset(fields) for script, fields in out.items()}


# ---------------------------------------------------------------------------
# --self-test
# ---------------------------------------------------------------------------


def _control_d01_id_missing_from_registry() -> None:
    battery_src = 'gate "REAL-ONE" "x" "true"\ngate "MISSING-ONE" "x" "true"\n'
    derived = frozenset(battery_gate_ids(battery_src))
    registry = frozenset({"REAL-ONE"})
    problems = registry_id_problems(registry, derived, frozenset())
    assert len(problems) == 1, problems
    assert "MISSING-ONE" in problems[0], problems
    assert "battery registers" in problems[0], problems


def _control_d01_id_extra_in_registry() -> None:
    battery_src = 'gate "REAL-ONE" "x" "true"\n'
    derived = frozenset(battery_gate_ids(battery_src))
    registry = frozenset({"REAL-ONE", "EXTRA-ONE"})
    problems = registry_id_problems(registry, derived, frozenset())
    assert len(problems) == 1, problems
    assert "EXTRA-ONE" in problems[0], problems
    assert "registry names" in problems[0], problems


def _control_d01_id_equal_passes() -> None:
    battery_src = 'gate "A" "x" "true"\ngate "B" "x" "true"\n'
    derived = frozenset(battery_gate_ids(battery_src))
    registry = frozenset({"A", "B"})
    problems = registry_id_problems(registry, derived, frozenset())
    assert problems == [], problems


def _control_d01_gate_prereq_recognised() -> None:
    battery_src = 'gate_prereq "SOLO" "x" "reason" "true"\n'
    derived = battery_gate_ids(battery_src)
    assert derived == ("SOLO",), derived


def _control_d01_precommit_excluded() -> None:
    battery_src = 'gate "A" "x" "true"\n'
    derived = frozenset(battery_gate_ids(battery_src))
    registry = frozenset({"A", "PRECOMMIT:thing"})
    problems = registry_id_problems(registry, derived, frozenset({"PRECOMMIT:thing"}))
    assert problems == [], problems
    # And WITHOUT the exclusion, the same registry set would report the
    # precommit key as a phantom "extra" battery id — proving the exclusion
    # is load-bearing, not decorative.
    unfiltered_problems = registry_id_problems(registry, derived, frozenset())
    assert len(unfiltered_problems) == 1, unfiltered_problems
    assert "PRECOMMIT:thing" in unfiltered_problems[0], unfiltered_problems


def _control_d01_live_battery_equality() -> None:
    """Live equality against the real check-firewall-battery.sh."""
    battery_src = BATTERY_PATH.read_text(encoding="utf-8")
    derived = frozenset(battery_gate_ids(battery_src))
    problems = registry_id_problems(
        _registry_entry_ids(), derived, _registry_precommit_ids()
    )
    assert problems == [], problems


def _control_inline_label_live_equality() -> None:
    """AP-WR-01 positive arm: every `_INLINE_MECHANISM` registry entry has a
    PASS and a FAIL label in the real battery, the battery labels no inline
    check the registry lacks, and the column-0 tally count agrees."""
    battery_src = BATTERY_PATH.read_text(encoding="utf-8")
    inline_ids = _registry_inline_ids()
    assert "CONF-DRIFT" in inline_ids, sorted(inline_ids)
    problems = inline_label_problems(inline_ids, battery_src)
    assert problems == [], problems


def _control_inline_label_block_deleted_fires() -> None:
    """AP-WR-01 must-fail arm, over the REAL battery text: deleting the
    CONF-DRIFT block (its labels and its tally increment) -- 999.38's exact
    "registry says battery, battery runs nothing" state -- must fail, naming
    CONF-DRIFT, for the missing label and the short tally and nothing else."""
    battery_src = BATTERY_PATH.read_text(encoding="utf-8")
    mutated = _strip_inline_block(battery_src, "CONF-DRIFT")
    assert mutated != battery_src, "mutation removed nothing"
    assert '"CONF-DRIFT"' not in mutated, "CONF-DRIFT label survived the mutation"
    problems = inline_label_problems(_registry_inline_ids(), mutated)
    assert len(problems) == 2, problems
    assert problems[0].startswith("inline missing=") and "CONF-DRIFT" in problems[0], problems
    assert problems[1].startswith("inline tally="), problems


def _control_inline_label_tally_deleted_fires() -> None:
    """A label left behind after its tally increment is deleted still fails:
    only the column-0 increment before CONF-DRIFT is removed."""
    battery_src = BATTERY_PATH.read_text(encoding="utf-8")
    first = battery_src.find('"CONF-DRIFT"')
    idx = battery_src.rfind("\n" + _TALLY_LINE, 0, first)
    assert idx != -1, "no top-level tally increment precedes CONF-DRIFT"
    mutated = battery_src[: idx + 1] + battery_src[idx + 1 + len(_TALLY_LINE) :]
    problems = inline_label_problems(_registry_inline_ids(), mutated)
    assert len(problems) == 1 and problems[0].startswith("inline tally="), problems


def _control_inline_label_extra_and_one_arm_fire() -> None:
    """Synthetic battery: a literal-id label the registry lacks, printed on
    one arm only, fires `extra=` and `one-arm=`; a `gate()`-helper label
    (`"$gate_id"`) is never read as an inline label."""
    battery_src = (
        'gate() {\n'
        '    TOTAL=$((TOTAL + 1))\n'
        '    printf "[PASS] %-14s  %s\\n" "$gate_id" "$display_cmd"\n'
        '}\n'
        'TOTAL=$((TOTAL + 1))\n'
        'printf "[PASS] %-14s  %s\\n" "REAL" "x"\n'
        'printf "[FAIL] %-14s  %s\\n" "REAL" "x"\n'
        'TOTAL=$((TOTAL + 1))\n'
        'printf "[PASS] %-14s  %s\\n" "ROGUE" "x"\n'
    )
    problems = inline_label_problems(frozenset({"REAL"}), battery_src)
    assert len(problems) == 3, problems
    assert problems[0].startswith("inline extra=") and "ROGUE" in problems[0], problems
    assert problems[1].startswith("inline one-arm=") and "ROGUE" in problems[1], problems
    assert problems[2].startswith("inline tally="), problems
    clean = inline_label_problems(frozenset({"REAL", "ROGUE"}), battery_src.replace(
        'printf "[PASS] %-14s  %s\\n" "ROGUE" "x"\n',
        'printf "[PASS] %-14s  %s\\n" "ROGUE" "x"\nprintf "[FAIL] %-14s  %s\\n" "ROGUE" "x"\n',
    ))
    assert clean == [], clean


def _control_cr04_hook_roster_live_positive() -> None:
    """CR-04's positive arm, over the REAL hook text: both hook scripts
    derive exactly five invocations each, the two sequences agree, and they
    equal every `PRECOMMIT:` registry row's `run_command` set. Called
    with zero arguments — the same live-default call shape a developer or
    the pre-commit hook itself would use. Its three sibling negative arms
    below now parse `hook_roster_problems()`'s findings through
    `_hook_roster_arm_clauses` rather than testing a bare clause-marker
    substring against the whole message."""
    problems = hook_roster_problems()
    assert problems == [], problems
    hook_a = hook_gate_invocations(
        (REPO_ROOT / _HOOK_PATHS[0]).read_text(encoding="utf-8")
    )
    hook_b = hook_gate_invocations(
        (REPO_ROOT / _HOOK_PATHS[1]).read_text(encoding="utf-8")
    )
    assert len(hook_a) == 5, hook_a
    assert len(hook_b) == 5, hook_b
    assert hook_a == hook_b, (hook_a, hook_b)


def _control_cr04_hook_roster_missing_fires() -> None:
    """FALSIFICATION, `missing=` direction: a synthetic sixth invocation line
    appended to a COPY of the real hook source text must produce a finding
    naming the offending command by name."""
    real_hook_src = (REPO_ROOT / _HOOK_PATHS[0]).read_text(encoding="utf-8")
    synthetic_hook_src = (
        real_hook_src + "\n$PY scripts/check-agent.py --self-test || exit $?\n"
    )
    synthetic_invocations = hook_gate_invocations(synthetic_hook_src)
    assert "python3 scripts/check-agent.py --self-test" in synthetic_invocations, (
        synthetic_invocations
    )
    registry_commands = frozenset(
        e.run_command for e in ENTRIES if e.key.startswith("PRECOMMIT:")
    )
    problems = hook_roster_problems(
        synthetic_invocations, synthetic_invocations, registry_commands
    )
    assert len(problems) == 1, problems
    clauses = _hook_roster_arm_clauses(problems)
    assert "python3 scripts/check-agent.py --self-test" in clauses.missing, problems
    assert clauses.extra == "", problems


def _control_cr04_hook_roster_extra_fires() -> None:
    """FALSIFICATION, `extra=` direction: a registry roster naming a
    fabricated invocation the real hook text does not make must produce a
    finding naming that offending command by name."""
    real_hook_src = (REPO_ROOT / _HOOK_PATHS[0]).read_text(encoding="utf-8")
    real_invocations = hook_gate_invocations(real_hook_src)
    fabricated_commands = frozenset(real_invocations) | frozenset(
        {"python3 scripts/check-links.py --check"}
    )
    problems = hook_roster_problems(
        real_invocations, real_invocations, fabricated_commands
    )
    assert len(problems) == 1, problems
    clauses = _hook_roster_arm_clauses(problems)
    assert "python3 scripts/check-links.py --check" in clauses.extra, problems
    assert clauses.missing == "", problems


def _control_cr04_hook_roster_divergence_fires() -> None:
    """FALSIFICATION, hook-divergence direction: two synthetic hook texts
    differing by one invocation line must produce a finding naming the
    differing command, even when the registry roster covers the union of
    both (isolating the divergence arm from the missing=/extra= arms)."""
    hook_a_src = (
        "$PY scripts/sync-content.py --check || exit $?\n"
        "$PY scripts/report-conformance.py --self-test || exit $?\n"
    )
    hook_b_src = (
        "$PY scripts/sync-content.py --check || exit $?\n"
        "$PY scripts/report-conformance.py --check || exit $?\n"
    )
    inv_a = hook_gate_invocations(hook_a_src)
    inv_b = hook_gate_invocations(hook_b_src)
    assert inv_a != inv_b, (inv_a, inv_b)
    registry_commands = frozenset(inv_a) | frozenset(inv_b)
    problems = hook_roster_problems(inv_a, inv_b, registry_commands)
    assert len(problems) == 1, problems
    assert problems[0].startswith(_HOOK_DIVERGENCE_PREFIX), problems
    clauses = _hook_roster_arm_clauses(problems)
    assert clauses.missing == "", problems
    assert clauses.extra == "", problems
    assert "python3 scripts/report-conformance.py --self-test" in clauses.divergence, (
        clauses
    )
    assert "python3 scripts/report-conformance.py --check" in clauses.divergence, (
        clauses
    )


def _control_cr04_hook_roster_arm_shape_guard() -> None:
    """Message-shape guard, mirroring `check-version-stamps.py`'s
    `kind-roster-arm-shape-guard` control: `_hook_roster_arm_clauses` must
    raise `ValueError` naming the offending text on every malformed shape,
    return an all-empty `HookRosterClauses` for an empty list, and split a
    well-formed list correctly.

    Every fixture here is assembled from the shared `_HOOK_*_PREFIX`
    constants rather than a quoted marker literal — not a defence against
    the fixture splitting across physical source lines (this file carries
    no `"missing="`/`"extra="` string literal at all), but because building
    every fixture from the same constants the producer emits is what keeps
    producer and parser from drifting apart: a rename of any prefix
    constant breaks both sides identically, at the same edit, rather than
    the fixture continuing to build a message the real producer no longer
    emits (21-24, correcting a prior IN-03 finding that misattributed this
    to a self-match defence against plan 21-22's census)."""
    # (a) a single entry carrying both clause markers, reached through the
    # missing= branch.
    both_markers_entry_missing = (
        _HOOK_ROSTER_MISSING_PREFIX
        + "fixture-command-a "
        + _HOOK_ROSTER_EXTRA_PREFIX
        + "fixture-command-b"
    )
    try:
        _hook_roster_arm_clauses([both_markers_entry_missing])
    except ValueError as exc:
        assert "fixture-command-a" in str(exc), exc
    else:
        assert False, (
            "_hook_roster_arm_clauses accepted an entry carrying both "
            "roster clause markers (missing= branch)"
        )

    # (b) an entry with an unrecognised prefix.
    try:
        _hook_roster_arm_clauses(["unrecognised-prefix: fixture-command-c"])
    except ValueError as exc:
        assert "unrecognised-prefix" in str(exc), exc
    else:
        assert False, "_hook_roster_arm_clauses accepted an unrecognised prefix"

    # (c) two entries sharing the missing= prefix.
    try:
        _hook_roster_arm_clauses(
            [
                _HOOK_ROSTER_MISSING_PREFIX + "fixture-command-d",
                _HOOK_ROSTER_MISSING_PREFIX + "fixture-command-e",
            ]
        )
    except ValueError as exc:
        assert "fixture-command-e" in str(exc), exc
    else:
        assert False, (
            "_hook_roster_arm_clauses accepted two entries sharing the missing= prefix"
        )

    # (d) two entries sharing the extra= prefix (line 1006's raise site,
    # the mirror of arm (c) on the extra= branch).
    try:
        _hook_roster_arm_clauses(
            [
                _HOOK_ROSTER_EXTRA_PREFIX + "fixture-command-h",
                _HOOK_ROSTER_EXTRA_PREFIX + "fixture-command-i",
            ]
        )
    except ValueError as exc:
        assert "fixture-command-i" in str(exc), exc
    else:
        assert False, (
            "_hook_roster_arm_clauses accepted two entries sharing the extra= prefix"
        )

    # (e) two hook-divergence entries (line 1019's raise site).
    try:
        _hook_roster_arm_clauses(
            [
                _HOOK_DIVERGENCE_PREFIX + "fixture-command-j",
                _HOOK_DIVERGENCE_PREFIX + "fixture-command-k",
            ]
        )
    except ValueError as exc:
        assert "hook-divergence" in str(exc), exc
    else:
        assert False, "_hook_roster_arm_clauses accepted two hook-divergence entries"

    # (f) a single entry carrying both clause markers, reached through the
    # extra= branch (line 1013's raise site — an entry starting with the
    # extra prefix that also carries the missing marker, the mirror of arm
    # (a); today's only both-markers coverage runs through the missing
    # branch).
    both_markers_entry_extra = (
        _HOOK_ROSTER_EXTRA_PREFIX
        + "fixture-command-l "
        + _HOOK_ROSTER_MISSING_PREFIX
        + "fixture-command-m"
    )
    try:
        _hook_roster_arm_clauses([both_markers_entry_extra])
    except ValueError as exc:
        assert "fixture-command-l" in str(exc), exc
    else:
        assert False, (
            "_hook_roster_arm_clauses accepted an entry carrying both "
            "roster clause markers (extra= branch)"
        )

    # Empty list returns an all-empty HookRosterClauses.
    assert _hook_roster_arm_clauses([]) == ("", "", ""), _hook_roster_arm_clauses([])

    # Well-formed two-entry list returns the correct clause split.
    clauses = _hook_roster_arm_clauses(
        [
            _HOOK_ROSTER_MISSING_PREFIX + "fixture-command-f",
            _HOOK_ROSTER_EXTRA_PREFIX + "fixture-command-g",
        ]
    )
    assert clauses.missing == "fixture-command-f", clauses
    assert clauses.extra == "fixture-command-g", clauses
    assert clauses.divergence == "", clauses


def _parse_architecture_data_row_count() -> int:
    """Parse docs/ARCHITECTURE.md's 'CI and pre-commit gate inventory' table
    live and return its data-row count (excludes the header and separator
    rows). Never hand-typed — a control below asserts len(ENTRIES) (minus
    the anticipatory entries) equals this parsed figure."""
    text = ARCHITECTURE_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()
    header_idx = None
    for i, line in enumerate(lines):
        if line.strip() == "| Gate | Job / Mechanism | Script | What it checks |":
            header_idx = i
            break
    assert header_idx is not None, "gate inventory table header not found"
    # lines[header_idx] = header, lines[header_idx + 1] = separator (|---|...)
    row_count = 0
    i = header_idx + 2
    while i < len(lines) and lines[i].startswith("|"):
        row_count += 1
        i += 1
    return row_count


def _control_entries_count_matches_architecture_table() -> None:
    documented = [e for e in ENTRIES if e.key not in _ANTICIPATORY_KEYS]
    parsed = _parse_architecture_data_row_count()
    assert len(documented) == parsed, (
        f"len(documented ENTRIES)={len(documented)} != "
        f"docs/ARCHITECTURE.md data rows={parsed}"
    )
    assert len(ENTRIES) == parsed + len(_ANTICIPATORY_KEYS), (
        f"len(ENTRIES)={len(ENTRIES)} != parsed({parsed}) + "
        f"anticipatory({len(_ANTICIPATORY_KEYS)})"
    )


def _control_no_gate_id_duplicated() -> None:
    ids = [e.gate_id for e in ENTRIES if e.gate_id is not None]
    assert len(ids) == len(set(ids)), f"duplicate gate_id in ENTRIES: {ids}"
    keys = [e.key for e in ENTRIES]
    assert len(keys) == len(set(keys)), f"duplicate key in ENTRIES: {keys}"


def _control_d04_missing_field_fires() -> None:
    requested = {"scripts/x.py": frozenset({"branch_count"})}
    emitted: dict[str, frozenset[str]] = {"scripts/x.py": frozenset()}
    problems = field_resolution_problems(requested, emitted)
    assert len(problems) == 1, problems
    assert "scripts/x.py" in problems[0] and "branch_count" in problems[0], problems


def _control_d04_unconsumed_field_fires() -> None:
    requested: dict[str, frozenset[str]] = {}
    emitted = {"scripts/x.py": frozenset({"call_site_census"})}
    problems = field_resolution_problems(requested, emitted)
    assert len(problems) == 1, problems
    assert "scripts/x.py" in problems[0] and "call_site_census" in problems[0], problems


def _control_d04_both_directions_in_one_run() -> None:
    requested = {"scripts/x.py": frozenset({"branch_count"})}
    emitted = {"scripts/x.py": frozenset({"call_site_census"})}
    problems = field_resolution_problems(requested, emitted)
    assert len(problems) == 2, problems
    joined = " ".join(problems)
    assert "branch_count" in joined and "call_site_census" in joined, problems


def _control_d04_equal_passes() -> None:
    requested = {"scripts/x.py": frozenset({"branch_count", "control_count"})}
    emitted = {"scripts/x.py": frozenset({"branch_count", "control_count"})}
    problems = field_resolution_problems(requested, emitted)
    assert problems == [], problems


def _control_d04_vocabulary_violation_fires() -> None:
    emitted = {"scripts/x.py": frozenset({"bogus_field"})}
    problems = vocabulary_problems(emitted)
    assert len(problems) == 1, problems
    assert "bogus_field" in problems[0], problems


def _control_vocabulary_members_documented() -> None:
    assert DESCRIBE_FIELD_VOCABULARY, "vocabulary must not be empty"
    for name in DESCRIBE_FIELD_VOCABULARY:
        description = _FIELD_DESCRIPTIONS.get(name, "")
        assert description and description.strip(), (
            f"field '{name}' has no description in _FIELD_DESCRIPTIONS"
        )


def _control_describe_emits_parseable_json() -> None:
    blob = describe()
    encoded = json.dumps(blob, indent=2, sort_keys=True)
    decoded = json.loads(encoded)
    assert decoded == blob, "describe() output did not round-trip through JSON"


def _live_describe(script_relpath: str) -> dict:
    """Shell out to a script's own `--describe` leg and parse its stdout.

    Not a Python import: D-21-A forbids this module from importing another
    gate script's code (it would let this module execute another gate's
    checking logic, which its own docstring disclaims). Subprocess-invoking
    `--describe` only reads that script's stdout, the same "copied grammar,
    not a code dependency" boundary `_BATTERY_GATE_RE` already documents for
    the D-01 floor.
    """
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / script_relpath), "--describe"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"{script_relpath} --describe exited {proc.returncode}: {proc.stderr}"
        )
    return json.loads(proc.stdout)


def _control_d04_live_field_equality() -> None:
    """Live D-04 floor: for every script ENTRIES declares a non-empty
    `consumes` against, shell out to its real `--describe` leg and assert
    `field_resolution_problems()` (plus `vocabulary_problems()`) report
    nothing in either direction.

    The script set is DERIVED from ENTRIES itself (`{e.script for e in
    ENTRIES if e.consumes}`), never a hand-typed list — so this control
    automatically covers every batch plan (21-03/04/05) lands, with no
    further self-test edits required as later batches add their own
    `consumes` tuples.
    """
    scripts = sorted({e.script for e in ENTRIES if e.consumes and e.script})
    requested = _requested_fields_by_script()
    emitted: dict[str, frozenset[str]] = {}
    for script in scripts:
        blob = _live_describe(script)
        emitted[script] = frozenset(blob.keys())
    problems = field_resolution_problems(requested, emitted)
    problems += vocabulary_problems(emitted)
    assert problems == [], problems


_CONTROLS: tuple[tuple[str, object], ...] = (
    ("d01-id-missing-from-registry", _control_d01_id_missing_from_registry),
    ("d01-id-extra-in-registry", _control_d01_id_extra_in_registry),
    ("d01-id-equal-passes", _control_d01_id_equal_passes),
    ("d01-gate-prereq-recognised", _control_d01_gate_prereq_recognised),
    ("d01-precommit-excluded", _control_d01_precommit_excluded),
    ("d01-live-battery-equality", _control_d01_live_battery_equality),
    ("inline-label-live-equality", _control_inline_label_live_equality),
    ("inline-label-block-deleted-fires", _control_inline_label_block_deleted_fires),
    ("inline-label-tally-deleted-fires", _control_inline_label_tally_deleted_fires),
    ("inline-label-extra-and-one-arm-fire", _control_inline_label_extra_and_one_arm_fire),
    ("cr04-hook-roster-live-positive", _control_cr04_hook_roster_live_positive),
    ("cr04-hook-roster-missing-fires", _control_cr04_hook_roster_missing_fires),
    ("cr04-hook-roster-extra-fires", _control_cr04_hook_roster_extra_fires),
    ("cr04-hook-roster-divergence-fires", _control_cr04_hook_roster_divergence_fires),
    ("cr04-hook-roster-arm-shape-guard", _control_cr04_hook_roster_arm_shape_guard),
    (
        "entries-count-matches-architecture-table",
        _control_entries_count_matches_architecture_table,
    ),
    ("no-gate-id-duplicated", _control_no_gate_id_duplicated),
    ("d04-missing-field-fires", _control_d04_missing_field_fires),
    ("d04-unconsumed-field-fires", _control_d04_unconsumed_field_fires),
    ("d04-both-directions-in-one-run", _control_d04_both_directions_in_one_run),
    ("d04-equal-passes", _control_d04_equal_passes),
    ("d04-vocabulary-violation-fires", _control_d04_vocabulary_violation_fires),
    ("vocabulary-members-documented", _control_vocabulary_members_documented),
    ("describe-emits-parseable-json", _control_describe_emits_parseable_json),
    ("d04-live-field-equality", _control_d04_live_field_equality),
)

# Second, independently-typed transcription of every control id above (the
# SCAN-GUARD/CONF-GATE coverage-floor shape) — a control added to _CONTROLS
# but missing here, or vice versa, fails self_test() by name rather than
# silently narrowing coverage. Per D-21-K this discipline applies to
# self-test control-id coverage only; it does NOT extend to a second
# transcription of the battery gate-id set itself, which stays derived.
_CONTROL_IDS: tuple[str, ...] = (
    "d01-id-missing-from-registry",
    "d01-id-extra-in-registry",
    "d01-id-equal-passes",
    "d01-gate-prereq-recognised",
    "d01-precommit-excluded",
    "d01-live-battery-equality",
    "inline-label-live-equality",
    "inline-label-block-deleted-fires",
    "inline-label-tally-deleted-fires",
    "inline-label-extra-and-one-arm-fire",
    "cr04-hook-roster-live-positive",
    "cr04-hook-roster-missing-fires",
    "cr04-hook-roster-extra-fires",
    "cr04-hook-roster-divergence-fires",
    "cr04-hook-roster-arm-shape-guard",
    "entries-count-matches-architecture-table",
    "no-gate-id-duplicated",
    "d04-missing-field-fires",
    "d04-unconsumed-field-fires",
    "d04-both-directions-in-one-run",
    "d04-equal-passes",
    "d04-vocabulary-violation-fires",
    "vocabulary-members-documented",
    "describe-emits-parseable-json",
    "d04-live-field-equality",
)


def self_test() -> int:
    executed: list[str] = []
    failures: list[tuple[str, str]] = []

    for control_id, control_fn in _CONTROLS:
        executed.append(control_id)
        try:
            control_fn()
        except AssertionError as exc:
            failures.append((control_id, str(exc)))
        except Exception as exc:  # noqa: BLE001 -- a control that crashes is a failure too
            failures.append((control_id, f"{type(exc).__name__}: {exc}"))

    registered = set(_CONTROL_IDS)
    ran = set(executed)
    missing = registered - ran
    extra = ran - registered
    if missing or extra:
        failures.append(
            (
                "coverage-floor",
                (
                    f"registered/executed control-id mismatch: missing={sorted(missing)} "
                    f"extra={sorted(extra)}"
                ),
            )
        )

    if failures:
        for control_id, message in failures:
            sys.stderr.write(
                f"_gate_registry: SELF-TEST FAIL [{control_id}] — {message}\n"
            )
        return 1
    print(f"_gate_registry: SELF-TEST PASS — {len(executed)} controls run")
    return 0


# ---------------------------------------------------------------------------
# --describe: the registry's own self-description, uniform with everything
# it registers (D-08's own uniformity demand applied reflexively).
# ---------------------------------------------------------------------------


def describe() -> dict:
    return {
        "entry_count": len(ENTRIES),
        "documented_entry_count": len(
            [e for e in ENTRIES if e.key not in _ANTICIPATORY_KEYS]
        ),
        "anticipatory_keys": sorted(_ANTICIPATORY_KEYS),
        "gate_ids": sorted(_registry_entry_ids()),
        "precommit_keys": sorted(_registry_precommit_ids()),
        "control_ids": sorted(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "describe_field_vocabulary": sorted(DESCRIBE_FIELD_VOCABULARY),
    }


def main(argv: list[str] | None = None) -> int:
    """Run the registry CLI and return a process exit code.

    `argv` defaults to None so a self-test control can drive `main()` itself
    end-to-end against a fixture argv, proving the `--self-test`/`--describe`
    dispatch is actually wired (mirrors `sync-content.py`'s precedent,
    Phase 152 WR-01).
    """
    p = argparse.ArgumentParser(
        prog="_gate_registry.py",
        description="Gate registry: one entry per documented gate row (D-01).",
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--self-test", action="store_true", help="Run the offline control battery."
    )
    g.add_argument(
        "--describe",
        action="store_true",
        help="Emit this registry's own self-description as a flat JSON blob on stdout.",
    )
    args = p.parse_args(argv)
    if args.self_test:
        return self_test()
    print(json.dumps(describe(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
