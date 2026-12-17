# Reverted real mutations

Each row is a real edit to the named script, followed by a run of its `--self-test` (exit code
recorded), then the file restored from a clean copy saved beforehand in a `mktemp -d` directory
outside the repository and the self-test run again. No mutation used `git stash`; after each
revert `cmp` reported the restored file byte-identical to the clean copy.

## scripts/conf-pilot-score.py

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| P2, K3 | within_tolerance: the relative tolerance multiplied by 10 | K3, P2, P3 | 1 | 0 |
| X1 | read_final: the Answer-section search removed (`ans = None`), so the whole document is read first | X1 | 1 | 0 |
| X1 | _parse_line: categorical normalisation removed, the raw value compared with the canonical choice and aliases | X1 | 1 | 0 |
| K1 | REDERIVE `_rd_motor`: divides by 1001 instead of 1000 | K1 | 1 | 0 |
| K5 | key_mismatches: the stored key compared with itself instead of the re-derived key | K5 | 1 | 0 |
| X2 | score_text: a reading that is not OK scored WRONG instead of INVALID | X1, X2 | 1 | 0 |
| R1 | self_test: the P3 control call removed | R1 | 1 | 0 |
