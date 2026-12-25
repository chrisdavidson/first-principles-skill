# Routing: one model decides, another does
Hard data puzzles, right of 32, with mean cost per run:
always Haiku 11, $0.009 | always Sonnet 29, $0.097 | Haiku or Opus chooses first 29, $0.098 / $0.127 (nearly everything sent to Sonnet)
Sonnet checks after 29, $0.130 | Opus checks after 29.6, $0.123 | **Opus plans, Haiku does 32, $0.031** | Haiku plans, Haiku does 13
Over hard and easy together (58 runs): always Sonnet 54.8, $0.093; Opus checks after 55.4, $0.101. Plan-then-do was not run on the easy cases.
Only plan-then-do met the hard-puzzle part of the rule in PLAN3.md. No plan contained the answer.
Opus's stated chance separated all 36 right from all 22 wrong Haiku answers.
A private document set gave the same direction: main mistake caught 20 of 24 against 11 for plain Haiku (p = 0.004).
Lite 0.3.0 on the hard puzzles: 24 of 31 (0.2.0: 22 of 32); one run was dropped by the runner. 
Limits: 4 puzzles, chosen because Haiku often fails them; Opus alone and decisions were not tested.
