#!/usr/bin/env python3
"""Apply the locked pilot rules to a collected pilot: counts, verdict and a cost projection.

The verdict is conf-eval's `pilot_verdict`, never reimplemented: the pilot passes only with a
valid share of at least gonogo.pilot.min_valid_fraction, at least
gonogo.pilot.min_wrong_problems distinct problems holding a wrong answer, and a projection to
gonogo.pilot.target_wrong wrong answers that fits within the smaller of what the ceiling leaves
after the confirmation allotment and the main-block allotment (pre-registration §9 and the
reference pilot vectors).

Counting rules (amendment A-2):
  - the pilot's runs are its entries that finished: status complete or abandoned (an entry
    voided three times is abandoned, and counts as an invalid run);
  - an invalid run is neither correct nor wrong and lowers the valid share;
  - wrong-bearing problems are counted distinct, not as wrong runs;
  - void attempts (usage limit, background-wait cut-off) count in runs spent, which is the
    collected file's runs_spent_total from the global counter, never in the pilot's runs.

The cost projection uses the first COST_SAMPLE completed entries by plan order that carry a cost and
a wall time. It excludes the reviewer's calls (FP_REVIEW=on) and the C2 check calls, which the
stream's cost does not include, and a Sonnet confirmation estimated from Haiku runs is a lower
bound.

`--self-test` is offline and makes no model call; it rebuilds every locked pilot vector of
tests/confidence-independent/prereg.json as a synthetic collected file.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"
EVAL_PATH = REPO_ROOT / "scripts" / "conf-eval.py"
STATUSES = ("complete", "abandoned", "pending", "void")
COST_SAMPLE = 3

_CONTROL_IDS = (
    "V1-locked-pilot-vectors",
    "V2-distinct-problems",
    "V3-invalid-and-abandoned",
    "V4-void-in-spent-only",
    "V5-contract-rejects",
    "V6-attempt-two-stops",
    "V7-cost-projection-first-three",
    "G1-verdict-stub-detected",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("V1-locked-pilot-vectors", "V2-distinct-problems", "V3-invalid-and-abandoned", "V4-void-in-spent-only", "V5-contract-rejects", "V6-attempt-two-stops", "V7-cost-projection-first-three", "G1-verdict-stub-detected", "R1-roster-complete")  # fmt: skip


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


conf_eval = _load("conf_eval_for_stop", EVAL_PATH)

_ENTRY_TYPES = {
    "entry": str, "problem": str, "round": int, "order": int, "status": str, "attempts": int,
    "valid": bool, "premise_planted": bool,
}  # fmt: skip
_NULLABLE = ("invalid_reason", "score", "final_value", "b0", "b0_source", "prereview_b0",
             "prereview_source", "panel_band", "review_error", "review_record", "analysis_path",
             "cost_usd", "wall_s", "num_turns")  # fmt: skip


def validate_collected(obj) -> list[str]:
    probs = []
    if not isinstance(obj, dict):
        return ["the collected file is not an object"]
    for k, t in (("stage", str), ("attempt", int), ("runs_spent_total", int), ("entries", list)):
        if not isinstance(obj.get(k), t) or isinstance(obj.get(k), bool):
            probs.append(f"top-level {k} missing or not {t.__name__}")
    if probs:
        return probs
    if obj["attempt"] < 1:
        probs.append("attempt must be at least 1")
    for i, e in enumerate(obj["entries"]):
        where = f"entry {i} ({e.get('entry')})" if isinstance(e, dict) else f"entry {i}"
        if not isinstance(e, dict):
            probs.append(f"{where}: not an object")
            continue
        for k, t in _ENTRY_TYPES.items():
            if k not in e or not isinstance(e[k], t) or (t is int and isinstance(e[k], bool)):
                probs.append(f"{where}: {k} missing or not {t.__name__}")
        for k in _NULLABLE:
            if k not in e:
                probs.append(f"{where}: {k} missing")
        if e.get("status") not in STATUSES:
            probs.append(f"{where}: status {e.get('status')!r} is not one of {STATUSES}")
        if e.get("valid") is True and e.get("status") != "complete":
            probs.append(f"{where}: valid is true on a {e.get('status')} entry")
        if e.get("valid") is True and e.get("score") not in ("CORRECT", "WRONG"):
            probs.append(f"{where}: a valid entry needs score CORRECT or WRONG")
        if e.get("valid") is False and e.get("score") is not None:
            probs.append(f"{where}: an invalid entry carries score {e.get('score')!r}")
    return probs


def pilot_counts(obj) -> dict:
    entries = obj["entries"]
    finished = [e for e in entries if e["status"] in ("complete", "abandoned")]
    valid = [e for e in finished if e["status"] == "complete" and e["valid"]]
    wrong = [e for e in valid if e["score"] == "WRONG"]
    return {
        "n_runs": len(finished),
        "n_valid": len(valid),
        "n_wrong": len(wrong),
        "n_wrong_problems": len({e["problem"] for e in wrong}),
        "runs_spent": obj["runs_spent_total"],
        "attempt": obj["attempt"],
        "n_abandoned": sum(1 for e in entries if e["status"] == "abandoned"),
        "n_pending": sum(1 for e in entries if e["status"] in ("pending", "void")),
        "wrong_planted": sum(1 for e in wrong if e["premise_planted"]),
        "wrong_not_planted": sum(1 for e in wrong if not e["premise_planted"]),
        "wrong_problems_planted": len({e["problem"] for e in wrong if e["premise_planted"]}),
        "wrong_problems_not_planted": len({e["problem"] for e in wrong if not e["premise_planted"]}),
    }


class Partial(Exception):
    """Entries remain pending and --allow-partial was not given."""


def evaluate(obj, const, allow_partial: bool = False, verdict_fn=None) -> dict:
    verdict_fn = verdict_fn or conf_eval.pilot_verdict
    c = pilot_counts(obj)
    if c["n_pending"] and not allow_partial:
        raise Partial(f"{c['n_pending']} entries are pending or void")
    p, ce = const["pilot"], const["ceiling"]
    allowed = min(ce["total"] - c["runs_spent"] - ce["phase105"], ce["phase104"])
    projected = math.ceil(Fraction(p["target_wrong"] * c["n_runs"], c["n_wrong"])) if c["n_wrong"] else None
    if c["n_runs"] == 0:
        verdict, reason = "no runs", "no finished run to evaluate"
    else:
        verdict = verdict_fn(c["n_runs"], c["n_valid"], c["n_wrong"], c["n_wrong_problems"],
                             c["runs_spent"], c["attempt"], const)
        reasons = []
        if projected is None or projected > allowed:
            reasons.append(f"projected runs {projected if projected is not None else 'unbounded'} exceed the {allowed} left")
        if Fraction(c["n_valid"], c["n_runs"]) < Fraction(str(p["min_valid_fraction"])):
            reasons.append(f"valid share {c['n_valid']}/{c['n_runs']} below {p['min_valid_fraction']}")
        if c["n_wrong_problems"] < p["min_wrong_problems"]:
            reasons.append(f"{c['n_wrong_problems']} wrong-bearing problems, fewer than {p['min_wrong_problems']}")
        reason = "; ".join(reasons) or "every clause holds"
    return {
        "counts": c,
        "verdict": verdict,
        "provisional": bool(c["n_pending"]),
        "projection": {"projected_runs": projected, "allowed_runs": allowed},
        "reason": reason,
    }


def project_cost(obj, const) -> dict:
    done = sorted((e for e in obj["entries"] if e["status"] == "complete"
                   and e.get("cost_usd") is not None and e.get("wall_s") is not None),
                  key=lambda e: e["order"])  # fmt: skip
    note = ("excludes the reviewer's calls (FP_REVIEW=on) and the C2 check calls, which the "
            "stream's cost does not include")
    if len(done) < COST_SAMPLE:
        return {"projection": None, "reason": f"{len(done)} completed entries with a cost, {COST_SAMPLE} needed", "note": note}
    first = done[:COST_SAMPLE]
    cost = sum(e["cost_usd"] for e in first) / COST_SAMPLE
    wall = sum(e["wall_s"] for e in first) / COST_SAMPLE
    remaining = sum(1 for e in obj["entries"] if e["status"] in ("pending", "void"))
    ce = const["ceiling"]
    return {
        "sample": [e["entry"] for e in first],
        "mean_cost_usd": cost,
        "mean_wall_s": wall,
        "projection": {
            "pilot_remaining": {"runs": remaining, "cost_usd": cost * remaining, "wall_s": wall * remaining},
            "main_block": {"runs": ce["phase104"], "cost_usd": cost * ce["phase104"], "wall_s": wall * ce["phase104"]},
            "confirmation": {"runs": ce["phase105"], "cost_usd": cost * ce["phase105"], "wall_s": wall * ce["phase105"],
                             "label": "author differs: Sonnet, Haiku-based estimate is a lower bound"},
        },
        "note": note,
    }


# ---------------------------------------------------------------------------
# Self-test.
# ---------------------------------------------------------------------------


def _entry(i, problem, status="complete", valid=True, score="CORRECT", planted=False, cost=None, wall=None):
    return {"entry": f"pilot-a1-r1-{problem}-{i}", "problem": problem, "round": 1, "order": i,
            "status": status, "attempts": 1, "valid": valid, "invalid_reason": None if valid else "NO_FINAL",
            "score": score if valid else None, "final_value": None, "b0": 1 if valid else None,
            "b0_source": None, "prereview_b0": None, "prereview_source": None, "panel_band": None,
            "review_error": None, "review_record": None, "analysis_path": None,
            "premise_planted": planted, "cost_usd": cost, "wall_s": wall, "num_turns": None}  # fmt: skip


def synthetic(n_runs, n_valid, n_wrong, n_wrong_problems, runs_spent, attempt, n_abandoned=0, n_void=0, n_pending=0):
    entries, i = [], 0
    for _ in range(n_abandoned):
        entries.append(_entry(i, f"X-{i}", status="abandoned", valid=False)); i += 1
    for _ in range(n_runs - n_valid - n_abandoned):
        entries.append(_entry(i, f"X-{i}", valid=False)); i += 1
    for w in range(n_wrong):
        entries.append(_entry(i, f"W-{w % n_wrong_problems}", score="WRONG", planted=w % 2 == 0)); i += 1
    for _ in range(n_valid - n_wrong):
        entries.append(_entry(i, f"C-{i}")); i += 1
    for _ in range(n_void):
        entries.append(_entry(i, f"V-{i}", status="void", valid=False)); i += 1
    for _ in range(n_pending):
        entries.append(_entry(i, f"P-{i}", status="pending", valid=False)); i += 1
    return {"stage": "pilot", "attempt": attempt, "runs_spent_total": runs_spent,
            "problems_sha256": "0" * 64, "author_model": "claude-haiku-5-5", "entries": entries}


# Not a locked vector: the locked pilot vectors all spend exactly their own runs, so this one
# makes runs spent differ from the pilot's runs (an earlier attempt's 120 runs already spent).
_OWN_VECTORS = {
    "spent_differs": dict(n_runs=80, n_valid=80, n_wrong=32, n_wrong_problems=22, runs_spent=200,
                          attempt=1, expected="stop"),
}  # fmt: skip


def check_v1(const, verdict_fn=None) -> list[str]:
    bad = []
    vectors = dict(const["raw"]["reference"]["decision"]["pilot"])
    vectors.update(_OWN_VECTORS)
    for name, v in sorted(vectors.items()):
        obj = synthetic(v["n_runs"], v["n_valid"], v["n_wrong"], v["n_wrong_problems"], v["runs_spent"], v["attempt"])
        if validate_collected(obj):
            bad.append(f"{name}: the synthetic file is malformed")
            continue
        out = evaluate(obj, const, verdict_fn=verdict_fn)
        c = out["counts"]
        if (c["n_runs"], c["n_valid"], c["n_wrong"], c["n_wrong_problems"]) != (v["n_runs"], v["n_valid"], v["n_wrong"], v["n_wrong_problems"]):
            bad.append(f"{name}: counts {c} do not rebuild the vector")
        if out["verdict"] != v["expected"]:
            bad.append(f"{name}: verdict {out['verdict']}, locked {v['expected']}")
    if len(vectors) < 2:
        bad.append("no pilot vector was checked")
    return bad


def check_v2(const) -> list[str]:
    obj = synthetic(80, 80, 30, 15, 80, 1)
    out = evaluate(obj, const)
    bad = []
    if out["counts"]["n_wrong_problems"] != 15:
        bad.append(f"wrong-bearing problems counted {out['counts']['n_wrong_problems']}, expected 15")
    if out["verdict"] == "pass":
        bad.append("30 wrong runs in 15 problems passed")
    return bad


def check_v3(const) -> list[str]:
    obj = synthetic(80, 71, 32, 22, 80, 1, n_abandoned=9)
    out = evaluate(obj, const)
    bad = []
    if out["counts"]["n_runs"] != 80 or out["counts"]["n_abandoned"] != 9:
        bad.append(f"abandoned entries not counted as runs: {out['counts']}")
    if out["verdict"] == "pass":
        bad.append("a valid share of 71/80 passed")
    return bad


def check_v4(const) -> list[str]:
    base = synthetic(80, 80, 32, 22, 80, 1)
    voided = synthetic(80, 80, 32, 22, 85, 1, n_void=5)
    a, b = evaluate(base, const, allow_partial=True), evaluate(voided, const, allow_partial=True)
    bad = []
    if b["counts"]["n_runs"] != 80 or b["counts"]["runs_spent"] != 85:
        bad.append(f"void entries: n_runs {b['counts']['n_runs']}, spent {b['counts']['runs_spent']}; expected 80 and 85")
    if a["projection"]["allowed_runs"] - b["projection"]["allowed_runs"] not in (0, 5):
        bad.append("spent did not feed the allowance")
    return bad


def check_v5() -> list[str]:
    bad = []
    good = synthetic(80, 76, 32, 22, 80, 1)
    if validate_collected(good):
        bad.append(f"a well-formed file was rejected: {validate_collected(good)[:2]}")
    mutants = {
        "WRONG on an invalid entry": lambda o: o["entries"][0].update(score="WRONG"),
        "valid on an abandoned entry": lambda o: o["entries"][0].update(status="abandoned", valid=True, score="CORRECT"),
        "valid entry without a score": lambda o: o["entries"][-1].update(score=None),
        "unknown status": lambda o: o["entries"][-1].update(status="done"),
        "missing field": lambda o: o["entries"][-1].pop("cost_usd"),
        "missing runs_spent_total": lambda o: o.pop("runs_spent_total"),
    }  # fmt: skip
    for name, fn in mutants.items():
        obj = json.loads(json.dumps(good))
        fn(obj)
        if not validate_collected(obj):
            bad.append(f"{name} was accepted")
    return bad


def check_v6(const) -> list[str]:
    v = const["raw"]["reference"]["decision"]["pilot"]["rewrite_valid"]
    first = evaluate(synthetic(v["n_runs"], v["n_valid"], v["n_wrong"], v["n_wrong_problems"], v["runs_spent"], 1), const)
    second = evaluate(synthetic(v["n_runs"], v["n_valid"], v["n_wrong"], v["n_wrong_problems"], v["runs_spent"], 2), const)
    bad = []
    if first["verdict"] != "rewrite" or second["verdict"] != "stop":
        bad.append(f"attempt 1 {first['verdict']}, attempt 2 {second['verdict']}; expected rewrite then stop")
    partial = synthetic(40, 40, 10, 8, 40, 1, n_pending=40)
    try:
        evaluate(partial, const)
        bad.append("pending entries were evaluated without --allow-partial")
    except Partial:
        pass
    if not evaluate(partial, const, allow_partial=True)["provisional"]:
        bad.append("a partial evaluation was not labelled provisional")
    return bad


def check_v7(const) -> list[str]:
    obj = synthetic(5, 5, 0, 1, 5, 1, n_pending=10)
    for e, (order, cost, wall) in zip(obj["entries"], [(4, 20.0, 400), (0, 1.0, 100), (3, 10.0, 300), (1, 2.0, 200), (2, 3.0, 300)]):
        e.update(order=order, cost_usd=cost, wall_s=wall)
    out = project_cost(obj, const)
    bad = []
    if out["projection"] is None or out["mean_cost_usd"] != 2.0 or out["mean_wall_s"] != 200:
        bad.append(f"mean cost {out.get('mean_cost_usd')}, wall {out.get('mean_wall_s')}; expected 2.0 and 200 from the first three by order")
    elif out["projection"]["pilot_remaining"]["runs"] != 10 or out["projection"]["main_block"]["runs"] != const["ceiling"]["phase104"]:
        bad.append(f"projection runs wrong: {out['projection']}")
    for e in obj["entries"]:
        e["cost_usd"] = None
    out = project_cost(obj, const)
    if out["projection"] is not None or not out.get("reason"):
        bad.append("no costs: a projection was made, or no reason given")
    return bad


def check_g1(const) -> list[str]:
    if not check_v1(const, verdict_fn=lambda *a, **k: "pass"):
        return ["STUB-UNDETECTED: V1 passed with a pilot_verdict that always answers pass"]
    return []


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"conf-pilot-stop --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for x in problems[:12]:
                print(f"    {x}")

    const = conf_eval.load_constants(PREREG_PATH)
    control("V1-locked-pilot-vectors", check_v1(const))
    control("V2-distinct-problems", check_v2(const))
    control("V3-invalid-and-abandoned", check_v3(const))
    control("V4-void-in-spent-only", check_v4(const))
    control("V5-contract-rejects", check_v5())
    control("V6-attempt-two-stops", check_v6(const))
    control("V7-cost-projection-first-three", check_v7(const))
    control("G1-verdict-stub-detected", check_g1(const))
    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}")
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-pilot-stop --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-pilot-stop --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["tests/confidence-independent/prereg.json"],
        "disclosed_bounds_anchors": [
            "it makes no model call and runs no live agent",
            "the cost projection excludes reviewer and C2 calls",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    ev = sub.add_parser("evaluate", help="print counts, verdict and cost projection (no model call)")
    ev.add_argument("--collected", required=True)
    ev.add_argument("--allow-partial", action="store_true")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return self_test()
    if args.cmd == "evaluate":
        obj = json.loads(Path(args.collected).read_text(encoding="utf-8"))
        probs = validate_collected(obj)
        if obj.get("stage") != "pilot":
            probs.append(f"stage is {obj.get('stage')!r}; pilot verdicts apply to the pilot only")
        if probs:
            for p in probs:
                print(f"conf-pilot-stop evaluate: CONTRACT {p}")
            return 2
        const = conf_eval.load_constants(PREREG_PATH)
        try:
            out = evaluate(obj, const, allow_partial=args.allow_partial)
        except Partial as e:
            print(f"conf-pilot-stop evaluate: REFUSED {e}; pass --allow-partial for a provisional reading")
            return 2
        out["cost_projection"] = project_cost(obj, const)
        print(json.dumps(out, indent=1, sort_keys=True, default=str))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
