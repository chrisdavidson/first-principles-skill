# First test: v0.1 against 9.23.0

Run 2026-12-24, Sonnet 5.5, 20 runs per arm. Plan and amendments: [eval/PLAN.md](eval/PLAN.md).
Scores: [results/first-test/summary.json](results/first-test/summary.json). Every scored document is in `results/first-test/documents/`.

| | 9.23.0 | lite | plain prompt |
|---|---|---|---|
| Right answer in the chat reply | 12/12 | 12/12 | 12/12 |
| Right answer on the requested line of the saved document | 3/12 | 10/12 | 12/12 |
| Planted flaws found | 32/32 | 32/32 | 32/32 |
| Median cost, short question / decision | $1.09 / $1.97 | $0.07 / $0.09 | $0.05 / $0.07 |
| Median time, short question / decision | 386 s / 783 s | 16 s / 28 s | 12 s / 36 s |
| Median words, short question / decision | 2,781 / 4,982 | 467 / 895 | 554 / 1,072 |

Blind preference, 16 judgings per pairing (8 document pairs, both orders): lite 9, 9.23.0 7;
plain 16, lite 0; plain 16, 9.23.0 0 (this last pairing was added after seeing the others).

**By the rule set in advance, lite matches 9.23.0.** The plain prompt also matches lite, and its
reports were preferred to both.

## Limits

- Everything hit the ceiling on correctness, so this cannot show which arm reasons best on problems
  hard enough to get wrong.
- One author wrote the questions, the small version and the plain prompt.
- The plain prompt is not bare Claude: its one paragraph asks for first-principles reasoning.
- Preference comes from one judge model on four decisions. The 16 judgings are not independent.
- One model. A weaker one may gain more from structure.
- Eight 9.23.0 runs were cut off by a headless time limit and repeated (Amendment 1).
