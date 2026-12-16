#!/usr/bin/env python3
"""CONF-CALC -- Dempster-Shafer confidence from an evidence ledger.

Reads an evidence ledger (format v1, below) and computes the conclusion's Belief,
Plausibility, the accumulated conflict K, the confidence band and the most valuable
check, exactly as sections 4 to 6 of docs/confidence-ds-preregistration.md lock them.
Every mass, band threshold, tie rule, tolerance and discount is read at runtime from
tests/confidence-ds/prereg.json; none is written here. Standard library only. This is
an implementation independent of the pre-registration checker's own Dempster-Shafer
code: it imports nothing from it, so agreement on the locked vectors is a cross-check.

Ledger format v1 (one JSON object per run; reference: docs/confidence-ds-ledger.md):

  run_id      string, required
  inputs      object, required: input id -> {kind, type?}
                kind  one of read_at_source, user_stated, recalled, assumption,
                      unknown_assumption
                type  assumptions only: "physical law", "current constraint",
                      "convention", "untested belief", or null; null or any other
                      string counts as untested belief
  chains      object, required: chain id -> {cites, steps}
                cites  list of input ids and chain ids
                steps  list of {id, kind, rating?, expr?, claimed?}
                         id       "C<n>.<k>"
                         kind     judged or arithmetic
                         rating   judged only: SUPPORTS, DOES-NOT-SUPPORT,
                                  UNDECIDABLE, or null (unrated)
                         expr     arithmetic only: numbers, + - * / **, unary minus
                                  and parentheses
                         claimed  arithmetic only: the number the analysis wrote
  conclusion  object, required: {rests_on: list of chain ids, open_rivals: int >= 0}
  panel       optional list of reviewer mass functions {holds, fails, dont_know}
  provenance  optional, free-form, ignored

Output record (one JSON line per ledger, keys sorted, full floats):

  {run_id, belief, plausibility, k, band, most_valuable: {id, belief_after},
   dropped: null | reason, counts: {unknown_ids, arithmetic_mismatch, parse_fail}}

Drop reasons: "malformed" (the ledger does not have the shape above, or a chain has
neither cites nor steps), "no_rests_on" (the conclusion rests on nothing), "cycle"
(a chain cites itself, directly or through other chains). A dropped record carries
null figures and zero counts. A cited id found in neither inputs nor chains is not a
drop: it takes the cited-id-absent assumption mass and is counted in unknown_ids.

What it cannot see: whether a ledger is faithful to the analysis it describes, and
whether the interval ranks right answers above wrong ones.
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = ROOT / "tests" / "confidence-ds" / "prereg.json"

INPUT_KINDS = (
    "read_at_source",
    "user_stated",
    "recalled",
    "assumption",
    "unknown_assumption",
)
ASSUMPTION_TYPES = {
    "physical law": "physical_law",
    "current constraint": "current_constraint",
    "convention": "convention",
    "untested belief": "untested_belief",
}
STEP_KINDS = ("judged", "arithmetic")
RATING_ROWS = {
    None: "judged_unrated",
    "SUPPORTS": "judged_supports",
    "DOES-NOT-SUPPORT": "judged_does_not_support",
    "UNDECIDABLE": "judged_undecidable",
}
TIE_BREAK = "gt_then_a_then_step_by_number"
# Guards, not locked values: the floor under a zero claimed value, the tolerance on a
# mass row's sum, the precision gains are compared at, and the expression length cap.
_CLAIMED_FLOOR = 1e-12
_SUM_SLACK = 1e-9
_GAIN_DIGITS = 12
_EXPR_MAX = 1000


class ConfigError(ValueError):
    """prereg.json does not hold a valid set of locked constants."""


class ArithmeticParseError(ValueError):
    """An arithmetic expression is outside the admitted grammar or does not evaluate."""


class MalformedLedger(ValueError):
    """The ledger does not have the v1 shape."""


# ---------------------------------------------------------------------------
# Locked constants.
# ---------------------------------------------------------------------------


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _valid_mass(row: dict, keys: tuple[str, ...]) -> bool:
    if not isinstance(row, dict) or set(row) != set(keys):
        return False
    vals = [row[k] for k in keys]
    if not all(_is_number(v) and 0 <= v <= 1 for v in vals):
        return False
    return abs(sum(vals) - 1) <= _SUM_SLACK


def load_constants(path: Path | str = PREREG_PATH) -> dict:
    """Read and validate the locked constants; raises ConfigError on a bad file."""
    try:
        const = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    try:
        for name, row in const["mass"].items():
            if not _valid_mass(row, ("holds", "fails", "dont_know")):
                raise ConfigError(f"mass.{name} is not a valid mass function")
        for name, row in const["assumption_mass"].items():
            if not _valid_mass(row, ("holds", "dont_know")):
                raise ConfigError(
                    f"assumption_mass.{name} is not a valid mass function"
                )
        for row in (*RATING_ROWS.values(), "open_rival", "arithmetic_recomputes"):
            if row not in const["mass"]:
                raise ConfigError(f"mass.{row} is missing")
        if "arithmetic_mismatch" not in const["mass"]:
            raise ConfigError("mass.arithmetic_mismatch is missing")
        for row in (*ASSUMPTION_TYPES.values(), "id_not_in_table"):
            if row not in const["assumption_mass"]:
                raise ConfigError(f"assumption_mass.{row} is missing")
        mvc = const["most_valuable_check"]
        if mvc["replacement"] not in const["mass"]:
            raise ConfigError("most_valuable_check.replacement is not a mass row")
        if mvc["tie_break"] != TIE_BREAK:
            raise ConfigError(f"most_valuable_check.tie_break is not {TIE_BREAK}")
        for leaf in (
            "high_min_belief",
            "high_max_k",
            "low_below_belief",
            "low_above_k",
        ):
            if not _is_number(const["band"][leaf]):
                raise ConfigError(f"band.{leaf} is not a number")
        for section, leaf in (
            ("arithmetic", "tolerance_rel"),
            ("cautious", "dogmatic_discount"),
        ):
            v = const[section][leaf]
            if not _is_number(v) or v < 0:
                raise ConfigError(f"{section}.{leaf} is missing or negative")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ConfigError(f"prereg.json lacks a locked leaf: {exc}") from exc
    return const


def _row(const: dict, name: str) -> tuple[float, float, float]:
    m = const["mass"][name]
    return (float(m["holds"]), float(m["fails"]), float(m["dont_know"]))


def _assumption_row(const: dict, name: str) -> tuple[float, float, float]:
    m = const["assumption_mass"][name]
    return (float(m["holds"]), 0.0, float(m["dont_know"]))


# ---------------------------------------------------------------------------
# The locked rules.
# ---------------------------------------------------------------------------


def conjunction(items):
    """Section 5: holds is the product of h, fails 1 minus the product of (1 - f), and
    don't know the clipped remainder; fails is scaled down when holds + fails > 1."""
    h = 1.0
    keep = 1.0
    for ih, if_, _ in items:
        h *= ih
        keep *= 1.0 - if_
    f = 1.0 - keep
    if h + f > 1.0:
        f = 1.0 - h
    return (h, f, max(0.0, 1.0 - h - f))


