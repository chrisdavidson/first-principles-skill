# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

A Claude Code plugin with two slash-only commands. The whole plugin is `first-principles/`, and it is
edited by hand; nothing is generated.

| File | What it does |
|---|---|
| `skills/check/SKILL.md` | Runs on Haiku. Calls the planner, does the work, writes the report and a `.calc` file |
| `skills/decide/SKILL.md` | A one-paragraph prompt on Opus. The reply is the report |
| `agents/planner.md` | Runs on Opus. Writes the plan for `check` |
| `hooks/check.py` | Checks a report's length, stated confidence and arithmetic. As the Stop hook, sends `check` back at most twice and saves `decide`'s reply |
| `hooks/pdf.py`, `hooks/report.typ` | Make the PDF of a report with pandoc and typst; the Stop hook calls them. `report.typ` is the page design |
| `hooks/test_check.py`, `hooks/test_pdf.py` | Tests for the hook, the checker, the PDF and the version numbers |

## Commands

```sh
uv run pytest first-principles/hooks
claude plugin validate ./first-principles
claude --plugin-dir ./first-principles
```

CI (`.github/workflows/validation.yml`) runs the tests, the manifest check and markdownlint.

## Rules

- **Plugin name.** `check/SKILL.md` and `hooks/check.py` both spell out `first-principles:`. Change
  the name in one place and the planner call or the hook stops working without an error.
- **Versions.** `plugin.json` and `.claude-plugin/marketplace.json` carry the same version. Installs
  update on the version, not on content.
- **The hook must never trap a session.** It allows the stop on any internal error and blocks at most
  twice.
- **Keep it small.** The measured result behind 10.0 is that a short prompt did as well as the large
  9.x method on the problems tested. Add an instruction only with a run that shows it helps.
- **Claims need a falsifier:** a command that fails if the claim is false, not a search showing the
  sentence is present. When a claim is corrected, search for the idea, not only the exact sentence.
- **Reviews.** Mark each finding `product` or `apparatus`, by who the wrong claim would mislead. Only
  product findings block.

## Tests

The only tests are in `first-principles/hooks/`, beside the code they test. They do not read the
prompts, so test a change to a skill or the planner with a real run. When you remove a feature, remove
its tests in the same change: do not keep a test that cannot run or that only checks an old record.

## History

`docs/` is the record of 9.x and earlier. Do not edit it to match the current plugin. What it describes
(`shared/`, `scripts/`, `tests/`, the old agent and skills) is at the `v9.23.0` tag, so its links to
those only work there.
