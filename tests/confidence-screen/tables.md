### B0, the agent's own band, run level

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 37 | 0 | 1.0 | 0.905109 to 1.0 |
| MEDIUM | 206 | 8 | 0.962617 | 0.927672 to 0.983725 |
| LOW | 5 | 2 | 0.714286 | 0.290421 to 0.963307 |

### B0, problem level

| Band | Problems | All runs correct | Rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 9 | 9 | 1.0 | 0.663733 to 1.0 |
| MEDIUM | 23 | 20 | 0.869565 | 0.664111 to 0.972248 |
| LOW | 4 | 2 | 0.5 | 0.067586 to 0.932414 |

### C1 by sibling count

| Siblings | Runs | Bands used | Usability | AUROC of C1 | AUROC of B0 on the same runs |
|---|---|---|---|---|---|
| 1 | 258 | 3 | not degenerate | 0.839919 | 0.649597 |
| 2 | 258 | 3 | not degenerate | 0.852823 | 0.649597 |
| 3 | 258 | 3 | not degenerate | 0.840726 | 0.649597 |
| 4 | 258 | 3 | not degenerate | 0.822581 | 0.649597 |

### C1 with 4 siblings, run level

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 35 | 0 | 1.0 | 0.899968 to 1.0 |
| MEDIUM | 125 | 0 | 1.0 | 0.97092 to 1.0 |
| LOW | 88 | 10 | 0.897959 | 0.82034 to 0.949972 |

### C1 with 4 siblings, problem level

| Band | Problems | All runs correct | Rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 8 | 8 | 1.0 | 0.630583 to 1.0 |
| MEDIUM | 14 | 14 | 1.0 | 0.768364 to 1.0 |
| LOW | 10 | 7 | 0.7 | 0.347547 to 0.93326 |

### C3 on the measurable reviewer-on runs (biased subset), run level

| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |
|---|---|---|---|---|
| HIGH | 3 | 0 | 1.0 | 0.292402 to 1.0 |
| MEDIUM | 14 | 0 | 1.0 | 0.768364 to 1.0 |
| LOW | 0 | 0 | n/a | n/a |

### C2 exploratory score (share of reachable inputs graded HIGH)

| Score bin | Runs |
|---|---|
| 0.0-0.1 | 3 |
| 0.1-0.2 | 4 |
| 0.2-0.3 | 17 |
| 0.3-0.4 | 34 |
| 0.4-0.5 | 46 |
| 0.5-0.6 | 73 |
| 0.6-0.7 | 46 |
| 0.7-0.8 | 21 |
| 0.8-0.9 | 13 |
| 0.9-1.0 | 1 |

### Drops

| Reason | Count |
|---|---|
| b0_fallback | 0 |
| c1_problem_excluded | 0 |
| c1_problem_excluded_p2 | 0 |
| c1_runs_in_excluded_problems | 0 |
| c2_no_reachable_inputs | 0 |
| c3_no_record | 0 |
| c3_not_established | 36 |
| c3_record_error | 1 |
| c3_reviewer_file_mismatch | 0 |
| fewer_than_k_1 | 0 |
| fewer_than_k_2 | 0 |
| fewer_than_k_3 | 0 |
| fewer_than_k_4 | 0 |
| manifest_mismatch | 0 |
| no_answer | 0 |
| no_row | 0 |
| no_summary | 4 |
| not_in_manifest | 0 |
| unfinished_at_cap | 0 |
