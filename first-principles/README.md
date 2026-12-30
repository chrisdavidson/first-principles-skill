# First Principles

A Claude Code plugin with two commands. Type the one that fits the job:

- `/first-principles:check <what to check>`: find mistakes in a document, test a claim, or work out a
  figure from data. Opus writes a short plan, Haiku does the work, and a script checks that the
  arithmetic adds up.
- `/first-principles:decide <the decision>`: advice on a decision, or on why something keeps
  going wrong. Opus does all of it.

Both save the report in `.first-principles/` in the current folder, with a PDF beside it if `pandoc` and
`typst` are installed. Neither starts unless you type it.

`python3` must be on your path. It runs the arithmetic check and the hook that saves `decide`'s reply.

To try a local copy: `claude --plugin-dir <path to this folder>`
