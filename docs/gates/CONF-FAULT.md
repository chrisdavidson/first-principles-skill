# CONF-FAULT: The fault-injection test's code behaves as locked, against stubs only.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (24): `S1-selection-rule`, `S2-selection-stops`, `B1-item-ids-and-order`, `B2-smoke-pairs`, `L1-leak-control`, `W1-flag-rule`, `W2-review-votes`, `W3-json-argv-and-cost`, `W4-c3-model`, `W5-c2-item`, `E1-run-counts-resume`, `E2-cap-refuses`, `E3-lock-refuses`, `E4-usage-limit`, `E5-main-gate`, `E6-preflight`, `E7-smoke-report`, `E8-c2-run`, `V1-reference-vectors`, `V2-decision-vectors`, `V3-evaluate`, `X1-stub-only`, `X2-companion-self-tests`, `R1-roster-complete`
- `control_count`: `24`
- `registered_surfaces` (2): `tests/confidence-fault/prereg.json`, `tests/confidence-fault/selection.json`
- `disclosed_bounds_anchors` (2): `it never calls a model`, `it proves nothing about how well any checker detects a fault`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/conf-fault.py --self-test
```

CI job: `conf-fault`
<!-- END GENERATED:HOW-TO-RUN -->
