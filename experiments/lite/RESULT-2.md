# Second test: rebuilt plugin (v0.2) on harder problems

Run 2026-12-24. Plan, written first: [eval/PLAN2.md](eval/PLAN2.md). Documents: `results/second-test/`.

| Right answers | 9.23.0 | v0.2 | plain prompt |
|---|---|---|---|
| Haiku 5.5 (main result) | 15/32 | **22/32** | 11/32 |
| Sonnet 5.5 | 12/12 | 31/32 | 29/32 |
| Median cost, Haiku / Sonnet | $0.04 / $1.56 | $0.02 / $0.14 | $0.01 / $0.09 |
| Median time, Haiku / Sonnet | 112 s / 541 s | 63 s / 36 s | 36 s / 25 s |

Haiku by case (of 8): U01 5, 8, 3; U03 0, 2, 3; U08 6, 7, 4; V3 4, 5, 1 (9.23.0, v0.2, plain).

**v0.2 beats the plain prompt on Haiku by the rule set in advance (p = 0.009). 9.23.0 does not
(p = 0.42).** On Sonnet no difference is shown. v0.2 against 9.23.0 was not a planned comparison;
`eval/compare.py` prints it.

Readability, v0.2 against the plain prompt: preferred 7 to 9, level by the rule (v0.1 lost 0 to 16).

## Limits

- Four cases, all about noticing a problem in data files, picked from 26 because the plain prompt
  missed them. Most of the 26 were answered correctly every time without the plugin.
- The test does not say which part of v0.2 helps: the instructions, the checker, or both.
- One author wrote the plugin, the prompt and the cases. The plugin was frozen before the cases.
- The p-value treats repeat runs of a case as independent; it does not show the result carries over
  to other kinds of problem.
