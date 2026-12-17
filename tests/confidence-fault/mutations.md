# Fault-injection mutation records

Each row is a reverted real mutation of the named source file: the file was copied aside, mutated, its
self-test run (Mutated: exit code, must be 1), restored from the copy, the self-test run again
(Reverted: exit code, must be 0), and the restored file compared byte for byte with the copy (cmp).
Failing lists the controls the mutated self-test reported as FAIL.

## Injector and verifier (plan 104-02)

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/conf-fault-inject.py` | F1 substitution writes the old value back | P-F1, D1-deterministic, M1-fault-applied | 1 | 0 | identical |
| 2 | `scripts/conf-fault-inject.py` | clean_copy appends one trailing space | K1-clean-unchanged, M2-clean-unaltered | 1 | 0 | identical |
| 3 | `scripts/conf-fault-inject.py` | inject appends an HTML comment carrying the type id | P-F1, P-F2, P-F3, P-F4, P-F5, D1-deterministic, V1-validity-gate, M3-no-label-leak | 1 | 0 | identical |
| 4 | `scripts/conf-fault-inject.py` | the summary splice leaves a trailing comma | P-F3, P-F4, D1-deterministic, M4-summary-parses | 1 | 0 | identical |
| 5 | `scripts/conf-fault-inject.py` | the M3 call removed from the self-test | R1-roster-complete | 1 | 0 | identical |
| 6 | `scripts/conf-fault-verify.py` | the verifier's clean-vs-source comparison replaced by `if False:` | X-CLEAN-ALTERED | 1 | 0 | identical |

## Pre-registration checker (plan 104-04)

Each mutation edits the checker (or, for row 8, prereg.json) in place, runs `python3 scripts/check-confidence-fault-prereg.py --self-test`, restores the file from a copy, runs it again and compares the bytes.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/check-confidence-fault-prereg.py` | A1's comparison always passes | F1-locked-constant-mutation | 1 | 0 | identical |
| 2 | `scripts/check-confidence-fault-prereg.py` | L1 skips the delivery-guard hash | L1-locked-files | 1 | 0 | identical |
| 3 | `scripts/check-confidence-fault-prereg.py` | K1 compares the injector table with itself | K1-constants-agree | 1 | 0 | identical |
| 4 | `scripts/check-confidence-fault-prereg.py` | the checker's Clopper-Pearson returns (0, 1) | E1-reference-vectors | 1 | 0 | identical |
| 5 | `scripts/check-confidence-fault-prereg.py` | the pass rule drops the false-alarm clause | E2-decision-vectors | 1 | 0 | identical |
| 6 | `scripts/check-confidence-fault-prereg.py` | the pass rule uses reading (a) for clause 4 | E2-decision-vectors | 1 | 0 | identical |
| 7 | `scripts/check-confidence-fault-prereg.py` | the R1 call removed | R1-roster-complete | 1 | 0 | identical |
| 8 | `tests/confidence-fault/prereg.json` | one byte of prereg.json edited in place | A1-prereg-json-sha, B1-tables-equal-json, B2-prose-pins | 1 | 0 | identical |

## Selection and wrappers (plan 104-05)

Each mutation edits `scripts/conf-fault.py` in place, runs `python3 scripts/conf-fault.py --self-test`, restores the file from a copy, runs it again and compares the bytes. Every checker call in the self-test goes to a Python stub; no binary is launched.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/conf-fault.py` | reviewer_flag ignores BAND | W1-flag-rule | 1 | 0 | identical |
| 2 | `scripts/conf-fault.py` | ARITHMETIC WRONG no longer flags (ruling O-1) | W1-flag-rule, W2-review-votes | 1 | 0 | identical |
| 3 | `scripts/conf-fault.py` | review_item counts a missing vote as a flag | W2-review-votes | 1 | 0 | identical |
| 4 | `scripts/conf-fault.py` | select stops minimising the same-problem count | S1-selection-rule | 1 | 0 | identical |
| 5 | `scripts/conf-fault.py` | leak_problems skips the review prompt | L1-leak-control | 1 | 0 | identical |
| 6 | `scripts/conf-fault.py` | the R1 call removed | R1-roster-complete | 1 | 0 | identical |

## Runner and evaluation (plan 104-06)

Each mutation edits `scripts/conf-fault.py` in place, runs `python3 scripts/conf-fault.py --self-test`, restores the file from a copy, runs it again and compares the bytes. The runner controls call a stub `claude` binary only; X1 asserts every logged argv[0] is the stub.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/conf-fault.py` | Counter.take never refuses | E2-cap-refuses | 1 | 0 | identical |
| 2 | `scripts/conf-fault.py` | the main-stage gate removed | E5-main-gate | 1 | 0 | identical |
| 3 | `scripts/conf-fault.py` | preflight skips the delivery-guard hash | E6-preflight | 1 | 0 | identical |
| 4 | `scripts/conf-fault.py` | smoke-report ignores the flag-none rule | E7-smoke-report | 1 | 0 | identical |
| 5 | `scripts/conf-fault.py` | separation counts ties as 1 | V1-reference-vectors | 1 | 0 | identical |
| 6 | `scripts/conf-fault.py` | clause 4 switched to reading (a) | V2-decision-vectors | 1 | 0 | identical |
| 7 | `scripts/conf-fault.py` | dropped pairs counted as not flagged instead of dropped | V3-evaluate | 1 | 0 | identical |
| 8 | `scripts/conf-fault.py` | the stub argv[0] assertion removed | X1-stub-only | 1 | 0 | identical |

