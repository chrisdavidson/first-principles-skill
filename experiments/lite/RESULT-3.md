# Are 9.23.0's worked examples good tests for the small plugin?

**Mostly no.** The plain one-paragraph prompt already makes nearly every point the examples are meant to teach,
so they leave little room to show a benefit. Neither plugin was run here.

**Method.** 13 of the 14 examples (not `self-application`, which is about this repo), using the prompts in
`tests/example-rerun-2/prompts.json`. 49 points to look for (`POINTS` in `eval/examples.py`) were written before any run,
from the examples and `docs/example-rerun-2-reading.md`. Plain prompt only, two runs each on Haiku 5.5 and Sonnet 5.5
(52 runs, $2.63). Opus 5.6 marked each answer, twice: the markings agreed on 194 of 196 points.

| | Points made (first marking) | Without `theoretical-limit-carnot` |
|---|---|---|
| Sonnet 5.5 | 90/98 | 86/90 |
| Haiku 5.5 | 77/98 | 76/90 |

Per point: `results/worked-examples/table.txt`.

**`theoretical-limit-carnot` has a disputed key.** It treats the 565 C salt as a source that stays at 565 C, giving 62.3%.
In the plant it describes the salt cools to 290 C as it gives up heat, and the limit for that stream is
1 - Tc ln(T1/T2)/(T1-T2) = 54.3% at the example's own 316 K condenser. Three of the four plain answers used
that tighter limit as their main ceiling and the fourth showed it, so low marks there are not evidence of worse
answers. The example's 62.3% is a valid upper bound but not the tight one.

**Unfair to 9.23.0's rivals unless changed:** 9.23.0 ships these 14 files and its agent body links to them. Past runs
opened only `self-application`, but a comparison should delete `references/examples/` from the test copy.

**Limits.** Two runs per example and model; one author for the points; an AI marker; the points measure whether known
considerations appear, not whether the advice is good overall. The example prompts are public, so models may have seen them.
