# Lite 0.4.0 against Opus alone (written before the runs)
Lite 0.4.0: the skill runs on Haiku, asks an Opus planner for a plan, does the work, runs the checker. Opus alone: the one-paragraph prompt on Opus.
Both start with the session on Opus. Every run is boxed: it cannot see the vault, the projects or any other run.
Sets: 4 hard puzzles, 4 runs each; 3 private chapters, 6 runs each; 8 decision questions (O1-O4, Q1-Q4), 2 runs each.
Measures: puzzles right (of 16); main mistake caught (of 18, marked twice, first counts); decisions: planned points made on O1-O4 (of 32), and which of each pair a blind judge would rather act on (16 pairs, Opus and Sonnet judging, both orders).
Decision rule. Lite is worth releasing over "just use Opus" if it costs at most half as much per run overall AND is at most 2 behind on puzzles, at most 3 behind on chapters, and wins at least 40% of decision preferences.
Limits: too few runs to prove the two equal; puzzles and chapters were already used to pick this design; decision questions have no known outcomes; judges may favour a style.
