# First Principles Thinking — Claude Code Plugin

A Claude Code plugin packaging the 5-phase first-principles methodology as an agent, with
companion thinking techniques loaded on demand rather than carried in every context.

## What this plugin ships

- **One agent** at `agents/first-principles.md` — the methodology spine, all five phases inlined.
- **Eight companion-technique references** under `references/` — Five Whys, fishbone,
  inversion, pre-mortem, trade-off analysis, second-order thinking, estimate, and
  theoretical-limit. The agent loads each on demand when the relevant trigger fires, so a
  technique that is not being used costs no context. Four of them carry a further `-detail.md`
  appendix, loaded only on a named trigger.
- **Two spine references** — `references/output-template.md` (the output document's
  section shape) and `references/validation-rubric.md` (the self-audit gate), plus
  `assumption-taxonomy.md` for within-type assumption subtypes.
- **Fourteen worked examples** under `references/examples/` — spread across
  software/systems, product/business, personal/general, and science/engineering, each showing a
  real dead-end and a complete validation pass. Pulled in when an in-context illustration helps.
- **Slash-invocable skills** under `skills/` — a full-analysis launcher, thirteen
  focused modes (the eight techniques above and five phase skills: identify-essence,
  challenge-assumptions, ground-truths, reason-upward, validate), and the `persona`
  reader-view companion. All are registered slash-only (`disable-model-invocation: true`);
  the agent never auto-routes to them.

## Install

```sh
/plugin marketplace add chrisdavidson/first-principles-skill
/plugin install first-principles@first-principles-skill
```

For a local development install instead:

```bash
claude --plugin-dir ./first-principles
```

## Invoke

```text
@agent-first-principles:first-principles   # auto-routed
/first-principles:first-principles         # explicit
/first-principles:five-whys                # a focused mode, by name
```

Verify with `/doctor` inside Claude Code; the `first-principles` agent should appear in the listing.

Automatic delegation is not reliable in every session — prefer the explicit slash form when it
matters.

**Where the analysis lands.** A full analysis is written to
`.first-principles/analysis-<UTC timestamp>.md` in the working directory, one section at a time,
and the agent's final message points to that file. The file is the analysis: a long analysis can
exceed what one message carries, and writing it once, section by section, keeps it whole. The file
opens with a one-page executive summary (the Answer), then the six sections unchanged, then the working process as a trailing
appendix. Add `.first-principles/` to `.gitignore` if you do not want these files tracked.

**The delivery guard.** The plugin ships one hook, `hooks/hooks.json`, which runs
`hooks/delivery-guard.py` with `python3` whenever the agent tries to finish. If the agent is
about to stop without having written and assembled its analysis file and the reader report —
answering in chat instead, say — the hook sends it back to its procedure, at most twice per run.
It reads only the agent's own transcript and the files it wrote. If `python3` is missing or the
hook errors, it does nothing and the agent finishes as it would have without it.

**The independent review (opt-in).** It is off by default; set `FP_REVIEW=on` in the environment
to turn it on. It costs three model calls per run and has not been measured to improve
correctness. When on, once the analysis is delivered, the same hook sends its sections 1,
3, 4, 5 and 6 — nothing else — to three fresh `claude -p` processes, which run with no tools,
no plugins and no hooks, in parallel. The hook reads the model the agent ran on from its
transcript and chooses the reviewers' model from a different family than every model the agent
used: `claude-opus-5-5` by default and `claude-sonnet-5-5` when the agent ran on Opus. When that
cannot be established (the author's model cannot be read, is of an unknown family, or the run
used both Opus and Sonnet), the reviewers run on `claude-opus-5-5` and the disclosure says
independence is unconfirmed. Where a majority of
the reviewers find a conclusion claim its derivations do not support, a figure that does not
recompute, a stronger rival, a confidence band above what the evidence licenses, or another material objection, the
hook sends the agent back once with those objections to revise or rebut; on its next stop the
reviewers' majority band is a ceiling, and a band left above it is lowered in the analysis and
its reader report with a `**Disclosed:**` paragraph. The review is one round of three calls per
run and adds their time and cost to it; a record lands beside the analysis as
`independent-review-<UTC>.json`. If the reviewers fail, the analysis is delivered unreviewed and
the hook says so. `FP_REVIEW_DISABLE=1` turns the review off even when `FP_REVIEW=on` is set.

**Headless runs (`claude -p`).** Under `claude -p` the launcher can start the agent in the
background, and `claude -p` waits only about 10 minutes (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`,
default 600000) after its last turn before stopping it, so a full analysis can run longer and be
cut off half-written. Set `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` higher, for example `2700000`
(45 minutes), or run the analysis interactively. Do not set it to 0, which waits indefinitely.

## More

- [Getting started](https://github.com/chrisdavidson/first-principles-skill/blob/master/docs/GETTING-STARTED.md)
  — install options, verification, invoking each skill, common issues.
- [Repo README](https://github.com/chrisdavidson/first-principles-skill/blob/master/README.md)
  — what the methodology is and when to reach for it.
- [CHANGELOG](https://github.com/chrisdavidson/first-principles-skill/blob/master/CHANGELOG.md)
  — release history, including the v2.x → v3.0.0 upgrade path.

Links here are absolute on purpose: `docs/` and the repo root are not part of an installed
plugin, so a relative link out of this directory would be dead for anyone who installed rather
than cloned.