def dempster(a, b):
    """Dempster's rule on {holds, fails}: returns the normalised masses and K."""
    h1, f1, u1 = a
    h2, f2, u2 = b
    k = h1 * f2 + f1 * h2
    s = 1.0 - k
    return (
        (
            (h1 * h2 + h1 * u2 + u1 * h2) / s,
            (f1 * f2 + f1 * u2 + u1 * f2) / s,
            u1 * u2 / s,
        ),
        k,
    )


def accumulate_k(ks):
    """K over several Dempster steps: 1 - prod(1 - K_j)."""
    surv = 1.0
    for k in ks:
        surv *= 1.0 - k
    return 1.0 - surv


def cautious_combine(members, eps):
    """Denoeux's cautious rule on {holds, fails}, by the closed form of the canonical
    weights: w(holds) = u / (h + u), w(fails) = u / (f + u), the minimum of each across
    members, recombined and normalised. A member with no don't-know mass is first
    discounted by eps."""
    wh = wf = None
    for h, f, u in members:
        if u == 0:
            h, f, u = (1 - eps) * h, (1 - eps) * f, (1 - eps) * u + eps
        mh, mf = u / (h + u), u / (f + u)
        wh = mh if wh is None else min(wh, mh)
        wf = mf if wf is None else min(wf, mf)
    holds = (1 - wh) * wf
    fails = wh * (1 - wf)
    dont = wh * wf
    total = holds + fails + dont
    return (holds / total, fails / total, dont / total)


def band_of(belief, k, band):
    if belief >= band["high_min_belief"] and k <= band["high_max_k"]:
        return "HIGH"
    if belief < band["low_below_belief"] or k > band["low_above_k"]:
        return "LOW"
    return "MEDIUM"


def id_key(input_id: str):
    """Section 5 tie order: GT by number, then A by number, then C<chain>.<step>."""
    for rank, pat in ((0, r"GT-(\d+)"), (1, r"A-(\d+)"), (2, r"C(\d+)\.(\d+)")):
        m = re.fullmatch(pat, input_id)
        if m:
            return (rank, *(int(g) for g in m.groups()))
    return (3, input_id)


RULES = {
    "conjunction": conjunction,
    "accumulate_k": accumulate_k,
    "panel": cautious_combine,
    "id_key": id_key,
    "band": band_of,
}


# ---------------------------------------------------------------------------
# Arithmetic: a whitelisted AST walk, never eval.
# ---------------------------------------------------------------------------

_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a**b,
}


