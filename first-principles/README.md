# First Principles

A Claude Code plugin with three commands. Type the one that fits the job:

- `/first-principles:check <what to check>`: find mistakes in a document, test a claim, or work out a
  figure from data. Opus writes a short plan, Haiku does the work, and a script checks that the
  arithmetic adds up.
- `/first-principles:decide <the decision>`: advice on a decision. Opus does all of it.
- `/first-principles:diagnose <the problem>`: why something went wrong or keeps happening. Opus does all
  of it.

Each saves its report in `.first-principles/` in the current folder. None starts unless you type it.

`python3` must be on your path. It runs the arithmetic check and the hook that saves the reply from
`decide` and `diagnose`.

To try a local copy: `claude --plugin-dir <path to this folder>`
