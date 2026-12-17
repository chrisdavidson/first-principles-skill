# Reverted real mutations

Each row is a real edit to the named script, followed by a run of its `--self-test` (exit code
recorded), then the file restored from a clean copy saved beforehand and the self-test run again.

## scripts/conf-screen.py (plan 01)

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| I2 (key leak) | isolation_check: the forbidden-object string loop (key and label strings) removed | I2 | 1 | 0 |
| I2 (run id) | isolation_check: the run-id check removed | I2 | 1 | 0 |
| K1 (cap removed) | Counter.take: the `if self.count >= self.cap: return False` refusal removed | K1 | 1 | 0 |
| P1 | preflight: the GROUPING_INPUT_SHA256 comparison replaced by `if False:` | P1 | 1 | 0 |
| K2 | cmd_group: the lock opened with `os.O_CREAT \| os.O_WRONLY` (O_EXCL dropped, so an existing lock no longer refuses) | K2 | 1 | 0 |
| T1 | run_record: the attempt limit read as `cfg["max_attempts"] + 1` | T1 | 1 | 0 |
| T2 | run_record: an `ok` reply that does not parse treated as a failed attempt (retried) | T2 | 1 | 0 |
| S1 (wrong siblings) | select_siblings: the skip of a sibling without a readable Answer section removed | S1 | 1 | 0 |
| I3 | DENY_BASENAMES: "baseline-rows.json" removed from the guarded opener's deny list | I3 | 1 | 0 |
| R1 | self_test: the T3-smoke-stop control call removed | R1 | 1 | 0 |

No mutation used `git stash`. After the last revert `cmp scripts/conf-screen.py` against the clean
copy reported no difference, and the self-test exited 0.

## scripts/conf-screen.py (plan 02)

| Control | Mutation (function and the exact change) | Controls failing | Exit mutated | Exit reverted |
|---|---|---|---|---|
| E5 (one-shot) | cmd_score: the refusal when result.json, scores.jsonl or tables.md exists removed | E5 | 1 | 0 |
| E2 (band raised) | c1_for_run: `c1_band(const["HIGH"], a, const)` in place of `c1_band(b0, a, const)` | E1, E2, E3 | 1 | 0 |
| E3 (wrong siblings) | c1_for_run: siblings taken in raw pool order (readable runs of the problem, first k) instead of select_siblings | E1, E3 | 1 | 0 |
| E3 (wrong pass) | cmd_score: pass seeds swapped, so the pass-2 grouping is primary | E1, E3, E4 | 1 | 0 |
| E6 | cmd_score: the C3 count comparison replaced by `if False:` | E6 | 1 | 0 |
| E4 | cmd_score: the no-readable-Answer exclusion replaced by `elif False:` (the run gets agreement from an empty group) | E1, E3, E4 | 1 | 0 |
| E7 (label) | cmd_score: correct read as `answer_correct >= 0.5` | E1, E7 | 1 | 0 |
| E7 (unfinished) | cmd_score: the unfinished-record refusal replaced by `if False:` | E7 | 1 | 0 |
| R1 | self_test: the E9-tables-deterministic control call removed | R1 | 1 | 0 |

No mutation used `git stash`. After the last revert `cmp scripts/conf-screen.py` against the clean
copy reported no difference, and the self-test exited 0.
