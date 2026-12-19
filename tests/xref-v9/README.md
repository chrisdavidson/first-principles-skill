# xref-v9 fixtures

Working files after the delivery pass that anchors and links ground-truth, success-criterion and
chain ids (agent body, delivery step 8). Used by SUMM-BLOCK, PERSONA-GATE and PROV-ROLLUP to
prove a linked working file reads exactly like its unlinked original.

| Twin | Source |
|------|--------|
| `xref-edge.linked.md` | `xref-edge.md` (hand-written edge cases: undefined ids, `ABC1`, `#C1`, `GT-1x`, `C1's`, a definition carrying a URL link, a duplicate definition, inline code, fenced blocks) |
| `software-systems.linked.md` | `shared/examples/software-systems.md` |
| `personal-general.linked.md` | `shared/examples/personal-general.md` |
| `estimate-fermi.linked.md` | `shared/examples/estimate-fermi.md` |
| `product-business-2.linked.md` | `shared/examples/product-business-2.md` |

## Regeneration

Each twin is the shipped step-8 shell block, run once over a scratch copy of its source. Extract
the first indented `sh` fence after `8. **Link the cross-references` in
`shared/spine/SKILL-body.md`, dedent it, substitute `<path>` with the scratch copy and `<report>`
with the empty string, run it with `sh`, and copy the scratch file to `tests/xref-v9/<slug>.linked.md`.

Generated at HEAD `a5f2d453` plus the uncommitted step 8 text.

Regenerate every twin whenever step 8 changes. SUMM-BLOCK controls XR1 to XR3 require
`strip_xrefs(twin)` to equal its source byte for byte, so a stale twin fails the gate.

## Twin sources

Editing any of the four `shared/examples/*.md` files used as twin sources
(software-systems, personal-general, estimate-fermi, product-business-2) also requires
regenerating its twin here: FIG-GATE control X01 compares fresh step-8 output with each twin byte
for byte, so a stale twin fails it. FIG-GATE (`scripts/check-report-figures.py`) runs the shipped
step 6, 8 and 9 blocks over these fixtures.
