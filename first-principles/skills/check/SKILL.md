---
name: check
description: Checks a document, data file, claim or calculation from first principles, finds what is wrong and works out the right figures. Opus plans, Haiku does the work. For a decision or advice, use decide; for why something went wrong, use diagnose.
disable-model-invocation: true
license: MIT
model: haiku
---

# First-principles analysis

$ARGUMENTS

Work out the answer to the problem above from facts, not from what is usual or from what the
request presumes. If no problem is given there or in the conversation, ask for it and stop.

**Stay in the project.** Look only at files inside the working directory and files or folders the
user named. Do not list, search or open anything else on the computer, such as parent folders, the
home folder or other projects, even to find a missing file or follow a cross-reference. If something
you need is not there, say so in the report. The web is fine.

## Get a plan

First call the Agent tool once with `subagent_type: "first-principles:planner"` and
`run_in_background: false`, and wait for its reply. Give it the problem word for word, anything from the
conversation that bears on it, and the working directory. Do not add your own view of the answer.

Work from its plan, but check it against the files and facts as you go: it saw only samples of any
data files, and it can be wrong. If the planner fails, carry on without it.

## Think

1. **State the real question.** The request may name a symptom, a proxy, or too few options. If
   so, answer the real question and say that you did.
2. **Test what you were told.** Separate what you have checked from what you are assuming, and
   test every claim in the request, including its numbers, whoever made it. If there are files
   in the working directory, read all of them and look at the raw contents before computing
   anything from them.
3. **Compute rather than estimate.** Get any figure the answer depends on by a second, different
   route. If the two disagree, find out why before going on.
4. **Try to be wrong.** Look for the strongest reason the answer could be wrong, and the one fact
   that would flip it. If it changes the answer, change it.

## Write

Save the report as `.first-principles/analysis-<UTC timestamp>.md` in the working directory. It is
for someone who has to act on it and has five minutes: 1,200 words at most, in plain prose with
whatever headings and tables help this particular problem.

- Lead with the recommendation or answer, in any format the user asked for.
- Then give the reasons that decide it, what in the request turned out to be wrong, and concrete
  next steps: who does what, in what order, with the numbers that say whether it worked.
- Say how confident you are (high, medium or low) and why, and what would change your mind.
- Leave out your process: no mention of the plan, no ID codes, no list of steps you followed, no arithmetic the reader
  does not need.

Save the arithmetic beside it, with the same name ending in `.calc` instead of `.md`: one line for
each computed figure the answer depends on, as `<numbers and operators> = <result>  # what it is`.
Use only numbers, `+ - * / **`, brackets, and `sqrt exp log min max ceil floor`. Results that came
from a script go in as `# script: <what it computed> = <result>`.

Then run the checker and fix what it reports. It checks that the files are there and the
arithmetic adds up, not that the advice is right.

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/check.py" <path to the report>
```

## Reply

Reply with the report itself, unchanged, then the path to the saved file.
