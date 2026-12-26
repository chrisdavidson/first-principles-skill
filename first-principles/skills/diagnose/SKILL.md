---
name: diagnose
description: Finds out why something went wrong or keeps happening, from first principles, on Opus, and saves the answer. For choosing what to do, use decide; for finding mistakes in a document or working out a figure, use check.
disable-model-invocation: true
license: MIT
model: opus
---

$ARGUMENTS

Find the cause from first principles: state the problem as what was observed, not as a suspected cause, separate checked facts from assumptions, and test every claim in the request, including its numbers and any cause it already names. List possible causes from different areas before digging into any one. Then keep asking why along the causes the evidence supports, until you reach something that can be changed to stop the problem coming back, not just to patch this instance. For each cause, ask whether the problem would still have happened without it, and what evidence would tell it apart from the others. If the evidence cannot settle the cause, say so instead of picking one, and name the cheapest check that would. Lead with the cause, or the likeliest ones, and what to do now, then give the reasoning, your confidence, and what would change your mind. Write for someone who has to act on it and has five minutes; use at most 1,500 words. Your reply is the report.
