# CONF-PREREG2: The independent-signals pre-registration is binding, not advisory: the sha256 block of `docs/confidence-independent-preregistration.md` must equal the committed `tests/confidence-independent/prereg.json`, the answer-grouping prompt, the hand-check and the fingerprint of the checker's own reference grouping-input code; every binding-table cell must equal its leaf and every leaf sit in exactly one cell; each pinned prose phrase must appear once with its numbers equal to their leaves, and any other digit-number in running text fails.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (17): `A1-prereg-json-sha`, `B1-tables-equal-json`, `B2-prose-pins`, `B3-no-unpinned-number`, `C1-grouping-prompt-and-input`, `C2-check-prompt-locked`, `L2-pilot-set-locked`, `H1-handcheck-locked`, `D1-population-crosscheck`, `E1-reference-vectors`, `E2-decision-vectors`, `E3-c2-mapping-census-dropped`, `M1-grouping-input-masked`, `P1-grouping-parse`, `F1-locked-constant-mutation`, `G1-auroc-stub-detected`, `R1-roster-complete`
- `control_count`: `17`
- `registered_surfaces` (7): `docs/confidence-independent-preregistration.md`, `scripts/conf-pilot-score.py`, `tests/confidence-independent/c2-check-prompt.txt`, `tests/confidence-independent/grouping-prompt.txt`, `tests/confidence-independent/handcheck.md`, `tests/confidence-independent/prereg.json`, `tests/confidence-pilot/problems.json`
- `disclosed_bounds_anchors` (4): `it makes no model call and runs no live agent`, `a pass proves the numbers are locked, not that any candidate works`, `the stored answers are re-masked only where the local backup exists`, `number words are pinned only where a phrase pins them`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-confidence-independent-prereg.py --self-test
```

CI job: `check-confidence-independent-prereg`
<!-- END GENERATED:HOW-TO-RUN -->
