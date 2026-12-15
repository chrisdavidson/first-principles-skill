# TRACKB-01: Offline controls for the pre-registered agent-vs-unaided comparative harness — the project's first measurement against NOT using its own agent, every prior 'A/B' here having contrasted two versions of the same agent body.

<!-- GENERATED:FACTS -->
## Facts

- `registered_surfaces` (5): `docs/trackb-preregistration.md`, `docs/trackb-neutral-rubric.md`, `tests/trackb-catalog-v9.13.md`, `docs/trackb-2-preregistration.md`, `docs/trackb-3-preregistration.md`
- `control_ids` (37): `C01-rubric-format-neutral`, `C02-rubric-neutralises-format-and-length`, `C03-judge-prompt-no-leak`, `C04-catalog-parses-balanced`, `C05-scoreline-roundtrip`, `C06-malformed-scorelines-rejected`, `C07-permutation-calibrated`, `C08-drift-blocks-noise-sized-effect`, `C09-no-drift-arm-cannot-clear`, `C10-real-effect-does-clear`, `C11-broken-mechanics-inconclusive`, `C12-extraction-integrity`, `C13-prereg-code-agree`, `C14-status-vocabulary`, `C15-transport-bg-wait-fix`, `C16-delegation-stub-rejected`, `C17-status-is-derived-not-asserted`, `C18-plugin-arm-rejects-orchestrator-summary`, `C19-frozen-arm-t-captures-would-void`, `C20-prereg2-code-agree`, `C21-void-cap`, `C22-dispatch-detection`, `C23-arm-isolation`, `C24-delivered-file-accepted`, `C25-spent-protocol-refuses`, `C26-unchanged-is-verbatim`, `C27-limit-stub-false-positive-fixed`, `C28-judge-equal-generator-refused`, `C29-format-tell-pair-fails-blinding`, `C30-length-cap-breach-fails`, `C31-judge-guess-blinding-cap`, `C32-cross-day-drift-threshold`, `C33-human-rating-import`, `C34-trackb3-prompts-no-leak`, `C35-trackb2-design-refused-by-blinding`, `C36-prereg3-code-agree`, `C37-trackb3-record-from-capture`
- `control_count`: `37`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-trackb-comparative.py --self-test
```

CI job: `check-trackb-comparative`
<!-- END GENERATED:HOW-TO-RUN -->
