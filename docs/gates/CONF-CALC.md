# CONF-CALC: The Dempster-Shafer confidence calculator, standard library only, turns an evidence ledger (format in `docs/confidence-ds-ledger.md`) into Belief, Plausibility, the conflict K, the band and the most valuable check, reading every mass, threshold, tolerance, comparison precision and the dogmatic discount from `tests/confidence-ds/prereg.json`; the tie order is implemented in the calculator, which validates the tie rule's name against prereg.json and refuses to run on any other.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (23): `V1-worked-examples`, `V2-cautious-vectors`, `V3-panel-not-triple-counted`, `P1-prereg-mutation`, `Z1-zadeh-never-high`, `E1-ast-evaluator`, `E2-arithmetic-mismatch-fails`, `U1-drop-reasons`, `D1-determinism`, `S1-stub-conjunction`, `S2-stub-k-summed`, `S3-stub-dempster-panel`, `S4-stub-tie-order`, `W1-shared-evidence-once`, `C1-missing-cites-batch-survives`, `N1-assumption-type-normalised`, `N2-unicode-operators`, `N3-question-mark-ids`, `M1-most-valuable-candidates`, `T1-tie-order-multi-digit`, `K1-band-compare-rounded`, `H1-unreachable-defects-counted`, `R1-roster-complete`
- `control_count`: `23`
- `registered_surfaces` (3): `docs/confidence-ds-ledger.md`, `docs/confidence-ds-preregistration.md`, `tests/confidence-ds/prereg.json`
- `disclosed_bounds_anchors` (4): `the calculator makes no model call and runs no live agent`, `a pass proves the locked rules compute as written for the ledger shapes its fixtures cover, not that the interval ranks right answers above wrong ones`, `the reviewer panel is exercised offline only; the primary test runs with the reviewer off`, `ledgers are taken as written; whether a ledger is faithful to its analysis is phase 97 and 98's check`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/ds-confidence.py --self-test
```

CI job: `ds-confidence`
<!-- END GENERATED:HOW-TO-RUN -->
