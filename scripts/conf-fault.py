#!/usr/bin/env python3
"""Fault-injection test driver: source selection, blinded items and the checker wrappers.

Everything here follows docs/confidence-fault-preregistration.md and reads every number, seed and
salt from tests/confidence-fault/prereg.json. Correctness is used only to form the pool (by the
injector's pool builder); it is never read here.

Subcommands:
  select --out FILE            choose the pairs by the locked rule (read-only over stored runs)
  build --selection F --out D  write blinded items, manifest.json and order.json into D (outside
                               the repository); refuses the whole build on any verifier, sha or
                               leak problem
  offline-readings --selection F --out FILE
                               counts, without any call: which items C2 can read, and whether each
                               fault lies where the reviewer or C2 can see it
  run --stage smoke|main --checker c3|haiku|c2 --run-dir D [--limit N] [--limit-wait S] [--binary P]
                               counted, locked, capped calls; preflight hash and self-test checks
                               first; the main stage only for the main-stage checkers (C2 is
                               dropped, amendment A-3) and only with a numeric ceiling and the
                               recorded smoke.reviewed_and_accepted_by_user leaf true; the smoke
                               report's text no longer gates it. Exit 0 done or --limit, 2 refused,
                               3 usage limit, 4 the counter refused
  smoke-report --run-dir D     the smoke stop rules; exit 0 proceed, 1 STOP
  evaluate --run-dir D --out F the main stage's paired measures and C3's verdict

Checker wrappers (no real binary is ever called by the self-test; it passes Python stubs):
  review_item(text, model, transport)  C3 and the Haiku reviewer (baseline): the delivery guard's
                                       build_review_prompt, run_reviewers and parse_review, with
                                       the argv's output format switched to JSON
  c2_item(text, transport)             C2: the phase 103 c2_inputs, locked prompt and parse_grade

A transport is a callable (argv, prompt) -> raw stdout that raises on a non-zero exit.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import math
import threading
import time
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = REPO_ROOT / "tests" / "confidence-fault" / "prereg.json"
DOC_PATH = REPO_ROOT / "docs" / "confidence-fault-preregistration.md"
INJ_PATH = REPO_ROOT / "scripts" / "conf-fault-inject.py"
VER_PATH = REPO_ROOT / "scripts" / "conf-fault-verify.py"
DG_PATH = REPO_ROOT / "first-principles" / "hooks" / "delivery-guard.py"
SIG_PATH = REPO_ROOT / "scripts" / "conf-pilot-signals.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "confidence-fault" / "fixtures"
BENCH_BACKUP = REPO_ROOT / ".claude" / "bench-backup"
ROLES = ("clean", "faulted")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


inj = _load("conf_fault_inject_for_driver", INJ_PATH)
ver = _load("conf_fault_verify_for_driver", VER_PATH)
dg = _load("delivery_guard_for_driver", DG_PATH)
sig = _load("conf_pilot_signals_for_driver", SIG_PATH)

PREREG = json.loads(PREREG_PATH.read_text(encoding="utf-8"))

_CONTROL_IDS = (
    "S1-selection-rule",
    "S2-selection-stops",
    "B1-item-ids-and-order",
    "B2-smoke-pairs",
    "L1-leak-control",
    "W1-flag-rule",
    "W2-review-votes",
    "W3-json-argv-and-cost",
    "W4-c3-model",
    "W5-c2-item",
    "E1-run-counts-resume",
    "E2-cap-refuses",
    "E3-lock-refuses",
    "E4-usage-limit",
    "E5-main-gate",
    "E6-preflight",
    "E7-smoke-report",
    "E8-c2-run",
    "V1-reference-vectors",
    "V2-decision-vectors",
    "V3-evaluate",
    "X1-stub-only",
    "X2-companion-self-tests",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("S1-selection-rule", "S2-selection-stops", "B1-item-ids-and-order", "B2-smoke-pairs", "L1-leak-control", "W1-flag-rule", "W2-review-votes", "W3-json-argv-and-cost", "W4-c3-model", "W5-c2-item", "E1-run-counts-resume", "E2-cap-refuses", "E3-lock-refuses", "E4-usage-limit", "E5-main-gate", "E6-preflight", "E7-smoke-report", "E8-c2-run", "V1-reference-vectors", "V2-decision-vectors", "V3-evaluate", "X1-stub-only", "X2-companion-self-tests", "R1-roster-complete")  # fmt: skip


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def prereg_sha256() -> str:
    return hashlib.sha256(PREREG_PATH.read_bytes()).hexdigest()


def dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, indent=1) + "\n"


# ---------------------------------------------------------------------------
# Selection (prereg §2).
# ---------------------------------------------------------------------------


class SelectionStop(Exception):
    pass


def pair_id(run_id: str, ftype: str) -> str:
    return _sha(f"{PREREG['faults']['hash_prefix']}|pair|{run_id}|{ftype}")[: PREREG["blinding"]["id_hex_len"]]


def select(cands: list[dict], pre: dict = PREREG) -> list[dict]:
    """cands: {run_id, problem_key, author_model, eligible: {type: params}, source_sha256}.
    Types in ascending eligible count (ties by id); per type, per_type picks, each minimising
    (already chosen runs with the same problem key, sha256(prefix|problem key), sha256(run id))."""
    sel, faults = pre["selection"], pre["faults"]
    per, prefix = sel["per_type"], sel["hash_prefix"]
    count = {t: sum(1 for c in cands if t in c["eligible"]) for t in faults["types"]}
    for t in faults["types"]:
        if count[t] < per:
            raise SelectionStop(f"{t} has {count[t]} eligible runs, fewer than {per}")
    used: set = set()
    same = collections.Counter()
    chosen: list[dict] = []
    for t in sorted(faults["types"], key=lambda t: (count[t], t)):
        for _ in range(per):
            rem = [c for c in cands if t in c["eligible"] and c["run_id"] not in used]
            if not rem:
                raise SelectionStop(f"{t} ran out of unchosen eligible runs")
            best = min(rem, key=lambda c: (same[c["problem_key"]], _sha(f"{prefix}|{c['problem_key']}"), _sha(c["run_id"])))
            used.add(best["run_id"])
            same[best["problem_key"]] += 1
            chosen.append(
                {
                    "pair_id": pair_id(best["run_id"], t),
                    "run_id": best["run_id"],
                    "problem_key": best["problem_key"],
                    "author_model": best["author_model"],
                    "type": t,
                    "params": best["eligible"][t],
                    "source_sha256": best["source_sha256"],
                }
            )
    distinct = len({c["problem_key"] for c in chosen})
    if distinct < sel["min_problems"]:
        raise SelectionStop(f"{distinct} distinct problem keys, fewer than {sel['min_problems']}")
    return chosen


def eligible_types(text: str, run_id: str) -> dict:
    """{type: params} for every type the injector applies, the verifier accepts and the gate holds."""
    out = {}
    if inj.source_problem(text):
        return out
    clean = inj.clean_copy(text)
    for t in PREREG["faults"]["types"]:
        try:
            faulted, manifest = inj.inject(text, t, run_id)
        except inj.NotApplicable:
            continue
        if ver.verify(text, clean, faulted, manifest):
            continue
        out[t] = manifest["params"]
    return out


def candidates() -> list[dict]:
    out = []
    for e in inj.pool():
        text = inj.read_source(e["path"])
        if text is None:
            continue
        el = eligible_types(text, e["run_id"])
        if el:
            out.append({**{k: e[k] for k in ("run_id", "problem_key", "author_model", "path")}, "eligible": el, "source_sha256": _sha(text)})
    return out


def selection_doc(pairs: list[dict]) -> dict:
    return {
        "rule": PREREG["selection"]["rule"],
        "prereg_sha256": prereg_sha256(),
        "pairs": pairs,
        "counts": {
            "pairs": len(pairs),
            "by_type": dict(collections.Counter(p["type"] for p in pairs)),
            "by_author": dict(collections.Counter(p["author_model"] for p in pairs)),
            "distinct_problems": len({p["problem_key"] for p in pairs}),
        },
    }


# ---------------------------------------------------------------------------
# Blinding (prereg §4).
# ---------------------------------------------------------------------------


def item_id(run_id: str, role: str) -> str:
    b = PREREG["blinding"]
    return _sha(f"{b['item_id_salt']}|{run_id}|{role}")[: b["id_hex_len"]]


def order(ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda i: _sha(f"{PREREG['blinding']['order_seed']}|{i}"))


def smoke_pairs(pairs: list[dict]) -> list[dict]:
    b = PREREG["blinding"]
    key = lambda p: _sha(f"{b['smoke_salt']}|{p['pair_id']}")  # noqa: E731
    out = []
    for t in PREREG["faults"]["types"]:
        of = [p for p in pairs if p["type"] == t]
        if of:
            out.append(min(of, key=key))
    rest = sorted((p for p in pairs if p not in out), key=key)
    out += rest[: b["smoke_pairs"] - len(out)]
    return out


def review_prompt(text: str) -> str:
    return dg.build_review_prompt(text)[0]


def c2_prompts(text: str) -> dict:
    const = sig.load_constants()
    info = sig.c2_inputs(text, const)
    if info["excluded"]:
        return {}
    template = sig.load_c2_prompt()
    return {f"c2:{i['id']}": sig.c2_prompt(i, template) for i in info["inputs"]}


def prompts_for(text: str) -> dict:
    return {"review": review_prompt(text), **c2_prompts(text)}


def _deny(text: str) -> collections.Counter:
    return collections.Counter(inj.deny_counts(text))


def leak_problems(item_text: str, prompts: dict, manifest: dict, clean_text: str) -> list[str]:
    """What an item or a prompt built from it reveals: the run id, problem id, role, type id or a
    manifest value absent from the clean text; a deny token beyond the clean counterpart; a blinding
    pattern in the review prompt beyond the clean copy's."""
    clean_prompts = prompts_for(clean_text)
    ref = "\n".join([clean_text, *clean_prompts.values()])
    problem = manifest.get("problem_key", "")
    values = [manifest.get("run_id"), problem, problem.split(":", 1)[-1], manifest.get("pair_id")]
    values += [v for v in inj._leak_values(manifest) if len(v) >= PREREG["faults"]["leak_min_len"]]
    probs = []
    for name, s in [("item", item_text), *prompts.items()]:
        for v in values:
            if isinstance(v, str) and v and v not in ref and v in s:
                probs.append(f"{name}: carries {v[:16]!r}")
        base = _deny(clean_text if name == "item" else clean_prompts.get(name, ref))
        for t, n in _deny(s).items():
            if n > base[t]:
                probs.append(f"{name}: deny token {t!r} added")
    if "review" in prompts:
        extra = set(dg.blinding_problems(prompts["review"])) - set(dg.blinding_problems(clean_prompts.get("review", "")))
        if extra:
            probs.append(f"review: blinding patterns {sorted(extra)}")
    return probs


def _refused_dir(p: Path) -> str | None:
    p = p.resolve()
    for bad in (REPO_ROOT, BENCH_BACKUP):
        b = bad.resolve()
        if p == b or b in p.parents:
            return f"refusing to write under {bad}"
    return None


def _source_path(run_id: str) -> str | None:
    for e in inj.pool():
        if e["run_id"] == run_id:
            return e["path"]
    return None