def _walk(node):
    if isinstance(node, ast.Expression):
        return _walk(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_walk(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_walk(node.left), _walk(node.right))
    raise ArithmeticParseError(f"{type(node).__name__} is not admitted")


def safe_eval(expr) -> float:
    """Evaluate numbers, + - * / **, unary minus and parentheses; anything else, or a
    result that is not a finite real number, raises ArithmeticParseError."""
    if not isinstance(expr, str) or len(expr) > _EXPR_MAX:
        raise ArithmeticParseError("expression is not a string of admitted length")
    try:
        value = _walk(ast.parse(expr, mode="eval"))
    except ArithmeticParseError:
        raise
    except (
        SyntaxError,
        ZeroDivisionError,
        OverflowError,
        ValueError,
        TypeError,
        RecursionError,
        MemoryError,
    ) as exc:
        raise ArithmeticParseError(f"{type(exc).__name__}: {exc}") from exc
    if not isinstance(value, float) or not math.isfinite(value):
        raise ArithmeticParseError("result is not a finite real number")
    return value


# ---------------------------------------------------------------------------
# Ledger evaluation.
# ---------------------------------------------------------------------------

_COUNT_KEYS = ("unknown_ids", "arithmetic_mismatch", "parse_fail")


def _validate(ledger) -> None:
    if not isinstance(ledger, dict):
        raise MalformedLedger("ledger is not an object")
    if not isinstance(ledger.get("run_id"), str):
        raise MalformedLedger("run_id")
    inputs, chains = ledger.get("inputs"), ledger.get("chains")
    if not isinstance(inputs, dict) or not isinstance(chains, dict):
        raise MalformedLedger("inputs or chains")
    for spec in inputs.values():
        if not isinstance(spec, dict) or spec.get("kind") not in INPUT_KINDS:
            raise MalformedLedger("input kind")
        if spec.get("type") is not None and not isinstance(spec["type"], str):
            raise MalformedLedger("input type")
    for chain in chains.values():
        if not isinstance(chain, dict):
            raise MalformedLedger("chain")
        cites, steps = chain.get("cites", []), chain.get("steps", [])
        if not isinstance(cites, list) or not all(isinstance(c, str) for c in cites):
            raise MalformedLedger("cites")
        if not isinstance(steps, list) or not (cites or steps):
            raise MalformedLedger("steps")
        for step in steps:
            if not isinstance(step, dict) or not isinstance(step.get("id"), str):
                raise MalformedLedger("step id")
            if step.get("kind") not in STEP_KINDS:
                raise MalformedLedger("step kind")
            if step["kind"] == "judged" and step.get("rating") not in RATING_ROWS:
                raise MalformedLedger("step rating")
    concl = ledger.get("conclusion")
    if not isinstance(concl, dict):
        raise MalformedLedger("conclusion")
    rests = concl.get("rests_on")
    if not isinstance(rests, list) or not all(isinstance(c, str) for c in rests):
        raise MalformedLedger("rests_on")
    rivals = concl.get("open_rivals")
    if isinstance(rivals, bool) or not isinstance(rivals, int) or rivals < 0:
        raise MalformedLedger("open_rivals")
    panel = ledger.get("panel")
    if panel is not None:
        if not isinstance(panel, list):
            raise MalformedLedger("panel")
        for member in panel:
            if not _valid_mass(member, ("holds", "fails", "dont_know")):
                raise MalformedLedger("panel member")


def _has_cycle(chains: dict) -> bool:
    state: dict[str, int] = {}

    def visit(cid: str) -> bool:
        state[cid] = 1
        for ref in chains[cid].get("cites", []):
            if ref in chains:
                if state.get(ref) == 1:
                    return True
                if ref not in state and visit(ref):
                    return True
        state[cid] = 2
        return False

    return any(cid not in state and visit(cid) for cid in chains)


def _reachable(chains: dict, roots: list[str]) -> list[str]:
    seen: list[str] = []
    stack = [r for r in reversed(roots) if r in chains]
    while stack:
        cid = stack.pop()
        if cid in seen:
            continue
        seen.append(cid)
        stack.extend(r for r in reversed(chains[cid].get("cites", [])) if r in chains)
    return seen


def _input_mass(const: dict, spec: dict):
    kind = spec["kind"]
    if kind == "assumption":
        row = ASSUMPTION_TYPES.get(spec.get("type"), "untested_belief")
        return _assumption_row(const, row)
    if kind == "unknown_assumption":
        return _assumption_row(const, "id_not_in_table")
    return _row(const, kind)


def _step_mass(const: dict, step: dict, counts: dict):
    if step["kind"] == "judged":
        return _row(const, RATING_ROWS[step.get("rating")])
    expr, claimed = step.get("expr"), step.get("claimed")
    try:
        if not _is_number(claimed):
            raise ArithmeticParseError("claimed is missing or not a finite number")
        value = safe_eval(expr)
    except ArithmeticParseError:
        counts["parse_fail"] += 1
        counts["arithmetic_mismatch"] += 1
        return _row(const, "arithmetic_mismatch")
    tol = const["arithmetic"]["tolerance_rel"]
    if abs(value - claimed) <= tol * max(abs(claimed), _CLAIMED_FLOOR):
        return _row(const, "arithmetic_recomputes")
    counts["arithmetic_mismatch"] += 1
    return _row(const, "arithmetic_mismatch")


def _dropped(run_id, reason: str) -> dict:
    return {
        "run_id": run_id if isinstance(run_id, str) else None,
        "belief": None,
        "plausibility": None,
        "k": None,
        "band": None,
        "most_valuable": None,
        "dropped": reason,
        "counts": dict.fromkeys(_COUNT_KEYS, 0),
    }


def evaluate_ledger(ledger, const: dict, rules: dict = RULES) -> dict:
    """One ledger in, one output record out (module docstring)."""
    run_id = ledger.get("run_id") if isinstance(ledger, dict) else None
    try:
        _validate(ledger)
    except MalformedLedger:
        return _dropped(run_id, "malformed")
    inputs, chains = ledger["inputs"], ledger["chains"]
    concl = ledger["conclusion"]
    if not concl["rests_on"]:
        return _dropped(run_id, "no_rests_on")
    if _has_cycle(chains):
        return _dropped(run_id, "cycle")

    counts = dict.fromkeys(_COUNT_KEYS, 0)
    order = _reachable(chains, concl["rests_on"])
    leaf_mass: dict[str, tuple] = {}
    unknown: list[str] = []
    for ref in [*concl["rests_on"], *(r for c in order for r in chains[c]["cites"])]:
        if ref in chains or ref in leaf_mass:
            continue
        if ref in inputs:
            leaf_mass[ref] = _input_mass(const, inputs[ref])
        else:
            leaf_mass[ref] = _assumption_row(const, "id_not_in_table")
            unknown.append(ref)
    counts["unknown_ids"] = len(unknown)
    step_mass = {
        (cid, i): _step_mass(const, step, counts)
        for cid in order
        for i, step in enumerate(chains[cid].get("steps", []))
    }
    rival = _row(const, "open_rival")
    panel = ledger.get("panel") or []
    members = [(m["holds"], m["fails"], m["dont_know"]) for m in panel]
    panel_mass = (
        rules["panel"](members, const["cautious"]["dogmatic_discount"])
        if members
        else None
    )
    conj = rules["conjunction"]

    def run(override: dict) -> tuple[float, float, float]:
        memo: dict[str, tuple] = {}

        def item(ref):
            if ref in chains:
                return chain(ref)
            return override.get(ref, leaf_mass[ref])

        def chain(cid):
            if cid not in memo:
                steps = chains[cid].get("steps", [])
                memo[cid] = conj(
                    [item(r) for r in chains[cid]["cites"]]
                    + [
                        override.get(s["id"], step_mass[(cid, i)])
                        for i, s in enumerate(steps)
                    ]
                )
            return memo[cid]

        m = conj([item(r) for r in concl["rests_on"]])
        ks = []
        for _ in range(concl["open_rivals"]):
            m, k = dempster(m, rival)
            ks.append(k)
        if panel_mass is not None:
            m, k = dempster(m, panel_mass)
            ks.append(k)
        return m[0], 1.0 - m[1], rules["accumulate_k"](ks)

    belief, plaus, k = run({})
    replacement = _row(const, const["most_valuable_check"]["replacement"])
    candidates = list(leaf_mass) + [
        s["id"] for cid in order for s in chains[cid].get("steps", [])
    ]
    best = None
    for cand in sorted(
        dict.fromkeys(candidates), key=lambda c: (rules["id_key"](c), c)
    ):
        after = run({cand: replacement})[0]
        gain = round(after - belief, _GAIN_DIGITS)
        if best is None or gain > best[0]:
            best = (gain, cand, after)
    return {
        "run_id": run_id,
        "belief": belief,
        "plausibility": plaus,
        "k": k,
        "band": rules["band"](belief, k, const["band"]),
        "most_valuable": None
        if best is None
        else {"id": best[1], "belief_after": best[2]},
        "dropped": None,
        "counts": counts,
    }


def render(record: dict) -> str:
    return json.dumps(record, sort_keys=True)


# ---------------------------------------------------------------------------
# Self-test. Fixture ledgers carry their own numbers (test vectors); every locked
# target and every mass is read from prereg.json.
# ---------------------------------------------------------------------------

_CONTROL_IDS = (
    "V1-worked-examples",
    "V2-cautious-vectors",
    "V3-panel-not-triple-counted",
    "P1-prereg-mutation",
    "Z1-zadeh-never-high",
    "E1-ast-evaluator",
    "E2-arithmetic-mismatch-fails",
    "U1-drop-reasons",
    "D1-determinism",
    "S1-stub-conjunction",
    "S2-stub-k-summed",
    "S3-stub-dempster-panel",
    "S4-stub-tie-order",
    "R1-roster-complete",
)
# Typed separately from _CONTROL_IDS: removing a control from both the call sequence
# and the list above still leaves it here, and R1 turns red.
_ROSTER_LOCK = (
    "V1-worked-examples", "V2-cautious-vectors", "V3-panel-not-triple-counted",
    "P1-prereg-mutation", "Z1-zadeh-never-high", "E1-ast-evaluator",
    "E2-arithmetic-mismatch-fails", "U1-drop-reasons", "D1-determinism",
    "S1-stub-conjunction", "S2-stub-k-summed", "S3-stub-dempster-panel",
    "S4-stub-tie-order", "R1-roster-complete",
)  # fmt: skip


def _step(sid, kind="judged", rating=None, **extra):
    return {"id": sid, "kind": kind, "rating": rating, **extra}


def _ledger(inputs, chains, rests_on, rivals, run_id="fixture", panel=None):
    out = {
        "run_id": run_id,
        "inputs": inputs,
        "chains": chains,
        "conclusion": {"rests_on": rests_on, "open_rivals": rivals},
    }
    if panel is not None:
        out["panel"] = panel
    return out


def _one_chain(inputs, steps, rivals, panel=None, run_id="fixture"):
    return _ledger(
        inputs, {"C1": {"cites": list(inputs), "steps": steps}}, ["C1"], rivals,
        run_id, panel,
    )  # fmt: skip


_READ = {"kind": "read_at_source"}
_USER = {"kind": "user_stated"}


def _worked_ledgers() -> dict:
    """The worked examples of the pre-registration's section 6, as v1 ledgers."""
    return {
        "ex1": _one_chain({"GT-1": _READ, "GT-2": _USER}, [_step("C1.1")], 1, run_id="ex1"),
        "ex2": _one_chain({"GT-1": _READ, "GT-2": _READ}, [_step("C1.1")], 1, run_id="ex2"),
        "ex3": _one_chain(
            {"GT-1": _READ}, [_step("C1.1", rating="SUPPORTS")], 2, run_id="ex3"
        ),
        "ex4": _one_chain(
            {"GT-1": _READ},
            [
                _step("C1.1", "arithmetic", expr="2+2", claimed=5),
                _step("C1.2", rating="SUPPORTS"),
            ],
            1,
            run_id="ex4",
        ),
        "ex5": _ledger(
            {"A-1": {"kind": "assumption", "type": "current constraint"}, "GT-3": _USER},
            {
                "C1": {"cites": ["A-1"], "steps": [_step("C1.1", rating="SUPPORTS")]},
                "C2": {"cites": ["C1", "GT-3"], "steps": [_step("C2.1", rating="SUPPORTS")]},
            },
            ["C2"],
            1,
            run_id="ex5",
        ),
    }  # fmt: skip


def _mass_triple(m: dict) -> tuple[float, float, float]:
    return (m["holds"], m["fails"], m["dont_know"])


_PHYS = {"A-1": {"kind": "assumption", "type": "physical law"}}


def _extra_fixtures() -> dict:
    """Fixtures that reach every rule leaf P1 mutates, and the Zadeh cases."""
    arith_ok = [_step("C1.1", "arithmetic", expr="6*7", claimed=42)]
    fx = {
        "near_high": _one_chain(_PHYS, [], 1, run_id="near_high"),
        "zadeh_rivals": _one_chain({}, arith_ok, 2, run_id="zadeh_rivals"),
        "zadeh_panel": _one_chain(
            _PHYS, [], 0, panel=[{"holds": 0.5, "fails": 0.45, "dont_know": 0.05}],
            run_id="zadeh_panel",
        ),
        "dogmatic_panel": dict(
            _worked_ledgers()["ex1"],
            run_id="dogmatic_panel",
            panel=[{"holds": 0.7, "fails": 0.3, "dont_know": 0}] * 3,
        ),
        "tolerance": _one_chain(
            {}, [_step("C1.1", "arithmetic", expr="100", claimed=100.55)], 0,
            run_id="tolerance",
        ),
        "arithmetic_recomputes": _one_chain({}, arith_ok, 1),
        "arithmetic_mismatch": _one_chain(
            {}, [_step("C1.1", "arithmetic", expr="6*7", claimed=43)], 1
        ),
        "unknown_assumption": _one_chain(
            {"A-1": {"kind": "unknown_assumption"}}, [], 1
        ),
    }  # fmt: skip
    for kind in ("read_at_source", "user_stated", "recalled"):
        fx[kind] = _one_chain({"GT-1": {"kind": kind}}, [], 1, run_id=kind)
    for rating, row in RATING_ROWS.items():
        fx[row] = _one_chain({}, [_step("C1.1", rating=rating)], 1, run_id=row)
    for typ, row in ASSUMPTION_TYPES.items():
        fx[row] = _one_chain(
            {"A-1": {"kind": "assumption", "type": typ}}, [], 1, run_id=row
        )
    return fx


def _fixture_output(const: dict) -> str:
    ledgers = {**_worked_ledgers(), **_extra_fixtures()}
    return "\n".join(
        render(evaluate_ledger(ledgers[name], const)) for name in sorted(ledgers)
    )


def _v1_problems(const: dict, rules: dict = RULES) -> list[str]:
    probs = []
    w = const["worked_examples"]
    d = w["decimals"]
    for name, ledger in _worked_ledgers().items():
        rec = evaluate_ledger(ledger, const, rules)
        locked = w[name]
        if rec["dropped"] is not None:
            probs.append(f"{name.upper()}: dropped {rec['dropped']}")
            continue
        got = {
            "belief": round(rec["belief"], d),
            "plausibility": round(rec["plausibility"], d),
            "k": round(rec["k"], d),
            "band": rec["band"],
            "most_valuable": rec["most_valuable"]["id"],
        }
        for leaf, val in got.items():
            if leaf in locked and val != locked[leaf]:
                probs.append(f"{name.upper()}: {leaf} is {val}, locked {locked[leaf]}")
    over_full = (0.9, 0.3, -0.2)
    clip = round(rules["conjunction"]([over_full, over_full])[1], d)
    if clip != w["clip_fails"]:
        probs.append(f"CLIP: fails is {clip}, locked {w['clip_fails']}")
    return probs


def _v2_problems(const: dict, panel=cautious_combine) -> list[str]:
    probs = []
    w = const["worked_examples"]
    d = w["decimals"]
    eps = const["cautious"]["dogmatic_discount"]
    ident, pair = w["cautious_identical"], w["cautious_pair"]
    for label, members, locked in (
        ("IDENTICAL", [_mass_triple(ident["reviewer"])] * ident["count"], ident),
        (
            "PAIR",
            [_mass_triple(pair["reviewer_1"]), _mass_triple(pair["reviewer_2"])],
            pair,
        ),
    ):
        got = tuple(round(x, d) for x in panel(members, eps))
        if got != _mass_triple(locked["result"]):
            probs.append(f"CAUTIOUS-{label}: {got}, locked {locked['result']}")
    return probs


def _dempster_panel(members, eps):
    m = members[0]
    for other in members[1:]:
        m = dempster(m, other)[0]
    return m


def _figures(rec: dict) -> tuple:
    return (rec["belief"], rec["plausibility"], rec["k"])


def _check_v3(const: dict) -> list[str]:
    probs = []
    reviewer = const["worked_examples"]["cautious_identical"]["reviewer"]
    base = _worked_ledgers()["ex1"]
    one = evaluate_ledger(dict(base, panel=[reviewer]), const)
    three = evaluate_ledger(dict(base, panel=[reviewer] * 3), const)
    if _figures(one) != _figures(three):
        probs.append(
            f"TRIPLE-COUNTED: one reviewer {_figures(one)}, three {_figures(three)}"
        )
    demp = evaluate_ledger(
        dict(base, panel=[reviewer] * 3), const, {**RULES, "panel": _dempster_panel}
    )
    if round(demp["belief"], 9) == round(three["belief"], 9):
        probs.append("VACUOUS: Dempster across the panel gives the same Belief")
    return probs


# The P1 sweep: every row of the mass tables and every named rule leaf. The control
# also requires this list to equal what a walk of prereg.json finds.
_P1_TARGETS = (
    "mass.read_at_source", "mass.user_stated", "mass.recalled",
    "mass.judged_unrated", "mass.judged_supports", "mass.judged_does_not_support",
    "mass.judged_undecidable", "mass.arithmetic_recomputes",
    "mass.arithmetic_mismatch", "mass.open_rival",
    "assumption_mass.physical_law", "assumption_mass.current_constraint",
    "assumption_mass.convention", "assumption_mass.untested_belief",
    "assumption_mass.id_not_in_table",
    "band.high_min_belief", "band.high_max_k", "band.low_below_belief",
    "band.low_above_k", "arithmetic.tolerance_rel", "cautious.dogmatic_discount",
    "most_valuable_check.replacement", "most_valuable_check.tie_break",
)  # fmt: skip
_P1_LEAF_VALUES = {
    "band.high_min_belief": 0.55,
    "band.high_max_k": 0.1,
    "band.low_below_belief": 0.45,
    "band.low_above_k": 0.15,
    "arithmetic.tolerance_rel": 0.006,
    "cautious.dogmatic_discount": 0.01,
    "most_valuable_check.replacement": "user_stated",
}
_P1_SHIFT = 0.05


def _mutate_row(row: dict) -> None:
    """Move mass inside a row, keeping its sum at 1."""
    if row["holds"] > 0:
        src, dst = "holds", "dont_know"
    elif row.get("fails", 0) > 0:
        src, dst = "fails", "dont_know"
    else:
        src, dst = "dont_know", "holds"
    row[src] -= _P1_SHIFT
    row[dst] += _P1_SHIFT


def _check_p1() -> list[str]:
    import tempfile

    probs = []
    pristine = json.loads(PREREG_PATH.read_text(encoding="utf-8"))
    walked = [f"{t}.{r}" for t in ("mass", "assumption_mass") for r in pristine[t]]
    walked += [
        f"{s}.{leaf}"
        for s in ("band", "arithmetic", "cautious", "most_valuable_check")
        for leaf in pristine[s]
    ]
    if sorted(walked) != sorted(_P1_TARGETS):
        probs.append(
            f"SWEEP: the mutation list {sorted(_P1_TARGETS)} is not prereg.json's "
            f"{sorted(walked)}"
        )
    baseline = _fixture_output(load_constants())

    def output_with(data: dict) -> str | None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prereg.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            try:
                return _fixture_output(load_constants(path))
            except ConfigError:
                return None

    for target in _P1_TARGETS:
        data = json.loads(json.dumps(pristine))
        section, leaf = target.split(".", 1)
        if section in ("mass", "assumption_mass"):
            _mutate_row(data[section][leaf])
        elif target == "most_valuable_check.tie_break":
            data[section][leaf] += "x"
        else:
            data[section][leaf] = _P1_LEAF_VALUES[target]
        if output_with(data) == baseline:
            probs.append(f"NOT-READ: mutating {target} left the output unchanged")
    over = json.loads(json.dumps(pristine))
    over["mass"]["read_at_source"]["holds"] += _P1_SHIFT
    if output_with(over) is not None:
        probs.append("UNVALIDATED: a mass row summing above 1 was accepted")
    return probs


def _check_z1(const: dict) -> list[str]:
    probs = []
    band = const["band"]
    fx = _extra_fixtures()

    def k_blind(belief, k, b):
        return band_of(belief, 0.0, b)

    for name in ("zadeh_rivals", "zadeh_panel"):
        rec = evaluate_ledger(fx[name], const)
        if rec["band"] == "HIGH":
            probs.append(f"{name.upper()}: reads HIGH with K {rec['k']}")
        if not (
            rec["belief"] >= band["high_min_belief"] and rec["k"] > band["high_max_k"]
        ):
            probs.append(
                f"{name.upper()}: not a high-Belief, high-K case: {_figures(rec)}"
            )
        stub = evaluate_ledger(fx[name], const, {**RULES, "band": k_blind})
        if stub["band"] != "HIGH":
            probs.append(f"{name.upper()}: a K-blind band does not read HIGH")
    return probs


def _check_e1() -> list[str]:
    probs = []
    if abs(safe_eval("-(2+3)*4/5**2") + 0.8) > 1e-12:
        probs.append("GRAMMAR: -(2+3)*4/5**2 is not -0.8")
    bad = [
        "__import__('os')", "x", "abs(1)", "(1).real", "1 if 1 else 2", "[1]",
        "'s'", "True", "1 and 2", "1/0", "10.0**10**10", "2**-0.5j",
        "1+" * 500 + "1", 42,
    ]  # fmt: skip
    for expr in bad:
        try:
            safe_eval(expr)
        except ArithmeticParseError:
            continue
        probs.append(f"ADMITTED: {expr!r}")
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"eval", "exec", "compile"}
        ):
            probs.append(f"UNSAFE-CALL: {node.func.id} at line {node.lineno}")
    return probs


