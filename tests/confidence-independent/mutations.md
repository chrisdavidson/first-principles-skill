# Reverted real mutations

Each row is a real edit to the named script, followed by a run of its `--self-test` (exit code
recorded), then the file restored from a clean copy saved beforehand and the self-test run again.
No mutation used `git stash`; after the last revert the file was byte-identical to the clean copy.

## scripts/conf-eval.py

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| V1 | auroc: tie weight read as 1 instead of the locked leaf | V1, V2, V3, V4 | 1 | 0 |
| V2 | _boot: each resample draws run indices from the generator instead of resampling problems | V2, V3, V4 | 1 | 0 |
| V4 | load_constants: tails taken as 0.025 and 0.975 | V4, L1 | 1 | 0 |
| U1 | usability: min_bands_used check removed | U1, L1 | 1 | 0 |
| G1 | final_verdict: HIGH-coverage clause removed | G1 | 1 | 0 |
| B1 | c1_band: allowed to return above b0 | B1 | 1 | 0 |
| V5 | clopper_pearson: replaced by a Wald interval | V5 | 1 | 0 |
| R1 | self_test: the M4 control call removed | R1 | 1 | 0 |

## scripts/check-confidence-independent-prereg.py

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| C1, M1 | answer_section: band-token substitution removed | C1, M1 | 1 | 0 |
| F1 | check_b1: numeric comparison skipped | F1 | 1 | 0 |
| E1 | _auroc: ties counted as 1 | E1 | 1 | 0 |
| F1 | check_b1: coverage loop over leaves dropped | F1 | 1 | 0 |
| R1 | self_test: the P1 control call removed | R1 | 1 | 0 |

## Registration

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| REG-GUARD live leg | `.github/workflows/validation.yml`: the `conf-eval (CONF-EVAL)` job deleted; `python3 scripts/check-registration.py` reports the battery gate without a CI job | REG-GUARD | 1 | 0 |
| CONF-SURFACE | `scripts/_gate_registry.py`: the CONF-PREREG2 entry deleted without regenerating; `python3 scripts/gen-gate-docs.py --check` reports a battery gate id with no registry entry | CONF-SURFACE | 1 | 0 |
