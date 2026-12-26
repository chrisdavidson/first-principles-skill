<!-- generated-by: gsd-doc-writer -->
# Testing

> **Record of 9.x and earlier.** This describes the plugin that version 10.0 replaced. Some links and
> commands only work at the [`v9.23.0` tag](https://github.com/chrisdavidson/first-principles-skill/tree/v9.23.0).

This document covers how to run every CI gate and the pre-commit gate locally (including offline `--self-test` modes), the anti-masking measurement invariants, and what the pre-commit gate checks. See [`docs/v8.7-constraint-teardown.md`](v8.7-constraint-teardown.md) for the retirement of the body-budget gate that used to fire alongside it.

For the full at-a-glance gate inventory — every gate mapped to its owning script and job name — see [docs/ARCHITECTURE.md#ci-and-pre-commit-gate-inventory](ARCHITECTURE.md#ci-and-pre-commit-gate-inventory).

## CI gates — operational run-detail

<!-- GENERATED — DO NOT EDIT. Source: scripts/_gate_registry.py. Regenerate via: scripts/gen-gate-docs.py --write. -->
`docs/TESTING.md` is how to run every gate locally; `docs/gates/<GATE-ID>.md` is what each gate asserts and what it does not. One row below per registry entry — the id (or `—` for an entry with no standalone gate id), the detail page, and the exact local run command.

| Gate | Page | Run command |
|------|------|-------------|
| VAL-01 | [`docs/gates/VAL-01.md`](gates/VAL-01.md) | `claude plugin validate ./first-principles` |
| VAL-02 | [`docs/gates/VAL-02.md`](gates/VAL-02.md) | `markdownlint-cli2 --config .markdownlint.jsonc 'first-principles/**/*.md'` |
| VAL-03 | [`docs/gates/VAL-03.md`](gates/VAL-03.md) | `python3 scripts/check-links.py --self-test && python3 scripts/check-links.py && .venv/bin/python3 -m pytest scripts/check-links_anchors_test.py -q  # or any pytest-capable interpreter` |
| VERSION-01 | [`docs/gates/VERSION-01.md`](gates/VERSION-01.md) | `python3 scripts/check-version-stamps.py --self-test && python3 scripts/check-version-stamps.py` |
| REG-GUARD | [`docs/gates/REG-GUARD.md`](gates/REG-GUARD.md) | `python3 scripts/check-registration.py --self-test && python3 scripts/check-registration.py` |
| DUAL-04 | [`docs/gates/DUAL-04.md`](gates/DUAL-04.md) | `python3 scripts/sync-content.py --check` |
| GATE-02-v8.5 | [`docs/gates/GATE-02-v8.5.md`](gates/GATE-02-v8.5.md) | `python3 scripts/sync-content.py --self-test` |
| GATE-01 | [`docs/gates/GATE-01.md`](gates/GATE-01.md) | `python3 scripts/check-agent.py --self-test && python3 scripts/check-agent.py` |
| BATT-06 | [`docs/gates/BATT-06.md`](gates/BATT-06.md) | `python3 scripts/check-routing-battery.py --self-test` |
| STEP0-08 | [`docs/gates/STEP0-08.md`](gates/STEP0-08.md) | `python3 scripts/check-step0-emulator.py --self-test` |
| STEP0-06 | [`docs/gates/STEP0-06.md`](gates/STEP0-06.md) | `python3 scripts/check-step0-live.py --self-test` |
| TRACE-03 | [`docs/gates/TRACE-03.md`](gates/TRACE-03.md) | `python3 scripts/check-traceability.py --self-test` |
| CONF-DRIFT | [`docs/gates/CONF-DRIFT.md`](gates/CONF-DRIFT.md) | `python3 scripts/report-conformance.py --check` |
| QUAL-01 | [`docs/gates/QUAL-01.md`](gates/QUAL-01.md) | `python3 scripts/check-quality-harness.py --self-test` |
| PROV-GUARD | [`docs/gates/PROV-GUARD.md`](gates/PROV-GUARD.md) | `python3 scripts/check-provenance.py --self-test` |
| HARN-01 | [`docs/gates/HARN-01.md`](gates/HARN-01.md) | `python3 scripts/check-act-limb.py --self-test` |
| HARN-02 | [`docs/gates/HARN-02.md`](gates/HARN-02.md) | `python3 scripts/check-loop-closure.py --self-test` |
| HARN-03 | [`docs/gates/HARN-03.md`](gates/HARN-03.md) | `python3 scripts/check-focused-parity.py --self-test` |
| SCAN-GUARD | [`docs/gates/SCAN-GUARD.md`](gates/SCAN-GUARD.md) | `python3 scripts/check-selfaudit-scan.py --self-test && python3 scripts/check-selfaudit-scan.py` |
| HC-BOUND | [`docs/gates/HC-BOUND.md`](gates/HC-BOUND.md) | `python3 scripts/check-high-confidence-bound.py --self-test` |
| CONF-GATE | [`docs/gates/CONF-GATE.md`](gates/CONF-GATE.md) | `python3 scripts/check-conf-gate.py --self-test && python3 scripts/check-conf-gate.py` |
| INVARIANT-CHECK | [`docs/gates/INVARIANT-CHECK.md`](gates/INVARIANT-CHECK.md) | `bash scripts/check-firewall-battery.sh  # INVARIANT-CHECK runs inline; no standalone command` |
| FROZEN-EVIDENCE | [`docs/gates/FROZEN-EVIDENCE.md`](gates/FROZEN-EVIDENCE.md) | `bash scripts/check-firewall-battery.sh  # FROZEN-EVIDENCE runs inline; no standalone command` |
| — | [`docs/gates/PRECOMMIT-sync-drift-gate.md`](gates/PRECOMMIT-sync-drift-gate.md) | `python3 scripts/sync-content.py --check` |
| — | [`docs/gates/PRECOMMIT-conformance-generator-self-test.md`](gates/PRECOMMIT-conformance-generator-self-test.md) | `python3 scripts/report-conformance.py --self-test` |
| — | [`docs/gates/PRECOMMIT-claim-surface-generator-self-test.md`](gates/PRECOMMIT-claim-surface-generator-self-test.md) | `python3 scripts/gen-gate-docs.py --self-test` |
| CONF-SURFACE | [`docs/gates/CONF-SURFACE.md`](gates/CONF-SURFACE.md) | `python3 scripts/gen-gate-docs.py --self-test && python3 scripts/gen-gate-docs.py --check` |
| RETRACT-01 | [`docs/gates/RETRACT-01.md`](gates/RETRACT-01.md) | `python3 scripts/check-retracted-claims.py --self-test && python3 scripts/check-retracted-claims.py` |
| PROV-ROLLUP | [`docs/gates/PROV-ROLLUP.md`](gates/PROV-ROLLUP.md) | `python3 scripts/check-provenance-rollup.py --self-test && python3 scripts/check-provenance-rollup.py --dir shared/examples` |
| CHAIN-JUDGE | [`docs/gates/CHAIN-JUDGE.md`](gates/CHAIN-JUDGE.md) | `python3 scripts/check-claim-chain-judge.py --self-test` |
| EMIT-STAGE-A | [`docs/gates/EMIT-STAGE-A.md`](gates/EMIT-STAGE-A.md) | `python3 scripts/check-emission-stage-a.py --self-test` |
| EVIDENCE-01 | [`docs/gates/EVIDENCE-01.md`](gates/EVIDENCE-01.md) | `python3 scripts/gen-evidence-card.py --self-test && python3 scripts/gen-evidence-card.py --check` |
| TRACKB-01 | [`docs/gates/TRACKB-01.md`](gates/TRACKB-01.md) | `python3 scripts/check-trackb-comparative.py --self-test` |
| SUMM-BLOCK | [`docs/gates/SUMM-BLOCK.md`](gates/SUMM-BLOCK.md) | `python3 scripts/check-summary-block.py --self-test && python3 scripts/check-summary-block.py --exemplar shared/examples/*.md && python3 scripts/check-summary-block.py --exemplar first-principles/references/examples/*.md` |
| FIG-GATE | [`docs/gates/FIG-GATE.md`](gates/FIG-GATE.md) | `python3 scripts/check-report-figures.py --self-test` |
| PERSONA-GATE | [`docs/gates/PERSONA-GATE.md`](gates/PERSONA-GATE.md) | `python3 scripts/check-persona-view.py --self-test` |
| DELIVERY-GUARD | [`docs/gates/DELIVERY-GUARD.md`](gates/DELIVERY-GUARD.md) | `python3 scripts/check-delivery-guard.py --self-test` |
| CORRECT-01 | [`docs/gates/CORRECT-01.md`](gates/CORRECT-01.md) | `python3 scripts/check-correctness-set.py --self-test` |
| CONF-PREREG | [`docs/gates/CONF-PREREG.md`](gates/CONF-PREREG.md) | `python3 scripts/check-confidence-prereg.py --self-test` |
| CONF-CALC | [`docs/gates/CONF-CALC.md`](gates/CONF-CALC.md) | `python3 scripts/ds-confidence.py --self-test` |
| CONF-PREREG2 | [`docs/gates/CONF-PREREG2.md`](gates/CONF-PREREG2.md) | `python3 scripts/check-confidence-independent-prereg.py --self-test` |
| CONF-EVAL | [`docs/gates/CONF-EVAL.md`](gates/CONF-EVAL.md) | `python3 scripts/conf-eval.py --self-test` |
| CONF-PILOT-SET | [`docs/gates/CONF-PILOT-SET.md`](gates/CONF-PILOT-SET.md) | `python3 scripts/conf-pilot-score.py --self-test` |
| CONF-PREREG3 | [`docs/gates/CONF-PREREG3.md`](gates/CONF-PREREG3.md) | `python3 scripts/check-confidence-fault-prereg.py --self-test` |
| CONF-FAULT | [`docs/gates/CONF-FAULT.md`](gates/CONF-FAULT.md) | `python3 scripts/conf-fault.py --self-test` |
<!-- END GENERATED -->

## Routing battery (developer tools — not in CI)

Two developer tools let you run live routing batteries against a Claude session. Neither is wired into CI.

**Main-agent routing battery** — tests DELEGATE / NO-DELEGATE routing for the orchestrating agent:

```sh
python3 scripts/check-routing.py --catalog tests/routing-catalog.md --repeat 5 --min-pass 3
python3 scripts/check-routing.py --dry-run --catalog tests/routing-catalog.md   # parse-only, no live session
```

**Merged dual-signal battery (live run)** — see [`docs/gates/BATT-06.md`](gates/BATT-06.md) for the `check-routing-battery.py` live invocation.

Routing outcomes vary between sessions, plugin sets, and Claude routing-model versions. Never attribute a single FAIL to one commit without a same-window control run. Each prompt gets a fresh `claude -p` session.

**Retired shims.** Retired at the 2026-08-16 audit ([`audit-2026-08-16-duplication-staleness.md`](audit-2026-08-16-duplication-staleness.md)): the two deprecated shims `check-sub-skill-routing.py` and `check-focused-output.py`, plus `check-inventory.py`. Call `check-routing-battery.py` directly, with its namespaced `--boundary-*` / `--focused-*` threshold flags.

## Pre-commit gates

These gates fire on every `git commit` when a hook mechanism is installed — the sync-drift gate, the conformance generator self-test, and the claim-surface generator self-test. Both `.githooks/pre-commit` and `scripts/git-hooks/pre-commit` run the same gates, in the same order — see `CLAUDE.md`'s `### Pre-commit gates` section for the full per-gate detail. For how to install the hook, see [docs/DEVELOPMENT.md](DEVELOPMENT.md). The conformance-baseline drift check (`scripts/report-conformance.py --check`) no longer runs at commit time: Phase 89 (D-01) moved it out of the hooks, and it runs in the offline battery as inline check CONF-DRIFT (registered at Phase 90). The claim-surface drift comparison still runs at commit time: Phase 89 (D-02) removed the standalone `gen-gate-docs.py --check` gate, but the claim-surface generator self-test drives `main(["--check"])` against the working tree, so stale generated surfaces block a commit in both hook modes, including the `SKIP_DRIFT_CHECK` fast path. The standalone `--check` runs in the battery as CONF-SURFACE, which is also a CI job.

### Agent body size (not a gate)

No script reports or gates the agent body's line count. The pre-commit gate that once enforced a
line budget was retired under TEARDOWN-01 (`docs/v8.7-constraint-teardown.md`); its report-only
reporter and the offline battery's untallied `[INFO]` line were themselves retired under
[`docs/v9.4-gate-retirement.md`](v9.4-gate-retirement.md). To measure the body's current size:

```sh
wc -l first-principles/agents/first-principles.md
```

### Sync-drift gate

**Owning script:** `scripts/sync-content.py --check`

Blocks the commit if `shared/` and the generated `first-principles/` tree have diverged. This is the same check as CI gate DUAL-04 — it fires before the commit to catch drift locally.

```sh
python3 scripts/sync-content.py --check    # detect drift
python3 scripts/sync-content.py --write    # fix drift (regenerate)
```

### Conformance-baseline drift gate

**Owning script:** `scripts/report-conformance.py --check`

Runs in the offline battery (`bash scripts/check-firewall-battery.sh`) as the inline check CONF-DRIFT. It has no CI job, and since Phase 89 no pre-commit hook runs it. It fails when `docs/conformance-baseline.md` or `docs/data/conformance.json` no longer match a fresh `report-conformance.py` run, and — regardless of regeneration — when a catalogued target is caught or missed against `_CORPUS_TARGET_CAUGHT_LOCK` (`TARGET CAUGHT-SET DRIFT`) or when any corpus or live-conformance floor fails. It never fails on a conformance count being high.

`docs/conformance-baseline.md` publishes five labelled surfaces: `shared-examples`, `generated-twin`, `adversarial-corpus`, and, as of Phase 20, `live-conformance` — the agent's own live-invoked output, captured under `tests/live-conformance-v9.0/` and scored by the same `detect_defects` (its CONTRACT-06-frozen extractors unmodified; its column set widened at backlog 999.120). `live-conformance` has **no CI job and no battery gate**; its published rate is a recorded observation stated with its N, never a pass/fail threshold, and it is subject to the same K-of-5 noise discipline documented under [Measurement layers](MEASUREMENT-MAP.md#measurement-layers) — the CONF-DRIFT check keeps the published reading byte-reproducible against the committed captures and enforces the live-conformance roster, disposition and population floors, but it never fails on the rate itself. `tests/live-conformance-v9.0` and `tests/live-conformance-catalog.md` are registered `_FROZEN_PATHS` entries (see [FROZEN-EVIDENCE](ARCHITECTURE.md#ci-and-pre-commit-gate-inventory)).

```sh
python3 scripts/report-conformance.py --check    # detect drift
python3 scripts/report-conformance.py            # fix drift (regenerate)
```

There is no commit-time block to bypass: a stale baseline turns the battery's CONF-DRIFT line red until it is regenerated, and a caught-set or floor failure stays red after regeneration until the cause is fixed.

## Anti-masking measurement invariants

The routing battery's focused-output scoring depends on two constants in `scripts/_battery_core.py`:

```
MIN_HEADER_HITS: int = 2       # scripts/_battery_core.py, line 2156
_COMPOSER_FOCUS_CEILING: int = 4   # scripts/_battery_core.py, line 2178
```

**`MIN_HEADER_HITS=2`** — the minimum number of distinct technique-category header hits required for the battery to classify an output as a focused single-technique response. An output must match at least two distinct headers from the technique's category set; a single incidental match does not trigger focused-mode classification. This prevents false-positive focused classifications from incidental prose matches.

**`_COMPOSER_FOCUS_CEILING=4`** — the threshold above which the battery classifies an output as full-composer rather than focused single-technique. An output scoring four or more composer-structure hits is classified `full-composer`; an output scoring fewer hits may still be classified as focused if the single-technique signal is strong enough. This ceiling distinguishes a focused output that touches a few structural elements from a full multi-technique composition.

The two constants are no longer locked the same way. `MIN_HEADER_HITS` is still asserted by a literal drift guard inside the `self_test_boundary()` sentinels in `scripts/_battery_core.py` (BATT-06 `--self-test`) — any edit to it trips those sentinels directly. `_COMPOSER_FOCUS_CEILING`'s literal `== 4` drift guard was retired under TEARDOWN-02 (`docs/v8.7-constraint-teardown.md`); the freeze on retuning its value is released, though the value itself stays 4. What survives is RR-77-08's pair of surviving conjuncts (`_rr7708_composer == 3` and `_rr7708_composer == _COMPOSER_FOCUS_CEILING - 1`), which prove the ceiling still constrains classification — **not** "without pinning its literal value": together the two conjuncts still entail `_COMPOSER_FOCUS_CEILING == 4` exactly, so an edit to the constant alone still trips BATT-06. Removing the literal drift guard did not make the constant freely editable in practice; a future retune is a two-part edit — the constant itself and the fixture that proves the relative check load-bearing (`163-02-PLAN.md`'s flagged assumption) — not a one-line change.

## Quick reference

Run all offline gates locally in sequence:

```sh
python3 scripts/check-agent.py --self-test
python3 scripts/check-agent.py --file first-principles/agents/first-principles.md
python3 scripts/check-links.py
python3 scripts/sync-content.py --check
python3 scripts/check-routing-battery.py --self-test
python3 scripts/check-step0-emulator.py --self-test
python3 scripts/check-step0-live.py --self-test
python3 scripts/check-traceability.py --self-test
python3 scripts/check-quality-harness.py --self-test  # QUAL-01 (v8.7 Phase 164)
```

Or with `uv` (auto-resolves Python deps):

```sh
uv run scripts/sync-content.py --check
uv run scripts/check-agent.py --file first-principles/agents/first-principles.md
```

Ruff lint and format checks (`uv run ruff check`, `uv run ruff format --check`) are a local
convention and are not part of the battery or CI; see
[DEVELOPMENT.md](DEVELOPMENT.md#lint-and-format-ruff).

## Mutation probes and the bytecode cache

CPython reuses a `__pycache__` entry when the source's mtime (whole seconds) and size
match the ones the entry recorded. A same-size edit made within a second of the previous
one, such as a mutate-run-restore probe swapping a digit, can therefore be served stale
bytecode in either direction. The mutation can go unexecuted and the run report green, or a
restored file can still be read as mutated. Turning off bytecode writes does not help on its
own, because an existing stale entry is still read.

The battery, both pre-commit hooks and `tests/conftest.py` redirect the cache to a directory
that begins empty and is removed when the run ends, and every child process they spawn
inherits it. No entry from an earlier run is ever read. Processes within a run, where no
source is edited, still share compiled modules. A probe that runs a single script by hand is
not covered: export `PYTHONPYCACHEPREFIX` to a fresh directory first, as the top of
`scripts/check-firewall-battery.sh` does.

## See also

- [docs/ARCHITECTURE.md#ci-and-pre-commit-gate-inventory](ARCHITECTURE.md#ci-and-pre-commit-gate-inventory) — full gate inventory (canonical source)
- [docs/DEVELOPMENT.md](DEVELOPMENT.md) — pre-commit hook install paths and standard editing loop
- [docs/CONFIGURATION.md](CONFIGURATION.md) — frontmatter invariants and plugin configuration
- [docs/testing-agents-headlessly.md](testing-agents-headlessly.md) — methodology behind the routing battery (two-signal detection, `--permission-mode bypassPermissions`)
