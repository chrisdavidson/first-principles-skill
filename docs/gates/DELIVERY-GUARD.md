# DELIVERY-GUARD: The plugin's one piece of executable code — the SubagentStop delivery guard in `first-principles/hooks/` that refuses the agent's stop, at most twice, until its analysis file is assembled and its reader report exists (backlog 999.196) — is wired and decides right.

<!-- GENERATED:FACTS -->
## Facts

- `control_ids` (18): `P1-live-wiring`, `P2-guard-self-test`, `P3-corpus-verdicts`, `M1-matcher-renamed`, `M2-command-path-missing`, `M3-second-subagentstop-entry`, `M4-guard-always-allows`, `M5-guard-always-blocks`, `M6-corpus-floor`, `P4-review-controls`, `P5-review-wired-end-to-end`, `P6-review-pins-chain-judge`, `M7-review-argv-model-dropped`, `M8-review-single-call`, `M9-review-error-blocks`, `M10-review-stub-always-supports`, `P7-review-opus-author-non-opus`, `M11-review-fixed-pin-chooser`
- `control_count`: `18`
- `registered_surfaces` (2): `first-principles/hooks/delivery-guard.py`, `first-principles/hooks/hooks.json`
- `disclosed_bounds_anchors` (6): `decides delivery from the file on disk, never from the analysis's quality`, `blocks at most twice per run, then lets the stop through`, `whether a blocked agent then delivers is a live reading, never gated`, `the reviewer is a stub offline; whether live reviewers agree or are right is never gated`, `one review round and one review block per run; reviewer failure allows with a disclosure`, `the author's model is read from the transcript; an unread, unknown-family or Opus-and-Sonnet author falls back to the default pin with an independence-unconfirmed disclosure, never a block`
<!-- END GENERATED:FACTS -->

<!-- GENERATED:HOW-TO-RUN -->
## How to run

```sh
python3 scripts/check-delivery-guard.py --self-test
```

CI job: `check-delivery-guard`
<!-- END GENERATED:HOW-TO-RUN -->
