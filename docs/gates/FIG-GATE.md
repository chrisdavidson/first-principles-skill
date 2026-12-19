# FIG-GATE: Renders both figures of the typst library in `shared/spine/references/report-figures.md` (the shipped source) against the real-analysis fixture, a two-digit-id worst-case fixture and every worked example's structured-summary block, and asserts through `typst eval 'query(...)'` that drawn edges equal the total of every chain `rests_on` entry, conclusion edges equal `conclusion.rests_on`, the matrix total equals the assumption count, no label overflows its box and every SVG fits the text column.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (25): `P01`, `M01`, `M02`, `M03`, `M04`, `F01`, `F02`, `B01`, `U01`, `U02`, `U03`, `U04`, `U05`, `L01`, `L02`, `L03`, `L04`, `L05`, `X01`, `X02`, `X03`, `X04`, `X05`, `X06`, `X07`
- `control_count`: `25`
- `registered_surfaces` (6): `shared/spine/references/report-figures.md`, `first-principles/references/report-figures.md`, `shared/spine/references/report-layout.md`, `first-principles/references/report-layout.md`, `shared/spine/SKILL-body.md`, `first-principles/agents/first-principles.md`
- `checked_files` (16): `tests/report-figures-v9.17/analysis-20261001T204943Z.json`, `tests/report-figures-v9.17/worst-case-labels.json`, `tests/report-layout-v9.20/report-layout-45f6244a.md`, `shared/examples/product-business-2.md`, `shared/spine/references/how-to-read.md`, `tests/exec-summary-v9/executive-summary-max.md`, `tests/xref-v9/xref-edge.md`, `tests/xref-v9/xref-edge.linked.md`, `shared/examples/software-systems.md`, `tests/xref-v9/software-systems.linked.md`, `shared/examples/personal-general.md`, `tests/xref-v9/personal-general.linked.md`, `shared/examples/estimate-fermi.md`, `tests/xref-v9/estimate-fermi.linked.md`, `shared/examples/product-business-2.md`, `tests/xref-v9/product-business-2.linked.md`
- `locked_constants` (4 entries): `FONTS`, `MAX_WIDTH_PT`, `mutation_anchors`, `xref_mutation_anchors`
- `derived_counts` (4 entries): `example_fixtures`=14, `finding_codes`=16, `mutations`=4, `xref_fixtures`=5
- `disclosed_bounds_anchors` (12): `battery-blocked-decided-by-command-v-not-exit-code`, `counts-read-from-library-metadata-not-svg-geometry`, `executive-summary-one-page-proven-on-one-worst-case-fixture`, `label-fit-proven-to-two-digit-ids`, `markdown-anchors-read-with-pandoc-gfm-html-not-github-or-vscode`, `page-template-proven-to-compile-not-to-look-right`, `pandoc-absent-is-blocked-not-pass`, `requires-noto-sans-or-liberation-sans`, `typst-absent-is-blocked-not-pass`, `visual-legibility-is-inspection-not-gate`, `xref-proven-on-five-fixtures-not-every-live-report`, `xref-step-run-verbatim-from-shipped-body`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-report-figures.py --self-test
```

CI job: `check-report-figures`
<!-- END GENERATED:HOW-TO-RUN -->
