# Edge case C1 fixture

## Answer

The estimate follows from C1 and GT-1, with SC1 met.

## 1. Problem Essence

**Success criteria:**

- SC1 — the figure is within a factor of two.
- SC2 — every input traces to a ground truth (see GT-3).

Undefined mentions stay plain: C99 and SC9. Boundary cases: ABC1, #C1, GT-1x, C1's, (GT-2?).

## 2. Assumptions Table

| ID | Assumption |
|----|------------|
| A1 | GT-1 holds in the target region. |

## 3. Ground Truths

- **GT-1** The base rate is 4 per hundred. [source](https://example.org/a)
- **GT-2?** The growth rate is unconfirmed.
- **GT-3** The population is 1000. A plain GT-3 mention next to [a link](https://example.org/b) in the same line.

Inline code `GT-1` next to a plain GT-1 on one line.

## 4. Derivation Chains

### Conclusion C1: the base figure

Uses GT-1 and GT-3 to reach 40.

### Conclusion C2: builds on C1 and GT-2?

Scales C1 by the growth rate (GT-2?).

## 5. Abandoned Reasoning

Dead end: tried SC2 without GT-3.

## 6. Conclusion

C1 and C2 support the recommendation.

1. Re-run the check from chain C1, then read the log at http://example.org/C1/GT-1/log:

   ```sh
   ./check --chain C1 --gt GT-1
   ```

## Appendix — process output

- **GT-1** restated in the appendix.

```text
GT-1 SC1 C1 inside a text fence
```

```json
{"rests_on": ["GT-1", "SC1", "C1"]}
```
