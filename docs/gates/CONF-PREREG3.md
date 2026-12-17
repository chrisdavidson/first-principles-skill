# CONF-PREREG3: The fault-injection pre-registration is binding, not advisory: the locked block in `docs/confidence-fault-preregistration.md` must equal the sha256 of `tests/confidence-fault/prereg.json`, the fault injector, the independent verifier, the delivery guard, the guard's review prompt header (recovered by ast without importing the guard), the C2 check prompt, and under amendment A-1 the fault driver and its selection.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (12): `A1-prereg-json-sha`, `L1-locked-files`, `B1-tables-equal-json`, `B2-prose-pins`, `B3-no-unpinned-number`, `K1-constants-agree`, `E1-reference-vectors`, `E2-decision-vectors`, `F1-locked-constant-mutation`, `G1-stub-detected`, `L2-driver-and-selection-locked`, `R1-roster-complete`
- `control_count`: `12`
- `registered_surfaces` (2): `docs/confidence-fault-preregistration.md`, `tests/confidence-fault/prereg.json`
- `disclosed_bounds_anchors` (2): `it makes no model call`, `a pass proves the numbers, rules and named code are the committed ones, not that any checker detects a fault`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-confidence-fault-prereg.py --self-test
```

CI job: `check-confidence-fault-prereg`
<!-- END GENERATED:HOW-TO-RUN -->