def _check_e2(const: dict) -> list[str]:
    probs = []
    tol = const["arithmetic"]["tolerance_rel"]
    mismatch_fails = const["mass"]["arithmetic_mismatch"]["fails"]

    def run(expr, claimed):
        return evaluate_ledger(
            _one_chain(
                {}, [_step("C1.1", "arithmetic", expr=expr, claimed=claimed)], 0
            ),
            const,
        )

    ok = run("6*7", 42)
    if (ok["belief"], ok["plausibility"], ok["counts"]["arithmetic_mismatch"]) != (
        1.0,
        1.0,
        0,
    ):
        probs.append(f"RECOMPUTES: {ok}")
    for expr, claimed, parse in (("6*7", 43, 0), ("6*", 42, 1)):
        rec = run(expr, claimed)
        want = (0.0, 1.0 - mismatch_fails, 1, parse)
        got = (
            rec["belief"],
            rec["plausibility"],
            rec["counts"]["arithmetic_mismatch"],
            rec["counts"]["parse_fail"],
        )
        if any(abs(a - b) > 1e-12 for a, b in zip(got, want)):
            probs.append(f"MISMATCH {expr!r} claimed {claimed}: {got}, expected {want}")
    inside = run("42", 42 / (1 + 0.99 * tol))
    outside = run("42", 42 / (1 + 1.01 * tol))
    if inside["counts"]["arithmetic_mismatch"] != 0:
        probs.append("BOUNDARY: a claim just inside the tolerance is a mismatch")
    if outside["counts"]["arithmetic_mismatch"] != 1:
        probs.append("BOUNDARY: a claim just outside the tolerance recomputes")
    return probs


