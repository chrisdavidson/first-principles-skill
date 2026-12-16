# CONF-PREREG: The confidence-from-evidence pre-registration is binding, not advisory: the sha256 block in `docs/confidence-ds-preregistration.md` must equal the committed `tests/confidence-ds/prereg.json`, every binding-table cell must equal its leaf and every leaf must be in exactly one cell, and the rater prompt must match its locked hash byte for byte.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (14): `A1-prereg-json-sha`, `B1-tables-equal-json`, `B2-prose-pins`, `C1-rater-prompt-sha`, `D1-baseline-recompute`, `D2-manifest-integrity`, `E1-worked-examples`, `E2-power-recompute`, `F1-locked-constant-mutation`, `G1-auroc-stub-detected`, `H1-delong-reference`, `M1-rater-input-masked`, `N1-g97-non-degeneracy`, `R1-roster-complete`
- `control_count`: `14`
- `registered_surfaces` (5): `docs/confidence-ds-preregistration.md`, `tests/confidence-ds/baseline-rows.json`, `tests/confidence-ds/prereg.json`, `tests/confidence-ds/rater-prompt.txt`, `tests/confidence-ds/run-manifest.json`
- `disclosed_bounds_anchors` (4): `the gate makes no model call and runs no live agent`, `the manifest's files are re-hashed only where the local backup exists`, `a pass proves the numbers are locked, not that the interval works`, `G-97 can only stop the work`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-confidence-prereg.py --self-test
```

CI job: `check-confidence-prereg`
<!-- END GENERATED:HOW-TO-RUN -->
