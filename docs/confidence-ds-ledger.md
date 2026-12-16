# Evidence ledger format v1

An evidence ledger is the input of `scripts/ds-confidence.py`, the Dempster–Shafer confidence
calculator. It records, for one run, the evidence a conclusion rests on: the inputs (ground truths
and assumptions), the reasoning chains that cite them, each chain's steps, and the conclusion's open
rivals. The phase-97 extractor writes ledgers from stored analyses, and the phase-98 agent schema
writes them directly. The calculator turns each ledger into Belief, Plausibility, the conflict K,
a band and the most valuable check by the rules locked in
[the confidence pre-registration](confidence-ds-preregistration.md) (§4 to §6). Every mass and
threshold comes from `tests/confidence-ds/prereg.json` at runtime. This page therefore names
`prereg.json` leaves and never their values.

## Fields

A ledger is one JSON object per run.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `run_id` | string | yes | identifies the run; copied to the output |
| `inputs` | object | yes | input id → `{kind, type?}`; ids such as `GT-1` or `A-2` |
| `inputs.<id>.kind` | string | yes | `read_at_source`, `user_stated`, `recalled`, `assumption` or `unknown_assumption` |
| `inputs.<id>.type` | string or null | assumptions only | `physical law`, `current constraint`, `convention`, `untested belief`; null or any other string counts as untested belief |
| `chains` | object | yes | chain id → `{cites, steps}`; ids such as `C1` |
| `chains.<id>.cites` | list of strings | no (default empty) | input ids and chain ids the chain cites |
| `chains.<id>.steps` | list of objects | no (default empty) | the chain's steps; a chain needs at least one cite or one step |
| `steps[].id` | string | yes | `C<n>.<k>`, step k of chain n |
| `steps[].kind` | string | yes | `judged` or `arithmetic` |
| `steps[].rating` | string or null | judged only | `SUPPORTS`, `DOES-NOT-SUPPORT`, `UNDECIDABLE`, or null for unrated |
| `steps[].expr` | string | arithmetic only | the computation as written, recomputed by the calculator |
| `steps[].claimed` | number | arithmetic only | the value the analysis wrote for `expr` |
| `conclusion` | object | yes | `{rests_on, open_rivals}` |
| `conclusion.rests_on` | list of strings | yes | chain ids the conclusion rests on; must be non-empty |
| `conclusion.open_rivals` | integer ≥ 0 | yes | rival conclusions left open |
| `panel` | list of objects | no | reviewer mass functions `{holds, fails, dont_know}`, each summing to 1 |
| `provenance` | any | no | free-form; ignored by the calculator |

## Masses

| Ledger entry | `prereg.json` row |
|---|---|
| input `read_at_source`, `user_stated`, `recalled` | `mass.<kind>` |
| input `assumption`, type physical law / current constraint / convention / untested belief | `assumption_mass.physical_law` / `current_constraint` / `convention` / `untested_belief` |
| input `assumption`, type null or unrecognised | `assumption_mass.untested_belief` |
| input `unknown_assumption` | `assumption_mass.id_not_in_table` |
| cited id in neither `inputs` nor `chains` | `assumption_mass.id_not_in_table` |
| judged step, rating null / SUPPORTS / DOES-NOT-SUPPORT / UNDECIDABLE | `mass.judged_unrated` / `judged_supports` / `judged_does_not_support` / `judged_undecidable` |
| arithmetic step that recomputes | `mass.arithmetic_recomputes` |
| arithmetic step that does not recompute or does not parse | `mass.arithmetic_mismatch` |
| each open rival | `mass.open_rival` |

A chain's mass is the §5 conjunction over its cited inputs and cited chains, followed by its steps.
The conclusion is the conjunction over the chains in `rests_on`. Dempster's rule then combines
the conclusion with each open rival in turn, and finally with the panel if one is present.

## Arithmetic steps