def _check_u1(const: dict) -> list[str]:
    probs = []
    read = {"GT-1": _READ}
    good = _one_chain(read, [_step("C1.1")], 0)
    cases = [
        ("mutual cycle", _ledger({}, {"C1": {"cites": ["C2"], "steps": []}, "C2": {"cites": ["C1"], "steps": []}}, ["C1"], 0), "cycle"),
        ("self cycle", _ledger(read, {"C1": {"cites": ["C1", "GT-1"], "steps": []}}, ["C1"], 0), "cycle"),
        ("empty rests_on", dict(good, conclusion={"rests_on": [], "open_rivals": 0}), "no_rests_on"),
        ("no conclusion", {k: v for k, v in good.items() if k != "conclusion"}, "malformed"),
        ("no run_id", {k: v for k, v in good.items() if k != "run_id"}, "malformed"),
        ("kind guess", _one_chain({"GT-1": {"kind": "guess"}}, [], 0), "malformed"),
        ("rating MAYBE", _one_chain(read, [_step("C1.1", rating="MAYBE")], 0), "malformed"),
    ]  # fmt: skip
    for label, ledger, reason in cases:
        rec = evaluate_ledger(ledger, const)
        if rec["dropped"] != reason or rec["belief"] is not None:
            probs.append(f"{label}: dropped {rec['dropped']!r}, expected {reason!r}")
    unk = evaluate_ledger(
        _ledger(read, {"C1": {"cites": ["GT-1", "GT-9"], "steps": []}}, ["C1"], 0),
        const,
    )
    got = (
        unk["dropped"],
        unk["counts"]["unknown_ids"],
        unk["belief"],
        (unk["most_valuable"] or {}).get("id"),
    )
    if got != (None, 1, 0.0, "GT-9"):
        probs.append(f"UNKNOWN-ID: {got}, expected (None, 1, 0.0, 'GT-9')")
    return probs


