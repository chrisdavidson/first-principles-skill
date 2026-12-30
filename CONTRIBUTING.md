# Contributing

The plugin is the `first-principles/` folder: two skills, one planning agent and one Python hook.
Edit it directly. Nothing is generated.

Before you open a pull request:

```sh
uv run pytest first-principles/hooks          # the hook, the arithmetic checker and the version numbers
claude plugin validate ./first-principles
claude --plugin-dir ./first-principles        # try your change in a session
```

- **Version numbers.** `first-principles/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json` must carry the same version. Installed copies only update when it
  changes, so raise both for any change users should get.
- **Prompt changes.** The tests do not read the prompts. If you change a skill or the planner, say in
  the pull request what you ran and what came out.
- **Claims.** Back a factual claim about the plugin with something that would fail if it were false.

`docs/` is the record of 9.x and earlier. Leave it as it is. The old tests and their recorded runs are at
the `v9.23.0` tag.
