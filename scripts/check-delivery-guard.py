#!/usr/bin/env python3
"""DELIVERY-GUARD -- the shipped SubagentStop delivery guard is wired and decides right.

Backlog 999.196. The plugin ships `first-principles/hooks/hooks.json`, which runs
`first-principles/hooks/delivery-guard.py` when the first-principles agent stops,
and refuses the stop (at most twice) until the analysis file is assembled and the
reader report exists. That guard is the only executable code in the plugin, so a
wiring slip -- a matcher that no longer names the agent, a command path that no
longer resolves -- would turn it off with every other gate green. This gate checks:

  1. Wiring: hooks.json's SubagentStop list holds only the guard's entry, its matcher is
     `<plugin.json name>:<agent name from shared/spine/SKILL.meta.yml>`, and its
     command runs `${CLAUDE_PLUGIN_ROOT}/hooks/delivery-guard.py`, which exists.
  2. The shipped guard's own `--self-test` passes, with its capture controls run.
  3. Corpus: the guard's decision on every current-body capture in
     tests/pointer-fix/raw, tests/example-rerun-2/raw and the `new` arm of
     tests/skip-paired/raw equals an independently transcribed verdict table --
     every recorded skip blocked, every delivered run passed.

  4. Independent review (recommendation 3), opt-in with FP_REVIEW=on since
     v9.22: run as a process with the switch unset, the hook never calls the
     reviewer and lets a delivered run stop. With it on, once a run has
     delivered, the guard has the analysis reviewed by REVIEW_K fresh `claude -p`
     processes on the chosen model -- a different family from every model the
     author used, read from the run's transcript, Opus by default -- and acts on the majority.
     Offline, with a stubbed reviewer: the guard's own review controls pass (argv
     carries the chosen model and is isolated, an Opus author gets a non-Opus
     reviewer, an author that cannot be read, is of unknown family or used both Opus and Sonnet falls back to Opus with an unconfirmed-independence disclosure, majority of
     k, fail-safe, a planted unsupported claim blocks, band ceiling, no
     recursion); the hook run as a process against a stub `claude` binary calls it
     k times, each with the chosen `--model`, and blocks on the planted claim; the
     verdict vocabulary and blinding terms equal CHAIN-JUDGE's. P7 runs the hook as
     a process on an Opus-author transcript and requires every `--model` to be
     non-Opus.

Must-fail controls mutate the wiring and stub the guard's decision (always-allow,
always-block), drop `--model` from the reviewer argv, replace the k-reviewer
vote with a single call, turn a reviewer failure into a block, and make the
stub reviewer approve everything, and require each to turn this gate red.

What it cannot see: whether the live agent, once blocked, then delivers, and
whether the live reviewers agree with each other or are right. Those are live
readings (docs/delivery-guard-reading.md), never gated here.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN = REPO_ROOT / "first-principles"
HOOKS_JSON = PLUGIN / "hooks" / "hooks.json"
GUARD = PLUGIN / "hooks" / "delivery-guard.py"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
SPINE_META = REPO_ROOT / "shared" / "spine" / "SKILL.meta.yml"
GUARD_COMMAND = 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/delivery-guard.py"'

# Independent transcription of each current-body capture's verdict, read from the
# transcripts and the readings (docs/pointer-fix-reading.md "Skips";
# docs/example-rerun-2-reading.md; docs/skip-paired-reading.md), not derived
# from the guard. True = the run delivered (the guard must let it stop).
# skip-paired's `old` arm ran v9.13.0, whose file is never assembled under
# `## Answer`, so it is outside this body's contract and not listed.
_SKIPS = {
    "pointer-fix": {
        "decompose-irreducibility.a1",  # web searches only
        "product-business.a1",  # no tool call
        "science-engineering-2.a1",  # Skill: the slash-only launcher
        "self-application.a1",  # Skill: claude-api
        "science-engineering-2.supp1.a1",  # working file only, report steps skipped
    },
    "example-rerun-2": {
        "decompose-irreducibility.a1",  # Skill that does not exist
        "personal-general-2.a2",  # two Bash calls, no file
        "product-business.a1",  # no tool call
    },
    "skip-paired": {
        "decompose-irreducibility.new.r3.a1",  # assembled, no reader report
    },
}
_CORPORA = {
    "pointer-fix": REPO_ROOT / "tests" / "pointer-fix" / "raw",
    "example-rerun-2": REPO_ROOT / "tests" / "example-rerun-2" / "raw",
    "skip-paired": REPO_ROOT / "tests" / "skip-paired" / "raw",
}
# Floor: the corpus must still hold at least this many current-body captures,
# so a deleted or renamed capture tree cannot shrink the check to nothing.
_CORPUS_FLOOR = 40

_CONTROL_IDS = (
    "P1-live-wiring",
    "P2-guard-self-test",
    "P3-corpus-verdicts",
    "M1-matcher-renamed",
    "M2-command-path-missing",
    "M3-second-subagentstop-entry",
    "M4-guard-always-allows",
    "M5-guard-always-blocks",
    "M6-corpus-floor",
    "P4-review-controls",
    "P5-review-wired-end-to-end",
    "P6-review-pins-chain-judge",
    "M7-review-argv-model-dropped",
    "M8-review-single-call",
    "M9-review-error-blocks",
    "M10-review-stub-always-supports",
    "P7-review-opus-author-non-opus",
    "M11-review-fixed-pin-chooser",
)
CHAIN_JUDGE = REPO_ROOT / "scripts" / "check-claim-chain-judge.py"


def _load_guard():
    spec = importlib.util.spec_from_file_location("fp_delivery_guard", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def expected_matcher() -> str:
    plugin = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))["name"]
    agent = yaml.safe_load(SPINE_META.read_text(encoding="utf-8"))["agent"]["name"]
    return f"{plugin}:{agent}"


def wiring_problems(hooks: dict, guard_exists: bool = True) -> list[str]:
    problems: list[str] = []
    entries = (hooks.get("hooks") or {}).get("SubagentStop")
    if not isinstance(entries, list) or len(entries) != 1:
        n = len(entries) if isinstance(entries, list) else 0
        return [f"WIRE-COUNT: expected exactly one SubagentStop entry, found {n}"]
    entry = entries[0]
    want = expected_matcher()
    if entry.get("matcher") != want:
        problems.append(
            f"WIRE-MATCHER: matcher is {entry.get('matcher')!r}, expected {want!r}"
        )
    commands = [
        h.get("command") for h in entry.get("hooks", []) if h.get("type") == "command"
    ]
    if commands != [GUARD_COMMAND]:
        problems.append(
            f"WIRE-COMMAND: commands are {commands!r}, expected [{GUARD_COMMAND!r}]"
        )
    if not guard_exists:
        problems.append(f"WIRE-TARGET: {GUARD.relative_to(REPO_ROOT)} does not exist")
    return problems


def guard_self_test_problems() -> list[str]:
    proc = subprocess.run(
        [sys.executable, str(GUARD), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    problems = []
    if proc.returncode != 0:
        problems.append(
            f"GUARD-SELFTEST: exit {proc.returncode}\n{proc.stdout}{proc.stderr}"
        )
    if "C12 capture" not in proc.stdout:
        problems.append("GUARD-SELFTEST: capture controls C11/C12 did not run")
    return problems


def corpus_verdicts(decide_problem) -> tuple[dict[str, bool], list[str]]:
    """{corpus/capture: delivered?} as `decide_problem` judges it, plus problems."""
    verdicts: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as td:
        for corpus, raw in _CORPORA.items():
            if not raw.is_dir():
                return verdicts, [f"CORPUS-MISSING: {raw.relative_to(REPO_ROOT)}"]
            for agent_dir in sorted(raw.glob("*.agent")):
                name = agent_dir.name[: -len(".agent")]
                if corpus == "skip-paired" and ".new." not in name:
                    continue
                transcripts = sorted(agent_dir.glob("*.jsonl"))
                if len(transcripts) != 1:
                    return verdicts, [
                        f"CORPUS-SHAPE: {agent_dir} has {len(transcripts)} transcripts"
                    ]
                cwd = Path(td) / corpus / name
                files = raw / f"{name}.files"
                if files.is_dir():
                    shutil.copytree(files, cwd / ".first-principles")
                else:
                    cwd.mkdir(parents=True)
                verdicts[f"{corpus}/{name}"] = (
                    decide_problem(transcripts[0], cwd) is None
                )
    return verdicts, []


def corpus_problems(decide_problem) -> list[str]:
    verdicts, problems = corpus_verdicts(decide_problem)
    if problems:
        return problems
    if len(verdicts) < _CORPUS_FLOOR:
        return [f"CORPUS-FLOOR: {len(verdicts)} captures, floor {_CORPUS_FLOOR}"]
    for corpus, skips in _SKIPS.items():
        for name in skips:
            if f"{corpus}/{name}" not in verdicts:
                problems.append(
                    f"CORPUS-UNLISTED: {corpus}/{name} is in the verdict table but not on disk"
                )
    for key, delivered in sorted(verdicts.items()):
        corpus, name = key.split("/", 1)
        want = name not in _SKIPS[corpus]
        if delivered != want:
            kind = "passed a recorded skip" if delivered else "blocked a delivered run"
            problems.append(f"CORPUS-VERDICT: guard {kind}: {key}")
    return problems


def review_problems(guard) -> list[str]:
    """Every failing review control of `guard` (a loaded, possibly mutated, module)."""
    return [
        f"REVIEW-{label.upper()}: {p}"
        for label, problems in guard.review_control_problems(guard).items()
        for p in problems
    ]


def review_control(guard, label: str) -> list[str]:
    return guard.review_control_problems(guard)[label]


_STUB_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
sys.stdin.read()
with open(os.environ["FP_STUB_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps(sys.argv[1:]) + "\\n")
print("=== INDEPENDENT-REVIEW-START ===")
print("ITEM-1: DOES-NOT-SUPPORT -- chain C1 reaches 50%, not 90%")
print("ITEM-2: SUPPORTS -- stub")
print("ARITHMETIC: OK -- stub")
print("RIVAL: NONE -- stub")
print("BAND: LOW -- stub")
print("=== INDEPENDENT-REVIEW-END ===")
"""