def _reverse_keys(obj):
    if isinstance(obj, dict):
        return {k: _reverse_keys(obj[k]) for k in reversed(list(obj))}
    if isinstance(obj, list):
        return [_reverse_keys(v) for v in obj]
    return obj


def _check_d1(const: dict) -> list[str]:
    import contextlib
    import io
    import tempfile

    probs = []
    ledgers = _worked_ledgers()
    for name, ledger in ledgers.items():
        a = render(evaluate_ledger(ledger, const))
        b = render(evaluate_ledger(json.loads(json.dumps(ledger)), const))
        c = render(evaluate_ledger(_reverse_keys(ledger), const))
        if not a == b == c:
            probs.append(f"{name.upper()}: output differs between identical runs")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "ledgers"
        src.mkdir()
        for name, ledger in ledgers.items():
            (src / f"{name}.json").write_text(json.dumps(ledger), encoding="utf-8")
        outs = []
        for i in (1, 2):
            out = root / f"out{i}.jsonl"
            with contextlib.redirect_stdout(io.StringIO()):
                main([str(src), "--jsonl", str(out)])
            outs.append(out.read_bytes())
        if outs[0] != outs[1]:
            probs.append("CLI: two runs wrote different files")
        ids = [json.loads(line)["run_id"] for line in outs[0].decode().splitlines()]
        if ids != sorted(ledgers):
            probs.append(f"CLI: lines in order {ids}, expected {sorted(ledgers)}")
    return probs


