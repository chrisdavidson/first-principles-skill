#!/usr/bin/env python3
"""CONF-CALC -- Dempster-Shafer confidence from an evidence ledger.

Reads an evidence ledger (format v1, below) and computes the conclusion's Belief,
Plausibility, the accumulated conflict K, the confidence band and the most valuable
check, exactly as sections 4 to 6 of docs/confidence-ds-preregistration.md lock them.
Every mass, band threshold, tolerance, comparison precision and discount is read at
runtime from tests/confidence-ds/prereg.json; none is written here. The tie order is
implemented in id_key, and the calculator refuses to run unless prereg.json's tie-rule
leaf names that order. Standard library only. This is
an implementation independent of the pre-registration checker's own Dempster-Shafer
code: it imports nothing from it, so agreement on the locked vectors is a cross-check.

Ledger format v1 (one JSON object per run; reference: docs/confidence-ds-ledger.md):

  run_id      string, required
  inputs      object, required: input id -> {kind, type?}
                kind  one of read_at_source, user_stated, recalled, assumption,
                      unknown_assumption
                type  assumptions only: "physical law", "current constraint",
                      "convention", "untested belief", or null. It is lowercased,
                      stripped, cut at the first "(" and stripped again before it is
                      matched; null or anything else counts as untested belief and is
                      counted in unknown_type
  chains      object, required: chain id -> {cites?, steps?}
                cites  list of input ids and chain ids (default empty)
                steps  list of {id, kind, rating?, expr?, claimed?} (default empty)
                         id       "C<n>.<k>"
                         kind     judged or arithmetic
                         rating   judged only: SUPPORTS, DOES-NOT-SUPPORT,
                                  UNDECIDABLE, or null (unrated)
                         expr     arithmetic only: numbers, + - * / **, unary minus
                                  and parentheses; ×, ÷ and U+2212 read as * / -
                         claimed  arithmetic only: the number the analysis wrote
  conclusion  object, required: {rests_on: list of chain ids, open_rivals: int >= 0}
  panel       optional list of reviewer mass functions {holds, fails, dont_know}
  provenance  optional, free-form, ignored

Every id (input keys, chain keys, cites, rests_on, step ids) is read with one trailing
"?" removed. The conclusion's conjunction runs over the set of leaf inputs and steps
reachable from rests_on through chain citations, each distinct id counted once.

Output record (one JSON line per ledger, keys sorted, full floats):

  {run_id, belief, plausibility, k, band, most_valuable: null | {id, belief_after},
   dropped: null | reason, counts: {unknown_ids, unknown_type, unreachable_defects,
   arithmetic_mismatch, parse_fail}}

Drop reasons: "malformed" (the ledger does not have the shape above, a chain the
conclusion reaches has neither cites nor steps, the file does not parse, or the
evaluation raised), "no_rests_on" (the conclusion rests on nothing), "cycle" (a chain
the conclusion reaches cites itself, directly or through other chains). A dropped
record carries null figures and zero counts. An empty or cyclic chain the conclusion
does not reach is not a drop: it is counted in unreachable_defects. A cited id found
in neither inputs nor chains is not a drop: it takes the cited-id-absent assumption
mass and is counted in unknown_ids.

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
# The one tie order id_key implements; load_constants refuses any other tie-rule leaf.
TIE_BREAK = "gt_then_a_then_step_by_number"
# Guards, not locked values: the tolerance on a mass row's sum, the precision gains are
# compared at, and the expression length cap.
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
            ("arithmetic", "tolerance_floor"),
            ("cautious", "dogmatic_discount"),
        ):
            v = const[section][leaf]
            if not _is_number(v) or v < 0:
                raise ConfigError(f"{section}.{leaf} is missing or negative")
        dec = const["band"]["compare_decimals"]
        if isinstance(dec, bool) or not isinstance(dec, int) or dec < 0:
            raise ConfigError("band.compare_decimals is not a non-negative integer")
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
    """Section 5 readout, on Belief and K rounded to band.compare_decimals, so float
    noise such as 1 - (1 - 0.3) = 0.30000000000000004 cannot cross a threshold."""
    d = band["compare_decimals"]
    belief, k = round(belief, d), round(k, d)
    if belief >= band["high_min_belief"] and k <= band["high_max_k"]:
        return "HIGH"
    if belief < band["low_below_belief"] or k > band["low_above_k"]:
        return "LOW"
    return "MEDIUM"


def id_key(input_id: str):
    """Section 5 tie order: GT by number, then A by number, then C<chain>.<step>. Ids
    reach it with any trailing "?" already stripped (_normalise)."""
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


# Section 5 writes the operators as + − × ÷; they are read as their ASCII forms.
_UNICODE_OPS = str.maketrans({"\u00d7": "*", "\u00f7": "/", "\u2212": "-"})


def safe_eval(expr) -> float:
    """Evaluate numbers, + - * / **, unary minus and parentheses, with ×, ÷ and the
    minus sign U+2212 read as *, / and -; anything else, or a result that is not a
    finite real number, raises ArithmeticParseError."""
    if not isinstance(expr, str) or len(expr) > _EXPR_MAX:
        raise ArithmeticParseError("expression is not a string of admitted length")
    try:
        value = _walk(ast.parse(expr.translate(_UNICODE_OPS), mode="eval"))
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

_COUNT_KEYS = (
    "unknown_ids",
    "unknown_type",
    "unreachable_defects",
    "arithmetic_mismatch",
    "parse_fail",
)


def _validate(ledger) -> None:
    """Shape only. An empty chain or a cycle is judged after reachability (_evaluate):
    it drops the run only when the conclusion reaches it."""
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
        if not isinstance(steps, list):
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


def _strip_id(ident: str) -> str:
    """A-11: a trailing "?" (the template's mark for an unverified ground truth) is not
    part of the id."""
    return ident.removesuffix("?")


def _normalise(ledger: dict):
    """Ids with any trailing "?" stripped, absent cites or steps as empty lists. When
    two keys strip to the same id, the key that sorts first wins ("GT-5" before
    "GT-5?"), so the result does not depend on key order."""
    inputs: dict[str, dict] = {}
    for key in sorted(ledger["inputs"]):
        inputs.setdefault(_strip_id(key), ledger["inputs"][key])
    chains: dict[str, dict] = {}
    for key in sorted(ledger["chains"]):
        raw = ledger["chains"][key]
        chains.setdefault(
            _strip_id(key),
            {
                "cites": [_strip_id(r) for r in raw.get("cites", [])],
                "steps": [dict(s, id=_strip_id(s["id"])) for s in raw.get("steps", [])],
            },
        )
    rests = [_strip_id(r) for r in ledger["conclusion"]["rests_on"]]
    return inputs, chains, rests


def _reachable(chains: dict, roots: list[str]) -> list[str]:
    seen: list[str] = []
    stack = [r for r in reversed(roots) if r in chains]
    while stack:
        cid = stack.pop()
        if cid in seen:
            continue
        seen.append(cid)
        stack.extend(r for r in reversed(chains[cid]["cites"]) if r in chains)
    return seen


def _on_cycle(chains: dict, cid: str) -> bool:
    """True when chain cid reaches itself through its citations."""
    return cid in _reachable(chains, chains[cid]["cites"])


def assumption_type(raw):
    """A-11 type rule: lowercase, strip, cut at the first "(", strip, then match one
    of the four type names exactly. Returns the assumption_mass row, or None."""
    if not isinstance(raw, str):
        return None
    return ASSUMPTION_TYPES.get(raw.strip().lower().split("(", 1)[0].strip())


def _input_mass(const: dict, spec: dict, counts: dict):
    kind = spec["kind"]
    if kind == "assumption":
        row = assumption_type(spec.get("type"))
        if row is None:
            counts["unknown_type"] += 1
            row = "untested_belief"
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
    arith = const["arithmetic"]
    if abs(value - claimed) <= arith["tolerance_rel"] * max(
        abs(claimed), arith["tolerance_floor"]
    ):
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
    """One ledger in, one output record out (module docstring). Never raises: an
    unexpected error on one ledger drops that ledger as malformed."""
    run_id = ledger.get("run_id") if isinstance(ledger, dict) else None
    try:
        return _evaluate(ledger, const, rules)
    except Exception:  # noqa: BLE001 -- one bad ledger must not end a batch
        return _dropped(run_id, "malformed")


def _evaluate(ledger, const: dict, rules: dict) -> dict:
    run_id = ledger.get("run_id") if isinstance(ledger, dict) else None
    try:
        _validate(ledger)
    except MalformedLedger:
        return _dropped(run_id, "malformed")
    inputs, chains, rests = _normalise(ledger)
    concl = ledger["conclusion"]
    if not rests:
        return _dropped(run_id, "no_rests_on")
    order = _reachable(chains, rests)
    if any(not chains[c]["cites"] and not chains[c]["steps"] for c in order):
        return _dropped(run_id, "malformed")
    if any(_on_cycle(chains, c) for c in order):
        return _dropped(run_id, "cycle")

    counts = dict.fromkeys(_COUNT_KEYS, 0)
    counts["unreachable_defects"] = sum(
        1
        for c in chains
        if c not in order
        and (
            (not chains[c]["cites"] and not chains[c]["steps"]) or _on_cycle(chains, c)
        )
    )
    # A-11: the conclusion's conjunction runs over the set of leaf inputs and steps
    # reachable from rests_on, each distinct id once, however many chains cite it.
    leaf_mass: dict[str, tuple] = {}
    for ref in [*rests, *(r for c in order for r in chains[c]["cites"])]:
        if ref in chains or ref in leaf_mass:
            continue
        if ref in inputs:
            leaf_mass[ref] = _input_mass(const, inputs[ref], counts)
        else:
            leaf_mass[ref] = _assumption_row(const, "id_not_in_table")
            counts["unknown_ids"] += 1
    step_mass: dict[str, tuple] = {}
    for cid in order:
        for step in chains[cid]["steps"]:
            if step["id"] not in step_mass:
                step_mass[step["id"]] = _step_mass(const, step, counts)
    key = rules["id_key"]
    leaf_ids = sorted(leaf_mass, key=lambda c: (key(c), c))
    step_ids = sorted(step_mass, key=lambda c: (key(c), c))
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
        m = conj(
            [override.get(i, leaf_mass[i]) for i in leaf_ids]
            + [override.get(s, step_mass[s]) for s in step_ids]
        )
        ks = []
        for _ in range(concl["open_rivals"]):
            m, k = dempster(m, rival)
            ks.append(k)
        if panel_mass is not None:
            m, k = dempster(m, panel_mass)
            ks.append(k)
        return m[0], 1.0 - m[1], rules["accumulate_k"](ks)

    belief, plaus, k = run({})
    # A-11: candidates are the ledger's own inputs and steps (a cited id the ledger
    # does not define, or a chain id, is never one); a replacement that lowers Belief
    # is never reported. A tie, including a tie at no change, goes by the section 5
    # order, so a worked example whose inputs are all already at the replacement
    # value still names its first input.
    replacement = _row(const, const["most_valuable_check"]["replacement"])
    candidates = [i for i in leaf_ids if i in inputs] + step_ids
    best = None
    for cand in sorted(candidates, key=lambda c: (key(c), c)):
        after = run({cand: replacement})[0]
        gain = round(after - belief, _GAIN_DIGITS)
        if gain < 0:
            continue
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
    "W1-shared-evidence-once",
    "C1-missing-cites-batch-survives",
    "N1-assumption-type-normalised",
    "N2-unicode-operators",
    "N3-question-mark-ids",
    "M1-most-valuable-candidates",
    "T1-tie-order-multi-digit",
    "K1-band-compare-rounded",
    "H1-unreachable-defects-counted",
    "R1-roster-complete",
)
# Typed separately from _CONTROL_IDS: removing a control from both the call sequence
# and the list above still leaves it here, and R1 turns red.
_ROSTER_LOCK = (
    "V1-worked-examples", "V2-cautious-vectors", "V3-panel-not-triple-counted",
    "P1-prereg-mutation", "Z1-zadeh-never-high", "E1-ast-evaluator",
    "E2-arithmetic-mismatch-fails", "U1-drop-reasons", "D1-determinism",
    "S1-stub-conjunction", "S2-stub-k-summed", "S3-stub-dempster-panel",
    "S4-stub-tie-order", "W1-shared-evidence-once",
    "C1-missing-cites-batch-survives", "N1-assumption-type-normalised",
    "N2-unicode-operators", "N3-question-mark-ids", "M1-most-valuable-candidates",
    "T1-tie-order-multi-digit", "K1-band-compare-rounded",
    "H1-unreachable-defects-counted", "R1-roster-complete",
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
        "zero_claimed": _one_chain(
            {}, [_step("C1.1", "arithmetic", expr="0.0000001", claimed=0)], 0,
            run_id="zero_claimed",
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
    "band.low_above_k", "band.compare_decimals", "arithmetic.tolerance_rel",
    "arithmetic.tolerance_floor", "cautious.dogmatic_discount",
    "most_valuable_check.replacement", "most_valuable_check.tie_break",
)  # fmt: skip
_P1_LEAF_VALUES = {
    "band.high_min_belief": 0.55,
    "band.high_max_k": 0.1,
    "band.low_below_belief": 0.45,
    "band.low_above_k": 0.15,
    "band.compare_decimals": 0,
    "arithmetic.tolerance_rel": 0.006,
    "arithmetic.tolerance_floor": 0.001,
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
        ("reached empty chain", _ledger(read, {"C1": {"cites": ["C2"], "steps": []}, "C2": {}}, ["C1"], 0), "malformed"),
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
    # GT-9 is not in the ledger, so it is never the most valuable check (A-11);
    # GT-1 is already at the replacement value and wins at no change.
    if got != (None, 1, 0.0, "GT-1"):
        probs.append(f"UNKNOWN-ID: {got}, expected (None, 1, 0.0, 'GT-1')")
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


def _check_panel_path(const: dict, rules: dict = RULES) -> list[str]:
    """Two different reviewers through evaluate_ledger's own panel rule must land within
    the locked precision of the same ledger with Example 7's locked cautious result as
    its single reviewer; Dempster across the two lands well outside it."""
    w = const["worked_examples"]
    pair, tol = w["cautious_pair"], 10 ** -w["decimals"]
    base = _worked_ledgers()["ex1"]
    got = evaluate_ledger(
        dict(base, panel=[pair["reviewer_1"], pair["reviewer_2"]]), const, rules
    )
    want = evaluate_ledger(dict(base, panel=[pair["result"]]), const)
    if got["dropped"] is not None or any(
        abs(got[f] - want[f]) > tol for f in ("belief", "plausibility")
    ):
        return [
            f"PANEL-PATH: two reviewers give {_figures(got)}, expected {_figures(want)}"
        ]
    return []


def _belief(ledger: dict, const: dict, rules: dict = RULES) -> float | None:
    return evaluate_ledger(ledger, const, rules)["belief"]


def _close(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= 1e-12


def _check_w1(const: dict) -> list[str]:
    """A-11: each distinct leaf input and step counts once in the conclusion."""
    probs = []
    read = const["mass"]["read_at_source"]["holds"]
    sup = const["mass"]["judged_supports"]["holds"]
    gt = {"GT-1": _READ}
    cases = (
        ("shared input", _ledger(gt, {"C1": {"cites": ["GT-1"]}, "C2": {"cites": ["GT-1"]}}, ["C1", "C2"], 0), read),
        ("chain cited and in rests_on", _ledger(gt, {"C1": {"cites": ["GT-1"]}, "C2": {"cites": ["C1"], "steps": [_step("C2.1", rating="SUPPORTS")]}}, ["C1", "C2"], 0), read * sup),
        ("duplicate ids", _ledger(gt, {"C1": {"cites": ["GT-1", "GT-1"]}}, ["C1", "C1"], 0), read),
        ("step id in two chains", _ledger(gt, {"C1": {"cites": ["GT-1"], "steps": [_step("C1.1", rating="SUPPORTS")]}, "C2": {"cites": ["C1"], "steps": [_step("C1.1", rating="SUPPORTS")]}}, ["C2"], 0), read * sup),
    )  # fmt: skip
    for label, ledger, want in cases:
        got = _belief(ledger, const)
        if not _close(got, want):
            probs.append(f"{label}: Belief {got}, expected {want}")
    return probs


def _check_c1(const: dict) -> list[str]:
    """CR-01: absent cites or steps default to empty; no ledger raises; a directory
    always yields one record per file; an unparseable file keeps its stem as run_id."""
    import contextlib
    import io
    import tempfile

    probs = []
    sup = const["mass"]["judged_supports"]["holds"]
    read = const["mass"]["read_at_source"]["holds"]
    no_cites = _ledger(
        {},
        {"C1": {"steps": [_step("C1.1", rating="SUPPORTS")]}},
        ["C1"],
        0,
        run_id="no_cites",
    )
    no_steps = _ledger(
        {"GT-1": _READ}, {"C1": {"cites": ["GT-1"]}}, ["C1"], 0, run_id="no_steps"
    )
    for ledger, want in ((no_cites, sup), (no_steps, read)):
        try:
            rec = evaluate_ledger(ledger, const)
        except Exception as exc:  # noqa: BLE001
            probs.append(f"{ledger['run_id']}: raised {type(exc).__name__}")
            continue
        if rec["dropped"] is not None or not _close(rec["belief"], want):
            probs.append(
                f"{ledger['run_id']}: {rec['dropped']!r}, Belief {rec['belief']}"
            )

    def boom(items):
        raise RuntimeError("unexpected")

    try:
        rec = evaluate_ledger(
            _worked_ledgers()["ex1"], const, {**RULES, "conjunction": boom}
        )
        if rec["dropped"] != "malformed" or rec["run_id"] != "ex1":
            probs.append(
                f"RAISING-RULE: dropped {rec['dropped']!r}, run_id {rec['run_id']!r}"
            )
    except Exception as exc:  # noqa: BLE001
        probs.append(f"RAISING-RULE: evaluate_ledger raised {type(exc).__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "ledgers"
        src.mkdir()
        (src / "a.json").write_text(json.dumps(no_cites), encoding="utf-8")
        (src / "b.json").write_text(
            json.dumps(_worked_ledgers()["ex1"]), encoding="utf-8"
        )
        (src / "c.json").write_text("{not json", encoding="utf-8")
        (src / "d.json").write_bytes(b"\xff\xfe\x00")
        out = Path(tmp) / "out.jsonl"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                code = main([str(src), "--jsonl", str(out)])
            recs = [json.loads(x) for x in out.read_text().splitlines()]
        except Exception as exc:  # noqa: BLE001
            return probs + [f"BATCH: the directory run raised {type(exc).__name__}"]
        got = [(r["run_id"], r["dropped"]) for r in recs]
        want = [
            ("no_cites", None),
            ("ex1", None),
            ("c", "malformed"),
            ("d", "malformed"),
        ]
        if code != 0 or got != want:
            probs.append(f"BATCH: exit {code}, records {got}, expected {want}")
    return probs  # fmt: skip


def _check_n1(const: dict) -> list[str]:
    """A-11 type rule: qualified cells of the four types match; anything else is
    untested belief and counted in unknown_type."""
    probs = []
    am = const["assumption_mass"]
    cases = (
        ("Physical law (Fourier) anchored", "physical_law", 0),
        ("physical law (derived)", "physical_law", 0),
        (" Current constraint (expires at term end) ", "current_constraint", 0),
        ("CONVENTION", "convention", 0),
        ("untested belief", "untested_belief", 0),
        ("physical_law", "untested_belief", 1),
        ("convention — analogy-as-evidence", "untested_belief", 1),
        ("", "untested_belief", 1),
        (None, "untested_belief", 1),
    )
    for typ, row, unknown in cases:
        rec = evaluate_ledger(
            _one_chain({"A-1": {"kind": "assumption", "type": typ}}, [], 0), const
        )
        if (
            not _close(rec["belief"], am[row]["holds"])
            or rec["counts"]["unknown_type"] != unknown
        ):
            probs.append(
                f"TYPE {typ!r}: Belief {rec['belief']}, unknown_type "
                f"{rec['counts']['unknown_type']}; expected {row}, {unknown}"
            )
    return probs  # fmt: skip


def _check_n2(const: dict) -> list[str]:
    """× ÷ and U+2212 read as * / -."""
    probs = []
    for expr in ("2 × 3", "−5+11", "12 ÷ 2", "(7 − 1) × 2 ÷ 2"):
        rec = evaluate_ledger(
            _one_chain({}, [_step("C1.1", "arithmetic", expr=expr, claimed=6)], 0),
            const,
        )
        if (rec["counts"]["arithmetic_mismatch"], rec["counts"]["parse_fail"]) != (
            0,
            0,
        ):
            probs.append(f"UNICODE {expr!r}: counts {rec['counts']}")
    return probs  # fmt: skip


def _check_n3(const: dict) -> list[str]:
    """A-11: a trailing "?" is stripped from every id before lookup and tie order."""
    probs = []
    read = const["mass"]["read_at_source"]["holds"]
    ex5 = _worked_ledgers()["ex5"]
    q = json.loads(json.dumps(ex5).replace('"GT-3"', '"GT-3?"'))
    a, b = evaluate_ledger(ex5, const), evaluate_ledger(q, const)
    if (b["most_valuable"] or {}).get("id") != "GT-3" or _figures(a) != _figures(b):
        probs.append(f"TIE A-1 vs GT-3?: {b['most_valuable']}, figures {_figures(b)}")
    for label, ledger in (
        (
            "cited GT-5?, input GT-5",
            _ledger({"GT-5": _READ}, {"C1": {"cites": ["GT-5?"]}}, ["C1"], 0),
        ),
        (
            "cited GT-5, input GT-5?",
            _ledger({"GT-5?": _READ}, {"C1": {"cites": ["GT-5"]}}, ["C1"], 0),
        ),
        (
            "rests_on C1?",
            _ledger({"GT-5": _READ}, {"C1": {"cites": ["GT-5"]}}, ["C1?"], 0),
        ),
    ):
        rec = evaluate_ledger(ledger, const)
        if rec["counts"]["unknown_ids"] != 0 or not _close(rec["belief"], read):
            probs.append(
                f"{label}: Belief {rec['belief']}, unknown_ids {rec['counts']['unknown_ids']}"
            )
    rec = evaluate_ledger(_one_chain({}, [_step("C1.1?", rating="SUPPORTS")], 0), const)
    if (rec["most_valuable"] or {}).get("id") != "C1.1":
        probs.append(f"STEP C1.1?: most valuable {rec['most_valuable']}")
    return probs  # fmt: skip


def _check_m1(const: dict) -> list[str]:
    """A-11: candidates are the ledger's own inputs and steps, never a replacement
    that lowers Belief; with none left the check is null."""
    probs = []
    lowers = _one_chain(_PHYS, [_step("C1.1", "arithmetic", expr="6*7", claimed=42)], 0)
    rec = evaluate_ledger(lowers, const)
    if rec["most_valuable"] is not None:
        probs.append(f"ALL-LOWER: most valuable {rec['most_valuable']}, expected null")
    missing = _ledger({"GT-1": _READ}, {"C1": {"cites": ["GT-1"]}}, ["C1", "C9"], 0)
    rec = evaluate_ledger(missing, const)
    if (rec["most_valuable"] or {}).get("id") != "GT-1":
        probs.append(
            f"MISSING-CHAIN: most valuable {rec['most_valuable']}, expected GT-1"
        )
    for name, ledger in {**_worked_ledgers(), **_extra_fixtures()}.items():
        rec = evaluate_ledger(ledger, const)
        mv = rec["most_valuable"]
        if mv is not None and mv["belief_after"] < rec["belief"] - 1e-12:
            probs.append(f"{name}: most valuable {mv['id']} lowers Belief")
    return probs  # fmt: skip


def _tie_problems(const: dict, rules: dict = RULES) -> list[str]:
    """Multi-digit ids order by number, not by string."""
    probs = []
    cases = (
        ("GT-2 vs GT-10", _one_chain({"GT-10": _USER, "GT-2": _USER}, [], 0), "GT-2"),
        ("C1.2 vs C1.10", _one_chain({}, [_step("C1.10"), _step("C1.2")], 0), "C1.2"),
        (
            "A-2 vs A-10",
            _one_chain(
                {"A-10": {"kind": "recalled"}, "A-2": {"kind": "recalled"}}, [], 0
            ),
            "A-2",
        ),
    )
    for label, ledger, want in cases:
        got = (evaluate_ledger(ledger, const, rules)["most_valuable"] or {}).get("id")
        if got != want:
            probs.append(f"{label}: tie goes to {got}, expected {want}")
    return probs  # fmt: skip


def _check_k1(const: dict, band=band_of) -> list[str]:
    """IN-01: Belief and K are compared at band.compare_decimals."""
    b = const["band"]
    mid = (b["low_below_belief"] + b["high_min_belief"]) / 2
    cases = (
        (mid, accumulate_k([b["low_above_k"]]), "MEDIUM"),
        (b["high_min_belief"] - 1e-15, accumulate_k([b["high_max_k"]]), "HIGH"),
        (b["low_below_belief"] - 1e-15, 0.0, "MEDIUM"),
        (b["low_below_belief"] - 1e-6, 0.0, "LOW"),
        (b["high_min_belief"] - 1e-6, 0.0, "MEDIUM"),
    )
    return [
        f"EDGE belief {x!r} k {k!r}: {band(x, k, b)}, expected {want}"
        for x, k, want in cases
        if band(x, k, b) != want
    ]


def _check_h1(const: dict) -> list[str]:
    """IN-02: an empty or cyclic chain the conclusion does not reach is counted in
    unreachable_defects and does not drop the run."""
    probs = []
    ex1 = _worked_ledgers()["ex1"]
    base = evaluate_ledger(ex1, const)
    for label, extra, n in (
        ("unreachable empty chain", {"C9": {}}, 1),
        ("unreachable cycle", {"C8": {"cites": ["C9"]}, "C9": {"cites": ["C8"]}}, 2),
    ):
        rec = evaluate_ledger(dict(ex1, chains={**ex1["chains"], **extra}), const)
        if (
            rec["dropped"] is not None
            or rec["counts"]["unreachable_defects"] != n
            or _figures(rec) != _figures(base)
        ):
            probs.append(
                f"{label}: dropped {rec['dropped']!r}, unreachable_defects "
                f"{rec['counts']['unreachable_defects']}, expected None and {n}"
            )
    return probs


def _stub_string_order(input_id: str):
    return (0, input_id)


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
    control("V3-panel-not-triple-counted", _check_v3(const) + _check_panel_path(const))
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
    s3 = []
    if not _v2_problems(const, _dempster_panel):
        s3.append("STUB-UNDETECTED: V2 passes with Dempster across the panel")
    if not _check_panel_path(const, {**RULES, "panel": _dempster_panel}):
        s3.append("STUB-UNDETECTED: two different reviewers pass with Dempster")
    control("S3-stub-dempster-panel", s3)
    s4 = list(s_results["S4-stub-tie-order"])
    if not _tie_problems(const, {**RULES, "id_key": _stub_string_order}):
        s4.append("STUB-UNDETECTED: multi-digit ties pass with string order")
    control("S4-stub-tie-order", s4)
    control("W1-shared-evidence-once", _check_w1(const))
    control("C1-missing-cites-batch-survives", _check_c1(const))
    control("N1-assumption-type-normalised", _check_n1(const))
    control("N2-unicode-operators", _check_n2(const))
    control("N3-question-mark-ids", _check_n3(const))
    control("M1-most-valuable-candidates", _check_m1(const))
    control("T1-tie-order-multi-digit", _tie_problems(const))
    control("K1-band-compare-rounded", _check_k1(const))
    control("H1-unreachable-defects-counted", _check_h1(const))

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
            "a pass proves the locked rules compute as written for the ledger shapes its fixtures cover, not that the interval ranks right answers above wrong ones",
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
    """A file that cannot be read or parsed is dropped as malformed under its file
    name's stem, so the drop can be traced to its run."""
    try:
        ledger = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 -- one bad file must not end a batch
        return _dropped(path.stem, "malformed")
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
