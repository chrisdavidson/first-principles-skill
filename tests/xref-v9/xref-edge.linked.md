# Edge case C1 fixture

## Answer

The estimate follows from [C1](#c1) and [GT-1](#gt-1), with [SC1](#sc1) met.

## 1. Problem Essence

**Success criteria:**

- <span id="sc1"></span>SC1 — the figure is within a factor of two.
- <span id="sc2"></span>SC2 — every input traces to a ground truth (see [GT-3](#gt-3)).

Undefined mentions stay plain: C99 and SC9. Boundary cases: ABC1, #C1, GT-1x, [C1](#c1)'s, ([GT-2?](#gt-2)).

## 2. Assumptions Table

| ID | Assumption |
|----|------------|
| A1 | [GT-1](#gt-1) holds in the target region. |

## 3. Ground Truths

- <span id="gt-1"></span>**GT-1** The base rate is 4 per hundred. [source](https://example.org/a)
- <span id="gt-2"></span>**GT-2?** The growth rate is unconfirmed.
- <span id="gt-3"></span>**GT-3** The population is 1000. A plain GT-3 mention next to [a link](https://example.org/b) in the same line.

Inline code `GT-1` next to a plain [GT-1](#gt-1) on one line.

## 4. Derivation Chains

### <span id="c1"></span>Conclusion C1: the base figure

Uses [GT-1](#gt-1) and [GT-3](#gt-3) to reach 40.

### <span id="c2"></span>Conclusion C2: builds on [C1](#c1) and [GT-2?](#gt-2)

Scales [C1](#c1) by the growth rate ([GT-2?](#gt-2)).

## 5. Abandoned Reasoning

Dead end: tried [SC2](#sc2) without [GT-3](#gt-3).

## 6. Conclusion

[C1](#c1) and [C2](#c2) support the recommendation.

1. Re-run the check from chain [C1](#c1), then read the log at http://example.org/C1/GT-1/log:

   ```sh
   ./check --chain C1 --gt GT-1
   ```

## Appendix — process output

- **[GT-1](#gt-1)** restated in the appendix.

```text
GT-1 SC1 C1 inside a text fence
```

```json
{"rests_on": ["GT-1", "SC1", "C1"]}
```
