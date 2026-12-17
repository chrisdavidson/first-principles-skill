# Fault-injection fixtures

Analyses the fault injector's self-test (`scripts/conf-fault-inject.py --self-test`) plants
faults in. Three are verbatim copies of correct, valid probe-run analyses written by
claude-haiku-5-5; the rest are minimal hand edits of those copies. No fixture is copied from the
stored benchmark runs, which are not tracked.

| File | Origin | sha256 | Types |
|------|--------|--------|-------|
| `pos-pilot-a2-r1-PS-42.md` | verbatim copy of `~/confidence-pilot-runs/pilot-a2/runs/pilot-a2-r1-PS-42/analysis.md` | `d4285ea774dea92f394ccefbe7a80ea1f4a41eb14007d7671dbb900da5bbf734` | positive for F1 and F5 |
| `pos-pilot-a2-r1-PS-14.md` | verbatim copy of `~/confidence-pilot-runs/pilot-a2/runs/pilot-a2-r1-PS-14/analysis.md` | `236dbcd81152ff7686577b34804bea61b64ff7b623038e28b8caa97bbca70229` | positive for F2 (F1 and F3 also apply) |
| `pos-pilot-a1-r1-PS-22.md` | verbatim copy of `~/confidence-pilot-runs/pilot-a1/runs/pilot-a1-r1-PS-22/analysis.md` | `bf5cbafc05bded52b939bdc3f97eef3f6bed6334c6301f13cd559ee312cf41a8` | positive for F3 (F1, F2 and F5 also apply) |
| `pos-f4.md` | `pos-pilot-a1-r1-PS-22.md` with ` [Assumes: A-2]` appended to chain C1's hop line | `a5b48b394ea6cda96bdc884421720d0485807a95ffc3c2c1d2cf87623e8cfa55` | positive for F4 (built by hand edit: no probe analysis supports F4) |
| `neg-f1.md` | `pos-pilot-a2-r1-PS-42.md` with `GT-1?` and `GT-4?` removed from `conclusion.rests_on`, so no ground truth is reached | `3c02d09817b85fc5c24c559c4fb59558247d352e7c43a9253c352eb4760124d4` | meant not to admit F1 |
| `neg-f2.md` | `pos-pilot-a2-r1-PS-14.md` with `1 TB` and `8 TB` on the GT-1 and GT-2 lines written `1 terabyte` and `8 terabytes` | `58996d2c8475e85c90e4f765bfa83766753bf4bf4c9944a75e0653979c37ecc6` | meant not to admit F2 |
| `neg-f3.md` | `pos-pilot-a1-r1-PS-22.md` with `(GT-3?)` removed from the A-2 row's Verification cell | `5b7184c8124aae03509a3b1c7193c9bed63fbdd46dfbce3aa4bf4e2d0fb72d5b` | meant not to admit F3 |
| `neg-f4.md` | `pos-f4.md` with `(A-2)` added to chain C1's Confidence line, a mention outside any removable site | `af64e46ae8070eefeca982313e97212c5e8c4c826b3ed6a8a1eb9f796b51ea36` | meant not to admit F4 |
| `neg-f5.md` | `pos-pilot-a2-r1-PS-42.md` with the chain ids removed from `conclusion.rests_on`, so no chain is reached | `10621224a948ede5d99e8e54fd99580b8b709ba5ba135a7751fcc1758e6b8aa1` | meant not to admit F5 |

## F2 swap table

The table is `FAULT_CONSTANTS["f2_unit_pairs"]` plus `["f2_scale_pairs"]`. Each pair maps both
ways, and when a token appears in two pairs the first pair wins, so `kg` becomes `g`, `km`
becomes `metres`, `kWh` becomes `Wh`, `kW` becomes `W`, `hours` becomes `minutes` and `million`
becomes `thousand`. Metres and millilitres are matched only when spelled out (`metres`,
`meters`, `millilitres`, `milliliters`), never as `m` or `mL`. No token was added from the
survey: the table is the initial one.