## Amendment A-1 (plan 104-07)

Row 1 edits the injector and runs `python3 scripts/conf-fault.py --self-test` (CONF-FAULT runs the injector and verifier self-tests as control X2); rows 2 and 3 edit the checker and run `python3 scripts/check-confidence-fault-prereg.py --self-test`. Each file is restored from a copy and the self-test re-run.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/conf-fault-inject.py` | an injector control made to fail (clean_copy appends a space); read through CONF-FAULT | E6-preflight, X2-companion-self-tests | 1 | 0 | identical |
| 2 | `scripts/check-confidence-fault-prereg.py` | L2's comparison made `if False:` | L2-driver-and-selection-locked | 1 | 0 | identical |
| 3 | `scripts/check-confidence-fault-prereg.py` | the L2 call removed | R1-roster-complete | 1 | 0 | identical |

## Registration (plan 104-07)

Row 1 runs `python3 scripts/check-registration.py`; row 2 runs `python3 scripts/gen-gate-docs.py --check`. Each file is restored from a copy and the command re-run.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `.github/workflows/validation.yml` | the CONF-FAULT CI job deleted (REG-GUARD) | check-registration: battery gate CONF-FAULT has no CI job | 1 | 0 | identical |
| 2 | `scripts/_gate_registry.py` | the CONF-PREREG3 registry entry deleted (CONF-SURFACE) | gen-gate-docs --check D-01: battery registers CONF-PREREG3 with no registry entry | 1 | 0 | identical |

## Amendment A-2 (v9.25.1)

Rows 1 and 2 edit `tests/confidence-fault/prereg.json` in place and run `python3 scripts/check-confidence-fault-prereg.py --self-test`; row 3 edits `scripts/conf-fault.py` and runs `python3 scripts/conf-fault.py --self-test` (E6 fails too because the driver's own hash no longer matches its lock); row 4 edits the checker and runs its own self-test. Each file is restored from a copy and the self-test re-run.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `tests/confidence-fault/prereg.json` | the C2 limit reverted from 10 to 6 | A1-prereg-json-sha, B1-tables-equal-json, B2-prose-pins, E2-decision-vectors | 1 | 0 | identical |
| 2 | `tests/confidence-fault/prereg.json` | C3's limit loosened from 6 to 7 | A1-prereg-json-sha, B1-tables-equal-json, B2-prose-pins, E2-decision-vectors | 1 | 0 | identical |
| 3 | `scripts/conf-fault.py` | verdict applies C3's limit to every checker | E6-preflight, V2-decision-vectors | 1 | 0 | identical |
| 4 | `scripts/check-confidence-fault-prereg.py` | verdict applies C3's limit to every checker | E2-decision-vectors | 1 | 0 | identical |

## Amendment A-3 (v9.25.2)

Rows 1 to 8 edit `scripts/conf-fault.py` in place and run `python3 scripts/conf-fault.py --self-test`; rows 9 to 11 edit `scripts/check-confidence-fault-prereg.py` and run its own self-test. Each file is restored from a copy and the self-test re-run. E6 fails in rows 1 to 8 as well because the driver's own hash no longer matches its lock; the named V and E5 controls are the ones that catch the mutation itself. Every call in the self-tests goes to a Python stub.

| # | File | Mutation | Failing | Mutated | Reverted | cmp |
|---|------|----------|---------|---------|----------|-----|
| 1 | `scripts/conf-fault.py` | the pair-detected comparison flipped to at-least (ties count as detected) in pair_outcome | E6-preflight, V1-reference-vectors, V3-evaluate | 1 | 0 | identical |
| 2 | `scripts/conf-fault.py` | evaluate counts ties as detected | E6-preflight, V3-evaluate | 1 | 0 | identical |
| 3 | `scripts/conf-fault.py` | verdict swaps detected and reversed in the reversed-rate clause | E6-preflight, V2-decision-vectors | 1 | 0 | identical |
| 4 | `scripts/conf-fault.py` | evaluate computes the reversed rate from the detected count | E6-preflight, V3-evaluate | 1 | 0 | identical |
| 5 | `scripts/conf-fault.py` | the Haiku-difference clause dropped from the pass rule | E6-preflight, V2-decision-vectors | 1 | 0 | identical |
| 6 | `scripts/conf-fault.py` | the superseded absolute pass rule restored as the verdict | E6-preflight, V2-decision-vectors | 1 | 0 | identical |
| 7 | `scripts/conf-fault.py` | the main gate accepts without the smoke-accepted leaf | E5-main-gate, E6-preflight | 1 | 0 | identical |
| 8 | `scripts/conf-fault.py` | the main gate accepts with the ceiling unset | E5-main-gate, E6-preflight | 1 | 0 | identical |
| 9 | `scripts/check-confidence-fault-prereg.py` | the checker classifies ties as detected | E1-reference-vectors | 1 | 0 | identical |
| 10 | `scripts/check-confidence-fault-prereg.py` | the checker restores the absolute pass rule as the verdict | E2-decision-vectors | 1 | 0 | identical |
| 11 | `scripts/check-confidence-fault-prereg.py` | the checker drops the Haiku-difference clause | E2-decision-vectors | 1 | 0 | identical |
