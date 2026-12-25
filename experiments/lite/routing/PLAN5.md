# Lite 0.5.0 `decide` against Opus alone (written before the runs)
`decide` runs the same one-paragraph prompt on Opus as a plugin command; code saves the reply. `check` is 0.4.0's skill renamed.
Decisions: the 8 earlier questions (2 `decide` runs each, against the stored Opus-alone runs) and 4 new ones (N1-N4, 2 runs each way). 24 pairs, judged blind by Opus and Sonnet in both orders, 96 votes, same judge prompt as PLAN4.
`decide` passes if it wins at least 40% of votes, saves a report in every run, and costs at most 1.3 times Opus alone. If it fails, drop it.
`check`: the 4 hard puzzles twice each; fewer than 7 of 8 right means the rename broke something.
Limits: a truly equal command would still fail the 40% bar now and then (votes on one pair move together); judges are Claude models; no known outcomes.
