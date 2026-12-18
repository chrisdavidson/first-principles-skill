<!-- GENERATED — DO NOT EDIT. Source: shared/spine/references/how-to-read.md. Regenerate via: scripts/sync-content.py --write. -->

# How to Read This Analysis for Business Value

A first-principles analysis is long because it shows its work. This guide says where to look,
and in what order.

## Start at the Answer

Read the `## Answer` block first: in the reader report it is the one-page Executive Summary.
"The question" says what was asked; the "Recommendation", what to do; "Key findings" and "Value
and risks", why and at what cost; the "Band (from §6)", how much is still outstanding (HIGH, MEDIUM or
LOW); "Would change it", what evidence would move it; "Next steps", the actions in order. Each
line names its chain, such as (chain C2), so a doubtful claim can be traced.

## Map to your role

- **Decision owner:** read the Answer, then the "Conclusion", above all its "Recommended approach"
  and "Trade-offs acknowledged".
- **Operator:** read the "Derivation Chains" to see how each step follows from facts, then
  "Abandoned Reasoning" to see which routes were tried and why they fail.
- **Risk and compliance:** read the "Assumptions Table". A row typed `current constraint` holds
  only until something changes, and its verdict says when. A row typed `untested belief` is
  unproven. Then look in the "Ground Truths" for any id written as `GT-N?`: that fact was not
  verified.

A persona view beside the report summarises it for your role; the six sections remain the
source.

## Audit path for high-stakes decisions

Follow one claim back to its evidence:

1. Pick a claim in the "Conclusion" and note the chain it names.
2. Find that chain in the "Derivation Chains" and read each step.
3. Check every ground truth the chain starts from in the "Ground Truths", and whether it carries
   a `?`.
4. Check each assumption the chain marks with `[Assumes: A-N]` against the "Assumptions Table"
   and its verdict.
5. In the working file (analysis-), read the "Self-Audit Gate" verdicts and the structured
   summary at the end of the appendix: how the analysis scored itself.

## What business value looks like here

- **"Success criteria"** in the "Problem Essence": the measurable outcomes that would show the
  problem is solved. Use them as your acceptance test.
- **"expiry conditions"** on `current constraint` rows: the events that should trigger a review.
- **Each "Dead End"** in "Abandoned Reasoning": an option you need not fund again, with the reason
  it fails.
- **"Would change it":** the evidence that would change the recommendation; if it is cheap,
  get it first.

## When to act and when to dig

A HIGH band with no `?`-marked ground truth means the rubric found nothing outstanding. It is not a measured chance that the answer is right, so spot-check the one input you rely on most.
Section 6's `**Pre-check:**` line lists those inputs under `?-marked`; its `Inputs ceiling` only
caps the band, and the `**Confidence:**` line is the band itself.

Otherwise, treat "Would change it" as your evidence plan: gather that evidence before you
commit. A MEDIUM or LOW `**Confidence:**` line names what holds the band down
and what would lift it.
