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

## scripts/conf-pilot-signals.py

M1 carries the boundary pair 99.5 / 100.5 (a match under `max`, not under `min`); it was added
before mutation 1 was run, because the planned cases alone could not tell the two apart.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| M1 | values_match: the relative tolerance scaled by `min(abs(a), abs(b))` instead of `max` | M1 | 1 | 0 |
| M2 | c1_for_problem: the band raised by one when agreement is 1, so it can exceed B0 | M2 | 1 | 0 |
| M4 | c1_for_problem: a sibling also counts as matching when the run's value matches the problem's key | M2, M4 | 1 | 0 |
| C1 | c2_inputs: the reachability filter dropped (`reach = list(chains)`) | C1 | 1 | 0 |
| C2 | c2_inputs: the cap ignored (`kept = order`) | C2 | 1 | 0 |
| C3 | leak_check: returns no problem | C3 | 1 | 0 |
| S2 | Counter.take: never refuses (`if False:`) | S2 | 1 | 0 |
| C6 | c2_band: the minimum with B0 removed | C6 | 1 | 0 |
| R1 | self_test: the S5 control call removed | R1 | 1 | 0 |