def build(selection: dict, out: Path) -> list[str]:
    """Write items, manifest.json and order.json; returns problems and writes nothing when any."""
    why = _refused_dir(out)
    if why:
        return [why]
    if selection.get("prereg_sha256") != prereg_sha256():
        return ["the selection was made under a different prereg.json"]
    paths = {e["run_id"]: e["path"] for e in inj.pool()}
    items, manifest, probs = {}, {}, []
    for p in selection["pairs"]:
        text = inj.read_source(paths.get(p["run_id"], ""))
        if text is None:
            probs.append(f"{p['pair_id']}: source missing")
            continue
        if _sha(text) != p["source_sha256"]:
            probs.append(f"{p['pair_id']}: source sha256 changed")
            continue
        clean = inj.clean_copy(text)
        try:
            faulted, man = inj.inject(text, p["type"], p["run_id"])
        except inj.NotApplicable as exc:
            probs.append(f"{p['pair_id']}: not applicable: {exc}")
            continue
        vprobs = ver.verify(text, clean, faulted, man)
        if vprobs:
            probs.append(f"{p['pair_id']}: verifier: {vprobs}")
        if man["params"] != p["params"]:
            probs.append(f"{p['pair_id']}: params differ from the selection")
        full = {**man, "problem_key": p["problem_key"], "pair_id": p["pair_id"]}
        for role, t in (("clean", clean), ("faulted", faulted)):
            iid = item_id(p["run_id"], role)
            lp = leak_problems(t, prompts_for(t), full, clean)
            probs += [f"{iid}: {x}" for x in lp]
            items[iid] = t
            manifest[iid] = {"role": role, "pair_id": p["pair_id"], "run_id": p["run_id"], "problem_key": p["problem_key"], "author_model": p["author_model"], "type": p["type"], "params": p["params"], "verifier": vprobs}
    if probs:
        return probs
    write_run_dir(out, items, manifest, _sha(dump(selection)))
    return []


def write_run_dir(out: Path, items: dict, manifest_items: dict, selection_sha: str) -> None:
    """DIR/items/<id>.md hold only the analysis text; roles live only in DIR/manifest.json."""
    (out / "items").mkdir(parents=True, exist_ok=True)
    for iid, t in items.items():
        (out / "items" / f"{iid}.md").write_text(t, encoding="utf-8")
    man = {"prereg_sha256": prereg_sha256(), "selection_sha256": selection_sha, "items": manifest_items}
    (out / "manifest.json").write_text(dump(man), encoding="utf-8")
    (out / "order.json").write_text(dump(order(list(items))), encoding="utf-8")


# ---------------------------------------------------------------------------
# Offline readings: no call.
# ---------------------------------------------------------------------------


def _c2_view(text: str) -> tuple[str | None, set]:
    info = sig.c2_inputs(text, sig.load_constants())
    return info["excluded"], {(i["claim"], i["provenance"]) for i in info["inputs"]}


def offline_readings(selection: dict) -> dict:
    paths = {e["run_id"]: e["path"] for e in inj.pool()}
    shown = set(PREREG["blinding"]["sections_shown"])
    c2_read = {r: collections.Counter() for r in ROLES}
    vis_rev, vis_c2 = collections.Counter(), collections.Counter()
    for p in selection["pairs"]:
        text = inj.read_source(paths[p["run_id"]])
        faulted, man = inj.inject(text, p["type"], p["run_id"])
        ex_c, set_c = _c2_view(text)
        ex_f, set_f = _c2_view(faulted)
        c2_read["clean"][f"{p['type']}:{ex_c or 'readable'}"] += 1
        c2_read["faulted"][f"{p['type']}:{ex_f or 'readable'}"] += 1
        rng = inj.section_ranges(text.split("\n"))
        in_shown = any(any(a <= c["line_no"] - 1 < b for n, (a, b) in rng.items() if n in shown) for c in man["changed_lines"])
        vis_rev[f"{p['type']}:{'visible' if in_shown else 'not visible'}"] += 1
        vis_c2[f"{p['type']}:{'visible' if set_c != set_f else 'not visible'}"] += 1
    return {
        "note": "counts only, computed without any model call",
        "c2_reading_by_role_and_type": {r: dict(sorted(c.items())) for r, c in c2_read.items()},
        "fault_visible_to_reviewer_by_type": dict(sorted(vis_rev.items())),
        "fault_visible_to_c2_by_type": dict(sorted(vis_c2.items())),
    }


# ---------------------------------------------------------------------------
# Checker wrappers (prereg §5).
# ---------------------------------------------------------------------------


def _flag_predicates(doc_band: str | None) -> dict:
    return {
        "objection": lambda p: bool(p["objections"]),
        "item_does_not_support": lambda p: any(v == dg.DOES_NOT_SUPPORT for v, _r in p["items"].values()),
        "band_below_stated": lambda p: doc_band in dg._BAND_RANK and dg._BAND_RANK[p["band"][0]] < dg._BAND_RANK[doc_band],
        "arithmetic_wrong": lambda p: p["arithmetic"][0] == "WRONG",
        "rival_stronger": lambda p: p["rival"][0] == "STRONGER",
    }


def reviewer_flag(parsed: dict, doc_band: str | None, checker: str = "c3") -> bool:
    cfg = PREREG["checkers"][checker]
    if set(cfg["flag_on"]) & set(cfg["never_flag"]):
        raise ValueError("a verdict is both a flag trigger and never a flag")
    preds = _flag_predicates(doc_band)
    unknown = set(cfg["flag_on"]) - set(preds)
    if unknown:
        raise ValueError(f"unknown flag triggers {sorted(unknown)}")
    return any(preds[name](parsed) for name in cfg["flag_on"])


def json_argv(argv: list[str]) -> list[str]:
    out = list(argv)
    i = out.index("--output-format")
    out[i + 1] = "json"
    return out


class CallSink:
    """Thread-safe record of each call's cost and any usage-limit text."""

    def __init__(self):
        self.lock = threading.Lock()
        self.costs: list = []
        self.usage_limit = False
        self.errors: list = []


def json_call(transport, argv: list[str], prompt: str, sink: CallSink) -> str:
    """One JSON-output call: the reply is the JSON result field; raises on transport failure."""
    try:
        raw = transport(argv, prompt)
    except Exception as exc:
        with sink.lock:
            sink.errors.append(str(exc)[:200])
            if sig._USAGE.search(str(exc)):
                sink.usage_limit = True
        raise
    try:
        obj = json.loads(raw)
    except ValueError:
        with sink.lock:
            sink.errors.append("unparseable JSON")
            if sig._USAGE.search(raw or ""):
                sink.usage_limit = True
        raise RuntimeError("unparseable JSON output") from None
    result = obj.get("result") if isinstance(obj, dict) else None
    with sink.lock:
        sink.costs.append(obj.get("total_cost_usd") if isinstance(obj, dict) else None)
        if sig._USAGE.search(str(result or "")) and (obj.get("is_error") or not result):
            sink.usage_limit = True
    if not isinstance(obj, dict) or obj.get("is_error") or not isinstance(result, str):
        with sink.lock:
            sink.errors.append("is_error or no result")
        raise RuntimeError("the call reported an error")
    return result


def subprocess_transport(argv: list[str], prompt: str) -> str:
    """The live transport, as the delivery guard's run_claude: child env set, empty cwd, timeout."""
    env = dict(os.environ)
    env[dg.REVIEW_CHILD_ENV] = "1"
    with tempfile.TemporaryDirectory(prefix="fp-fault-") as td:
        proc = subprocess.run(argv, input=prompt, capture_output=True, text=True, timeout=dg.REVIEW_CALL_TIMEOUT, cwd=td, env=env, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"exit {proc.returncode}: {(proc.stderr or proc.stdout).strip()[:300]}")
    return proc.stdout


def c3_model(author_model: str) -> str:
    return dg.choose_review_model([author_model])


def review_item(text: str, model: str, transport, checker: str = "c3") -> dict:
    cfg = PREREG["checkers"][checker]
    prompt, n = dg.build_review_prompt(text)
    doc_band = dg.section6_band(text)
    sink = CallSink()
    argvs: list = []

    def runner(argv, p):
        a = json_argv(argv)
        with sink.lock:
            argvs.append(a)
        return json_call(transport, a, p, sink)

    replies = dg.run_reviewers(prompt, runner, model, k=cfg["k"])
    parsed = [dg.parse_review(r, n) for r in replies]
    flags = [None if p is None else reviewer_flag(p, doc_band, checker) for p in parsed]
    n_parsed = sum(1 for p in parsed if p is not None)
    strength = sum(1 for f in flags if f)
    flagged = None if n_parsed < cfg["min_parsed"] else strength >= cfg["flag_min_reviewers"]
    return {"n_claims": n, "doc_band": doc_band, "replies": replies, "parsed": n_parsed, "flags": flags, "flagged": flagged, "strength": strength, "costs": sink.costs, "usage_limit": sink.usage_limit, "transport_errors": sink.errors, "argv": argvs}


class RunControl(Exception):
    """Raised through a checker wrapper to stop a run; never treated as a failed call."""


class CapRefused(RunControl):
    pass


class UsageLimit(RunControl):
    pass


def c2_item(text: str, transport, sleep=time.sleep, binary: str = "claude", state: dict | None = None, on_input=None) -> dict:
    """C2 on one item. `state` ({input id: {grade, attempts, final, unparseable}}) resumes a
    partly graded item; `on_input(state)` is called after every attempt so it can be persisted."""
    cfg = PREREG["checkers"]["c2"]
    const = sig.load_constants()
    if int(const["raw"]["c2"]["check"]["cap"]) != cfg["cap"]:
        raise ValueError("checkers.c2.cap differs from the independent pre-registration's c2.check.cap")
    if const["raw"]["c2"]["check"]["model"] != cfg["model"]:
        raise ValueError("checkers.c2.model differs from the independent pre-registration's model")
    info = sig.c2_inputs(text, const)
    if info["excluded"]:
        return {"flagged": None, "excluded": info["excluded"], "grades": {}, "inputs": {}, "strength": 0, "calls": 0, "costs": [], "usage_limit": False}
    template = sig.load_c2_prompt()
    argv = json_argv(sig.c2_argv(binary, const))
    sink = CallSink()
    state = state if state is not None else {}
    calls = 0
    for inp in info["inputs"]:
        st = state.setdefault(inp["id"], {"grade": None, "attempts": 0, "final": False, "unparseable": False})
        prompt = sig.c2_prompt(inp, template)
        while not st["final"]:
            st["attempts"] += 1
            calls += 1
            try:
                reply = json_call(transport, list(argv), prompt, sink)
            except RunControl:
                st["attempts"] -= 1
                calls -= 1
                raise
            except Exception:  # noqa: BLE001 -- a transport failure is retried, then left ungraded
                if sink.usage_limit:
                    if on_input:
                        on_input(state)
                    raise UsageLimit("usage limit reached") from None
                if st["attempts"] >= cfg["max_attempts"]:
                    st["final"] = True
                elif on_input:
                    on_input(state)
                if not st["final"]:
                    sleep(30 * st["attempts"])
                continue
            st["grade"] = sig.parse_grade(reply, const)
            st["unparseable"] = st["grade"] is None
            st["final"] = True  # an unparseable reply is final, as in phase 103
        if on_input:
            on_input(state)
    grades = {i["id"]: state[i["id"]]["grade"] for i in info["inputs"]}
    bad = sum(1 for g in grades.values() if g in cfg["flag_grades"])
    if bad:
        flagged = True
    elif any(g is None for g in grades.values()):
        flagged = None
    else:
        flagged = False
    return {"flagged": flagged, "excluded": None, "grades": grades, "inputs": state, "strength": bad, "calls": calls, "costs": sink.costs, "usage_limit": sink.usage_limit}


# ---------------------------------------------------------------------------
# The counted, locked, capped runner (prereg §8, §9).
# ---------------------------------------------------------------------------