`expr` may contain only numbers, `+`, `-`, `*`, `/`, `**`, unary minus and parentheses. It is
parsed into a syntax tree and walked against that whitelist; it is never executed. Names, calls,
attributes, strings, booleans, complex numbers, an expression over 1000 characters, division by
zero, overflow and a non-finite result are all parse failures. A step recomputes when the value
and `claimed` agree within the relative tolerance `arithmetic.tolerance_rel`, as §5 of the
pre-registration states. Otherwise it takes the mismatch mass, which puts mass on fails.

Counts reported per run:

- `arithmetic_mismatch` counts every arithmetic step that took the mismatch mass.
- `parse_fail` counts those whose `expr` failed to parse or evaluate, or whose `claimed` is missing
  or not a number.
- Every parse failure is also a mismatch, so `parse_fail` never exceeds `arithmetic_mismatch`.

## Missing pieces and drops

- **Unknown id.** A cited id (in a chain's `cites` or in `rests_on`) that is in neither `inputs`
  nor `chains` is pure ignorance (`assumption_mass.id_not_in_table`) and is counted once per
  distinct id in `unknown_ids`. An input declared with kind `unknown_assumption` takes the same
  mass but is **not** counted there, because the ledger names it.
- **Drop reasons.** A dropped run carries null figures and zero counts, and is what the
  pre-registration's dropped-run rule (`gates.max_dropped_fraction`) counts.
  - `malformed`: the ledger does not have the shape above. This includes invalid JSON, a missing
    `run_id` or `conclusion`, a kind or rating outside the listed values, a panel member that is not
    a valid mass function, or a chain with neither cites nor steps.
  - `no_rests_on`: `conclusion.rests_on` is empty.
  - `cycle`: a chain cites itself, directly or through other chains.

Only chains reachable from `rests_on` contribute to the conclusion and to the counts.

## Reviewer panel

When `panel` is present and non-empty, its members combine by Denoeux's cautious rule, with a
member that has no don't-know mass first discounted by `cautious.dogmatic_discount`. The combined
panel enters the conclusion by Dempster's rule after the open rivals, and its conflict joins K.
§5 of the pre-registration defines the rule, and Examples 6 and 7 work it by hand. Identical
reviewers count once.

## Output record

One JSON line per ledger, keys sorted, floats unrounded:

| Field | Meaning |
|---|---|
| `run_id` | the ledger's `run_id`, or null if it had none |
| `belief` | m(holds) of the conclusion after every combination |
| `plausibility` | 1 − m(fails) |
| `k` | accumulated conflict, 1 − Π(1 − K_j) over every Dempster step |
| `band` | `HIGH`, `MEDIUM` or `LOW` by the `band.*` leaves |
| `most_valuable` | `{id, belief_after}`: the input or step whose replacement by `most_valuable_check.replacement` raises Belief most; ties go by the §5 order (GT, then A, then steps) |
| `dropped` | null, or the drop reason |
| `counts` | `{unknown_ids, arithmetic_mismatch, parse_fail}` |

## Command line

```sh
python3 scripts/ds-confidence.py LEDGER.json          # one record to stdout
python3 scripts/ds-confidence.py DIR                  # every DIR/*.json, sorted by name
python3 scripts/ds-confidence.py DIR --jsonl OUT      # write the records to OUT
```

The command exits 0 when every ledger produced a record, dropped ones included. It exits 2 on a
missing path or an invalid `prereg.json`.

## Example

Example 1 of §6 as a ledger:

```json
{
  "run_id": "example-1",
  "inputs": {
    "GT-1": {"kind": "read_at_source"},
    "GT-2": {"kind": "user_stated"}
  },
  "chains": {
    "C1": {
      "cites": ["GT-1", "GT-2"],
      "steps": [{"id": "C1.1", "kind": "judged", "rating": null}]
    }
  },
  "conclusion": {"rests_on": ["C1"], "open_rivals": 1}
}
```

Its output line:

```json
{"band": "MEDIUM", "belief": 0.5955882352941178, "counts": {"arithmetic_mismatch": 0, "parse_fail": 0, "unknown_ids": 0}, "dropped": null, "k": 0.12960000000000005, "most_valuable": {"belief_after": 0.682744088035589, "id": "GT-2"}, "plausibility": 0.9191176470588236, "run_id": "example-1"}
```
