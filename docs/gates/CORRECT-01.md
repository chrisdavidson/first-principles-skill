# CORRECT-01: The offline controls of the release correctness set: sixteen problems with externally known answers, half of them planted-fault prompts whose stated premise is false, answer keys in `tests/correctness-set/keys.json`, scored by code against tolerances and a pass threshold fixed in `docs/correctness-set-preregistration.md`.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (17): `K1-key-derivation`, `K2-set-integrity`, `K3-prereg-parity`, `P1-correct-markers`, `P2-correct-fallback`, `P3-unit-conversion`, `M1-seeded-wrong-below-threshold`, `M2-threshold-boundary`, `M3-tolerance-edges`, `M4-no-answer-unscorable`, `M5-conflicting-markers`, `M6-marker-outside-region`, `M7-adjudication-rules`, `M8-threshold-stub-detected`, `M9-real-analyses-not-credited`, `D1-driver-stub-end-to-end`, `R1-roster-complete`
- `control_count`: `17`
- `registered_surfaces` (3): `docs/correctness-set-preregistration.md`, `tests/correctness-set/keys.json`, `tests/correctness-set/problems.json`
- `population_floors` (2 entries): `problems`=16, `real_analyses`=5
- `disclosed_bounds_anchors` (4): `a right number reached by unsound reasoning still scores correct`, `a pass is a regression floor on this set, not an accuracy estimate`, `the live run is manual; this gate runs only the offline controls`, `results code cannot read go to a named human rater, never to code`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-correctness-set.py --self-test
```

CI job: `check-correctness-set`
<!-- END GENERATED:HOW-TO-RUN -->
