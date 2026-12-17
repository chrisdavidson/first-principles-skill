# CONF-EVAL: The statistics of the independent-signals test: AUROC with ties weighted as locked, the pooled AUROC difference with its problem-clustered bootstrap interval at the locked family level, Clopper-Pearson intervals, band-by-outcome tables, risk and coverage at three operating points, the mean within-problem AUROC, the usability rule, the C1, C2 and C3 band rules, the exploratory C2 score and the pilot, interim, final and confirmation verdicts, every number read from `tests/confidence-independent/prereg.json`.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (20): `V1-auroc-reference`, `V2-bootstrap-enumeration`, `V3-bootstrap-inconclusive`, `V4-prng-and-seeded-reference`, `V5-clopper-pearson`, `V6-risk-coverage-within`, `U1-usability-degenerate`, `U2-usability-band-cap`, `B1-c1-never-raises`, `B2-c2-grades-and-exploratory-score`, `B3-c3-never-raises`, `G1-final-verdict-vectors`, `G2-high-coverage-clause`, `G3-pilot-interim-confirmation-vectors`, `M1-tie-weight-stub`, `M2-run-resampling-stub`, `M3-interval-level-stub`, `M4-cp-normal-stub`, `L1-locked-constants-read`, `R1-roster-complete`
- `control_count`: `20`
- `registered_surfaces` (2): `docs/confidence-independent-preregistration.md`, `tests/confidence-independent/prereg.json`
- `disclosed_bounds_anchors` (3): `it makes no model call and runs no live agent`, `a pass proves the statistics compute as locked, not that any candidate works`, `the seeded reference is not hand-worked`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/conf-eval.py --self-test
```

CI job: `conf-eval`
<!-- END GENERATED:HOW-TO-RUN -->