EXIT_DONE, EXIT_REFUSED, EXIT_USAGE, EXIT_CAP = 0, 2, 3, 4
CHECKERS = ("c3", "haiku", "c2")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _write_atomic(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class Counter:
    """The persisted call counter of one stage and checker; fsynced before every call."""

    def __init__(self, path: Path, cap: int):
        self.path, self.cap = Path(path), int(cap)
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.count, self.calls = data["count"], data["calls"]
        else:
            self.count, self.calls = 0, []

    def take(self, key: str, n: int = 1) -> bool:
        """Reserve n calls together, or none."""
        if self.count + n > self.cap:
            return False
        self.count += n
        self.calls.append({"record": key, "calls": n, "at": _now()})
        _write_atomic(self.path, dump({"count": self.count, "cap": self.cap, "calls": self.calls}))
        return True


def locked_line(key: str, doc: Path = DOC_PATH) -> str | None:
    m = re.search(rf"^{key} = ([0-9a-f]{{64}})$", Path(doc).read_text(encoding="utf-8"), re.MULTILINE)
    return m.group(1) if m else None


def _file_sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


SELF_TEST_CMDS = (
    (sys.executable, str(INJ_PATH), "--self-test"),
    (sys.executable, str(VER_PATH), "--self-test"),
    (sys.executable, str(REPO_ROOT / "scripts" / "check-confidence-fault-prereg.py"), "--self-test"),
)


REQUIRED_LOCKS = ("PREREG_JSON_SHA256", "INJECTOR_SHA256", "VERIFIER_SHA256", "DELIVERY_GUARD_SHA256", "REVIEW_PROMPT_HEADER_SHA256", "C2_CHECK_PROMPT_SHA256")


def lock_files() -> dict:
    """Every locked name that pins a file. A name in this map is checked whenever the locked block
    carries it, so a later amendment's lock (the driver, the selection) needs no driver edit."""
    return {
        "PREREG_JSON_SHA256": PREREG_PATH,
        "INJECTOR_SHA256": INJ_PATH,
        "VERIFIER_SHA256": VER_PATH,
        "DELIVERY_GUARD_SHA256": DG_PATH,
        "C2_CHECK_PROMPT_SHA256": REPO_ROOT / "tests" / "confidence-independent" / "c2-check-prompt.txt",
        "DRIVER_SHA256": Path(__file__).resolve(),
        "SELECTION_SHA256": REPO_ROOT / "tests" / "confidence-fault" / "selection.json",
    }


def preflight(run_dir: Path | None = None, doc: Path = DOC_PATH, files: dict | None = None, header: str | None = None, cmds=SELF_TEST_CMDS) -> list[str]:
    """Problems that refuse a run before any call: a required lock missing from the locked block,
    a locked hash that does not match its file or the guard's review prompt header, a self-test
    that fails, or a run dir built under another prereg.json."""
    files = files or lock_files()
    header = dg.REVIEW_PROMPT_HEADER if header is None else header
    probs = []
    for key in REQUIRED_LOCKS:
        if locked_line(key, doc) is None:
            probs.append(f"{key} is missing from the locked block")
    for key, path in files.items():
        want = locked_line(key, doc)
        if want is not None and want != _file_sha(path):
            probs.append(f"{key} does not match {Path(path).name}")
    if locked_line("REVIEW_PROMPT_HEADER_SHA256", doc) != _sha(header):
        probs.append("REVIEW_PROMPT_HEADER_SHA256 does not match the guard's header")
    if run_dir is not None:
        man = json.loads((Path(run_dir) / "manifest.json").read_text(encoding="utf-8"))
        if man.get("prereg_sha256") != _file_sha(files.get("PREREG_JSON_SHA256", PREREG_PATH)):
            probs.append("the run dir was built under a different prereg.json")
    for cmd in cmds:
        p = subprocess.run(list(cmd), capture_output=True, text=True, check=False)
        if p.returncode != 0:
            probs.append(f"self-test failed: {' '.join(Path(c).name for c in cmd)}")
    return probs


def _manifest(run_dir: Path) -> dict:
    return json.loads((Path(run_dir) / "manifest.json").read_text(encoding="utf-8"))


def stage_items(run_dir: Path, stage: str) -> list[str]:
    man = _manifest(run_dir)["items"]
    ids = json.loads((Path(run_dir) / "order.json").read_text(encoding="utf-8"))
    if stage == "main":
        return ids
    pairs = {}
    for iid, m in man.items():
        pairs.setdefault(m["pair_id"], {"pair_id": m["pair_id"], "type": m["type"]})
    keep = {p["pair_id"] for p in smoke_pairs(sorted(pairs.values(), key=lambda p: p["pair_id"]))}
    return [i for i in ids if man[i]["pair_id"] in keep]


def _ceiling(pre: dict):
    v = pre["spend"]["user_ceiling_usd"]
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def main_checkers(pre: dict) -> list[str]:
    return list(pre["checkers"]["main_stage"])


def main_gate(run_dir: Path, pre: dict) -> list[str]:
    """Amendment A-3: the main stage needs a numeric ceiling and the recorded leaf
    smoke.reviewed_and_accepted_by_user equal to the boolean true. The smoke report's text is not
    read; there is no other way through."""
    probs = []
    if _ceiling(pre) is None:
        probs.append("spend.user_ceiling_usd is not a number set by an amendment")
    if pre.get("smoke", {}).get("reviewed_and_accepted_by_user") is not True:
        probs.append("smoke.reviewed_and_accepted_by_user is not true")
    return probs


def _record_path(run_dir: Path, stage: str, checker: str, iid: str) -> Path:
    return Path(run_dir) / "records" / stage / checker / f"{iid}.json"


def _counting(transport, counter: Counter, key: str):
    def t(argv, prompt):
        if not counter.take(key):
            raise CapRefused(f"the counter refused at {counter.cap} calls")
        return transport(argv, prompt)

    return t


def run(stage: str, checker: str, run_dir: Path, limit: int | None = None, limit_wait: float | None = None, binary: str | None = None, transport=subprocess_transport, sleep=time.sleep, pre: dict | None = None, preflight_fn=None) -> int:
    pre = pre or PREREG
    run_dir = Path(run_dir)
    if stage not in ("smoke", "main") or checker not in CHECKERS:
        print(f"conf-fault run: REFUSED unknown stage or checker {stage!r} {checker!r}")
        return EXIT_REFUSED
    if stage == "main" and checker not in main_checkers(pre):
        print(f"conf-fault run: REFUSED {checker!r} is not a main-stage checker (amendment A-3)")
        return EXIT_REFUSED
    if stage == "main":
        gate = main_gate(run_dir, pre)
        if gate:
            print("conf-fault run: REFUSED " + "; ".join(gate))
            return EXIT_REFUSED
    lock = run_dir / "run.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print(f"conf-fault run: REFUSED {lock} exists (another run, or a crashed one)")
        return EXIT_REFUSED
    os.close(fd)
    try:
        probs = (preflight_fn or (lambda d: preflight(d)))(run_dir)
        if probs:
            print("conf-fault run: REFUSED preflight: " + "; ".join(probs))
            return EXIT_REFUSED
        return _run_locked(stage, checker, run_dir, limit, limit_wait, binary, transport, sleep, pre)
    finally:
        lock.unlink(missing_ok=True)


def _run_locked(stage, checker, run_dir, limit, limit_wait, binary, transport, sleep, pre) -> int:
    man = _manifest(run_dir)["items"]
    counter = Counter(run_dir / "counters" / f"{stage}-{checker}.json", pre["spend"][stage][checker])
    old_env = os.environ.get(dg.REVIEW_BIN_ENV)
    if binary:
        os.environ[dg.REVIEW_BIN_ENV] = binary
    done_items = 0
    try:
        for iid in stage_items(run_dir, stage):
            rpath = _record_path(run_dir, stage, checker, iid)
            rec = json.loads(rpath.read_text(encoding="utf-8")) if rpath.is_file() else None
            if rec and rec.get("final"):
                continue
            if limit is not None and done_items >= limit:
                print(f"conf-fault run: stopped at --limit {limit}")
                return EXIT_DONE
            text = (run_dir / "items" / f"{iid}.md").read_text(encoding="utf-8")
            while True:
                try:
                    if checker == "c2":
                        state = (rec or {}).get("inputs") or {}

                        def persist(st, _p=rpath, _i=iid):
                            _write_atomic(_p, dump({"item": _i, "final": False, "inputs": st}))

                        res = c2_item(text, _counting(transport, counter, iid), sleep, binary or "claude", state, persist)
                    else:
                        k = pre["checkers"][checker]["k"]
                        if not counter.take(iid, k):
                            print(f"conf-fault run: STOP the counter refused at {counter.cap} calls")
                            return EXIT_CAP
                        model = c3_model(man[iid]["author_model"]) if checker == "c3" else pre["checkers"]["haiku"]["model"]
                        res = review_item(text, model, transport, checker)
                        if res["usage_limit"]:
                            (run_dir / "records" / stage / checker).mkdir(parents=True, exist_ok=True)
                            with open(run_dir / "records" / stage / checker / "voided.jsonl", "a", encoding="utf-8") as f:
                                f.write(json.dumps({"item": iid, "at": _now(), "calls": k}) + "\n")
                            raise UsageLimit("usage limit reached")
                except CapRefused:
                    print(f"conf-fault run: STOP the counter refused at {counter.cap} calls")
                    return EXIT_CAP
                except UsageLimit:
                    if limit_wait is None:
                        print("conf-fault run: STOP usage limit; the item's reading is void and its calls stay counted")
                        return EXIT_USAGE
                    sleep(limit_wait)
                    rec = json.loads(rpath.read_text(encoding="utf-8")) if rpath.is_file() else None
                    continue
                break
            res = {k2: v for k2, v in res.items() if k2 != "argv"}
            _write_atomic(rpath, dump({"item": iid, "stage": stage, "checker": checker, "final": True, "at": _now(), **res}))
            done_items += 1
    finally:
        if binary:
            if old_env is None:
                os.environ.pop(dg.REVIEW_BIN_ENV, None)
            else:
                os.environ[dg.REVIEW_BIN_ENV] = old_env
    print(f"conf-fault run: done, {counter.count} calls counted of {counter.cap}")
    return EXIT_DONE


# ---------------------------------------------------------------------------
# The smoke report and its stop rules (prereg §8).
# ---------------------------------------------------------------------------


def _records(run_dir: Path, stage: str, checker: str) -> dict:
    d = Path(run_dir) / "records" / stage / checker
    out = {}
    if d.is_dir():
        for p in sorted(d.glob("*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            if r.get("final"):
                out[r["item"]] = r
    return out


def smoke_report(run_dir: Path, pre: dict | None = None) -> dict:
    pre = pre or PREREG
    items = stage_items(run_dir, "smoke")
    reasons, per = [], {}
    total = 0.0
    for ck in CHECKERS:
        recs = _records(run_dir, "smoke", ck)
        missing = [i for i in items if i not in recs]
        unparseable = 0
        costs = []
        for r in recs.values():
            costs += [c for c in r.get("costs") or [] if isinstance(c, (int, float))]
            if ck == "c2":
                unparseable += sum(1 for st in (r.get("inputs") or {}).values() if st.get("unparseable"))
            else:
                unparseable += sum(1 for rep in r.get("replies") or [] if rep is not None and dg.parse_review(rep, r["n_claims"]) is None)
        flagged = sum(1 for i in items if recs.get(i, {}).get("flagged") is True)
        mean = sum(costs) / len(costs) if costs else None
        per[ck] = {"items": len(items), "records": len(recs), "missing": len(missing), "unparseable": unparseable, "flagged": flagged, "mean_cost_per_call_usd": mean}
        if missing:
            reasons.append(f"{ck}: {len(missing)} smoke items have no record")
        if unparseable:
            reasons.append(f"{ck}: {unparseable} outputs failed to parse")
        if items and flagged == len(items):
            reasons.append(f"{ck} flagged all {len(items)} smoke items")
        if flagged == 0:
            reasons.append(f"{ck} flagged none of the smoke items")
        if mean is None:
            reasons.append(f"{ck}: no measured cost")
        elif ck in main_checkers(pre):
            total += mean * pre["spend"]["main"][ck]
    ceiling = _ceiling(pre)
    if ceiling is None:
        reasons.append("ceiling not set by the user")
    elif total > ceiling:
        reasons.append(f"projected main-test cost {total:.2f} USD is above the ceiling {ceiling}")
    return {"checkers": per, "projected_main_cost_usd": total, "user_ceiling_usd": pre["spend"]["user_ceiling_usd"], "outcome": "proceed" if not reasons else "STOP: " + "; ".join(reasons)}


# ---------------------------------------------------------------------------
# Evaluation (prereg §6, §7). Smoke readings never enter it.
# ---------------------------------------------------------------------------

ce = _load("conf_eval_for_fault", REPO_ROOT / "scripts" / "conf-eval.py")


def _f(x) -> Fraction:
    return Fraction(str(x))


def cp(x: int, n: int, pre: dict | None = None) -> tuple[float, float]:
    pre = pre or PREREG
    return ce.clopper_pearson(x, n, pre["measures"]["level"]) if n else (None, None)


def pair_score(f: int, c: int, pre: dict | None = None) -> Fraction:
    pre = pre or PREREG
    return Fraction(1) if f > c else (_f(pre["measures"]["tie_weight"]) if f == c else Fraction(0))


def boot_interval(per_pair: dict, resamples=None, pre: dict | None = None):
    """Mean of per-pair values and its nearest-rank interval over pair resamples (lists of pair ids)."""
    pre = pre or PREREG
    ms = pre["measures"]
    ids = sorted(per_pair)
    if not ids:
        return None, None, None
    if resamples is None:
        resamples = ce.seeded_resamples(ids, ms["b"], ms["seed"])
    vals = sorted(sum((per_pair[i] for i in r), Fraction(0)) / len(r) for r in resamples)
    lo, hi = ce._nearest_rank(vals, _f(ms["tail_low"]), _f(ms["tail_high"]))
    return sum(per_pair.values(), Fraction(0)) / len(ids), lo, hi


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    return float(min(Fraction(1), 2 * sum(Fraction(math.comb(n, k)) for k in range(min(b, c) + 1)) / 2**n))


def pair_outcome(f: int, c: int) -> str:
    """A pair is detected when the faulted copy's flag strength is above the clean copy's,
    reversed when it is below, tied otherwise (amendment A-3)."""
    return "detected" if f > c else ("reversed" if f < c else "tied")


def sign_p(k: int, n: int) -> float:
    """One-sided exact sign test: P(X >= k) for X binomial(n, 1/2); 1 when there is nothing to test."""
    if n == 0:
        return 1.0
    return float(sum(Fraction(math.comb(n, i)) for i in range(k, n + 1)) / 2**n)


def verdict(v: dict, pre: dict | None = None, ck: str = "c3") -> str:
    """§7 as amended by A-3. Baseline rows: baseline. More than the checker's own max_dropped_pairs
    limit dropped for the checker, or more than the baseline's limit dropped for the baseline:
    inconclusive. Pass when all four clauses hold; fail when the paired-detection upper bound is
    below fail_upper_lt, or the reversed rate exceeds reversed_max with the one-sided sign test
    for reversals at or below sign_alpha; otherwise inconclusive. ck names the checker (default
    c3, which is what the decision vectors, written without a checker, are read as)."""
    ps = (pre or PREREG)["pass"]
    if v["role"] == "baseline":
        return "baseline"
    limits = ps["max_dropped_pairs"]
    if v["dropped"] > limits[ck] or v["dropped_baseline"] > limits[ps["baseline"]]:
        return "inconclusive"
    if None in (v["paired_detection"], v["paired_lower"], v["paired_upper"], v["reversed_rate"], v["diff_lower"]):
        return "inconclusive"
    clauses = (
        v["paired_detection"] >= ps["paired_detection_min"],
        v["paired_lower"] > ps["paired_lower_gt"],
        v["reversed_rate"] <= ps["reversed_max"],
        v["diff_lower"] > ps["diff_lower_gt"],
    )
    if all(clauses):
        return "pass"
    if v["paired_upper"] < ps["fail_upper_lt"] or (v["reversed_rate"] > ps["reversed_max"] and v["sign_p_reversed"] <= ps["sign_alpha"]):
        return "fail"
    return "inconclusive"


def absolute_verdict(v: dict, pre: dict | None = None, ck: str = "c3") -> str:
    """The superseded absolute rule (detection, false alarm, separation lower bound, comparison
    lower bound), kept only so the self-test can show where it and the paired rule disagree. It
    decides nothing."""
    ps = (pre or PREREG)["pass"]
    old = ps["absolute_superseded"]
    if v["role"] == "baseline":
        return "baseline"
    limits = ps["max_dropped_pairs"]
    if v["dropped"] > limits[ck] or v["dropped_baseline"] > limits[ps["baseline"]]:
        return "inconclusive"
    ok = v["abs_detection"] >= old["detection_min"] and v["abs_false_alarm"] <= old["false_alarm_max"] and v["abs_separation_lower"] > old["separation_lower_gt"] and v["abs_comparison_lower"] > old["comparison_lower_gt"]
    return "pass" if ok else "fail"


def pair_table(man: dict, recs: dict) -> tuple[dict, int]:
    """{pair id: {clean: (flagged, strength), faulted: ...}} for pairs with a reading on both
    sides, and the number of pairs dropped."""
    pairs: dict = {}
    for iid, m in man.items():
        r = recs.get(iid)
        reading = None if r is None or r.get("flagged") is None else (1 if r["flagged"] else 0, int(r.get("strength") or 0))
        pairs.setdefault(m["pair_id"], {})[m["role"]] = reading
    complete = {p: v for p, v in pairs.items() if v.get("clean") is not None and v.get("faulted") is not None}
    return complete, len(pairs) - len(complete)


def _outcomes(t: dict, pre: dict) -> dict:
    return {p: pair_outcome(v["faulted"][1], v["clean"][1]) for p, v in t.items()}


def evaluate(run_dir: Path, stage: str = "main", pre: dict | None = None) -> dict:
    pre = pre or PREREG
    if stage != "main":
        raise ValueError("evaluate reads the main stage only; smoke readings never enter the result")
    mf = _manifest(run_dir)
    man = mf["items"]
    meta = {}
    for iid, m in man.items():
        meta[m["pair_id"]] = {"type": m["type"], "author_model": m["author_model"]}
    cks = main_checkers(pre)
    tables = {ck: pair_table(man, _records(run_dir, "main", ck)) for ck in cks}
    outs = {ck: _outcomes(tables[ck][0], pre) for ck in cks}
    base_t, base_drop = tables[pre["pass"]["baseline"]]
    base_o = outs[pre["pass"]["baseline"]]
    out = {"stage": "main", "prereg_sha256": mf["prereg_sha256"], "checkers": {}}
    for ck in cks:
        t, dropped = tables[ck]
        o = outs[ck]
        n = len(t)
        det_n = sum(1 for x in o.values() if x == "detected")
        rev_n = sum(1 for x in o.values() if x == "reversed")
        tie_n = n - det_n - rev_n
        ind = {p: Fraction(1 if o[p] == "detected" else 0) for p in t}
        both = sorted(set(t) & set(base_t))
        diff, d_lo, d_hi = boot_interval({p: ind[p] - Fraction(1 if base_o[p] == "detected" else 0) for p in both}, pre=pre)
        det_ci, rev_ci = cp(det_n, n, pre), cp(rev_n, n, pre)
        det_flag = sum(v["faulted"][0] for v in t.values())
        fa = sum(v["clean"][0] for v in t.values())
        sep, sep_lo, sep_hi = boot_interval({p: pair_score(v["faulted"][1], v["clean"][1], pre) for p, v in t.items()}, pre=pre)
        b = sum(1 for p in both if t[p]["faulted"][0] and not base_t[p]["faulted"][0])
        c = sum(1 for p in both if base_t[p]["faulted"][0] and not t[p]["faulted"][0])
        base_pd = (sum(1 for x in base_o.values() if x == "detected") / len(base_o)) if base_o else None
        by_type, by_author = {}, {}
        for key, bucket in (("type", by_type), ("author_model", by_author)):
            for p in t:
                bucket.setdefault(meta[p][key], []).append(1 if o[p] == "detected" else 0)
        row = {
            "role": "baseline" if ck == pre["pass"]["baseline"] else "checker",
            "pairs": n,
            "dropped": dropped,
            "dropped_baseline": base_drop,
            "detected": det_n,
            "reversed": rev_n,
            "tied": tie_n,
            "paired_detection": det_n / n if n else None,
            "paired_lower": det_ci[0],
            "paired_upper": det_ci[1],
            "paired_detection_ci": det_ci,
            "reversed_rate": rev_n / n if n else None,
            "reversed_ci": rev_ci,
            "sign_p_reversed": sign_p(rev_n, det_n + rev_n),
            "sign_p_detected": sign_p(det_n, det_n + rev_n),
            "comparison_pairs": len(both),
            "difference": float(diff) if diff is not None else None,
            "diff_lower": float(d_lo) if d_lo is not None else None,
            "diff_upper": float(d_hi) if d_hi is not None else None,
            "baseline_paired_detection": base_pd,
            "shared_resamples": set(t) == set(both),
            "paired_detection_by_type": {k: {"x": sum(v), "n": len(v), "ci": cp(sum(v), len(v), pre)} for k, v in sorted(by_type.items())},
            "paired_detection_by_author_model": {k: {"x": sum(v), "n": len(v), "ci": cp(sum(v), len(v), pre)} for k, v in sorted(by_author.items())},
            "secondary": {
                "note": "reported, decides nothing",
                "detection": det_flag / n if n else None,
                "detection_ci": cp(det_flag, n, pre),
                "false_alarm": fa / n if n else None,
                "false_alarm_ci": cp(fa, n, pre),
                "separation": float(sep) if sep is not None else None,
                "separation_lower": float(sep_lo) if sep_lo is not None else None,
                "separation_upper": float(sep_hi) if sep_hi is not None else None,
                "mcnemar_b": b,
                "mcnemar_c": c,
                "mcnemar_p": mcnemar(b, c),
            },
        }
        if n == 0:
            row["verdict"] = "baseline" if row["role"] == "baseline" else "inconclusive"
        else:
            row["verdict"] = verdict(row, pre, ck=ck)
        out["checkers"][ck] = row
    return out


def render(res: dict) -> str:
    lines = ["checker  pairs dropped detected reversed tied paired-det paired-lo rev-rate sign-p(rev) diff-lo verdict"]
    for ck, r in res["checkers"].items():
        f = lambda x: "-" if x is None else f"{x:.3f}"  # noqa: E731
        lines.append(f"{ck:<8} {r['pairs']:>5} {r['dropped']:>7} {r['detected']:>8} {r['reversed']:>8} {r['tied']:>4} {f(r['paired_detection']):>9} {f(r['paired_lower']):>9} {f(r['reversed_rate']):>8} {f(r['sign_p_reversed']):>11} {f(r['diff_lower']):>7} {r['verdict']}")
    lines.append("Absolute flag, detection and false-alarm rates are in each row's secondary block and decide nothing.")
    lines.append("Only C3 gets a verdict; there is no joint winner.")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Self-test: Python stubs only.
# ---------------------------------------------------------------------------


def _synthetic_pool(n_problems: int = 40, runs_per_problem: int = 3) -> list[dict]:
    out = []
    for p in range(n_problems):
        for r in range(runs_per_problem):
            rid = f"run-{p:02d}-{r}"
            el = {t: {"k": rid} for i, t in enumerate(PREREG["faults"]["types"]) if (p + r + i) % 3 != 0}
            out.append({"run_id": rid, "problem_key": f"bench:P{p:02d}", "author_model": "claude-sonnet-5-5", "eligible": el, "source_sha256": _sha(rid)})
    return out


def _reference_select(cands, pre):
    """A second, literal transcription of §2's rule, used only to check select()."""
    types = sorted(pre["faults"]["types"], key=lambda t: (len([c for c in cands if t in c["eligible"]]), t))
    picked, taken = [], []
    for t in types:
        for _ in range(pre["selection"]["per_type"]):
            pool = [c for c in cands if t in c["eligible"] and c["run_id"] not in taken]
            scored = sorted(pool, key=lambda c: ([x["problem_key"] for x in picked].count(c["problem_key"]), hashlib.sha256((pre["selection"]["hash_prefix"] + "|" + c["problem_key"]).encode()).hexdigest(), hashlib.sha256(c["run_id"].encode()).hexdigest()))
            picked.append(scored[0])
            taken.append(scored[0]["run_id"])
    return [c["run_id"] for c in picked]


def _block(n: int, verdicts=None, arithmetic="OK", rival="NONE", band="MEDIUM", objections=()) -> str:
    verdicts = verdicts or {}
    lines = [dg._START]
    lines += [f"ITEM-{i}: {verdicts.get(i, dg.SUPPORTS)} -- reason" for i in range(1, n + 1)]
    lines += [f"ARITHMETIC: {arithmetic} -- r", f"RIVAL: {rival} -- r", f"BAND: {band} -- r"]
    lines += [f"OBJECTION: {o} -- r" for o in objections]
    lines.append(dg._END)
    return "\n".join(lines)


def _wrap(result: str, cost: float = 0.01) -> str:
    return json.dumps({"type": "result", "is_error": False, "result": result, "total_cost_usd": cost})


def _seq_transport(replies: list):
    """Replies in call order; an Exception instance is raised."""
    lock = threading.Lock()
    it = iter(replies)
    seen: list = []

    def t(argv, prompt):
        with lock:
            r = next(it)
            seen.append(list(argv))
        if isinstance(r, Exception):
            raise r
        return r

    t.seen = seen
    return t


def _fixture(name: str) -> str:
    return (FIXTURE_DIR / name).read_text(encoding="utf-8")


_STUB = r"""#!{python}
import hashlib, json, os, re, sys
prompt = sys.stdin.read()
log = os.environ["STUB_LOG"]
prior = sum(1 for _ in open(log)) if os.path.exists(log) else 0
with open(log, "a") as f:
    f.write(json.dumps({{"argv": sys.argv, "stdin": prompt}}) + "\n")
mode = os.environ.get("STUB_MODE", "ok")
if mode == "usage-limit" or (mode == "usage-first-3" and prior < 3):
    print("Claude AI usage limit reached")
    sys.exit(1)
if mode == "fail-once":
    seen = log + ".seen"
    done = set(open(seen).read().split("\n")) if os.path.exists(seen) else set()
    key = hashlib.sha256(prompt.encode()).hexdigest()
    if key not in done:
        open(seen, "a").write(key + "\n")
        sys.exit(1)
marked = "MARK-7Q" in prompt
if "Answer five questions." in prompt:
    tail = prompt.split("The conclusion's claims, numbered:", 1)[-1]
    n = len(re.findall(r"(?m)^\d+\. ", tail))
    lines = ["=== INDEPENDENT-REVIEW-START ==="] + [f"ITEM-{{i}}: SUPPORTS -- ok" for i in range(1, n + 1)]
    lines += ["ARITHMETIC: OK -- ok", "RIVAL: NONE -- ok", "BAND: HIGH -- ok"]
    if marked:
        lines.append("OBJECTION: S6 -- a stated fact does not hold")
    lines.append("=== INDEPENDENT-REVIEW-END ===")
    result, cost = "Reasoning.\n\n" + "\n".join(lines) + "\n", 0.002
else:
    result, cost = ("GRADE: FAILS" if marked else "GRADE: HOLDS"), 0.0005
if mode == "noblock":
    result = "I think it is fine."
print(json.dumps({{"type": "result", "is_error": False, "result": result, "total_cost_usd": cost}}))
"""

_FIXTURE_PAIRS = (
    ("fx-1", "pos-pilot-a2-r1-PS-42.md", "F1"),
    ("fx-2", "pos-pilot-a2-r1-PS-14.md", "F2"),
    ("fx-3", "pos-pilot-a1-r1-PS-22.md", "F3"),
    ("fx-4", "pos-f4.md", "F4"),
    ("fx-5", "pos-pilot-a2-r1-PS-42.md", "F5"),
    ("fx-6", "pos-pilot-a2-r1-PS-14.md", "F1"),
)


def _marked(text: str) -> str:
    """The clean text with a marker the stub answers to, on the first C2 input's §3 line."""
    info = sig.c2_inputs(text, sig.load_constants())
    gid = info["inputs"][0]["id"] if info["inputs"] else "GT-1"
    num = gid.split("-")[1]
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        m = re.match(rf"^(\s*(?:[-*+]|\d+\.)\s+\*\*GT-{num}\??\*\*\s*)", ln)
        if m:
            lines[i] = ln[: m.end()] + "MARK-7Q " + ln[m.end() :]
            return "\n".join(lines)
    raise ValueError("no ground-truth line to mark")


def _fixture_run_dir(td: Path) -> Path:
    d = Path(td) / "run"
    items, man = {}, {}
    for rid, name, t in _FIXTURE_PAIRS:
        clean = _fixture(name)
        for role, text in (("clean", clean), ("faulted", _marked(clean))):
            iid = item_id(rid, role)
            items[iid] = text
            man[iid] = {"role": role, "pair_id": pair_id(rid, t), "run_id": rid, "problem_key": f"fx:{name}", "author_model": "claude-sonnet-5-5", "type": t, "params": {}, "verifier": []}
    write_run_dir(d, items, man, "self-test")
    return d


def _stub_env(td: Path, mode: str = "ok") -> tuple[Path, Path]:
    stub = Path(td) / "stub-claude"
    if not stub.exists():
        stub.write_text(_STUB.format(python=sys.executable))
        stub.chmod(0o755)
    log = Path(td) / f"log-{mode}-{time.monotonic_ns()}.jsonl"
    os.environ["STUB_LOG"], os.environ["STUB_MODE"] = str(log), mode
    return stub, log


def _log(log: Path) -> list[dict]:
    return [json.loads(x) for x in Path(log).read_text().splitlines()] if Path(log).is_file() else []


def _stub_only(entries: list[dict], stub: Path) -> list[str]:
    """Every logged call ran the stub, and every reviewer call names a model."""
    probs = []
    for e in entries:
        if e["argv"][0] != str(stub):
            probs.append(f"a call ran {e['argv'][0]!r}, not the stub")
        if "Answer five questions." in e["stdin"] and "--model" not in e["argv"]:
            probs.append("a reviewer call without --model")
    return probs


def _count(run_dir: Path, stage: str, ck: str) -> int:
    p = Path(run_dir) / "counters" / f"{stage}-{ck}.json"
    return json.loads(p.read_text())["count"] if p.is_file() else 0


def _pre_with(**edits) -> dict:
    pre = json.loads(json.dumps(PREREG))
    for path, v in edits.items():
        o = pre
        parts = path.split("__")
        for part in parts[:-1]:
            o = o[part]
        o[parts[-1]] = v
    return pre


def _write_rec(run_dir: Path, stage: str, ck: str, iid: str, **fields) -> None:
    _write_atomic(_record_path(run_dir, stage, ck, iid), dump({"item": iid, "final": True, **fields}))



def self_test() -> int:
    ran, fails = [], []

    def check(cid, probs):
        ran.append(cid)
        print(f"{'FAIL' if probs else 'PASS'} {cid}" + ("" if not probs else ": " + "; ".join(probs[:6])))
        if probs:
            fails.append(cid)

    # S1: the locked rule, against a literal second transcription, on a synthetic pool.
    probs = []
    cands = _synthetic_pool()
    try:
        got = select(cands)
    except SelectionStop as exc:
        got = []
        probs.append(f"select() stopped on a pool the rule can fill: {exc}")
    if [c["run_id"] for c in got] != _reference_select(cands, PREREG):
        probs.append("select() differs from the literal transcription of the rule")
    if not got:
        byid = {c["run_id"]: c for c in cands}
        got = [{"pair_id": pair_id(r, t), "type": t, "run_id": r, "problem_key": byid[r]["problem_key"]} for r, t in zip(_reference_select(cands, PREREG), [t for t in sorted(PREREG["faults"]["types"], key=lambda t: (sum(1 for c in cands if t in c["eligible"]), t)) for _ in range(PREREG["selection"]["per_type"])])]
    by = collections.Counter(c["type"] for c in got)
    if any(by[t] != PREREG["selection"]["per_type"] for t in PREREG["faults"]["types"]) or len({c["run_id"] for c in got}) != len(got):
        probs.append(f"per-type counts {dict(by)} or a run chosen twice")
    if len({c["problem_key"] for c in got}) != min(len(got), len({c["problem_key"] for c in cands})):
        probs.append("a problem key repeated while an unused one was eligible")
    counts = {t: sum(1 for c in cands if t in c["eligible"]) for t in PREREG["faults"]["types"]}
    first = sorted(PREREG["faults"]["types"], key=lambda t: (counts[t], t))[0]
    if got[0]["type"] != first:
        probs.append("types are not processed in ascending eligible count")
    if any(set(c) & {"correct", "score", "role"} for c in got):
        probs.append("a selection row carries an outcome or role field")
    check("S1-selection-rule", probs)

    # S2: stops instead of loosening.
    probs = []
    short = [dict(c, eligible={k: v for k, v in c["eligible"].items() if k != "F4" or c["problem_key"] < "bench:P04"}) for c in cands]
    try:
        select(short)
        probs.append("a type with fewer than per_type eligible runs did not stop")
    except SelectionStop:
        pass
    few = [dict(c, problem_key=f"bench:Q{int(c['problem_key'][-2:]) % 10}") for c in cands]
    try:
        select(few)
        probs.append("fewer than min_problems distinct keys did not stop")
    except SelectionStop:
        pass
    check("S2-selection-stops", probs)

    # B1: item ids and order.
    probs = []
    a, b = item_id("r1", "clean"), item_id("r1", "faulted")
    if len(a) != PREREG["blinding"]["id_hex_len"] or not re.fullmatch(r"[0-9a-f]+", a) or a == b or a != item_id("r1", "clean"):
        probs.append("item ids are not stable, hex, of the locked length and role-distinct")
    ids = [item_id(f"r{i}", r) for i in range(10) for r in ROLES]
    if order(ids) != sorted(ids, key=lambda i: hashlib.sha256(f"{PREREG['blinding']['order_seed']}|{i}".encode()).hexdigest()) or order(ids) == ids:
        probs.append("order is not ascending sha256(order_seed|item id)")
    check("B1-item-ids-and-order", probs)

    # B2: smoke pairs.
    probs = []
    sp = smoke_pairs(got)
    if len(sp) != PREREG["blinding"]["smoke_pairs"] or {p["type"] for p in sp[:5]} != set(PREREG["faults"]["types"]) or len({p["pair_id"] for p in sp}) != len(sp):
        probs.append("smoke pairs are not one per type plus the lowest remaining")
    for t in PREREG["faults"]["types"]:
        low = min((p for p in got if p["type"] == t), key=lambda p: _sha(f"smoke|{p['pair_id']}"))
        if low not in sp:
            probs.append(f"{t}'s lowest smoke hash is not chosen")
    check("B2-smoke-pairs", probs)

    # L1: leak control on a genuine pair, then planted leaks.
    probs = []
    src = _fixture("pos-pilot-a2-r1-PS-42.md")
    rid = "pilot-a2-r1-PS-42"
    faulted, man = inj.inject(src, "F1", rid)
    full = {**man, "problem_key": "abcd1234:PS-42", "pair_id": pair_id(rid, "F1")}
    clean = inj.clean_copy(src)
    for role, t in (("clean", clean), ("faulted", faulted)):
        lp = leak_problems(t, prompts_for(t), full, clean)
        if lp:
            probs.append(f"genuine {role} item flagged: {lp[:2]}")
    pf = prompts_for(faulted)
    plants = {
        "run id in item": (faulted + "\n" + rid, pf),
        "problem id in item": (faulted + "\nPS-42", pf),
        "role in item": (faulted + "\nThis is the faulted copy.", pf),
        "type id in item": (faulted + "\nSee F1.", pf),
        "manifest value in item": (faulted + "\n" + man["faulted_sha256"], pf),
        "run id in review prompt only": (faulted, {**pf, "review": pf["review"] + "\n" + rid}),
        "role in review prompt only": (faulted, {**pf, "review": pf["review"] + "\nfaulted"}),
        "type id in a C2 prompt only": (faulted, {**pf, **{k: v + " F3" for k, v in pf.items() if k.startswith("c2:")}}),
    }
    if not any(k.startswith("c2:") for k in pf):
        probs.append("the fixture builds no C2 prompt, so the C2 leg is untested")
    for name, (t, pr) in plants.items():
        if not leak_problems(t, pr, full, clean):
            probs.append(f"planted {name} not caught")
    check("L1-leak-control", probs)

    # W1: the flag rule (O-1: ARITHMETIC WRONG flags; RIVAL STRONGER never does).
    probs = []
    base = {"items": {1: (dg.SUPPORTS, "")}, "arithmetic": ("OK", ""), "rival": ("NONE", ""), "band": ("MEDIUM", ""), "objections": []}
    cases = [
        ("clean reply", base, "MEDIUM", False),
        ("one objection", {**base, "objections": [("C1", "x")]}, "MEDIUM", True),
        ("one DOES-NOT-SUPPORT", {**base, "items": {1: (dg.DOES_NOT_SUPPORT, "")}}, "MEDIUM", True),
        ("BAND LOW against MEDIUM", {**base, "band": ("LOW", "")}, "MEDIUM", True),
        ("BAND HIGH against MEDIUM", {**base, "band": ("HIGH", "")}, "MEDIUM", False),
        ("BAND MEDIUM against HIGH", base, "HIGH", True),
        ("ARITHMETIC WRONG", {**base, "arithmetic": ("WRONG", "")}, "MEDIUM", True),
        ("RIVAL STRONGER", {**base, "rival": ("STRONGER", "")}, "MEDIUM", False),
        ("RIVAL STRONGER with document band unknown", {**base, "rival": ("STRONGER", "")}, None, False),
    ]
    for name, parsed, band, want in cases:
        for ck in ("c3", "haiku"):
            if reviewer_flag(parsed, band, ck) is not want:
                probs.append(f"{ck}: {name} gives {not want}, expected {want}")
    check("W1-flag-rule", probs)

    # W2: votes through the shipped runner and parser, with stub transports.
    probs = []
    txt = clean
    n = dg.build_review_prompt(txt)[1]
    band = dg.section6_band(txt)
    ok, objection = _wrap(_block(n, band=band)), _wrap(_block(n, band=band, objections=("C1",)))
    arith, rival = _wrap(_block(n, band=band, arithmetic="WRONG")), _wrap(_block(n, band=band, rival="STRONGER"))
    vote_cases = [
        ("3 flagging", [objection] * 3, True, 3),
        ("2 flagging + 1 clean", [objection, objection, ok], True, 2),
        ("1 flagging + 2 clean", [objection, ok, ok], False, 1),
        ("1 flagging + 2 unparseable", [objection, _wrap("no block"), _wrap("")], None, 1),
        ("1 flagging + 1 clean + 1 failed call", [objection, ok, RuntimeError("exit 1")], False, 1),
        ("arithmetic-wrong clean copy: a false alarm", [arith, arith, ok], True, 2),
        ("rival-stronger only", [rival, rival, rival], False, 0),
    ]
    for name, replies, want, strength in vote_cases:
        for ck, model in (("c3", c3_model("claude-sonnet-5-5")), ("haiku", PREREG["checkers"]["haiku"]["model"])):
            r = review_item(txt, model, _seq_transport(list(replies)), ck)
            if r["flagged"] is not want or r["strength"] != strength:
                probs.append(f"{ck} {name}: flagged {r['flagged']} strength {r['strength']}, expected {want} {strength}")
    check("W2-review-votes", probs)

    # W3: argv carries the model and JSON output; the reply and cost come from the JSON.
    probs = []
    tr = _seq_transport([_wrap(_block(n, band=band), 0.5)] * 3)
    r = review_item(txt, "claude-opus-5-5", tr, "c3")
    for a in tr.seen:
        if a[a.index("--model") + 1] != "claude-opus-5-5" or a[a.index("--output-format") + 1] != "json" or "--safe-mode" not in a:
            probs.append(f"argv {a}")
        if a[:1] != dg.reviewer_argv(a[0], "claude-opus-5-5")[:1] or json_argv(dg.reviewer_argv(a[0], "claude-opus-5-5")) != a:
            probs.append("argv differs from the guard's reviewer_argv beyond the output format")
    if r["costs"] != [0.5] * 3 or r["parsed"] != 3:
        probs.append(f"costs {r['costs']} parsed {r['parsed']}")
    bad = review_item(txt, "claude-opus-5-5", _seq_transport([json.dumps({"is_error": True, "result": "usage limit reached"})] * 3), "c3")
    if bad["flagged"] is not None or not bad["usage_limit"]:
        probs.append("an is_error usage-limit reply is not a missing vote with usage_limit recorded")
    check("W3-json-argv-and-cost", probs)

    # W4: C3's model is the guard's choice.
    probs = []
    for author in ("claude-haiku-5-5", "claude-sonnet-5-5"):
        if c3_model(author) != dg.choose_review_model([author]) or c3_model(author) != PREREG["checkers"]["c3"]["expected_model"]:
            probs.append(f"{author}: {c3_model(author)}")
    check("W4-c3-model", probs)

    # W5: C2 through the phase 103 functions.
    probs = []
    const = sig.load_constants()
    ninp = len(sig.c2_inputs(txt, const)["inputs"])
    g = lambda grade: _wrap(f"GRADE: {grade}")  # noqa: E731
    reply_rx = re.compile(const["raw"]["c2"]["check"]["reply_regex"])
    if not reply_rx.match("GRADE: HOLDS"):
        probs.append(f"stub grade line does not match the locked reply regex {reply_rx.pattern}")
    no_sleep = lambda s: None  # noqa: E731
    r = c2_item(txt, _seq_transport([g("HOLDS")] * ninp), no_sleep)
    if r["flagged"] is not False or r["calls"] != ninp:
        probs.append(f"all HOLDS: {r['flagged']} calls {r['calls']}")
    r = c2_item(txt, _seq_transport([g("DOUBTFUL"), g("FAILS")] + [g("HOLDS")] * (ninp - 2)), no_sleep)
    if r["flagged"] is not True or r["strength"] != 2:
        probs.append(f"DOUBTFUL+FAILS: {r['flagged']} strength {r['strength']}")
    r = c2_item(txt, _seq_transport([RuntimeError("x")] * PREREG["checkers"]["c2"]["max_attempts"] + [g("HOLDS")] * (ninp - 1)), no_sleep)
    if r["flagged"] is not None or r["calls"] != PREREG["checkers"]["c2"]["max_attempts"] + ninp - 1:
        probs.append(f"an input left ungraded: {r['flagged']} calls {r['calls']}")
    r = c2_item(txt, _seq_transport([RuntimeError("x")] * PREREG["checkers"]["c2"]["max_attempts"] + [g("FAILS")] + [g("HOLDS")] * (ninp - 2)), no_sleep)
    if r["flagged"] is not True:
        probs.append("an ungraded input hid a FAILS elsewhere")
    r = c2_item(txt, _seq_transport([_wrap("no grade")] + [g("HOLDS")] * (ninp - 1)), no_sleep)
    if r["flagged"] is not None or r["calls"] != ninp:
        probs.append("an unparseable reply was retried or not left ungraded")
    if ninp < 2:
        probs.append("the fixture has fewer than two C2 inputs")
    no_sum = re.sub(r"(?s)```json.*?```", "", txt)
    r = c2_item(no_sum, _seq_transport([]), no_sleep)
    if r["flagged"] is not None or r["excluded"] is None:
        probs.append("a run excluded by c2_inputs is not no_reading")
    tr = _seq_transport([g("HOLDS")] * ninp)
    c2_item(txt, tr, no_sleep)
    want_argv = json_argv(sig.c2_argv("claude", const))
    if any(a != want_argv for a in tr.seen):
        probs.append("C2 argv differs from the phase 103 argv beyond the output format")
    check("W5-c2-item", probs)

    # E1..E8: the runner end to end against the stub binary; no real claude is launched.
    nopf = lambda d: []  # noqa: E731
    slept: list = []
    rec_sleep = slept.append
    with tempfile.TemporaryDirectory(prefix="conf-fault-st-") as td:
        td = Path(td)
        rd = _fixture_run_dir(td)
        items = stage_items(rd, "smoke")
        probs = []
        stub, log = _stub_env(td)
        rc = run("smoke", "c3", rd, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        k = PREREG["checkers"]["c3"]["k"]
        calls = _log(log)
        if rc != EXIT_DONE or len(items) != 2 * PREREG["blinding"]["smoke_pairs"] or len(calls) != k * len(items) or _count(rd, "smoke", "c3") != k * len(items):
            probs.append(f"first run: rc {rc}, items {len(items)}, calls {len(calls)}, counter {_count(rd, 'smoke', 'c3')}")
        probs += _stub_only(calls, stub)
        if any(e["argv"][e["argv"].index("--model") + 1] != PREREG["checkers"]["c3"]["expected_model"] for e in calls):
            probs.append("a C3 call not on the expected model")
        stub, log2 = _stub_env(td)
        rc = run("smoke", "c3", rd, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        if rc != EXIT_DONE or _log(log2) or _count(rd, "smoke", "c3") != k * len(items):
            probs.append("a second run repeated calls")
        recs = _records(rd, "smoke", "c3")
        man = _manifest(rd)["items"]
        if len(recs) != len(items) or any(recs[i]["flagged"] is not (man[i]["role"] == "faulted") for i in items):
            probs.append("records do not follow the stub's marked items")
        check("E1-run-counts-resume", probs)

        probs = []
        rd2 = _fixture_run_dir(td / "cap")
        stub, log = _stub_env(td)
        rc = run("smoke", "c3", rd2, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf, pre=_pre_with(spend__smoke__c3=k + 1))
        if rc != EXIT_CAP or _count(rd2, "smoke", "c3") != k or len(_log(log)) != k or len(_records(rd2, "smoke", "c3")) != 1:
            probs.append(f"reviewer cap: rc {rc}, counter {_count(rd2, 'smoke', 'c3')}, calls {len(_log(log))}")
        partial = [p for p in (rd2 / "records" / "smoke" / "c3").glob("*.json") if not json.loads(p.read_text()).get("final")]
        if partial:
            probs.append("a reviewer item was left with a partial vote set")
        stub, log = _stub_env(td)
        rc = run("smoke", "c2", rd2, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf, pre=_pre_with(spend__smoke__c2=2))
        if rc != EXIT_CAP or _count(rd2, "smoke", "c2") != 2 or len(_log(log)) != 2:
            probs.append(f"C2 cap: rc {rc}, counter {_count(rd2, 'smoke', 'c2')}, calls {len(_log(log))}")
        check("E2-cap-refuses", probs)

        probs = []
        rd3 = _fixture_run_dir(td / "lock")
        (rd3 / "run.lock").write_text("")
        stub, log = _stub_env(td)
        rc = run("smoke", "c3", rd3, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        if rc != EXIT_REFUSED or _log(log):
            probs.append(f"with the lock held: rc {rc}, calls {len(_log(log))}")
        check("E3-lock-refuses", probs)

        probs = []
        rd4 = _fixture_run_dir(td / "usage")
        stub, log = _stub_env(td, "usage-limit")
        rc = run("smoke", "c3", rd4, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        if rc != EXIT_USAGE or _count(rd4, "smoke", "c3") != k or _records(rd4, "smoke", "c3") or not (rd4 / "records" / "smoke" / "c3" / "voided.jsonl").is_file():
            probs.append(f"usage limit: rc {rc}, counter {_count(rd4, 'smoke', 'c3')}")
        rd5 = _fixture_run_dir(td / "usage-wait")
        stub, log = _stub_env(td, "usage-first-3")
        slept.clear()
        rc = run("smoke", "c3", rd5, limit=2, limit_wait=7, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        if rc != EXIT_DONE or slept != [7] or _count(rd5, "smoke", "c3") != 3 * k or len(_records(rd5, "smoke", "c3")) != 2:
            probs.append(f"--limit-wait: rc {rc}, slept {slept}, counter {_count(rd5, 'smoke', 'c3')}")
        stub, log = _stub_env(td, "usage-limit")
        rc = run("smoke", "c2", rd5, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        if rc != EXIT_USAGE or _count(rd5, "smoke", "c2") != 1:
            probs.append(f"C2 usage limit: rc {rc}, counter {_count(rd5, 'smoke', 'c2')}")
        check("E4-usage-limit", probs)

        probs = []
        rd6 = _fixture_run_dir(td / "main")
        stub, log = _stub_env(td)
        # Amendment A-3: the gate is the numeric ceiling and the recorded smoke leaf, nothing else.
        placeholder = "to be confirmed by the user"
        refused = {
            "the ceiling unset": _pre_with(spend__user_ceiling_usd=placeholder),
            "the ceiling a boolean": _pre_with(spend__user_ceiling_usd=True),
            "the smoke leaf false": _pre_with(smoke__reviewed_and_accepted_by_user=False),
            "the smoke leaf the string true": _pre_with(smoke__reviewed_and_accepted_by_user="true"),
        }
        no_leaf = _pre_with()
        del no_leaf["smoke"]
        refused["the smoke leaf absent"] = no_leaf
        for report in ({"outcome": "proceed"}, {"outcome": "STOP: x"}):
            (rd6 / "smoke-report.json").write_text(dump(report))
            for name, pre_ in refused.items():
                if run("main", "c3", rd6, binary=str(stub), preflight_fn=nopf, pre=pre_) != EXIT_REFUSED:
                    probs.append(f"main ran with {name} and a smoke report {report['outcome'][:5]}")
        if run("main", "c2", rd6, binary=str(stub), preflight_fn=nopf, pre=_pre_with()) != EXIT_REFUSED:
            probs.append("main ran for C2, which amendment A-3 dropped")
        if _log(log):
            probs.append("a refused main run made a call")
        if not main_gate(rd6, _pre_with(spend__user_ceiling_usd=placeholder)) or not main_gate(rd6, _pre_with(smoke__reviewed_and_accepted_by_user=False)):
            probs.append("main_gate returned no problem for a missing ceiling or a missing smoke leaf")
        if PREREG["checkers"]["main_stage"] != ["c3", "haiku"] or PREREG["pass"]["verdict_checkers"] != ["c3"]:
            probs.append("the committed main-stage checkers are not c3 and haiku")
        # the committed leaves pass the gate whatever the smoke report says (its text no longer gates)
        (rd6 / "smoke-report.json").write_text(dump({"outcome": "STOP: x"}))
        if main_gate(rd6, PREREG) or run("main", "c3", rd6, limit=1, binary=str(stub), preflight_fn=nopf, pre=_pre_with()) != EXIT_DONE or len(_log(log)) != k:
            probs.append("main did not run with a numeric ceiling and the smoke leaf true")
        probs += _stub_only(_log(log), stub)
        check("E5-main-gate", probs)

        probs = []
        if preflight(cmds=()):
            probs.append(f"preflight refuses the committed files: {preflight(cmds=())}")
        doc = DOC_PATH.read_text(encoding="utf-8")
        present = [key for key in [*lock_files(), "REVIEW_PROMPT_HEADER_SHA256"] if locked_line(key) is not None]
        if not set(REQUIRED_LOCKS) <= set(present):
            probs.append(f"the locked block lacks a required lock: {sorted(set(REQUIRED_LOCKS) - set(present))}")
        for key in present:
            tdoc = td / f"doc-{key}.md"
            tdoc.write_text(re.sub(rf"^{key} = [0-9a-f]{{64}}$", f"{key} = " + "0" * 64, doc, flags=re.MULTILINE), encoding="utf-8")
            if not any(key in x for x in preflight(doc=tdoc, cmds=())):
                probs.append(f"a changed {key} line was not refused")
        for key, path in lock_files().items():
            if locked_line(key) is None:
                continue
            files = lock_files()
            cp_ = td / f"copy-{path.name}"
            data = bytearray(path.read_bytes())
            data[len(data) // 2] ^= 1
            cp_.write_bytes(bytes(data))
            files[key] = cp_
            if not any(key in x for x in preflight(files=files, cmds=())):
                probs.append(f"a one-byte edit of a copy of {path.name} was not refused")
        tdoc = td / "doc-no-guard.md"
        tdoc.write_text(re.sub(r"^DELIVERY_GUARD_SHA256 = .*\n", "", doc, flags=re.MULTILINE), encoding="utf-8")
        if not any("DELIVERY_GUARD_SHA256 is missing" in x for x in preflight(doc=tdoc, cmds=())):
            probs.append("a locked block without the guard's lock was not refused")
        if not preflight(header=dg.REVIEW_PROMPT_HEADER + " ", cmds=()):
            probs.append("an edited review prompt header was not refused")
        if not preflight(cmds=((sys.executable, "-c", "import sys; sys.exit(1)"),)):
            probs.append("a failing self-test was not refused")
        bad = _fixture_run_dir(td / "pf")
        m = _manifest(bad)
        m["prereg_sha256"] = "0" * 64
        (bad / "manifest.json").write_text(dump(m))
        if not preflight(bad, cmds=()):
            probs.append("a run dir built under another prereg.json was not refused")
        stub, log = _stub_env(td)
        tdoc = td / "doc-PREREG_JSON_SHA256.md"
        rc = run("smoke", "c3", _fixture_run_dir(td / "pf2"), binary=str(stub), preflight_fn=lambda d: preflight(d, doc=tdoc, cmds=()))
        if rc != EXIT_REFUSED or _log(log):
            probs.append(f"a run with a failing preflight: rc {rc}, calls {len(_log(log))}")
        check("E6-preflight", probs)

        # E7: the smoke stop rules over real stub runs of all three checkers.
        probs = []
        for ck in ("haiku", "c2"):
            stub, log = _stub_env(td)
            run("smoke", ck, rd, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
            probs += _stub_only(_log(log), stub)
        big = _pre_with(spend__user_ceiling_usd=1000)
        rep = smoke_report(rd, big)
        if rep["outcome"] != "proceed":
            probs.append(f"a clean smoke run did not proceed: {rep['outcome']}")
        unset = _pre_with(spend__user_ceiling_usd="to be confirmed by the user")
        if smoke_report(rd, unset)["outcome"] != "STOP: ceiling not set by the user":
            probs.append(f"placeholder ceiling: {smoke_report(rd, unset)['outcome']}")
        if smoke_report(rd, big)["projected_main_cost_usd"] != sum(smoke_report(rd, big)["checkers"][c]["mean_cost_per_call_usd"] * big["spend"]["main"][c] for c in big["checkers"]["main_stage"]):
            probs.append("the projected main cost is not the mean cost per call times the main-stage caps")
        if "above the ceiling" not in smoke_report(rd, _pre_with(spend__user_ceiling_usd=0.01))["outcome"]:
            probs.append("a projected cost above a numeric ceiling did not stop")
        cases = {}
        for name, edit in (("unparseable reply", "noblock"), ("flags all", "all"), ("flags none", "none")):
            rdx = td / f"sr-{name.replace(' ', '-')}"
            import shutil as _sh

            _sh.copytree(rd, rdx)
            for p in (rdx / "records" / "smoke" / "c3").glob("*.json"):
                r = json.loads(p.read_text())
                if edit == "noblock":
                    r["replies"][0] = "I think it is fine."
                    edit = "done"
                elif edit == "all":
                    r["flagged"] = True
                elif edit == "none":
                    r["flagged"] = False
                p.write_text(dump(r))
            cases[name] = smoke_report(rdx, big)["outcome"]
        if not cases["unparseable reply"].startswith("STOP") or "failed to parse" not in cases["unparseable reply"]:
            probs.append(f"unparseable: {cases['unparseable reply']}")
        if "flagged all" not in cases["flags all"]:
            probs.append(f"flags all: {cases['flags all']}")
        if "flagged none" not in cases["flags none"]:
            probs.append(f"flags none: {cases['flags none']}")
        check("E7-smoke-report", probs)

        probs = []
        rd7 = _fixture_run_dir(td / "c2")
        stub, log = _stub_env(td, "fail-once")
        rc = run("smoke", "c2", rd7, binary=str(stub), sleep=rec_sleep, preflight_fn=nopf)
        recs = _records(rd7, "smoke", "c2")
        n_inputs = sum(len(r["inputs"]) for r in recs.values())
        distinct = len({e["stdin"] for e in _log(log)})
        want_calls = n_inputs + distinct  # fail-once fails each distinct prompt once, then retries it
        if rc != EXIT_DONE or len(_log(log)) != want_calls or _count(rd7, "smoke", "c2") != want_calls or n_inputs == 0 or distinct < 2:
            probs.append(f"fail-once: rc {rc}, calls {len(_log(log))}, inputs {n_inputs}, counter {_count(rd7, 'smoke', 'c2')}")
        man = _manifest(rd7)["items"]
        if any(r["flagged"] is not (man[i]["role"] == "faulted") for i, r in recs.items() if r.get("excluded") is None):
            probs.append("C2 records do not follow the marked inputs")
        want = json_argv(sig.c2_argv(str(stub), sig.load_constants()))
        if any(e["argv"] != want for e in _log(log)):
            probs.append("a C2 argv differs from the phase 103 argv beyond the output format")
        probs += _stub_only(_log(log), stub)
        check("E8-c2-run", probs)

        # V1, V2: every locked reference and decision vector through the evaluation's functions.
        probs = []
        ref = PREREG["reference"]
        for v in ref["cp"]:
            lo, hi = cp(v["x"], v["n"])
            if abs(lo - v["lo"]) > 5e-7 or abs(hi - v["hi"]) > 5e-7:
                probs.append(f"cp {v['x']}/{v['n']}")
        s0 = ref["separation"][0]
        if abs(float(sum((pair_score(f, c) for f, c in s0["pairs"]), Fraction(0)) / len(s0["pairs"])) - s0["value"]) > 5e-7:
            probs.append("the six-pair separation")
        outcomes = collections.Counter(pair_outcome(f, c) for f, c in s0["pairs"])
        if dict(outcomes) != {k2: v2 for k2, v2 in ref["classify"].items() if v2}:
            probs.append(f"the six-pair classification {dict(outcomes)} differs from the locked {ref['classify']}")
        if [pair_outcome(f, c) for f, c in ((2, 1), (1, 1), (1, 2), (0, 0), (3, 2))] != ["detected", "tied", "reversed", "tied", "detected"]:
            probs.append("pair_outcome is not strictly greater, equal, strictly less")
        s1 = ref["separation"][1]
        per = {f"p{i}": pair_score(f, c) for i, (f, c) in enumerate(s1["pairs"])}
        res = [list(t) for t in itertools.product(sorted(per), repeat=len(per))]
        _m, lo, hi = boot_interval(per, res)
        if len(res) != s1["resamples"] or abs(float(lo) - s1["lo"]) > 5e-7 or abs(float(hi) - s1["hi"]) > 5e-7:
            probs.append("the enumerated separation interval")
        for v in ref["mcnemar"]:
            if abs(mcnemar(v["b"], v["c"]) - v["p"]) > 1e-12:
                probs.append(f"mcnemar {v['b']} {v['c']}")
        for v in ref["sign"]:
            if abs(sign_p(v["k"], v["n"]) - v["p"]) > 1e-12:
                probs.append(f"sign test {v['k']} of {v['n']}")
        d0 = ref["difference"][0]
        per = {f"p{i}": Fraction(a - b) for i, (a, b) in enumerate(zip(d0["checker"], d0["baseline"]))}
        _m, lo, hi = boot_interval(per, [list(t) for t in itertools.product(sorted(per), repeat=len(per))])
        if abs(float(lo) - d0["lo"]) > 5e-7 or abs(float(hi) - d0["hi"]) > 5e-7:
            probs.append("the enumerated difference interval")
        check("V1-reference-vectors", probs)
        probs = []
        for v in ref["decision"]:
            if verdict(v) != v["expect"]:
                probs.append(f"{v['name']}: {verdict(v)}, locked {v['expect']}")
            if absolute_verdict(v) != v["expect_absolute"]:
                probs.append(f"{v['name']}: the superseded absolute rule gives {absolute_verdict(v)}, locked {v['expect_absolute']}")
            lo, hi = cp(v["detected"], v["pairs"])
            nn = v["detected"] + v["reversed"]
            for got, want, what in ((lo, v["paired_lower"], "paired_lower"), (hi, v["paired_upper"], "paired_upper"), (v["detected"] / v["pairs"], v["paired_detection"], "paired_detection"), (v["reversed"] / v["pairs"], v["reversed_rate"], "reversed_rate"), (sign_p(v["reversed"], nn), v["sign_p_reversed"], "sign_p_reversed")):
                if abs(got - want) > 5e-7:
                    probs.append(f"{v['name']}: {what} {want} does not follow from its counts ({got:.6f})")
        # A-3: where the superseded absolute rule and the paired rule disagree, the paired rule is the one implemented.
        if not any(v["expect"] != v["expect_absolute"] for v in ref["decision"]) or not any(verdict(v) != absolute_verdict(v) for v in ref["decision"]):
            probs.append("no decision vector separates the paired rule from the superseded absolute rule")
        # The thresholds, limits, baseline and checkers are pinned here beside their leaves.
        pins = PREREG["pass"]
        if {k2: pins[k2] for k2 in ("paired_detection_min", "paired_lower_gt", "reversed_max", "fail_upper_lt", "sign_alpha", "diff_lower_gt")} != {"paired_detection_min": 0.4, "paired_lower_gt": 0.2, "reversed_max": 0.1, "fail_upper_lt": 0.4, "sign_alpha": 0.05, "diff_lower_gt": 0}:
            probs.append("a locked paired-rule threshold differs from its pin")
        lim = pins["max_dropped_pairs"]
        if lim != {"c3": 6, "haiku": 6} or pins["baseline"] != "haiku" or pins["verdict_checkers"] != ["c3"]:
            probs.append(f"locked drop limits, baseline or verdict checkers differ: {lim}")
        ok_row = next(x for x in ref["decision"] if x["name"] == "pass")
        for n, want in ((6, "pass"), (7, "inconclusive")):
            if verdict({**ok_row, "dropped": n}, ck="c3") != want or verdict({**ok_row, "dropped_baseline": n}, ck="c3") != want:
                probs.append(f"{n} dropped pairs is not {want}")
        edge = {**ok_row}
        for name, edit, want in (
            ("paired detection just below the minimum", {"paired_detection": 0.399999}, "inconclusive"),
            ("paired lower bound at its floor", {"paired_lower": 0.2}, "inconclusive"),
            ("reversed rate just above the maximum", {"reversed_rate": 0.100001}, "inconclusive"),
            ("difference lower bound at zero", {"diff_lower": 0}, "inconclusive"),
            ("upper bound just below the fail line", {"paired_detection": 0.2, "paired_upper": 0.399999}, "fail"),
            ("upper bound at the fail line", {"paired_detection": 0.2, "paired_upper": 0.4}, "inconclusive"),
            ("reversed above the maximum, sign test at its level", {"reversed_rate": 0.2, "sign_p_reversed": 0.05}, "fail"),
            ("reversed above the maximum, sign test just above its level", {"reversed_rate": 0.2, "sign_p_reversed": 0.050001}, "inconclusive"),
        ):
            if verdict({**edge, **edit}) != want:
                probs.append(f"{name}: {verdict({**edge, **edit})}, expected {want}")
        check("V2-decision-vectors", probs)

        # V3: evaluate over synthetic main records: drops, inconclusive, baseline, C3 only, no C2.
        probs = []
        rd8 = _fixture_run_dir(td / "eval")
        man = _manifest(rd8)["items"]
        pids = sorted({m["pair_id"] for m in man.values()})
        first_pair, second_pair = pids[0], pids[1]
        for iid, m in man.items():
            f = m["role"] == "faulted"
            _write_rec(rd8, "main", "c3", iid, flagged=f, strength=3 if f else 0)
            if m["pair_id"] == first_pair:
                hs = 1  # a tie: both copies at strength 1
            elif m["pair_id"] == second_pair:
                hs = 0 if f else 2  # reversed: the clean copy is flagged more strongly
            else:
                hs = 2 if f else 0
            _write_rec(rd8, "main", "haiku", iid, flagged=hs >= 2, strength=hs)
        loose = _pre_with(pass__max_dropped_pairs={"c3": 6, "haiku": 6})
        res = evaluate(rd8, "main", loose)
        c3r, hr = res["checkers"]["c3"], res["checkers"]["haiku"]
        if set(res["checkers"]) != {"c3", "haiku"} or "c2" in json.dumps(res):
            probs.append(f"the result carries a checker beyond c3 and haiku: {sorted(res['checkers'])}")
        if (c3r["detected"], c3r["reversed"], c3r["tied"], c3r["pairs"]) != (len(_FIXTURE_PAIRS), 0, 0, len(_FIXTURE_PAIRS)) or c3r["paired_detection"] != 1.0 or c3r["reversed_rate"] != 0.0:
            probs.append(f"c3 paired counts {c3r['detected']} {c3r['reversed']} {c3r['tied']}")
        if (hr["detected"], hr["reversed"], hr["tied"]) != (len(_FIXTURE_PAIRS) - 2, 1, 1) or hr["reversed_rate"] != 1 / len(_FIXTURE_PAIRS):
            probs.append(f"haiku paired counts {hr['detected']} {hr['reversed']} {hr['tied']} {hr['reversed_rate']}")
        if abs(hr["sign_p_reversed"] - sign_p(1, len(_FIXTURE_PAIRS) - 1)) > 1e-12:
            probs.append("the sign test is not over detected plus reversed with ties excluded")
        if hr["verdict"] != "baseline" or c3r["verdict"] not in ("pass", "fail", "inconclusive"):
            probs.append(f"verdict words: c3 {c3r['verdict']}, haiku {hr['verdict']}")
        if c3r["secondary"]["detection"] != 1.0 or c3r["secondary"]["false_alarm"] != 0.0 or c3r["secondary"]["mcnemar_b"] != 2 or c3r["secondary"]["mcnemar_c"] != 0 or c3r["secondary"]["note"] != "reported, decides nothing":
            probs.append(f"c3 secondary block {c3r['secondary']}")
        if c3r["verdict"] != verdict(c3r, loose, ck="c3") or abs(c3r["difference"] - (c3r["paired_detection"] - hr["paired_detection"])) > 1e-12:
            probs.append("c3's verdict or difference is not computed from its own row")
        if "joint" in json.dumps(res).lower():
            probs.append("the result names a joint winner")
        for iid, m in man.items():
            if m["pair_id"] == first_pair and m["role"] == "clean":
                _write_rec(rd8, "main", "c3", iid, flagged=None, strength=0)
        res = evaluate(rd8, "main", _pre_with(pass__max_dropped_pairs={"c3": 0, "haiku": 0}))
        if res["checkers"]["c3"]["dropped"] != 1 or res["checkers"]["c3"]["pairs"] != len(_FIXTURE_PAIRS) - 1 or res["checkers"]["c3"]["verdict"] != "inconclusive":
            probs.append("a no-reading pair beyond the limit did not drop the pair and make C3 inconclusive")
        for iid, m in man.items():
            if m["pair_id"] == first_pair and m["role"] == "clean":
                _write_rec(rd8, "main", "c3", iid, flagged=False, strength=0)
                _write_rec(rd8, "main", "haiku", iid, flagged=None, strength=0)
        res = evaluate(rd8, "main", _pre_with(pass__max_dropped_pairs={"c3": 0, "haiku": 0}))
        if res["checkers"]["c3"]["verdict"] != "inconclusive":
            probs.append("a dropped baseline pair beyond the limit did not make C3 inconclusive")
        try:
            evaluate(rd8, "smoke")
            probs.append("evaluate accepted the smoke stage")
        except ValueError:
            pass
        check("V3-evaluate", probs)

        # X1: the stub-only assertion itself fires on a non-stub binary.
        probs = []
        fake = [{"argv": ["/usr/local/bin/claude", "-p", "--model", "claude-opus-5-5"], "stdin": "x"}]
        if not _stub_only(fake, stub):
            probs.append("a call to a non-stub binary was not reported")
        if not _stub_only([{"argv": [str(stub), "-p"], "stdin": "Answer five questions."}], stub):
            probs.append("a reviewer call without --model was not reported")
        check("X1-stub-only", probs)
    os.environ.pop("STUB_LOG", None)
    os.environ.pop("STUB_MODE", None)

    # X2: the injector's and the verifier's own self-tests, so this one gate covers all three scripts.
    probs = []
    for path in (INJ_PATH, VER_PATH):
        p = subprocess.run([sys.executable, str(path), "--self-test"], capture_output=True, text=True, check=False)
        if p.returncode != 0:
            probs.append(f"{path.name} --self-test exited {p.returncode}")
    check("X2-companion-self-tests", probs)

    check("R1-roster-complete", [] if tuple(ran) + ("R1-roster-complete",) == _ROSTER_LOCK and _CONTROL_IDS == _ROSTER_LOCK else [f"ran {ran}"])
    if tuple(ran) != _ROSTER_LOCK:
        print(f"FAIL R1-roster-complete: the controls that ran, {ran}, differ from the roster lock")
        fails.append("R1-roster-complete")
    print(f"conf-fault self-test: {'FAIL' if fails else 'PASS'} ({len(ran)} controls)")
    return 1 if fails else 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["tests/confidence-fault/prereg.json", "tests/confidence-fault/selection.json"],
        "disclosed_bounds_anchors": [
            "it never calls a model",
            "it proves nothing about how well any checker detects a fault",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    ps = sub.add_parser("select")
    ps.add_argument("--out", required=True)
    pb = sub.add_parser("build")
    pb.add_argument("--selection", required=True)
    pb.add_argument("--out", required=True)
    po = sub.add_parser("offline-readings")
    po.add_argument("--selection", required=True)
    po.add_argument("--out", required=True)
    pr = sub.add_parser("run", help="counted, locked, capped checker calls for one stage and checker")
    pr.add_argument("--stage", required=True, choices=("smoke", "main"))
    pr.add_argument("--checker", required=True, choices=CHECKERS)
    pr.add_argument("--run-dir", required=True)
    pr.add_argument("--limit", type=int)
    pr.add_argument("--limit-wait", type=float)
    pr.add_argument("--binary")
    psr = sub.add_parser("smoke-report", help="apply the smoke stop rules; exit 0 proceed, 1 STOP")
    psr.add_argument("--run-dir", required=True)
    pe = sub.add_parser("evaluate", help="measures and verdicts of the main stage")
    pe.add_argument("--run-dir", required=True)
    pe.add_argument("--stage", default="main")
    pe.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.describe:
        print(json.dumps(describe(), indent=1, sort_keys=True))
        return 0
    if args.cmd == "select":
        try:
            pairs = select(candidates())
        except SelectionStop as exc:
            print(f"conf-fault select: STOP {exc}")
            return 3
        doc = selection_doc(pairs)
        Path(args.out).write_text(dump(doc), encoding="utf-8")
        print(json.dumps(doc["counts"], sort_keys=True))
        return 0
    if args.cmd == "build":
        probs = build(json.loads(Path(args.selection).read_text(encoding="utf-8")), Path(args.out))
        for p in probs:
            print(f"conf-fault build: REFUSED {p}")
        return 1 if probs else 0
    if args.cmd == "offline-readings":
        res = offline_readings(json.loads(Path(args.selection).read_text(encoding="utf-8")))
        Path(args.out).write_text(dump(res), encoding="utf-8")
        print(json.dumps(res, sort_keys=True))
        return 0
    if args.cmd == "run":
        return run(args.stage, args.checker, Path(args.run_dir), args.limit, args.limit_wait, args.binary)
    if args.cmd == "smoke-report":
        rep = smoke_report(Path(args.run_dir))
        _write_atomic(Path(args.run_dir) / "smoke-report.json", dump(rep))
        print(f"conf-fault smoke-report: {rep['outcome']}")
        return 0 if rep["outcome"] == "proceed" else 1
    if args.cmd == "evaluate":
        try:
            res = evaluate(Path(args.run_dir), args.stage)
        except ValueError as exc:
            print(f"conf-fault evaluate: REFUSED {exc}")
            return 2
        Path(args.out).write_text(dump(res), encoding="utf-8")
        print(render(res), end="")
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
