# Second test (written before any scored run)

**Questions:** does the rebuilt plugin (v0.2, 477 words, frozen in `frozen-v0.2.sha256`) or 9.23.0
get more right than the one-paragraph prompt when the problem is hard enough to get wrong? And is
v0.2 as readable as the prompt's own reports?

**Finding hard cases.** 26 data folders with computed answers were tried by the plain prompt on
Sonnet 5.5 and Haiku 5.5. One was dropped as ambiguous and two were reworded. Most were answered
correctly every time. The four used here are the ones that were missed and are fair:
U01 (staff test orders mixed in), U03 (clock change inside a shift), U08 (a reversed scale nobody
mentions), V3 (a median that ignores unresolved tickets).

**Part A, correctness.** Fresh runs only; screening runs are not counted, because the cases were
picked for the plain prompt failing them. Read by code from the `ANSWER:` line of the final reply.
- Haiku 5.5: 4 cases x 8 runs x 3 arms = 96 runs. **This is the main result**, since Haiku misses
  often enough to show a difference.
- Sonnet 5.5: 8 runs per case for `lite` and `plain`, 3 for `full` because of its cost. Secondary.

**Rule:** an arm beats `plain` on Haiku if it gets more right out of 32 and a two-sided permutation
test within cases gives p < 0.05. Otherwise there is no shown benefit.

**Part B, readability.** Four new decisions, two runs each, Sonnet 5.5, `lite` against `plain`, same
judge and prompt as before, both orders: 16 judgings. v0.1 lost 16-0. `lite` counts as level if it
wins at least 5.

**Limits known in advance:** four cases, all about noticing problems in data; one author; the
smaller model carries the main result.
