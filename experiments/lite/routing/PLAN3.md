# Routing test (written before any run)
Question: can one model decide and another do, and beat simply using one model for everything?

Cases: the 4 hard data puzzles (U01 U03 U08 V3, 8 stored Haiku runs each) and every other screened case (1 stored Haiku run each).
Ways tested:
1. **Choose first.** Haiku or Opus reads only the question and the first 40 lines of each file, and picks Haiku or Sonnet.
2. **Check after.** Sonnet or Opus reads the same plus Haiku's finished answer and gives the chance it is right. Under 80 of 100 goes to Sonnet.
3. **Plan, then do.** Opus writes a short plan from the question and the first 40 lines; Haiku does the work. 8 new runs per hard puzzle.
Compared with: always plain Haiku, always plain Sonnet (stored runs).
A way is worth building if on the hard puzzles it gets at least 26 of 32 right (within 3 of plain Sonnet's 29) and costs less per run than always using Sonnet, over hard and easy cases together and on the hard ones alone. For ways 1 and 2, an escalated run counts as that case's stored Sonnet success rate.
Folder rule (lite 0.3.0): the 3 private chapters, 8 runs each, count runs naming a place outside their folder (0.2.0: 14 of 24). Fixed if 2 or fewer.
Lite 0.3.0 must also not get worse on the hard puzzles: 8 runs each (0.2.0: 22 of 32); 18 or fewer counts as worse.
Limits: I designed the puzzles; few cases; routing by model only, not by plugin; judges see file samples, not whole files.

## Added after the first results, before the runs below
Plan-then-do got 32 of 32, so two follow-ups:
A. Haiku writes the plan instead of Opus (same prompt, 8 runs per hard puzzle). Tells us whether the stronger planner matters.
B. The 3 private chapters, 8 runs each: Opus reads the chapter and writes a plan of at most 200 words, Haiku does the review. Marked as before, twice.
   Helps if it catches the main mistake more often than plain Haiku's 11 of 24 with p < 0.05 (permutation test within chapter). Plain Sonnet's 8 of 9 is shown for context.
