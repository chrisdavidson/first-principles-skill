# First Principles

[![Validation](https://github.com/chrisdavidson/first-principles-skill/actions/workflows/validation.yml/badge.svg)](https://github.com/chrisdavidson/first-principles-skill/actions/workflows/validation.yml) [![License](https://img.shields.io/badge/license-MIT-green)](./LICENSE)

A Claude Code plugin that works a problem out from facts instead of from what is usual or from what
the request presumes. It has two commands:

| Command | Use it to | How it runs |
|---|---|---|
| `/first-principles:check <what to check>` | Find mistakes in a document, test a claim, or work out a figure from data | Opus writes a short plan, Haiku does the work, and a script checks that the arithmetic adds up |
| `/first-principles:decide <the decision>` | Get advice on a decision, or on why something keeps going wrong | Opus does all of it |

Both save a report you can act on in five minutes to `.first-principles/analysis-<UTC timestamp>.md` in
the current folder. If
[pandoc](https://pandoc.org/installing.html) and [typst](https://github.com/typst/typst#installation) are
installed, a PDF is saved beside it. Add `.first-principles/` to `.gitignore` if you do not want reports tracked.
Neither command starts unless you type it.

## Install

```text
/plugin marketplace add chrisdavidson/first-principles-skill
/plugin install first-principles@first-principles-skill
```

You need `python3` on your path. It runs the arithmetic check and the hook that saves `decide`'s
reply. For PDFs you also need `pandoc` and `typst`. Without them you still get the Markdown report.

## Upgrading from 9.x

Version 10 replaces the old plugin, and the old commands are gone. Use `decide` or `check` in place
of `/first-principles:first-principles-analysis`.

| In 9.x | In 10.x |
|---|---|
| The five-phase agent, which Claude could start by itself | Removed. Type `check` or `decide` |
| `five-whys` and `fishbone` | Removed. Ask `decide` why it is happening |
| The other eleven technique commands, such as `pre-mortem` | Removed. From 10.1, `decide` asks for the main idea of `pre-mortem`, `trade-off` and `second-order` |
| Reader views (`persona`) | Removed |
| PDF reports | Back in 10.2 in a shorter form, without the cover, contents page, evidence figures, reading guide or index |
| Numbered facts and reasoning chains in the report | Removed. The report is plain prose |

To stay on 9.23.0, install from its tag instead:

```text
/plugin marketplace remove first-principles-skill
/plugin marketplace add chrisdavidson/first-principles-skill#v9.23.0
/plugin install first-principles@first-principles-skill
```

## Does it work?

Version 0.5 of this design was compared with 9.23.0 on 16 new problems in December 2026. The pass
rule was fixed before the first run.

- **Eight decisions.** Judges who were not told which version wrote which answer preferred the new
  one on all eight, in 32 of 32 votes. It cost $0.27 a run on average against $1.57, with a median
  time of 48 seconds against 290.
- **Eight checking tasks with known answers.** Both versions got every one right. The new one cost
  $0.04 a run on average against $1.13.

What this does not show: the two versions usually gave the same advice, and 9.23.0 often set out
stronger evidence for it. The checking tasks were too easy to separate them, and a plain prompt also
got all eight right, so there is no evidence yet that `check` is more accurate than just asking. The
judges were Claude models, and eight decisions is a small sample.

Version 10.1 adds one sentence to `decide`. In the same kind of blind test it was preferred to 10.0 on
6 of 8 new decisions, the fewest that would have kept it, in 26 of 32 votes.

## Repository

- `first-principles/` is the plugin. Edit it directly; nothing is generated.
- `docs/` is the record of 9.x and earlier. It describes the old plugin, and some of its links and
  commands only work at the
  [`v9.23.0` tag](https://github.com/chrisdavidson/first-principles-skill/tree/v9.23.0), which also has
  the old tests and their recorded runs.

See [CONTRIBUTING.md](CONTRIBUTING.md) to work on it and [CHANGELOG.md](CHANGELOG.md) for history.

## License

MIT. See [LICENSE](./LICENSE).