def _stage(guard, root: Path, assistant_model: str | None):
    """Stub `claude`, planted analysis, transcript; returns (event, env, log)."""
    stub = root / "claude"
    stub.write_text(_STUB_CLAUDE, encoding="utf-8")
    stub.chmod(0o755)
    log = root / "argv.log"
    fp = root / "work" / ".first-principles"
    fp.mkdir(parents=True)
    stamp = "20261009T120000Z"
    (fp / f"analysis-{stamp}.md").write_text(
        guard.review_fixture(True), encoding="utf-8"
    )
    (fp / f"report-{stamp}.md").write_text("# Report\n", encoding="utf-8")
    lines = []
    if assistant_model is not None:
        lines.append(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "model": assistant_model,
                    "content": [{"type": "text", "text": "x"}],
                },
            }
        )
    lines.append(
        {
            "type": "user",
            "message": {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "content": f".first-principles/analysis-{stamp}.md",
                    }
                ],
            },
        }
    )
    transcript = root / "agent.jsonl"
    transcript.write_text(
        "\n".join(json.dumps(ln) for ln in lines) + "\n", encoding="utf-8"
    )
    event = {
        "hook_event_name": "SubagentStop",
        "agent_type": "first-principles:first-principles",
        "agent_transcript_path": str(transcript),
        "cwd": str(root / "work"),
        "session_id": f"delivery-guard-e2e-{root.name}",
        "agent_id": "e2e",
    }
    env = {k: v for k, v in os.environ.items() if not k.startswith("FP_REVIEW")}
    env.update({guard.REVIEW_BIN_ENV: str(stub), "FP_STUB_LOG": str(log)})
    return event, env, log


