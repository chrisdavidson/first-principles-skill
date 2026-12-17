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
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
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
    "R1-roster-complete",
)
_ROSTER_LOCK = ("S1-selection-rule", "S2-selection-stops", "B1-item-ids-and-order", "B2-smoke-pairs", "L1-leak-control", "W1-flag-rule", "W2-review-votes", "W3-json-argv-and-cost", "W4-c3-model", "W5-c2-item", "R1-roster-complete")  # fmt: skip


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


def c2_item(text: str, transport, sleep=time.sleep, binary: str = "claude") -> dict:
    cfg = PREREG["checkers"]["c2"]
    const = sig.load_constants()
    if int(const["raw"]["c2"]["check"]["cap"]) != cfg["cap"]:
        raise ValueError("checkers.c2.cap differs from the independent pre-registration's c2.check.cap")
    if const["raw"]["c2"]["check"]["model"] != cfg["model"]:
        raise ValueError("checkers.c2.model differs from the independent pre-registration's model")
    info = sig.c2_inputs(text, const)
    if info["excluded"]:
        return {"flagged": None, "excluded": info["excluded"], "grades": {}, "strength": 0, "calls": 0, "costs": [], "usage_limit": False}
    template = sig.load_c2_prompt()
    argv = json_argv(sig.c2_argv(binary, const))
    sink = CallSink()
    grades, calls = {}, 0
    for inp in info["inputs"]:
        prompt = sig.c2_prompt(inp, template)
        grade = None
        for attempt in range(1, cfg["max_attempts"] + 1):
            calls += 1
            try:
                reply = json_call(transport, list(argv), prompt, sink)
            except Exception:  # noqa: BLE001 -- a transport failure is retried, then left ungraded
                if attempt < cfg["max_attempts"]:
                    sleep(30 * attempt)
                continue
            grade = sig.parse_grade(reply, const)
            break  # an unparseable reply is final, as in phase 103
        grades[inp["id"]] = grade
    bad = sum(1 for g in grades.values() if g in cfg["flag_grades"])
    if bad:
        flagged = True
    elif any(g is None for g in grades.values()):
        flagged = None
    else:
        flagged = False
    return {"flagged": flagged, "excluded": None, "grades": grades, "strength": bad, "calls": calls, "costs": sink.costs, "usage_limit": sink.usage_limit}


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

    check("R1-roster-complete", [] if tuple(ran) + ("R1-roster-complete",) == _ROSTER_LOCK and _CONTROL_IDS == _ROSTER_LOCK else [f"ran {ran}"])
    if tuple(ran) != _ROSTER_LOCK:
        print(f"FAIL R1-roster-complete: the controls that ran, {ran}, differ from the roster lock")
        fails.append("R1-roster-complete")
    print(f"conf-fault self-test: {'FAIL' if fails else 'PASS'} ({len(ran)} controls)")
    return 1 if fails else 0


def describe() -> dict:
    return {"script": "scripts/conf-fault.py", "gate": "CONF-FAULT", "control_ids": list(_CONTROL_IDS), "control_count": len(_CONTROL_IDS)}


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
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
