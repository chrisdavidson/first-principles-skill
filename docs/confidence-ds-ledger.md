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
| `inputs.<id>.type` | string or null | assumptions only | `physical law`, `current constraint`, `convention`, `untested belief`, matched after the type rule below; null or any other string counts as untested belief and is counted in `unknown_type` |
| `chains` | object | yes | chain id → `{cites?, steps?}`; ids such as `C1` |
| `chains.<id>.cites` | list of strings | no (default empty) | input ids and chain ids the chain cites |
| `chains.<id>.steps` | list of objects | no (default empty) | the chain's steps; a chain needs at least one cite or one step |
| `steps[].id` | string | yes | `C<n>.<k>`, step k of chain n |
| `steps[].kind` | string | yes | `judged` or `arithmetic` |
| `steps[].rating` | string or null | judged only | `SUPPORTS`, `DOES-NOT-SUPPORT`, `UNDECIDABLE`, or null for unrated (see the note below) |
| `steps[].expr` | string | arithmetic only | the computation as written, recomputed by the calculator |
| `steps[].claimed` | number | arithmetic only | the value the analysis wrote for `expr` |
| `conclusion` | object | yes | `{rests_on, open_rivals}` |
| `conclusion.rests_on` | list of strings | yes | chain ids the conclusion rests on; must be non-empty |
| `conclusion.open_rivals` | integer ≥ 0 | yes | rival conclusions left open |
| `panel` | list of objects | no | reviewer mass functions `{holds, fails, dont_know}`, each summing to 1 |
| `provenance` | any | no | free-form; ignored by the calculator |

**Ids.** Every id (input keys, chain keys, `cites`, `rests_on` and step ids) is read with one
trailing `?` removed, so `GT-5?`, the output template's mark for an unverified ground truth, and
`GT-5` are the same input. When two keys of one object differ only by that `?`, the key that sorts
first (`GT-5`) is used.

**Assumption type rule.** The type is lowercased, stripped, cut at the first `(` and stripped
again, then matched exactly against the four type names: `Physical law (Fourier)` is a physical
law, `physical_law` and `convention — analogy` are not. An assumption whose type does not match,
null included, takes the untested-belief mass and is counted in `unknown_type`.

**A rating of null means "not rated by design".** A producer whose rater failed, or whose rater
output did not parse, must write `UNDECIDABLE` for every step of that run, as §7 of the
pre-registration requires. The calculator cannot tell a failed rating written as null from an
unrated step, and scores both as `mass.judged_unrated`.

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

The conclusion's mass is the §5 conjunction over the set of leaf inputs and steps reachable from
`rests_on` through chain citations, each distinct id counted once: an input cited by two chains,
a chain both in `rests_on` and cited by another, and an id repeated in one list each count once.
Dempster's rule then combines the conclusion with each open rival in turn, and finally with the
panel if one is present.

## Arithmetic steps

`expr` may contain only numbers, `+`, `-`, `*`, `/`, `**`, unary minus and parentheses; `×`, `÷`
and the minus sign `−` (U+2212) are read as `*`, `/` and `-`. It is parsed into a syntax tree and
walked against that whitelist; it is never executed. Names, calls,
attributes, strings, booleans, complex numbers, an expression over 1000 characters, division by
zero, overflow and a non-finite result are all parse failures. A step recomputes when the value
and `claimed` agree within the relative tolerance `arithmetic.tolerance_rel`, taken against
`abs(claimed)` or the floor `arithmetic.tolerance_floor`, whichever is larger, as §5 of the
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
  - `malformed`: the ledger does not have the shape above. This includes invalid JSON or an
    unreadable file (the record then takes the file name's stem as its `run_id`), a missing
    `run_id` or `conclusion`, a kind or rating outside the listed values, a panel member that is not
    a valid mass function, a chain the conclusion reaches with neither cites nor steps, or any
    unexpected error while evaluating that one ledger. One such ledger never ends a batch.
  - `no_rests_on`: `conclusion.rests_on` is empty.
  - `cycle`: a chain the conclusion reaches cites itself, directly or through other chains.
- **Unreachable defects.** An empty chain, or a chain on a cycle, that the conclusion does not
  reach does not drop the run; each such chain is counted in `unreachable_defects`.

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
| `band` | `HIGH`, `MEDIUM` or `LOW` by the `band.*` leaves, Belief and K rounded to `band.compare_decimals` first |
| `most_valuable` | `{id, belief_after}`: among the inputs and steps the ledger defines, the one whose replacement by `most_valuable_check.replacement` raises Belief most; a replacement that lowers Belief is never chosen, a tie (including a tie at no change) goes by the §5 order (GT, then A, then steps), and the field is null when every candidate would lower Belief |
| `dropped` | null, or the drop reason |
| `counts` | `{unknown_ids, unknown_type, unreachable_defects, arithmetic_mismatch, parse_fail}` |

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
{"band": "MEDIUM", "belief": 0.5955882352941178, "counts": {"arithmetic_mismatch": 0, "parse_fail": 0, "unknown_ids": 0, "unknown_type": 0, "unreachable_defects": 0}, "dropped": null, "k": 0.12960000000000005, "most_valuable": {"belief_after": 0.682744088035589, "id": "GT-2"}, "plausibility": 0.9191176470588236, "run_id": "example-1"}
```
