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
    for cand in sorted(dict.fromkeys(candidates), key=rules["id_key"]):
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
    args = ap.parse_args(argv)
    # --self-test and --describe are dispatched here, before a path is required.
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