def _stub_sum_conjunction(items):
    h = sum(i[0] for i in items)
    keep = 1.0
    for _, f, _ in items:
        keep *= 1.0 - f
    f = 1.0 - keep
    if h + f > 1.0:
        f = 1.0 - h
    return (h, f, max(0.0, 1.0 - h - f))


def _stub_tie_order(input_id: str):
    rank, *rest = id_key(input_id)
    return ({0: 2, 1: 1, 2: 0}.get(rank, rank), *rest)


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"ds-confidence --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for q in problems:
                print(f"    {q}")

    const = load_constants()
    control("V1-worked-examples", _v1_problems(const))
    control("V2-cautious-vectors", _v2_problems(const))
    control("V3-panel-not-triple-counted", _check_v3(const))
    control("P1-prereg-mutation", _check_p1())
    control("Z1-zadeh-never-high", _check_z1(const))
    control("E1-ast-evaluator", _check_e1())
    control("E2-arithmetic-mismatch-fails", _check_e2(const))
    control("U1-drop-reasons", _check_u1(const))
    control("D1-determinism", _check_d1(const))
    stubs = (
        ("S1-stub-conjunction", "conjunction", _stub_sum_conjunction),
        ("S2-stub-k-summed", "accumulate_k", sum),
        ("S4-stub-tie-order", "id_key", _stub_tie_order),
    )
    s_results = {}
    for cid, rule, stub in stubs:
        s_results[cid] = (
            []
            if _v1_problems(const, {**RULES, rule: stub})
            else [f"STUB-UNDETECTED: V1 passes with {rule} stubbed"]
        )
    control("S1-stub-conjunction", s_results["S1-stub-conjunction"])
    control("S2-stub-k-summed", s_results["S2-stub-k-summed"])
    control(
        "S3-stub-dempster-panel",
        []
        if _v2_problems(const, _dempster_panel)
        else ["STUB-UNDETECTED: V2 passes with Dempster across the panel"],
    )
    control("S4-stub-tie-order", s_results["S4-stub-tie-order"])

    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(
            f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}"
        )
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)

    if failures:
        print(
            f"ds-confidence --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})"
        )
        return 1
    print(f"ds-confidence --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": sorted(
            [
                "docs/confidence-ds-ledger.md",
                "docs/confidence-ds-preregistration.md",
                "tests/confidence-ds/prereg.json",
            ]
        ),
        "disclosed_bounds_anchors": [
            "the calculator makes no model call and runs no live agent",
            "a pass proves the locked rules compute as written, not that the interval ranks right answers above wrong ones",
            "the reviewer panel is exercised offline only; the primary test runs with the reviewer off",
            "ledgers are taken as written; whether a ledger is faithful to its analysis is phase 97 and 98's check",
        ],
    }


# ---------------------------------------------------------------------------
# Command line.
# ---------------------------------------------------------------------------


def _ledger_files(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(
            (p for p in path.glob("*.json") if p.is_file()), key=lambda p: p.name
        )
    return [path]


def _evaluate_file(path: Path, const: dict) -> dict:
    try:
        ledger = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _dropped(None, "malformed")
    return evaluate_ledger(ledger, const)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "path", nargs="?", help="a ledger file, or a directory of *.json ledgers"
    )
    ap.add_argument(
        "--jsonl", metavar="OUT", help="write the records here, one per line"
    )
    ap.add_argument("--self-test", action="store_true", help="run the offline controls")
    ap.add_argument(
        "--describe", action="store_true", help="print the gate description"
    )
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.path is None:
        ap.error("a ledger path is required")
    path = Path(args.path)
    if not path.exists():
        print(f"ds-confidence: no such path: {path}", file=sys.stderr)
        return 2
    try:
        const = load_constants()
    except ConfigError as exc:
        print(f"ds-confidence: {exc}", file=sys.stderr)
        return 2
    lines = [render(_evaluate_file(p, const)) for p in _ledger_files(path)]
    text = "".join(line + "\n" for line in lines)
    if args.jsonl:
        Path(args.jsonl).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
