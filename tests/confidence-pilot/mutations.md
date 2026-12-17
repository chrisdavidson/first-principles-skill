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

## scripts/conf-pilot-stop.py

V1 carries one vector of its own, `spent_differs` (80 runs, 32 wrong in 22 problems, 200 runs
spent, expected stop), beside the locked pilot vectors: every locked vector spends exactly its own
runs, so without it mutation 4 below could not turn V1 red.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| V2 | pilot_counts: wrong-bearing problems counted as wrong runs (`len(wrong)`) | V1, V2 | 1 | 0 |
| V3 | pilot_counts: abandoned entries left out of n_runs | V3 | 1 | 0 |
| V4 | pilot_counts: void entries added to n_runs | V4 | 1 | 0 |
| V1 | pilot_counts: runs spent read as the pilot's own finished entries instead of runs_spent_total | V1, V4 | 1 | 0 |
| V7 | project_cost: averages every completed entry instead of the first three by order | V7 | 1 | 0 |
| R1 | self_test: the V6 control call removed | R1 | 1 | 0 |

## scripts/conf-pilot.py

Mutation 6 was first tried as removing `th.start()`; that crashed the self-test (joining a thread
never started) rather than turning a control red, so it was redone as the row below, which
disables the watcher's poll while keeping the thread.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| K1 | Counter.take: never refuses (`if False:`) | K1 | 1 | 0 |
| A1 | build_env: `FP_REVIEW=on` no longer set | A1 | 1 | 0 |
| A1 | BG_WAIT_CEILING_MS set to `"0"` | A1 | 1 | 0 |
| V2 | classify: a background-wait cut-off classified complete | V2 | 1 | 0 |
| V1 | Counter.finish: a usage-limit void refunded to the counter | V1 | 1 | 0 |
| N1 | launch: the watcher thread's snapshot poll removed (only the final poll after exit remains) | N1, C2 | 1 | 0 |
| P1 | ordered_entries: problem-major order instead of round-major | P1 | 1 | 0 |
| F1 | cmd_run: preflight skipped (`bad = []`) | F1 | 1 | 0 |
| R1 | self_test: the S2 control call removed | R1 | 1 | 0 |

## Registration

Same procedure, with the registration's own checkers as the command.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| REG-GUARD | `.github/workflows/validation.yml`: the `conf-pilot-score (CONF-PILOT-SET)` job deleted; `python3 scripts/check-registration.py` | REG-GUARD (battery gate with no CI job) | 1 | 0 |
| CONF-SURFACE | `scripts/_gate_registry.py`: the CONF-PILOT-SET entry deleted without regenerating; `python3 scripts/gen-gate-docs.py --check` | CONF-SURFACE | 1 | 0 |

## Amendment A-4 re-run (harder problem set)

The set was replaced under amendment A-4, so the mutations that touch the problem set or the
path-B re-derivation table were run again on the new files. Same procedure as above: a clean copy of
each file in a `mktemp -d` directory outside the repository, one real edit, the self-test (or
`--check`) with its exit code recorded, the file restored from the clean copy, `cmp` byte-identical,
and the command run again. The K1 rows use re-derivation functions that exist in the new set.

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| P2, K3 | `scripts/conf-pilot-score.py` within_tolerance: the relative tolerance multiplied by 10 | K3, P2, P3 | 1 | 0 |
| X1 | read_final: the Answer-section search removed (`ans = None`) | X1 | 1 | 0 |
| X1 | _parse_line: categorical normalisation removed | K2, K3, P1, X1 | 1 | 0 |
| K1 | REDERIVE `_rd_flight`: the daylight-saving shift removed (`return guess`) | K1 | 1 | 0 |
| K1 | REDERIVE `_rd_gauge`: the kelvin offset 273.15 replaced by 273 | K1 | 1 | 0 |
| K1 | REDERIVE `_rd_median`: the odd-length index moved by one | K1 | 1 | 0 |
| K5 | key_mismatches: the stored key compared with itself | K5 | 1 | 0 |
| X2 | score_text: a reading that is not OK scored WRONG instead of INVALID | X1, X2 | 1 | 0 |
| R1 | self_test: the P3 control call removed | R1 | 1 | 0 |
| K0 | `scripts/conf-pilot-build-problems.py` cutting_bars: the bar count divides by one more piece per bar; `conf-pilot-build-problems.py --check` and the scorer self-test | `--check` DRIFT, scorer K0 | 1 | 0 |
| K3, P3 | builder PS-32 premise: the stated latent heat changed from 0 to 330 and `--write` run; builder INVARIANT (premise-accepted answer too close to the key) and the scorer self-test | builder invariant, scorer K0, K3, P3 | 1 | 0 |

The signals, stop and driver mutations above do not touch the set and were not repeated.
