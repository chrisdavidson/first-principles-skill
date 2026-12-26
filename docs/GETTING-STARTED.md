<!-- generated-by: gsd-doc-writer -->
# Getting Started

> **Record of 9.x and earlier.** This describes the plugin that version 10.0 replaced. Some links and
> commands only work at the [`v9.23.0` tag](https://github.com/chrisdavidson/first-principles-skill/tree/v9.23.0).

This guide walks you through installing the first-principles plugin and invoking the agent and companion skills for the first time.

## Prerequisites

- **Claude Code CLI** (required for all users)
- **Python ≥ 3.12 + PyYAML** (required only for contributors editing `shared/` source)

No Node.js, no build step. The plugin is Markdown apart from one small hook, `first-principles/hooks/delivery-guard.py`, which runs under the `python3` already on most systems; without `python3` the hook does nothing and the plugin still works.

## Installation

### Option 1: Plugin marketplace (recommended)

Inside a Claude Code session:

```sh
/plugin marketplace add chrisdavidson/first-principles-skill
/plugin install first-principles@first-principles-skill
```

A marketplace install pins a **version-pinned snapshot** in the plugin cache. Later releases reach
you only when the version number changes — `plugin update` compares versions, not content, and
reports "already at the latest version" when it has not resynced. If you are editing the plugin
rather than only using it, prefer Option 2 and read the install-surface section of
[DEVELOPMENT.md](DEVELOPMENT.md).

### Option 2: Local development install

Clone the repo and point Claude Code at the plugin directory:

```bash
git clone https://github.com/chrisdavidson/first-principles-skill.git
claude --plugin-dir ./first-principles-skill/first-principles
```

For a persistent development install that always reads your working tree — no cache copy, no
version pin — symlink it into the skills directory instead:

```bash
ln -s "$PWD/first-principles-skill/first-principles" ~/.claude/skills/first-principles
```

### Option 3: Project-scoped install

Place the `first-principles/` directory under `.claude/plugins/` inside your project repo. This version-controls the plugin with the codebase so the whole team gets the same agent version.

### Compatibility

This plugin targets Claude Code's plugin-manifest schema (`.claude-plugin/plugin.json`) and is
validated exclusively with the Claude Code CLI (`claude plugin validate`). Other agent runtimes
(Cursor, other CLI agents) are untested and not officially supported.

## Verifying the install

Inside a Claude Code session, run:

```sh
/doctor
```

The `first-principles` agent should appear in the agent listing. If it does not, confirm `claude --plugin-dir` was passed correctly or that the marketplace install completed without errors.

## Invoking the agent

The agent routes automatically when your prompt matches known trigger phrases — you do not need to type a slash command:

- "Analyze from first principles…"
- "Challenge the assumptions behind…"
- "Reason from ground truth about…"
- "Decompose this problem into its foundations…"
- "Stress-test the reasoning behind…"
- "Question the design of…"
- "Evaluate whether a claim or design really works…"

### Automatic delegation is not reliable — use the slash command

The trigger phrases above route to the agent only intermittently. Measured on 2026-07-27, the
agent was reached on roughly **one prompt in seventeen** built from its own documented triggers,
while explicit dispatch worked. See `dispatch-attribution-findings.md` — removed from the tree in the 2026-08-16 docs prune; read it at its last tag with `git show v8.17:docs/dispatch-attribution-findings.md`.

> **Age of this reading, stated rather than left to be discovered.** The one-in-seventeen figure
> is from 2026-07-27 and has not been re-measured since; the agent body, its routing description
> and the shipped skill set have all changed across several releases in the interval. Read it as
> *the last time this was measured*, not as a current rate — the direction of the finding (explicit
> dispatch is reliable, phrase routing is not) is what the advice below rests on, and that
> direction has not been contradicted by any reading since.

**The reliable way to run a full analysis is the slash command:**

```
/first-principles-analysis <your problem statement>
```

It hands the problem to the same agent through an explicit dispatch, so nothing about the
methodology changes — only how the agent is reached. Prefer it over phrasing your request and
hoping the routing fires.

To invoke explicitly by name instead:

```
@agent-first-principles:first-principles
```

## Companion skills

Slash-invocable skills extend the methodology — the full-analysis launcher above, thirteen
focused modes, and the `persona` reader-view companion. Each can be invoked directly:

| Skill | Invocation | When to use |
|-------|-----------|-------------|
| **Full Analysis** | `/first-principles-analysis` | **Run the complete five-phase methodology — the reliable entry point** |
| Identify Essence | `/first-principles:identify-essence` | Strip away implementation details to name the core question |
| Challenge Assumptions | `/first-principles:challenge-assumptions` | Classify and challenge every assumption in play |
| Ground Truths | `/first-principles:ground-truths` | Compile verified facts with stable GT-IDs |
| Reason Upward | `/first-principles:reason-upward` | Build derivation chains from ground truths |
| Validate | `/first-principles:validate` | Adversarial pass over completed chains |
| Five Whys | `/first-principles:five-whys` | Root-cause drill-down (use during Phase 3) |
| Fishbone | `/first-principles:fishbone` | Multi-causal assumption brainstorm (use during Phase 2) |
| Inversion | `/first-principles:inversion` | Failure-enumeration (use during Phase 2) |
| Pre-mortem | `/first-principles:pre-mortem` | Prospective-hindsight failure analysis (use during Phase 5) |
| Trade-off | `/first-principles:trade-off` | Weighted-criteria decision between options (use during Phase 4) |
| Second-order | `/first-principles:second-order` | Downstream-consequence extension (use during Phase 4) |
| Estimate | `/first-principles:estimate` | Order-of-magnitude rebuild from unit factors (use during Phase 4) |
| Theoretical Limit | `/first-principles:theoretical-limit` | Law-permitted-ceiling check on a conventional figure (use during Phase 4) |
| Persona View | `/first-principles:persona <role> [analysis-path]` | Role-specific reader view of a finished analysis, written to a sibling file |

## What the agent produces

A complete first-principles analysis produces a six-section document (the fixed-shape output defined in `shared/spine/references/output-template.md`):

1. **Problem Essence** — the core question stated in one sentence, plus checkable success criteria
2. **Assumptions Table** — every assumption classified by type with a prescribed treatment and verdict
3. **Ground Truths** — verified facts with stable GT-N IDs and source citations
4. **Derivation Chains** — conclusions in the form `GT-N + GT-M → [intermediate] → [conclusion]`
5. **Abandoned Reasoning** — dead ends that were explored and ruled out, so future analysts do not re-explore them
6. **Conclusion** — synthesis of what the chains established, with recommended approach, key insight, trade-offs, and confidence level

All six sections are always present in this fixed order. If a section has no content for a given analysis, the template requires an explicit `Nothing material here — [reason]` note rather than omitting the heading.

The delivered file leads with a short, chain-cited `## Answer` above section 1 — a recommendation, the Conclusion's confidence band, and what would change it — and trails the six sections with a `## Appendix — process output` holding the working process (the self-audit scan, the closure ledger, the Self-Audit Gate's verdict blocks, and the rest) in the order it was produced.

## Common issues

| Symptom | Cause | Fix |
|---------|-------|-----|
| Agent does not appear in `/doctor` | Plugin not installed or wrong path | Re-run install; confirm `first-principles/agents/first-principles.md` exists |
| Companion skills not found | Skills directory not under the plugin root | Confirm `first-principles/skills/` is present |
| Routing not triggering automatically | Trigger phrase not matched | Use explicit invocation `@agent-first-principles:first-principles` |
| `sync-content.py` fails | Python < 3.12 or PyYAML missing | `pip install --user 'pyyaml>=6.0'` or use `uv run scripts/sync-content.py` |

## Next steps

- [Architecture](ARCHITECTURE.md) — how the source-of-truth and generated surfaces relate
- [Configuration](CONFIGURATION.md) — frontmatter fields, skill schema, and gate options
- [Development](DEVELOPMENT.md) — how to edit shared/ and run the sync pipeline
- [Testing](TESTING.md) — validation scripts and routing battery
