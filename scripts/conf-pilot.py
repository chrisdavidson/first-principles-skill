#!/usr/bin/env python3
"""Pilot and main-block run driver for the confidence pilot: plan, run and collect a stage.

    conf-pilot.py plan --stage pilot|main|confirmation [--attempt N] [--problems PS-01,...]
                       [--author MODEL] [--root DIR]
    conf-pilot.py run --stage-dir DIR [--claude BIN] [--limit N] [--timeout S]
    conf-pilot.py collect --stage-dir DIR
    conf-pilot.py --self-test | --describe

`plan` writes <root>/<stage>-a<attempt>/plan.json: the round-major order of runs.order_rule (round
r ordered by the sha256 of "<stage>|<r>|<id>"), five rounds over the problem set, the pilot keeping
the first ceiling.phase103 entries, the main block all ceiling.phase104, a confirmation the first
ceiling.phase105 over the problems it is given. A plan is never overwritten.

`run` refuses to start unless the four tooling self-tests (conf-pilot-score, conf-pilot-signals,
conf-pilot-stop, check-confidence-independent-prereg) pass, then launches one agent run at a time
under <stage dir>/run.lock. Before every attempt it takes the global counter <root>/counter.json,
written atomically and fsynced, which refuses at the stage ceiling (ceiling.phase103 / phase104 /
phase105) and at ceiling.total. The pilot ceiling is counted over every pilot attempt together:
whether a re-pilot gets an allotment of its own is an open question for the user, and this driver
does not decide it. Each run is `claude -p` with `--model` pinned to the stage author, the absolute
working-tree plugin directory, stream-json output, the plugin-isolation settings, FP_REVIEW=on and
CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=2700000 in the environment, and a timeout. Every distinct
version of the analysis file seen while the run is live is copied to runs/<entry>/versions/, so
the pre-review band can be read from the version the reviewer record names.

Void attempts (ceiling.void_rule) are counted and re-queued: a usage limit (an
`"api_error_status":429` in the stream, or "usage limit" near its end with no analysis delivered)
stops the loop with exit 3; a background-wait cut-off or a timeout re-queues the entry for the next
pass, and an entry voided VOID_LIMIT times is abandoned (an invalid run). Exit codes: 0 finished or
stopped at --limit, 2 refused (lock, preflight, plan), 3 usage limit, 4 the counter refused.

`collect` writes <stage dir>/collected.json in the contract conf-pilot-stop and conf-pilot-signals
read: score and validity by conf-pilot-score, B0 from the Answer section's Band line (else section
6, counted), the pre-review band and its source, the reviewer record's band and error, cost and
wall time from the stream's result event, and runs_spent_total from the global counter.

`--self-test` launches only a stub `claude` written to a temporary directory and fails if any
other binary is launched; it makes no model call and runs no live agent.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"
PROBLEMS_PATH = REPO_ROOT / "tests" / "confidence-pilot" / "problems.json"
PLUGIN_DIR = REPO_ROOT / "first-principles"
DEFAULT_ROOT = REPO_ROOT / ".claude" / "confidence-pilot"
STAGES = ("pilot", "main", "confirmation")
STAGE_CEILING = {"pilot": "phase103", "main": "phase104", "confirmation": "phase105"}
ROUNDS = 5
VOID_LIMIT = 3
BG_WAIT_CEILING_MS = "2700000"
TIMEOUT_S = 3600
POLL_S = 0.5
SKILL = "/first-principles:first-principles-analysis "
ALLOWED_TOOLS = "--allowedTools=Read,Glob,Grep,WebFetch,WebSearch,Bash(*)"
ISOLATION = json.dumps({"enabledPlugins": {
    "first-principles@first-principles-skill": False,
    "bm@buildomator": False,
    "agent-router-fp@agent-router": False,
    "epistract@epistract": False,
}})  # fmt: skip
PREFLIGHT_SCRIPTS = (
    "conf-pilot-score.py",
    "conf-pilot-signals.py",
    "conf-pilot-stop.py",
    "check-confidence-independent-prereg.py",
)
_BAND_LINE = "**Band (from §6):**"
_BAND_WORD = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")
_LOWERED = re.compile(r"section 6 band lowered from (HIGH|MEDIUM|LOW)\b")
_KILLED = re.compile(r'"status"\s*:\s*"killed"')

_CONTROL_IDS = (
    "P1-plan-order-balanced",
    "P2-plan-stages",
    "A1-argv-env",
    "K1-counter-ceilings",
    "V1-void-usage-limit-stops",
    "V2-void-cutoff-requeued-abandoned",
    "S1-resume",
    "S2-lock",
    "N1-version-snapshots",
    "F1-preflight-refuses",
    "C1-collect-contract",
    "C2-b0-and-prereview-sources",
    "C3-review-error",
    "E1-end-to-end",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("P1-plan-order-balanced", "P2-plan-stages", "A1-argv-env", "K1-counter-ceilings", "V1-void-usage-limit-stops", "V2-void-cutoff-requeued-abandoned", "S1-resume", "S2-lock", "N1-version-snapshots", "F1-preflight-refuses", "C1-collect-contract", "C2-b0-and-prereview-sources", "C3-review-error", "E1-end-to-end", "R1-roster-complete")  # fmt: skip

_MODS: dict = {}


def _mod(key: str, filename: str):
    if key not in _MODS:
        spec = importlib.util.spec_from_file_location(f"{key}_for_pilot", SCRIPTS / filename)
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        _MODS[key] = m
    return _MODS[key]


def scorer():
    return _mod("score", "conf-pilot-score.py")


def stopper():
    return _mod("stop", "conf-pilot-stop.py")


def signals():
    return _mod("signals", "conf-pilot-signals.py")


def load_constants():
    return _mod("eval", "conf-eval.py").load_constants(PREREG_PATH)


def say(msg: str) -> None:
    print(f"conf-pilot: {msg}", flush=True)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _text_sha(path: Path) -> str:
    """The sha256 the delivery guard records: of the file read as UTF-8 text."""
    return _sha(path.read_text(encoding="utf-8", errors="replace").encode())


def _write_atomic(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    dfd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)


def _dump(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True) + "\n"


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------


def order_key(stage: str, rnd: int, pid: str) -> str:
    return _sha(f"{stage}|{rnd}|{pid}".encode())


def ordered_entries(stage: str, attempt: int, ids: list[str], n: int) -> list[dict]:
    out = []
    for rnd in range(1, ROUNDS + 1):
        for pid in sorted(ids, key=lambda p: order_key(stage, rnd, p)):
            out.append({"entry": f"{stage}-a{attempt}-r{rnd}-{pid}", "problem": pid,
                        "round": rnd, "order": len(out)})  # fmt: skip
    return out[:n]


def ceilings(const, override=None) -> dict:
    c = const["ceiling"]
    out = {s: int(c[STAGE_CEILING[s]]) for s in STAGES}
    out["total"] = int(c["total"])
    out.update(override or {})
    return out


def stage_author(stage: str, const) -> str:
    c = const["ceiling"]
    return c["author_105"] if stage == "confirmation" else c["author_103_104"]


def build_plan(stage, attempt, const, problems, only=None, author=None, ceil=None) -> dict:
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r}")
    if stage == "confirmation" and not only:
        raise ValueError("a confirmation plan needs --problems")
    by_id = {p["id"]: p for p in problems}
    ids = list(only) if only else [p["id"] for p in problems]
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        raise ValueError(f"unknown problems {unknown}")
    n = ceilings(const, ceil)[stage]
    return {
        "stage": stage,
        "attempt": attempt,
        "author_model": author or stage_author(stage, const),
        "problems_sha256": _sha(json.dumps(problems, sort_keys=True).encode()),
        "prereg_sha256": _sha(PREREG_PATH.read_bytes()),
        "order_rule": const["raw"]["runs"]["order_rule"],
        "entries": ordered_entries(stage, attempt, ids, n),
    }


def cmd_plan(stage, attempt, root: Path, const, problems, only=None, author=None, ceil=None) -> int:
    try:
        plan = build_plan(stage, attempt, const, problems, only, author, ceil)
    except ValueError as e:
        say(f"plan REFUSED {e}")
        return 2
    d = Path(root) / f"{stage}-a{attempt}"
    p = d / "plan.json"
    if p.exists():
        say(f"plan REFUSED {p} exists; a plan is never overwritten")
        return 2
    _write_atomic(p, _dump(plan))
    say(f"plan written: {p} ({len(plan['entries'])} entries, author {plan['author_model']})")
    return 0


# ---------------------------------------------------------------------------
# The global counter
# ---------------------------------------------------------------------------


class Counter:
    """Persisted attempt counter: taken, fsynced, before every launch."""

    def __init__(self, path: Path, stage: str, limits: dict):
        self.path, self.stage, self.limits = Path(path), stage, limits
        if self.path.is_file():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.data = {"total": 0, "by_stage": {}, "attempts": []}

    def take(self, entry: str) -> bool:
        used = self.data["by_stage"].get(self.stage, 0)
        if used >= self.limits[self.stage] or self.data["total"] >= self.limits["total"]:
            return False
        self.data["total"] += 1
        self.data["by_stage"][self.stage] = used + 1
        self.data["attempts"].append({"entry": entry, "at": time.time(), "outcome": "launched"})
        _write_atomic(self.path, _dump(self.data))
        return True

    def finish(self, entry: str, outcome: str) -> None:
        for a in reversed(self.data["attempts"]):
            if a["entry"] == entry and a["outcome"] == "launched":
                a["outcome"] = outcome
                break
        _write_atomic(self.path, _dump(self.data))


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------


def build_argv(binary: str, model: str, prompt: str) -> list[str]:
    return [binary, "-p", "--model", model, "--plugin-dir", str(PLUGIN_DIR.resolve()),
            "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
            ALLOWED_TOOLS, "--settings", ISOLATION, SKILL + prompt]  # fmt: skip


def build_env(base=None) -> dict:
    env = dict(os.environ if base is None else base)
    env.pop("FP_REVIEW_DISABLE", None)
    env["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] = BG_WAIT_CEILING_MS
    if os.environ.get("CONF_PILOT_REVIEW", "on") == "off":
        env.pop("FP_REVIEW", None)  # reviewer off: the user's pilot decision (2026-12-17)
    else:
        env["FP_REVIEW"] = "on"
    return env


def preflight() -> list[str]:
    bad = []
    for name in PREFLIGHT_SCRIPTS:
        p = subprocess.run([sys.executable, str(SCRIPTS / name), "--self-test"],
                           capture_output=True, text=True, cwd=REPO_ROOT)  # fmt: skip
        if p.returncode != 0:
            bad.append(f"{name} --self-test exited {p.returncode}")
    return bad


def _snapshot(fp_dir: Path, versions: Path) -> None:
    for a in sorted(fp_dir.glob("analysis-*.md")):
        try:
            sha = _text_sha(a)
        except OSError:
            continue
        dest = versions / f"{sha}.md"
        if not dest.exists():
            versions.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(a, dest)


def classify(stream_text: str, delivered: bool, timed_out: bool) -> str:
    if '"api_error_status":429' in stream_text or (
        not delivered and "usage limit" in stream_text[-4000:].lower()
    ):
        return "void_usage"
    if timed_out or "Background tasks still running" in stream_text or _KILLED.search(stream_text):
        return "void_cutoff"
    return "complete"


def result_event(stream_text: str) -> dict:
    last = {}
    for ln in stream_text.splitlines():
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "result":
            last = ev
    return last


def launch(argv, env, work: Path, rdir: Path, timeout: float, poll: float) -> dict:
    fp_dir = work / ".first-principles"
    versions = rdir / "versions"
    stop = threading.Event()

    def watch():
        while not stop.is_set():
            _snapshot(fp_dir, versions)
            stop.wait(poll)

    th = threading.Thread(target=watch, daemon=True)
    t0 = time.time()
    timed_out = False
    with open(rdir / "stream.jsonl", "w", encoding="utf-8") as out:
        th.start()
        proc = subprocess.Popen(argv, cwd=work, stdout=out, stderr=subprocess.STDOUT, env=env)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait()
            timed_out = True
    stop.set()
    th.join()
    _snapshot(fp_dir, versions)
    return {"rc": rc, "seconds": round(time.time() - t0, 3), "timed_out": timed_out}


def _state(rdir: Path) -> dict:
    p = rdir / "state.json"
    return json.loads(p.read_text()) if p.is_file() else {"status": "pending", "attempts": 0, "voids": 0}


def cmd_run(stage_dir: Path, binary: str = "claude", limit=None, timeout=TIMEOUT_S, const=None,
            problems=None, ceil=None, preflight_fn=preflight, poll=POLL_S, root=None) -> int:
    const = const or load_constants()
    stage_dir = Path(stage_dir)
    plan_path = stage_dir / "plan.json"
    if not plan_path.is_file():
        say(f"run REFUSED no plan at {plan_path}")
        return 2
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    problems = problems if problems is not None else scorer().load_problems()
    if _sha(json.dumps(problems, sort_keys=True).encode()) != plan["problems_sha256"]:
        say("run REFUSED the problem set differs from the one the plan was made from")
        return 2
    bad = preflight_fn()
    if bad:
        for b in bad:
            say(f"run REFUSED preflight: {b}")
        return 2
    lock = stage_dir / "run.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        say(f"run REFUSED {lock} exists (another run, or a crashed one)")
        return 2
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        return _run_loop(stage_dir, plan, binary, limit, timeout, const, problems, ceil, poll,
                         Path(root) if root else stage_dir.parent)  # fmt: skip
    finally:
        lock.unlink(missing_ok=True)


def _run_loop(stage_dir, plan, binary, limit, timeout, const, problems, ceil, poll, root) -> int:
    by_id = {p["id"]: p for p in problems}
    counter = Counter(root / "counter.json", plan["stage"], ceilings(const, ceil))
    env = build_env()
    attempts = 0
    while True:
        todo = [e for e in plan["entries"]
                if _state(stage_dir / "runs" / e["entry"])["status"] not in ("complete", "abandoned")]  # fmt: skip
        if not todo:
            say("run: every entry is complete or abandoned")
            return 0
        for e in todo:
            if limit is not None and attempts >= limit:
                say(f"run: stopped at --limit {limit}")
                return 0
            rdir = stage_dir / "runs" / e["entry"]
            st = _state(rdir)
            if not counter.take(e["entry"]):
                say(f"run: STOP the counter refused before {e['entry']} "
                    f"(stage {counter.data['by_stage'].get(plan['stage'], 0)}, total {counter.data['total']})")  # fmt: skip
                return 4
            attempts += 1
            work = rdir / "work"
            if work.exists():
                shutil.rmtree(work)
            work.mkdir(parents=True)
            argv = build_argv(binary, plan["author_model"], by_id[e["problem"]]["prompt"])
            res = launch(argv, env, work, rdir, timeout, poll)
            stream = (rdir / "stream.jsonl").read_text(encoding="utf-8", errors="replace")
            found = sorted((work / ".first-principles").glob("analysis-*.md"))
            outcome = classify(stream, bool(found), res["timed_out"])
            counter.finish(e["entry"], outcome)
            st["attempts"] += 1
            ev = result_event(stream)
            record = {"entry": e["entry"], "argv": argv, "exit": res["rc"], "seconds": res["seconds"],
                      "attempt": st["attempts"], "outcome": outcome,
                      "cost_usd": ev.get("total_cost_usd"), "duration_ms": ev.get("duration_ms"),
                      "num_turns": ev.get("num_turns"), "usage": ev.get("usage"),
                      "is_error": ev.get("is_error")}  # fmt: skip
            if outcome == "complete":
                st["status"] = "complete"
                if found:
                    shutil.copyfile(found[-1], rdir / "analysis.md")
                for rec in sorted((work / ".first-principles").glob("independent-review-*.json")):
                    shutil.copyfile(rec, rdir / rec.name)
            else:
                st["voids"] += 1
                st["status"] = "abandoned" if st["voids"] >= VOID_LIMIT else "void"
            _write_atomic(rdir / "record.json", _dump(record))
            _write_atomic(rdir / "state.json", _dump(st))
            say(f"run: {e['entry']} attempt {st['attempts']} {outcome} -> {st['status']} "
                f"(counter {counter.data['total']})")  # fmt: skip
            if outcome == "void_usage":
                say("run: STOP usage limit; resume later with the same command")
                return 3


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------


def band_line(text: str):
    for ln in text.splitlines():
        if ln.startswith(_BAND_LINE):
            m = _BAND_WORD.search(ln[len(_BAND_LINE):])
            return m.group(1) if m else None
    return None


def section6_band(text: str):
    inside = False
    for ln in text.splitlines():
        if ln.startswith("## "):
            inside = bool(re.match(r"##\s+6\b", ln))
            continue
        if inside and "**Confidence:**" in ln:
            m = _BAND_WORD.search(ln.split("**Confidence:**", 1)[1])
            return m.group(1) if m else None
    return None


def prereview(rdir: Path, records: list[dict]):
    if not records:
        return None, "no_review"
    rec = records[-1]
    v = rdir / "versions" / f"{rec.get('analysis_sha256')}.md"
    if v.is_file():
        w = band_line(v.read_text(encoding="utf-8", errors="replace"))
        if w:
            return w, "version"
    for note in rec.get("enforced") or []:
        m = _LOWERED.search(note)
        if m:
            return m.group(1), "enforced_note"
    return None, "not_established"


def collect_entry(e: dict, stage_dir: Path, prob: dict, const) -> dict:
    rdir = stage_dir / "runs" / e["entry"]
    st = _state(rdir)
    rec = json.loads((rdir / "record.json").read_text()) if (rdir / "record.json").is_file() else {}
    status = st["status"]
    out = {"entry": e["entry"], "problem": e["problem"], "round": e["round"], "order": e["order"],
           "status": status, "attempts": st["attempts"], "valid": False, "invalid_reason": None,
           "score": None, "final_value": None, "b0": None, "b0_source": None, "prereview_b0": None,
           "prereview_source": None, "panel_band": None, "review_error": None, "review_record": None,
           "analysis_path": None, "premise_planted": bool(prob.get("premise_planted")),
           "cost_usd": rec.get("cost_usd"),
           "wall_s": (rec["duration_ms"] / 1000 if rec.get("duration_ms") is not None else rec.get("seconds")),
           "num_turns": rec.get("num_turns")}  # fmt: skip
    if status == "abandoned":
        out["invalid_reason"] = "ABANDONED"
        return out
    if status != "complete":
        return out
    apath = rdir / "analysis.md"
    if not apath.is_file():
        out["invalid_reason"] = "NO_ANALYSIS"
        return out
    text = apath.read_text(encoding="utf-8", errors="replace")
    out["analysis_path"] = str(apath)
    sc = scorer().score_text(text, prob)
    out["final_value"] = sc["reading"]["value"]
    word = band_line(text)
    if word:
        out["b0_source"] = "answer"
    else:
        word = section6_band(text)
        out["b0_source"] = "section6" if word else None
    out["b0"] = const[word] if word else None
    records = [json.loads(p.read_text()) for p in sorted(rdir.glob("independent-review-*.json"))]
    pre, src = prereview(rdir, records)
    out["prereview_b0"], out["prereview_source"] = (const[pre] if pre else None), src
    if records:
        agg = records[-1].get("aggregate") or {}
        out["review_record"] = sorted(rdir.glob("independent-review-*.json"))[-1].name
        out["review_error"] = bool(agg.get("error"))
        out["panel_band"] = None if agg.get("error") or not agg.get("band") else const[agg["band"]]
    if sc["status"] == "INVALID":
        out["invalid_reason"] = sc["reading"]["status"]
    elif out["b0"] is None:
        out["invalid_reason"] = "NO_B0"
    else:
        out["valid"], out["score"] = True, sc["status"]
    return out


def cmd_collect(stage_dir: Path, const=None, problems=None, root=None) -> int:
    const = const or load_constants()
    stage_dir = Path(stage_dir)
    plan = json.loads((stage_dir / "plan.json").read_text(encoding="utf-8"))
    problems = problems if problems is not None else scorer().load_problems()
    by_id = {p["id"]: p for p in problems}
    cpath = (Path(root) if root else stage_dir.parent) / "counter.json"
    spent = json.loads(cpath.read_text())["total"] if cpath.is_file() else 0
    obj = {"stage": plan["stage"], "attempt": plan["attempt"], "problems_sha256": plan["problems_sha256"],
           "runs_spent_total": spent, "author_model": plan["author_model"],
           "entries": [collect_entry(e, stage_dir, by_id[e["problem"]], const) for e in plan["entries"]]}  # fmt: skip
    probs = stopper().validate_collected(obj) + signals().validate_for_c2(obj)
    if probs:
        for p in probs:
            say(f"collect CONTRACT {p}")
        return 2
    _write_atomic(stage_dir / "collected.json", _dump(obj))
    n_valid = sum(e["valid"] for e in obj["entries"])
    say(f"collect: {stage_dir / 'collected.json'} ({len(obj['entries'])} entries, {n_valid} valid, spent {spent})")
    return 0


# ---------------------------------------------------------------------------
# Self-test: a stub claude only.
# ---------------------------------------------------------------------------

_STUB = r'''#!{python}
import hashlib, json, os, sys, time
argv = sys.argv
spec = json.load(open(os.environ["STUB_SPEC"]))
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(json.dumps({{"argv": argv, "cwd": os.getcwd(), "env": {{k: os.environ.get(k) for k in
        ("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS", "FP_REVIEW", "FP_REVIEW_DISABLE")}}}}) + "\n")
prompt = argv[-1]
key = prompt.split("[STUB:", 1)[1].split("]", 1)[0]
s = spec[key]
seen = os.path.join(os.path.dirname(os.environ["STUB_LOG"]), "calls-" + key)
n = int(open(seen).read()) if os.path.exists(seen) else 0
open(seen, "w").write(str(n + 1))
mode = s["modes"][min(n, len(s["modes"]) - 1)]
fp = os.path.join(os.getcwd(), ".first-principles")
result = json.dumps({{"type": "result", "total_cost_usd": s.get("cost", 0.25), "duration_ms": 4000,
                      "num_turns": 7, "usage": {{"output_tokens": 10}}, "is_error": False}})
def put(name, text):
    os.makedirs(fp, exist_ok=True)
    tmp = os.path.join(fp, name + ".tmp")
    open(tmp, "w").write(text)
    os.replace(tmp, os.path.join(fp, name))
if mode == "usage":
    print(json.dumps({{"type": "assistant", "error": "rate_limit", "api_error_status":429}}).replace(": 429", ":429"))
    sys.exit(1)
if mode == "cutoff":
    print("Background tasks still running")
    sys.exit(0)
if mode == "noanalysis":
    print(result)
    sys.exit(0)
put("analysis-1.md", s["v1"])
if mode in ("review", "review_error", "enforced_only", "not_established"):
    time.sleep(1.5)
    sha = hashlib.sha256(s["v1"].encode()).hexdigest() if mode in ("review", "review_error") else "0" * 64
    agg = {{"error": "reviewers failed", "findings": []}} if mode == "review_error" else {{"band": "MEDIUM", "findings": []}}
    rec = {{"author_models": ["claude-haiku-5-5"], "model": "claude-opus-5-5", "k": 3,
            "analysis_sha256": sha, "aggregate": agg}}
    if mode in ("review", "enforced_only"):
        rec["enforced"] = ["section 6 band lowered from HIGH to MEDIUM"]
    put("independent-review-1.json", json.dumps(rec))
    if mode in ("review", "enforced_only"):
        put("analysis-1.md", s["v2"])
print(result)
'''


def _analysis(final: str, band="HIGH", answer_band=True) -> str:
    sig = signals()
    text = sig.make_analysis(
        {"GT-1": ("The pump delivers 150 litres per minute", True),
         "GT-2": ("The tank holds twelve thousand litres", True)},
        [("Demand stays flat", "untested belief")],
        [("C1", ["GT-1", "GT-2"], ["A-1"])], ["C1"], final=final, b0=band)  # fmt: skip
    if not answer_band:
        text = "\n".join(ln for ln in text.splitlines() if not ln.startswith(_BAND_LINE))
    return text


class Rig:
    """A temporary root, a stub claude and a small problem subset."""

    def __init__(self, td: Path, const, n_problems=4):
        self.td, self.const = Path(td), const
        self.root = self.td / "root"
        self.stub = self.td / "stub-claude"
        self.stub.write_text(_STUB.format(python=sys.executable))
        self.stub.chmod(0o755)
        self.log = self.td / "stub.jsonl"
        self.spec_path = self.td / "spec.json"
        real = scorer().load_problems()
        self.real = {p["id"]: p for p in real}
        self.problems, self.spec = [], {}
        for p in real[:n_problems]:
            self.add(p["id"], ["deliver"])

    def add(self, pid, modes, final=None, **kw):
        p = dict(self.real[pid])
        key = f"{pid}-{len(self.spec)}"
        p["prompt"] = f"[STUB:{key}] " + p["prompt"]
        self.problems = [q for q in self.problems if q["id"] != pid] + [p]
        self.spec = {k: v for k, v in self.spec.items() if not k.startswith(pid + "-")}
        if final is None:
            final = self.final_for(self.real[pid])
        v1 = kw.get("v1") or _analysis(final)
        v2 = kw.get("v2") or _analysis(final, band="MEDIUM")
        self.spec[key] = {"modes": modes, "v1": v1, "v2": v2, "cost": kw.get("cost", 0.25)}
        self.spec_path.write_text(json.dumps(self.spec))
        return p

    @staticmethod
    def final_for(p, wrong=False) -> str:
        if p["answer_kind"] == "categorical":
            choices = list(p["choices"])
            v = p["key"] if not wrong else next(c for c in choices if c != p["key"])
            return f"FINAL: {v}"
        v = p["key"] * 2 + 1 if wrong else p["key"]
        return f"FINAL: {v} {p['unit']}" if p.get("unit") else f"FINAL: {v}"

    def plan(self, stage="pilot", n=None, attempt=1):
        ceil = {stage: n or len(self.problems), "total": 10 ** 6}
        rc = cmd_plan(stage, attempt, self.root, self.const, self.problems, ceil=ceil)
        return rc, self.root / f"{stage}-a{attempt}"

    def run(self, stage_dir, **kw):
        os.environ["STUB_SPEC"], os.environ["STUB_LOG"] = str(self.spec_path), str(self.log)
        try:
            kw.setdefault("ceil", {"pilot": 10 ** 6, "main": 10 ** 6, "total": 10 ** 6})
            kw.setdefault("preflight_fn", lambda: [])
            return cmd_run(stage_dir, str(self.stub), const=self.const, problems=self.problems,
                           poll=0.1, root=self.root, **kw)  # fmt: skip
        finally:
            os.environ.pop("STUB_SPEC", None)
            os.environ.pop("STUB_LOG", None)

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.is_file() else []

    def counter(self):
        p = self.root / "counter.json"
        return json.loads(p.read_text()) if p.is_file() else None

    def state(self, stage_dir, pid):
        e = next(e for e in json.loads((stage_dir / "plan.json").read_text())["entries"] if e["problem"] == pid)
        return _state(stage_dir / "runs" / e["entry"])


def _stub_only(rig: Rig) -> list[str]:
    return [f"launched {c['argv'][0]}, not the stub" for c in rig.calls() if c["argv"][0] != str(rig.stub)]


def check_p1(const) -> list[str]:
    bad = []
    problems = scorer().load_problems()
    ids = [p["id"] for p in problems]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        if cmd_plan("pilot", 1, root, const, problems) != 0:
            return ["the pilot plan was refused"]
        p = root / "pilot-a1" / "plan.json"
        first = p.read_bytes()
        es = json.loads(first)["entries"]
        if len(es) != const["ceiling"]["phase103"]:
            bad.append(f"pilot plan has {len(es)} entries, not ceiling.phase103")
        r1 = [e["problem"] for e in es if e["round"] == 1]
        want = sorted(ids, key=lambda x: _sha(f"pilot|1|{x}".encode()))
        if r1 != want:
            bad.append("round 1 is not every problem once in sha256 order")
        r2 = [e["problem"] for e in es if e["round"] == 2]
        if r2 != sorted(ids, key=lambda x: _sha(f"pilot|2|{x}".encode()))[: len(r2)]:
            bad.append("round 2 does not follow its own sha256 order")
        if [e["order"] for e in es] != list(range(len(es))):
            bad.append("order is not 0..n-1")
        if cmd_plan("pilot", 1, root, const, problems) != 2 or p.read_bytes() != first:
            bad.append("an existing plan was overwritten")
        p.unlink()
        cmd_plan("pilot", 1, root, const, problems)
        if p.read_bytes() != first:
            bad.append("the plan is not byte-identical when regenerated")
        plan = build_plan("main", 1, const, problems)
        for k in range(1, ROUNDS + 1):
            pref = plan["entries"][: k * len(ids)]
            counts = {i: sum(1 for e in pref if e["problem"] == i) for i in ids}
            if set(counts.values()) != {k}:
                bad.append(f"the first {k} rounds are not balanced across problems")
    return bad


def check_p2(const) -> list[str]:
    bad = []
    problems = scorer().load_problems()
    plan = build_plan("main", 1, const, problems)
    if len(plan["entries"]) != const["ceiling"]["phase104"]:
        bad.append(f"main plan has {len(plan['entries'])} entries")
    if {sum(1 for e in plan["entries"] if e["problem"] == p["id"]) for p in problems} != {ROUNDS}:
        bad.append("a main-plan problem does not appear exactly five times")
    if plan["author_model"] != const["ceiling"]["author_103_104"]:
        bad.append("the main author is not ceiling.author_103_104")
    with tempfile.TemporaryDirectory() as td:
        if cmd_plan("confirmation", 1, Path(td), const, problems) != 2:
            bad.append("a confirmation plan without --problems was not refused")
        if cmd_plan("confirmation", 1, Path(td), const, problems, only=["PS-01", "PS-02"]) != 0:
            bad.append("a confirmation plan with --problems was refused")
        else:
            c = json.loads((Path(td) / "confirmation-a1" / "plan.json").read_text())
            if c["author_model"] != const["ceiling"]["author_105"] or {e["problem"] for e in c["entries"]} != {"PS-01", "PS-02"}:
                bad.append("the confirmation plan has the wrong author or problems")
    return bad


def check_a1(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=2)
        _, sd = rig.plan()
        os.environ["FP_REVIEW_DISABLE"] = "1"
        try:
            rc = rig.run(sd)
        finally:
            os.environ.pop("FP_REVIEW_DISABLE", None)
        calls = rig.calls()
        if rc != 0 or len(calls) != 2:
            bad.append(f"exit {rc}, {len(calls)} launches; expected 0 and 2")
        bad += _stub_only(rig)
        for c in calls:
            a = c["argv"]
            if a[a.index("--model") + 1] != const["ceiling"]["author_103_104"]:
                bad.append("--model is not the stage author")
            pd = a[a.index("--plugin-dir") + 1]
            if pd != str(PLUGIN_DIR.resolve()) or not Path(pd).is_absolute():
                bad.append(f"--plugin-dir is {pd}")
            if a[a.index("--output-format") + 1] != "stream-json" or a[a.index("--settings") + 1] != ISOLATION:
                bad.append("output format or isolation settings missing")
            if ALLOWED_TOOLS not in a or not a[-1].startswith(SKILL):
                bad.append("allowed tools or the skill invocation missing")
            env = c["env"]
            if env["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] != "2700000" or env["FP_REVIEW"] != "on" or env["FP_REVIEW_DISABLE"] is not None:
                bad.append(f"environment wrong: {env}")
            if not c["cwd"].startswith(str(sd / "runs")):
                bad.append(f"cwd {c['cwd']} is not a per-run work dir")
    return bad


def check_k1(const) -> list[str]:
    bad = []
    lim = ceilings(const)
    want = {"pilot": const["ceiling"]["phase103"], "main": const["ceiling"]["phase104"],
            "confirmation": const["ceiling"]["phase105"], "total": const["ceiling"]["total"]}  # fmt: skip
    if lim != want:
        bad.append(f"ceilings {lim} do not come from prereg {want}")
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=5)
        _, sd = rig.plan()
        rc = rig.run(sd, ceil={"pilot": 3, "total": 100})
        c = rig.counter()
        if rc != 4 or len(rig.calls()) != 3 or c["by_stage"]["pilot"] != 3 or c["total"] != 3:
            bad.append(f"stage ceiling 3: exit {rc}, {len(rig.calls())} launches, counter {c and c['total']}")
        rc = rig.run(sd, ceil={"pilot": 100, "total": 4})
        if rc != 4 or len(rig.calls()) != 4 or rig.counter()["total"] != 4:
            bad.append(f"total ceiling 4: exit {rc}, {len(rig.calls())} launches")
    return bad


def check_v1(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=3)
        second = rig.problems[1]["id"]
        rig.add(second, ["usage", "deliver"])
        rig.problems.sort(key=lambda p: p["id"])
        _, sd = rig.plan()
        order = [e["problem"] for e in json.loads((sd / "plan.json").read_text())["entries"]]
        rc = rig.run(sd)
        idx = order.index(second)
        st = rig.state(sd, second)
        c = rig.counter()
        if rc != 3 or len(rig.calls()) != idx + 1 or c["total"] != idx + 1:
            bad.append(f"usage limit: exit {rc}, {len(rig.calls())} launches, counter {c['total']}; expected 3 and {idx + 1}")
        if st["status"] != "void" or st["attempts"] != 1:
            bad.append(f"the usage-limited entry is {st}")
        if c["attempts"][idx]["outcome"] != "void_usage":
            bad.append("the counter did not record the void outcome")
        rc = rig.run(sd)
        if rc != 0 or rig.state(sd, second)["status"] != "complete" or rig.counter()["total"] != len(order) + 1:
            bad.append(f"resume after the usage limit: exit {rc}, counter {rig.counter()['total']}")
    return bad


def check_v2(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=3)
        ids = [p["id"] for p in rig.problems]
        rig.add(ids[0], ["cutoff"])
        rig.add(ids[1], ["cutoff", "deliver"])
        _, sd = rig.plan()
        rc = rig.run(sd)
        s0, s1, s2 = (rig.state(sd, i) for i in ids)
        n0 = sum(1 for c in rig.calls() if f"[STUB:{ids[0]}-" in c["argv"][-1])
        if rc != 0 or s0["status"] != "abandoned" or s0["attempts"] != VOID_LIMIT or n0 != VOID_LIMIT:
            bad.append(f"always cut off: exit {rc}, state {s0}, {n0} launches; expected abandoned after {VOID_LIMIT}")
        if s1["status"] != "complete" or s1["attempts"] != 2:
            bad.append(f"cut off once: {s1}; expected complete after 2")
        if s2["status"] != "complete" or rig.counter()["total"] != VOID_LIMIT + 2 + 1:
            bad.append(f"counter {rig.counter()['total']}; every void attempt must be counted")
    return bad


def check_s1(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=4)
        _, sd = rig.plan()
        rc1 = rig.run(sd, limit=2)
        rc2 = rig.run(sd)
        prompts = [c["argv"][-1] for c in rig.calls()]
        order = [e["problem"] for e in json.loads((sd / "plan.json").read_text())["entries"]]
        got = [p.split("[STUB:", 1)[1].split("-", 2)[0] + "-" + p.split("[STUB:", 1)[1].split("-", 2)[1] for p in prompts]
        if rc1 != 0 or rc2 != 0 or got != order or len(set(prompts)) != 4:
            return [f"resume: exits {rc1}/{rc2}, launched {got}, plan order {order}"]
    return []


def check_s2(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=2)
        _, sd = rig.plan()
        (sd / "run.lock").write_text("held")
        rc = rig.run(sd)
        if rc != 2 or rig.calls() or rig.counter() is not None:
            return [f"a held lock: exit {rc}, {len(rig.calls())} launches"]
        if not (sd / "run.lock").is_file():
            return ["a refused run removed another run's lock"]
    return []


def check_n1(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=1)
        p = rig.add(rig.problems[0]["id"], ["review"])
        _, sd = rig.plan()
        rig.run(sd)
        spec = next(iter(rig.spec.values()))
        e = json.loads((sd / "plan.json").read_text())["entries"][0]
        vdir = sd / "runs" / e["entry"] / "versions"
        have = {x.name for x in vdir.glob("*.md")} if vdir.is_dir() else set()
        want = {_sha(spec["v1"].encode()) + ".md", _sha(spec["v2"].encode()) + ".md"}
        if not want <= have:
            return [f"versions kept {sorted(have)}; expected both {sorted(want)} ({p['id']})"]
    return []


def check_f1(const) -> list[str]:
    bad = []
    if tuple(PREFLIGHT_SCRIPTS) != ("conf-pilot-score.py", "conf-pilot-signals.py", "conf-pilot-stop.py",
                                    "check-confidence-independent-prereg.py"):  # fmt: skip
        bad.append("the preflight set is not the four tooling self-tests")
    if any(not (SCRIPTS / s).is_file() for s in PREFLIGHT_SCRIPTS):
        bad.append("a preflight script is missing")
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=2)
        _, sd = rig.plan()
        rc = rig.run(sd, preflight_fn=lambda: ["conf-pilot-stop.py --self-test exited 1"])
        if rc != 2 or rig.calls() or rig.counter() is not None:
            bad.append(f"a red preflight: exit {rc}, {len(rig.calls())} launches, counter {rig.counter()}")
    return bad


def _collect(rig, sd):
    rc = cmd_collect(sd, rig.const, rig.problems, root=rig.root)
    obj = json.loads((sd / "collected.json").read_text()) if (sd / "collected.json").is_file() else None
    return rc, obj


def _by_problem(obj):
    return {e["problem"]: e for e in obj["entries"]}


def check_c1(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=5)
        ids = [e["problem"] for e in ordered_entries("pilot", 1, [p["id"] for p in rig.problems], 5)]
        rig.add(ids[1], ["deliver"], final=Rig.final_for(rig.real[ids[1]], wrong=True), cost=0.5)
        rig.add(ids[2], ["deliver"], final="no final line here")
        rig.add(ids[3], ["noanalysis"])
        rig.problems.sort(key=lambda p: p["id"])
        _, sd = rig.plan()
        rig.run(sd, limit=4)
        rc, obj = _collect(rig, sd)
        if rc != 0 or obj is None:
            return [f"collect exit {rc}"]
        if stopper().validate_collected(obj) or signals().validate_for_c2(obj):
            bad.append("the collected file fails a reader's contract")
        e = _by_problem(obj)
        if e[ids[0]]["score"] != "CORRECT" or not e[ids[0]]["valid"]:
            bad.append(f"a right answer: {e[ids[0]]}")
        if e[ids[1]]["score"] != "WRONG" or e[ids[1]]["cost_usd"] != 0.5 or e[ids[1]]["wall_s"] != 4.0:
            bad.append(f"a wrong answer or its cost: {e[ids[1]]}")
        if e[ids[2]]["valid"] or e[ids[2]]["score"] is not None or not e[ids[2]]["invalid_reason"]:
            bad.append(f"no FINAL line: {e[ids[2]]}")
        if e[ids[3]]["invalid_reason"] != "NO_ANALYSIS":
            bad.append(f"no analysis: {e[ids[3]]}")
        if e[ids[4]]["status"] != "pending":
            bad.append("an entry not yet run is not listed pending")
        if obj["runs_spent_total"] != 4:
            bad.append(f"runs_spent_total {obj['runs_spent_total']}, expected 4")
        if any(e[i]["premise_planted"] != bool(rig.real[i].get("premise_planted")) for i in ids):
            bad.append("premise_planted not taken from the problem")
    return bad


def check_c2(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=5)
        ids = [p["id"] for p in rig.problems]
        rig.add(ids[0], ["review"])
        rig.add(ids[1], ["enforced_only"])
        rig.add(ids[2], ["not_established"])
        rig.add(ids[4], ["deliver"], v1=_analysis(Rig.final_for(rig.real[ids[4]]), band="LOW", answer_band=False))
        _, sd = rig.plan()
        rig.run(sd)
        rc, obj = _collect(rig, sd)
        if rc != 0:
            return [f"collect exit {rc}"]
        e = _by_problem(obj)
        H, M, L = const["HIGH"], const["MEDIUM"], const["LOW"]
        want = {
            ids[0]: ("version", H, "answer", M),
            ids[1]: ("enforced_note", H, "answer", M),
            ids[2]: ("not_established", None, "answer", H),
            ids[3]: ("no_review", None, "answer", H),
            ids[4]: ("no_review", None, "section6", L),
        }
        for pid, (src, pre, b0src, b0) in want.items():
            got = (e[pid]["prereview_source"], e[pid]["prereview_b0"], e[pid]["b0_source"], e[pid]["b0"])
            if got != (src, pre, b0src, b0):
                bad.append(f"{pid}: prereview/b0 {got}, expected {(src, pre, b0src, b0)}")
        if e[ids[0]]["panel_band"] != M or e[ids[0]]["review_error"] is not False:
            bad.append(f"panel band {e[ids[0]]['panel_band']}, error {e[ids[0]]['review_error']}")
    return bad


def check_c3(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=1)
        rig.add(rig.problems[0]["id"], ["review_error"])
        _, sd = rig.plan()
        rig.run(sd)
        rc, obj = _collect(rig, sd)
        e = obj["entries"][0] if obj else {}
        if rc != 0 or e.get("review_error") is not True or e.get("panel_band") is not None:
            return [f"a failed review: exit {rc}, {e}"]
        if e.get("prereview_source") != "version":
            return [f"a failed review's pre-review source is {e.get('prereview_source')}"]
    return []


def check_e1(const) -> list[str]:
    bad = []
    sig = signals()
    with tempfile.TemporaryDirectory() as td:
        rig = Rig(Path(td), const, n_problems=4)
        ids = [p["id"] for p in rig.problems]
        rig.add(ids[1], ["review"], final=Rig.final_for(rig.real[ids[1]], wrong=True))
        _, sd = rig.plan()
        if rig.run(sd) != 0:
            return ["the stub pilot did not finish"]
        bad += _stub_only(rig)
        rc, obj = _collect(rig, sd)
        if rc != 0:
            return bad + [f"collect exit {rc}"]
        st = stopper()
        out = st.evaluate(obj, const)
        if out["verdict"] not in ("pass", "rewrite", "stop"):
            bad.append(f"the stop evaluator gave {out['verdict']!r}")
        stub, log = sig._stub_env(Path(td), "grade", "e2e")
        os.environ["STUB_LOG"], os.environ["STUB_MODE"] = str(log), "grade"
        try:
            rc = sig.cmd_c2_check(sd / "collected.json", sd / "c2", str(stub), sleep=lambda s: None, const=const)
        finally:
            os.environ.pop("STUB_LOG", None)
            os.environ.pop("STUB_MODE", None)
        if rc != 0 or sig.cmd_c2_score(sd / "collected.json", sd / "c2", const=const) != 0:
            bad.append(f"c2-check exit {rc}")
        else:
            res = json.loads((sd / "c2" / "c2.json").read_text())["per_entry"]
            valid = [e["entry"] for e in obj["entries"] if e["valid"]]
            if sorted(res) != sorted(valid) or any(res[v]["band"] is None for v in valid):
                bad.append(f"C2 bands {res}; expected a band for every valid entry {valid}")
        if any(json.loads(x)["argv"][0] != str(stub) for x in log.read_text().splitlines()):
            bad.append("a C2 call launched something other than the stub")
    return bad


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"conf-pilot --self-test: {cid} {'FAIL' if problems else 'PASS'}", flush=True)
        if problems:
            failures.append(cid)
            for x in problems[:12]:
                print(f"    {x}")

    const = load_constants()
    control("P1-plan-order-balanced", check_p1(const))
    control("P2-plan-stages", check_p2(const))
    control("A1-argv-env", check_a1(const))
    control("K1-counter-ceilings", check_k1(const))
    control("V1-void-usage-limit-stops", check_v1(const))
    control("V2-void-cutoff-requeued-abandoned", check_v2(const))
    control("S1-resume", check_s1(const))
    control("S2-lock", check_s2(const))
    control("N1-version-snapshots", check_n1(const))
    control("F1-preflight-refuses", check_f1(const))
    control("C1-collect-contract", check_c1(const))
    control("C2-b0-and-prereview-sources", check_c2(const))
    control("C3-review-error", check_c3(const))
    control("E1-end-to-end", check_e1(const))
    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}")
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-pilot --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-pilot --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["tests/confidence-pilot/problems.json", "tests/confidence-independent/prereg.json"],
        "disclosed_bounds_anchors": [
            "launches only a stub `claude` written to a temporary directory",
            "it makes no model call and runs no live agent",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan", help="write a stage's run plan (no model call)")
    p.add_argument("--stage", required=True, choices=STAGES)
    p.add_argument("--attempt", type=int, default=1)
    p.add_argument("--problems", default=None, help="comma list (confirmation only)")
    p.add_argument("--author", default=None)
    p.add_argument("--root", default=str(DEFAULT_ROOT))
    r = sub.add_parser("run", help="launch the stage's agent runs (spends agent runs)")
    r.add_argument("--stage-dir", required=True)
    r.add_argument("--claude", default="claude")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--timeout", type=int, default=TIMEOUT_S)
    c = sub.add_parser("collect", help="build collected.json from the stage's runs (no model call)")
    c.add_argument("--stage-dir", required=True)
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return self_test()
    if args.cmd == "plan":
        only = [x.strip() for x in args.problems.split(",")] if args.problems else None
        return cmd_plan(args.stage, args.attempt, Path(args.root), load_constants(),
                        scorer().load_problems(), only, args.author)  # fmt: skip
    if args.cmd == "run":
        return cmd_run(Path(args.stage_dir), args.claude, args.limit, args.timeout)
    if args.cmd == "collect":
        return cmd_collect(Path(args.stage_dir))
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
