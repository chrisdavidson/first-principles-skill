# CONF-PILOT-SET: The pilot problem set's code scorer: it reads the `FINAL:` line from the Answer section of an analysis (the whole document only when the Answer section has none), applies each problem's locked tolerance and scores the run correct, wrong or invalid, an invalid reading being neither.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (12): `K0-builder-check`, `K1-key-rederivation`, `K2-set-integrity`, `K3-wrong-outside-tolerance`, `K4-no-copy`, `K5-key-tamper-detected`, `P1-correct-scores-correct`, `P2-tolerance-edges`, `P3-premise-accepted-wrong`, `X1-extraction-forms`, `X2-invalid-cases`, `R1-roster-complete`
- `control_count`: `12`
- `registered_surfaces` (1): `tests/confidence-pilot/problems.json`
- `disclosed_bounds_anchors` (2): `it makes no model call and runs no live agent`, `a pass proves the scorer reads and scores as written, not that any problem is hard or any key is the truth beyond its cited source`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/conf-pilot-score.py --self-test
```

CI job: `conf-pilot-score`
<!-- END GENERATED:HOW-TO-RUN -->