def _run_hook_with_stub(
    guard,
    root: Path,
    assistant_model: str | None,
    session_suffix: str,
    guard_path: Path = GUARD,
) -> tuple[dict | None, list[list[str]], str]:
    """The hook as a process with FP_REVIEW=on: (reply, logged argvs, stderr)."""
    event, env, log = _stage(guard, root, assistant_model)
    event["session_id"] += session_suffix
    env[guard.REVIEW_ON_ENV] = "on"
    proc = subprocess.run(
        [sys.executable, str(guard_path)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=120,
    )
    Path(
        tempfile.gettempdir(),
        f"fp-delivery-guard-{event['session_id']}-e2e.review.json",
    ).unlink(missing_ok=True)
    try:
        reply = json.loads(proc.stdout) if proc.stdout.strip() else None
    except ValueError:
        reply = None
    calls = (
        [json.loads(ln) for ln in log.read_text().splitlines()] if log.is_file() else []
    )
    return reply, calls, f"{proc.stdout!r} {proc.stderr!r}"


def end_to_end_problems(guard) -> list[str]:
    """Run the shipped hook as Claude Code would, with a stub `claude` on the seam."""
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        event, env, log = _stage(guard, root, None)
        # Default off (v9.22): without FP_REVIEW=on the hook must not call the
        # reviewer at all, and a delivered run's stop goes through.
        off = subprocess.run(
            [sys.executable, str(GUARD)],
            input=json.dumps({**event, "session_id": event["session_id"] + "-off"}),
            capture_output=True,
            text=True,
            env=env,
            check=False,
            timeout=120,
        )
        if log.is_file() and log.read_text().strip():
            problems.append(
                "E2E-OPT-IN: the reviewer ran with FP_REVIEW unset (it must be opt-in)"
            )
        if off.stdout.strip():
            problems.append(
                f"E2E-OPT-IN: a delivered run was refused with the review off: {off.stdout!r}"
            )
    with tempfile.TemporaryDirectory() as td:
        reply, calls, raw = _run_hook_with_stub(guard, Path(td), None, "")
        if not (
            reply
            and reply.get("decision") == "block"
            and "R1" in reply.get("reason", "")
        ):
            problems.append(f"E2E-BLOCK: the planted claim did not block: {raw}")
        if not (reply and "unread" in reply.get("systemMessage", "")):
            problems.append(
                f"E2E-DISCLOSURE: an unread author's reply names no 'unread': {raw}"
            )
        if len(calls) != guard.REVIEW_K or guard.REVIEW_K < 3:
            problems.append(
                f"E2E-K: the stub reviewer ran {len(calls)} times, expected k={guard.REVIEW_K} >= 3"
            )
        for argv in calls:
            problems += [
                f"E2E-{p}" for p in guard.argv_problems(["claude", *argv], None)
            ]
    return problems


def opus_author_problems(guard, guard_path: Path = GUARD) -> list[str]:
    """An Opus-author run must get a reviewer that is not Opus, end to end.

    `guard_path` is the hook file run as the process, so a mutated copy of the
    shipped hook can be put through the same check.
    """
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        _reply, calls, raw = _run_hook_with_stub(
            guard, Path(td), "claude-opus-5-5", "-opus", guard_path
        )
        if len(calls) != guard.REVIEW_K:
            problems.append(
                f"OPUS-AUTHOR-K: the stub reviewer ran {len(calls)} times, expected {guard.REVIEW_K}: {raw}"
            )
        for argv in calls:
            if "--model" not in argv or argv.index("--model") + 1 >= len(argv):
                problems.append(f"OPUS-AUTHOR-MODEL: no --model in {argv!r}")
                continue
            model = argv[argv.index("--model") + 1]
            if "opus" in model.lower():
                problems.append(
                    f"OPUS-AUTHOR-SAME: an Opus author's reviewer ran on {model}"
                )
            problems += [
                f"OPUS-AUTHOR-{p}"
                for p in guard.argv_problems(["claude", *argv], ["claude-opus-5-5"])
            ]
    return problems


def fixed_pin_chooser_problems(guard) -> list[str]:
    """P7's check run against a copy of the shipped hook whose chooser always returns the default."""
    src = GUARD.read_text(encoding="utf-8")
    start = src.find("def choose_review_model(")
    end = src.find("def reviewer_argv(")
    if not 0 <= start < end:
        return ["FIXED-PIN: could not locate the chooser in the shipped hook"]
    mutated = (
        src[:start]
        + "def choose_review_model(authors):\n    return REVIEW_MODEL\n\n\n"
        + src[end:]
    )
    with tempfile.TemporaryDirectory() as td:
        copy_path = Path(td) / "delivery-guard.py"
        copy_path.write_text(mutated, encoding="utf-8")
        return opus_author_problems(guard, copy_path)


def chain_judge_pin_problems(guard) -> list[str]:
    spec = importlib.util.spec_from_file_location("_cj_for_delivery_guard", CHAIN_JUDGE)
    cj = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = cj
    spec.loader.exec_module(cj)
    problems = []
    if tuple(guard.VERDICT_VOCAB) != tuple(cj._VERDICT_VOCAB):
        problems.append(
            f"PIN-VOCAB: guard {guard.VERDICT_VOCAB!r} != CHAIN-JUDGE {cj._VERDICT_VOCAB!r}"
        )
    if tuple(guard.BLINDING_PATTERNS) != tuple(t.pattern for t in cj.FORBIDDEN_TERMS):
        problems.append(
            "PIN-BLINDING: guard blinding patterns differ from CHAIN-JUDGE's"
        )
    for fam in guard.MODEL_FAMILIES:
        chosen = guard.choose_review_model([f"claude-{fam}-x"])
        if guard.model_family(chosen) == fam:
            problems.append(
                f"PIN-COVER: an author of family {fam} is given {chosen}, the same family"
            )
    fams = (
        guard.model_family(guard.REVIEW_ALT_MODEL),
        guard.model_family(guard.REVIEW_MODEL),
    )
    if None in fams or fams[0] == fams[1]:
        problems.append(
            f"PIN-ALT: {guard.REVIEW_ALT_MODEL} and {guard.REVIEW_MODEL} are not two known families"
        )
    return problems


def _hooks() -> dict:
    return json.loads(HOOKS_JSON.read_text(encoding="utf-8"))


def self_test() -> int:
    failures: list[str] = []
    guard = _load_guard()

    def control(cid: str, problems: list[str], must_fail: bool) -> None:
        ok = bool(problems) if must_fail else not problems
        print(f"check-delivery-guard --self-test: {cid} {'PASS' if ok else 'FAIL'}")
        if not ok:
            failures.append(cid)
            for p in problems or ["(expected a finding, got none)"]:
                print(f"    {p}")

    control("P1-live-wiring", wiring_problems(_hooks(), GUARD.is_file()), False)
    control("P2-guard-self-test", guard_self_test_problems(), False)
    control("P3-corpus-verdicts", corpus_problems(guard.delivery_problem), False)

    renamed = copy.deepcopy(_hooks())
    renamed["hooks"]["SubagentStop"][0]["matcher"] = "first-principles"
    control("M1-matcher-renamed", wiring_problems(renamed), True)
    control(
        "M2-command-path-missing", wiring_problems(_hooks(), guard_exists=False), True
    )
    doubled = copy.deepcopy(_hooks())
    doubled["hooks"]["SubagentStop"].append(doubled["hooks"]["SubagentStop"][0])
    control("M3-second-subagentstop-entry", wiring_problems(doubled), True)
    control("M4-guard-always-allows", corpus_problems(lambda t, c: None), True)
    control("M5-guard-always-blocks", corpus_problems(lambda t, c: "stub"), True)

    global _CORPUS_FLOOR
    saved = _CORPUS_FLOOR
    _CORPUS_FLOOR = 10_000
    try:
        problems = corpus_problems(guard.delivery_problem)
    finally:
        _CORPUS_FLOOR = saved
    control(
        "M6-corpus-floor", [p for p in problems if p.startswith("CORPUS-FLOOR")], True
    )

    control("P4-review-controls", review_problems(_load_guard()), False)
    control("P5-review-wired-end-to-end", end_to_end_problems(_load_guard()), False)
    control(
        "P6-review-pins-chain-judge", chain_judge_pin_problems(_load_guard()), False
    )

    g = _load_guard()
    g.reviewer_argv = lambda binary, model: [
        a for a in ["claude", "-p", "--safe-mode", "--tools", ""] if a
    ]
    control(
        "M7-review-argv-model-dropped",
        [p for p in review_control(g, "argv-pinned") if p.startswith("ARGV-MODEL")],
        True,
    )

    g = _load_guard()
    g.run_reviewers = lambda prompt, runner, model, k=g.REVIEW_K: [
        runner(g.reviewer_argv("claude", model), prompt)
    ]
    control("M8-review-single-call", review_control(g, "majority-of-k"), True)

    g = _load_guard()
    g.aggregate = lambda responses, n, claims, band: {
        "k": len(responses),
        "quorum": 2,
        "parsed": 0,
        "band": None,
        "findings": [{"id": "R1", "kind": "objection", "text": "reviewer failed"}],
    }
    control("M9-review-error-blocks", review_control(g, "fail-safe"), True)

    g = _load_guard()
    g.scripted_reviewer = lambda argv, prompt: g._block(
        [g.SUPPORTS] * len(prompt.rsplit("numbered:", 1)[-1].strip().splitlines()),
        "HIGH",
    )
    control("M10-review-stub-always-supports", review_control(g, "planted-claim"), True)

    control(
        "P7-review-opus-author-non-opus", opus_author_problems(_load_guard()), False
    )
    control(
        "M11-review-fixed-pin-chooser",
        fixed_pin_chooser_problems(_load_guard()),
        True,
    )

    if failures:
        print(
            f"check-delivery-guard --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})"
        )
        return 1
    print(f"check-delivery-guard --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": [
            "first-principles/hooks/delivery-guard.py",
            "first-principles/hooks/hooks.json",
        ],
        "disclosed_bounds_anchors": [
            "decides delivery from the file on disk, never from the analysis's quality",
            "blocks at most twice per run, then lets the stop through",
            "whether a blocked agent then delivers is a live reading, never gated",
            "the reviewer is a stub offline; whether live reviewers agree or are right is never gated",
            "one review round and one review block per run; reviewer failure allows with a disclosure",
            "the author's model is read from the transcript; an unread, unknown-family or Opus-and-Sonnet author falls back to the default pin with an independence-unconfirmed disclosure, never a block",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
