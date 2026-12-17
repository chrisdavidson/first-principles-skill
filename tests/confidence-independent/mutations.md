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

## Amendment A-2 (phase 103)

Same procedure: the clean file copied to a `mktemp -d` directory outside the repository, one real
edit, `python3 scripts/check-confidence-independent-prereg.py --self-test` run (exit recorded), the
file restored from the copy, the self-test run again, and `cmp` of the restored file with the copy
reporting identical each time.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| F1 | check_c2prompt: the `C2_CHECK_PROMPT_SHA256` comparison replaced by `if False:` (the lock-line mutation survives) | F1 | 1 | 0 |
| C2-check-prompt-locked | `_C2_FORBIDDEN_CI` replaced by a pattern that matches nothing; the control's own negative fixture naming "conclusion" goes unflagged | C2-check-prompt-locked | 1 | 0 |
| R1 | self_test: the `C2-check-prompt-locked` control call removed | R1 | 1 | 0 |
| B3 | `_PROSE_PINS`: the `c2.check.cap` pin entry ("at most 6 of them per run") removed | B3 | 1 | 0 |

## Amendment A-3 (phase 103)

Same procedure as Amendment A-2.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| F1 | check_l2: the sha256 comparison of both pilot locks replaced by `if False:` (the lock-line and file-byte mutations survive) | F1 | 1 | 0 |
| R1 | self_test: the `L2-pilot-set-locked` control call removed | R1 | 1 | 0 |
