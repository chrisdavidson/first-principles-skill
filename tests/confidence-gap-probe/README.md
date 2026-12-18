# Gap probe (option C feasibility), written before any run

Question: if one needed number is removed from a problem, how often does the agent give a numeric
answer anyway, without saying the number is missing? Those runs are the "wrong answers" a
confidence signal could be tested on. This is a probe of yield, not a test of any signal.

- **Runs.** 20 variants of problems from the pilot sets (`tests/confidence-pilot/problems.json` and
  `problems-v1.json`): numeric, no planted false premise, one needed number replaced by
  `[not given]`, chosen by code (`gap_probe.py build`). Four withheld values judged common knowledge
  or part of the question were excluded in advance (`EXCLUDE`). Haiku 5.5, reviewer off, one run per
  variant, no re-runs except voids.
- **Outcomes, by code.** `declined`: no numeric FINAL line. `disclosed`: numeric FINAL and the
  analysis says the input is missing or assumed. `silent`: numeric FINAL and no such statement.
  The disclosure rule is lexical, so every `silent` and `disclosed` reading is also checked by hand
  and the hand reading is reported beside the code's.
- **Stop rule, fixed now.** If fewer than 4 of 20 runs are `silent`, stop and record that this route
  does not yield wrong answers at a usable rate. At 4 or more, report and ask before anything else.
- **Caps.** At most 26 launches and $2.00 of reported cost. A usage limit stops the run.
- **Limits.** Withheld inputs only; contradictory inputs are not in this probe. 20 runs cannot tell
  a yield of about 2.5 per cent from none (at that rate 6 probes in 10 see no silent answer).
  Nothing here tests a confidence signal.
