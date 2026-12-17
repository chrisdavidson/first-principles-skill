#!/usr/bin/env python3
"""CONF-EVAL -- the statistics of the independent-signals test.

Computes every number docs/confidence-independent-preregistration.md decides on: AUROC with
ties weighted as locked, the pooled AUROC difference between a candidate band and the
baseline band with its problem-clustered bootstrap interval (nearest-rank percentile at the
locked family level), Clopper-Pearson intervals, band-by-outcome tables and per-band correct
rates at run and problem level, risk and coverage at the three operating points, the mean
within-problem AUROC, the usability rule, the C1, C2 and C3 band rules, the exploratory C2
score, and the pilot, interim, final and confirmation verdicts.

Every threshold, seed, level and band value is read at runtime from
tests/confidence-independent/prereg.json through load_constants; none is written here. The
self-test reproduces the pre-registration's reference values by two independent paths (a
midrank AUROC against a pairwise count in exact fractions; float bisection against fraction
bisection for Clopper-Pearson), and its must-fail controls show that a tie counted as a win,
runs resampled instead of problems, a 95 per cent interval, a Wald interval, a dropped
usability rule or a dropped HIGH-coverage clause each give a different answer.

Standard library only. It imports no other project script.

What it cannot see: whether any candidate band ranks right answers above wrong ones. It
makes no model call and runs no live agent; a pass proves the statistics compute as locked,
not that any candidate works. The seeded reference is not hand-worked.

Usage:
  python3 scripts/conf-eval.py --self-test
  python3 scripts/conf-eval.py --describe
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
import tempfile
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = ROOT / "tests" / "confidence-independent" / "prereg.json"
_MASK64 = (1 << 64) - 1


class ConfigError(Exception):
    """prereg.json lacks a leaf this module needs, or a leaf is inconsistent."""


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


def _dec(x) -> Fraction:
    return Fraction(str(x))


def load_constants(path: Path = PREREG_PATH) -> dict:
    try:
        d = json.loads(Path(path).read_text())
        bands = d["bands"]
        p = d["primary"]
        s = d["secondary"]
        u = d["usability"]
        g = d["gonogo"]
        c = {
            "raw": d,
            "HIGH": int(bands["HIGH"]),
            "MEDIUM": int(bands["MEDIUM"]),
            "LOW": int(bands["LOW"]),
            "tie_weight": _dec(bands["auroc_tie_weight"]),
            "b": int(p["bootstrap_b"]),
            "seed": int(p["seed"]),
            "family_alpha": _dec(p["family_alpha"]),
            "n_candidates": int(p["n_candidates"]),
            "max_skipped": _dec(p["max_skipped_fraction"]),
            "cp_level": _dec(s["cp_level"]),
            "operating_points": list(s["operating_points"]),
            "min_bands": int(u["min_bands_used"]),
            "c1_one": _dec(d["c1"]["lower_one_if_agreement_below"]),
            "c1_two": _dec(d["c1"]["lower_two_if_agreement_at_most"]),
            "proxy_grade": dict(d["c2"]["proxy_grade"]),
            "c2_stored_band": d["c2"]["stored_band"],
            "pilot": g["pilot"],
            "interim": g["interim"],
            "final": g["final"],
            "ceiling": d["ceiling"],
        }
        half = c["family_alpha"] / c["n_candidates"] / 2
        c["tail_low"], c["tail_high"] = half, 1 - half
        if (
            round(float(half), 6) != p["tail_low"]
            or round(float(1 - half), 6) != p["tail_high"]
        ):
            raise ConfigError(
                "tails derived from family_alpha do not round to the locked tails"
            )
        if p["prng"] != "splitmix64" or p["resample_unit"] != "problem":
            raise ConfigError("prng or resample unit is not the one implemented here")
    except (KeyError, TypeError, ValueError) as e:
        raise ConfigError(f"prereg.json: {e!r}") from e
    return c


# ---------------------------------------------------------------------------
# AUROC
# ---------------------------------------------------------------------------


def auroc(correct, score, tie_weight=Fraction(1, 2)):
    """Midrank (Mann-Whitney) AUROC of score for correct (1) over wrong (0) runs; a tied
    correct-wrong pair counts tie_weight. None when either class is empty."""
    pos = sum(1 for c in correct if c == 1)
    neg = len(correct) - pos
    if pos == 0 or neg == 0:
        return None
    order = sorted(range(len(score)), key=lambda i: score[i])
    ranks = [0.0] * len(score)
    ties = 0
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and score[order[j + 1]] == score[order[i]]:
            j += 1
        mid = (i + j) / 2 + 1
        group = order[i : j + 1]
        gp = sum(1 for k in group if correct[k] == 1)
        ties += gp * (len(group) - gp)
        for k in group:
            ranks[k] = mid
        i = j + 1
    u = (
        sum(ranks[k] for k in range(len(score)) if correct[k] == 1)
        - pos * (pos + 1) / 2
    )
    u += (float(tie_weight) - 0.5) * ties
    return u / (pos * neg)


def auroc_exact(correct, score, tie_weight=Fraction(1, 2)):
    """Pairwise count in exact fractions, an algorithm independent of auroc()."""
    pos = [s for s, c in zip(score, correct) if c == 1]
    neg = [s for s, c in zip(score, correct) if c == 0]
    if not pos or not neg:
        return None
    t = Fraction(0)
    for a in pos:
        for b in neg:
            if a > b:
                t += 1
            elif a == b:
                t += tie_weight
    return t / (len(pos) * len(neg))


# ---------------------------------------------------------------------------
# Bootstrap over problems
# ---------------------------------------------------------------------------


def splitmix64(seed: int) -> Iterator[int]:
    state = seed & _MASK64
    while True:
        state = (state + 0x9E3779B97F4A7C15) & _MASK64
        z = state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        yield z ^ (z >> 31)


def seeded_resamples(problems: list[str], b: int, seed: int) -> Iterator[list[str]]:
    ps = sorted(problems)
    gen = splitmix64(seed)
    for _ in range(b):
        yield [ps[next(gen) % len(ps)] for _ in ps]


def _by_problem(rows) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["problem"], []).append(r)
    return out


def _nearest_rank(sorted_vals, tail_low, tail_high):
    n = len(sorted_vals)
    lo = math.ceil(Fraction(n) * tail_low) - 1
    hi = math.ceil(Fraction(n) * tail_high) - 1
    return sorted_vals[lo], sorted_vals[hi]


def _boot(rows, cand, base, resamples, b, seed, const, fn, tails):
    tw = const["tie_weight"]
    groups = _by_problem(rows)
    if resamples is None:
        resamples = seeded_resamples(
            list(groups),
            const["b"] if b is None else b,
            const["seed"] if seed is None else seed,
        )

    def diff(rs):
        c = [r["correct"] for r in rs]
        a = fn(c, [r["scores"][cand] for r in rs], tw)
        z = fn(c, [r["scores"][base] for r in rs], tw)
        return None if a is None or z is None else a - z

    point = diff(rows)
    vals, skipped, total = [], 0, 0
    for res in resamples:
        total += 1
        d = diff([r for p in res for r in groups[p]])
        if d is None:
            skipped += 1
        else:
            vals.append(d)
    frac = Fraction(skipped, total) if total else Fraction(1)
    reported = bool(vals) and frac <= const["max_skipped"]
    lo = hi = None
    if reported:
        tl, th = tails if tails else (const["tail_low"], const["tail_high"])
        lo, hi = _nearest_rank(sorted(vals), tl, th)
    return {
        "diff": point,
        "ci_low": lo,
        "ci_high": hi,
        "n_resamples": total,
        "n_skipped": skipped,
        "skipped_fraction": frac,
        "reported": reported,
        "status": "ok" if reported else "inconclusive",
    }


def bootstrap_diff(
    rows, cand, base, *, resamples=None, b=None, seed=None, const, tails=None
):
    return _boot(rows, cand, base, resamples, b, seed, const, auroc, tails)


def bootstrap_diff_exact(rows, cand, base, resamples, const, tails=None):
    return _boot(rows, cand, base, resamples, None, None, const, auroc_exact, tails)


# ---------------------------------------------------------------------------
# Clopper-Pearson
# ---------------------------------------------------------------------------


def _upper_tail(x, n, p):
    return sum(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(x, n + 1))


def _lower_tail(x, n, p):
    return sum(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(x + 1))


def _bisect(f, target, lo, hi, steps=None, tol=None):
    """Smallest p with f(p) >= target for an increasing f."""
    if steps is not None:
        for _ in range(steps):
            mid = (lo + hi) / 2
            if f(mid) < target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(x: int, n: int, level) -> tuple[float, float]:
    a = (1 - float(level)) / 2
    lo = (
        0.0
        if x == 0
        else _bisect(lambda p: _upper_tail(x, n, p), a, 0.0, 1.0, steps=200)
    )
    hi = (
        1.0
        if x == n
        else 1 - _bisect(lambda q: _lower_tail(x, n, 1 - q), a, 0.0, 1.0, steps=200)
    )
    return lo, hi


def clopper_pearson_exact(x: int, n: int, level, tol=Fraction(1, 10**9)):
    a = (1 - _dec(level)) / 2
    one, zero = Fraction(1), Fraction(0)
    lo = (
        zero
        if x == 0
        else _bisect(lambda p: _upper_tail(x, n, p), a, zero, one, tol=tol)
    )
    hi = (
        one
        if x == n
        else 1 - _bisect(lambda q: _lower_tail(x, n, 1 - q), a, zero, one, tol=tol)
    )
    return lo, hi


# ---------------------------------------------------------------------------
# Secondary measures
# ---------------------------------------------------------------------------


def _band_word(v, const):
    return {const["HIGH"]: "HIGH", const["MEDIUM"]: "MEDIUM", const["LOW"]: "LOW"}[v]


def band_outcome_table(rows, key, const=None):
    const = const or load_constants()
    out = {w: {"correct": 0, "wrong": 0} for w in ("HIGH", "MEDIUM", "LOW")}
    for r in rows:
        out[_band_word(r["scores"][key], const)][
            "correct" if r["correct"] == 1 else "wrong"
        ] += 1
    return out


def band_rates(rows, key, level, unit, const=None):
    const = const or load_constants()
    out = {}
    for w in ("HIGH", "MEDIUM", "LOW"):
        v = const[w]
        sel = [r for r in rows if r["scores"][key] == v]
        if unit == "run":
            x, n = sum(r["correct"] for r in sel), len(sel)
        else:
            per = _by_problem(sel)
            n = len(per)
            x = sum(1 for rs in per.values() if all(r["correct"] == 1 for r in rs))
        out[w] = {
            "x": x,
            "n": n,
            "rate": (x / n) if n else None,
            "ci": clopper_pearson(x, n, level) if n else None,
        }
    return out


def risk_coverage(rows, key, const=None):
    const = const or load_constants()
    accept = {
        "HIGH": lambda v: v == const["HIGH"],
        "HIGH_MEDIUM": lambda v: v >= const["MEDIUM"],
        "ALL": lambda v: True,
    }
    n = len(rows)
    out = {}
    for op in const["operating_points"]:
        sel = [r for r in rows if accept[op](r["scores"][key])]
        wrong = sum(1 for r in sel if r["correct"] == 0)
        out[op] = {
            "coverage": Fraction(len(sel), n) if n else None,
            "selective_risk": Fraction(wrong, len(sel)) if sel else None,
        }
    return out


def within_problem_auroc(rows, key, const=None):
    const = const or load_constants()
    vals = []
    for rs in _by_problem(rows).values():
        a = auroc_exact(
            [r["correct"] for r in rs],
            [r["scores"][key] for r in rs],
            const["tie_weight"],
        )
        if a is not None:
            vals.append(a)
    return {"mean": (sum(vals) / len(vals)) if vals else None, "n_problems": len(vals)}


def usability(rows, key, const):
    counts: dict[int, int] = {}
    for r in rows:
        counts[r["scores"][key]] = counts.get(r["scores"][key], 0) + 1
    cap = sum(1 for r in rows if r["correct"] == 1)
    findings = []
    if len(counts) < const["min_bands"]:
        findings.append(f"uses {len(counts)} band(s), fewer than {const['min_bands']}")
    for v, n in counts.items():
        if n > cap:
            findings.append(f"band {v} holds {n} runs, above the {cap} correct runs")
    return {
        "usable": not findings,
        "bands_used": len(counts),
        "band_counts": counts,
        "cap": cap,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Band rules
# ---------------------------------------------------------------------------


def c1_agreement(run_group: int, sibling_groups: list[int]) -> Fraction:
    return Fraction(
        sum(1 for g in sibling_groups if g == run_group), len(sibling_groups)
    )


def c1_band(b0: int, agreement: Fraction, const) -> int:
    if agreement <= const["c1_two"]:
        out = b0 - 2
    elif agreement < const["c1_one"]:
        out = b0 - 1
    else:
        out = b0
    return min(b0, max(const["LOW"], out))


_TYPE_KEYS = {
    "physical law": "physical_law",
    "current constraint": "current_constraint",
    "convention": "convention",
    "untested belief": "untested_belief",
}


def _norm_type(raw) -> str:
    if not isinstance(raw, str):
        return "untested_belief"
    t = raw.lower().strip().split("(", 1)[0].strip()
    return _TYPE_KEYS.get(t, "untested_belief")


def c2_grade(kind: str, type_, const) -> int:
    table = const["proxy_grade"]
    if kind in ("assumption", "unknown_assumption"):
        key = _norm_type(type_)
    elif kind in table:
        key = kind
    else:
        key = "id_not_in_table"
    return const[table[key]]


def c2_band(grades: list[int]) -> int:
    return min(grades)


def c2_exploratory_score(grades: list[int], const):
    """Share of reachable inputs graded HIGH; an exploratory reading with no band."""
    if not grades:
        return None
    return Fraction(sum(1 for g in grades if g == const["HIGH"]), len(grades))


def c3_band(b0: int, panel_band):
    if panel_band is None:
        return None
    return min(b0, panel_band)


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------


def _high_clause(cand_n, cand_wrong, base_n, base_wrong, n_runs, const, coverage=True):
    if cand_n == 0:
        return base_n == 0
    if base_n == 0:
        return True
    if Fraction(cand_wrong, cand_n) > Fraction(base_wrong, base_n):
        return False
    if coverage:
        ratio = _dec(const["final"]["high_coverage_min_ratio"])
        return Fraction(cand_n, n_runs) >= ratio * Fraction(base_n, n_runs)
    return True


def final_verdict(candidate, baseline, n_wrong, n_wrong_problems, const) -> str:
    """candidate: n_runs, skipped_fraction, ci_low, auroc, bands_used, max_band_runs,
    high_n, high_wrong; baseline: high_n, high_wrong."""
    f = const["final"]
    if n_wrong < f["min_wrong"] or n_wrong_problems < f["min_wrong_problems"]:
        return "inconclusive"
    if _dec(candidate["skipped_fraction"]) > const["max_skipped"]:
        return "inconclusive"
    n_correct = candidate["n_runs"] - n_wrong
    usable = (
        candidate["bands_used"] >= const["min_bands"]
        and candidate["max_band_runs"] <= n_correct
    )
    ok = (
        _dec(candidate["ci_low"]) > _dec(f["lower_bound_above"])
        and _dec(candidate["auroc"]) >= _dec(f["min_auroc"])
        and usable
        and _high_clause(
            candidate["high_n"],
            candidate["high_wrong"],
            baseline["high_n"],
            baseline["high_wrong"],
            candidate["n_runs"],
            const,
        )
    )
    return "go" if ok else "no-go"


def pilot_verdict(
    n_runs, n_valid, n_wrong, n_wrong_problems, runs_spent, attempt, const
) -> str:
    p, c = const["pilot"], const["ceiling"]
    projected = (
        math.ceil(Fraction(p["target_wrong"] * n_runs, n_wrong))
        if n_wrong
        else math.inf
    )
    allowed = min(c["total"] - runs_spent - c["phase105"], c["phase104"])
    if projected > allowed:
        return "stop"
    if (
        Fraction(n_valid, n_runs) >= _dec(p["min_valid_fraction"])
        and n_wrong_problems >= p["min_wrong_problems"]
    ):
        return "pass"
    return "rewrite" if attempt <= p["max_rewrites"] else "stop"


def interim_verdict(n_wrong, base_auroc, cand_aurocs, const) -> str:
    if n_wrong < const["interim"]["after_wrong"]:
        return "not yet"
    return (
        "continue" if any(_dec(a) > _dec(base_auroc) for a in cand_aurocs) else "stop"
    )


def confirmation_verdict(
    cand_auroc,
    base_auroc,
    cand_high_n,
    cand_high_wrong,
    base_high_n,
    base_high_wrong,
    const,
) -> str:
    ok = _dec(cand_auroc) > _dec(base_auroc) and _high_clause(
        cand_high_n,
        cand_high_wrong,
        base_high_n,
        base_high_wrong,
        1,
        const,
        coverage=False,
    )
    return "replicated" if ok else "not replicated"


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

_CONTROL_IDS = (
    "V1-auroc-reference",
    "V2-bootstrap-enumeration",
    "V3-bootstrap-inconclusive",
    "V4-prng-and-seeded-reference",
    "V5-clopper-pearson",
    "V6-risk-coverage-within",
    "U1-usability-degenerate",
    "U2-usability-band-cap",
    "B1-c1-never-raises",
    "B2-c2-grades-and-exploratory-score",
    "B3-c3-never-raises",
    "G1-final-verdict-vectors",
    "G2-high-coverage-clause",
    "G3-pilot-interim-confirmation-vectors",
    "M1-tie-weight-stub",
    "M2-run-resampling-stub",
    "M3-interval-level-stub",
    "M4-cp-normal-stub",
    "L1-locked-constants-read",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("V1-auroc-reference", "V2-bootstrap-enumeration", "V3-bootstrap-inconclusive", "V4-prng-and-seeded-reference", "V5-clopper-pearson", "V6-risk-coverage-within", "U1-usability-degenerate", "U2-usability-band-cap", "B1-c1-never-raises", "B2-c2-grades-and-exploratory-score", "B3-c3-never-raises", "G1-final-verdict-vectors", "G2-high-coverage-clause", "G3-pilot-interim-confirmation-vectors", "M1-tie-weight-stub", "M2-run-resampling-stub", "M3-interval-level-stub", "M4-cp-normal-stub", "L1-locked-constants-read", "R1-roster-complete")  # fmt: skip


def _r6(x):
    return None if x is None else round(float(x), 6)


def _fixture_rows(fx):
    rows = []
    for p in sorted(
        k for k, v in fx.items() if isinstance(v, list) and v and isinstance(v[0], dict)
    ):
        for i, r in enumerate(fx[p]):
            rows.append(
                {
                    "run_id": f"{p}/{i}",
                    "problem": p,
                    "correct": r["correct"],
                    "scores": {"base": r["base"], "cand": r["cand"]},
                }
            )
    return rows


def _eq(probs, name, got, want):
    if _r6(got) != _r6(want):
        probs.append(f"{name}: got {got!r}, locked {want!r}")


def check_v1(const):
    ref = const["raw"]["reference"]["auroc"]
    probs = []
    _eq(
        probs,
        "auroc midrank",
        auroc(ref["correct"], ref["score"], const["tie_weight"]),
        ref["value"],
    )
    _eq(
        probs,
        "auroc exact",
        auroc_exact(ref["correct"], ref["score"], const["tie_weight"]),
        ref["value"],
    )
    return probs


def _all_resamples(fx):
    ps = sorted(
        k for k, v in fx.items() if isinstance(v, list) and v and isinstance(v[0], dict)
    )
    return [list(t) for t in itertools.product(ps, repeat=len(ps))]


def check_v2(const):
    ref = const["raw"]["reference"]["enum"]
    rows, res = _fixture_rows(ref), _all_resamples(ref)
    probs = []
    for name, out in (
        ("float", bootstrap_diff(rows, "cand", "base", resamples=res, const=const)),
        ("exact", bootstrap_diff_exact(rows, "cand", "base", res, const)),
    ):
        _eq(probs, f"{name} point_diff", out["diff"], ref["point_diff"])
        _eq(probs, f"{name} ci_low", out["ci_low"], ref["ci_low"])
        _eq(probs, f"{name} ci_high", out["ci_high"], ref["ci_high"])
        if (out["n_resamples"], out["n_skipped"]) != (
            ref["n_resamples"],
            ref["n_skipped"],
        ):
            probs.append(
                f"{name}: resamples {out['n_resamples']} skipped {out['n_skipped']}"
            )
    chk = bootstrap_diff_exact(rows, "cand", "base", [["P1", "P1", "P2"]], const)
    two = [r for p in ("P1", "P1", "P2") for r in rows if r["problem"] == p]
    d2 = auroc_exact(
        [r["correct"] for r in two], [r["scores"]["cand"] for r in two]
    ) - auroc_exact([r["correct"] for r in two], [r["scores"]["base"] for r in two])
    _eq(probs, "resample (P1,P1,P2)", d2, ref["resample_check_2"])
    if chk["n_skipped"] != 0:
        probs.append("resample (P1,P1,P2) was skipped")
    return probs


def check_v3(const):
    ref = const["raw"]["reference"]["enum_inconclusive"]
    rows, res = _fixture_rows(ref), _all_resamples(ref)
    probs = []
    for name, out in (
        ("float", bootstrap_diff(rows, "cand", "base", resamples=res, const=const)),
        ("exact", bootstrap_diff_exact(rows, "cand", "base", res, const)),
    ):
        _eq(probs, f"{name} point_diff", out["diff"], ref["point_diff"])
        _eq(
            probs,
            f"{name} skipped_fraction",
            out["skipped_fraction"],
            ref["skipped_fraction"],
        )
        if (
            out["n_skipped"] != ref["n_skipped"]
            or out["n_resamples"] != ref["n_resamples"]
        ):
            probs.append(f"{name}: skipped {out['n_skipped']} of {out['n_resamples']}")
        if out["reported"] or out["status"] != ref["status"]:
            probs.append(f"{name}: status {out['status']}, reported {out['reported']}")
    return probs


def _seeded(const, tails=None, path_exact=False):
    ref = const["raw"]["reference"]["prng"]["seeded"]
    rows = _fixture_rows(ref)
    if path_exact:
        res = list(
            seeded_resamples(
                sorted({r["problem"] for r in rows}), ref["b"], ref["seed"]
            )
        )
        return bootstrap_diff_exact(rows, "cand", "base", res, const, tails=tails)
    return bootstrap_diff(
        rows, "cand", "base", b=ref["b"], seed=ref["seed"], const=const, tails=tails
    )


def check_v4(const):
    ref = const["raw"]["reference"]["prng"]
    probs = []
    gen = splitmix64(const["seed"])
    got = [str(next(gen)) for _ in ref["first_outputs"]]
    if got != ref["first_outputs"]:
        probs.append(f"splitmix64 first outputs {got}, locked {ref['first_outputs']}")
    s = ref["seeded"]
    for name, out in (
        ("float", _seeded(const)),
        ("exact", _seeded(const, path_exact=True)),
    ):
        _eq(probs, f"{name} point_diff", out["diff"], s["point_diff"])
        _eq(probs, f"{name} ci_low", out["ci_low"], s["ci_low"])
        _eq(probs, f"{name} ci_high", out["ci_high"], s["ci_high"])
        if out["n_skipped"] != s["n_skipped"]:
            probs.append(f"{name}: skipped {out['n_skipped']}, locked {s['n_skipped']}")
    lo95 = _seeded(const, tails=(Fraction(1, 40), Fraction(39, 40)))["ci_low"]
    _eq(probs, "ci_low at the 95 per cent tails", lo95, s["ci_low_95"])
    if _r6(lo95) == _r6(s["ci_low"]):
        probs.append(
            "the 95 per cent and locked-level lower ends coincide: the fixture cannot tell them apart"
        )
    return probs


def check_v5(const, cp=clopper_pearson, cpx=clopper_pearson_exact):
    probs = []
    for k, (x, n, lo, hi) in sorted(const["raw"]["reference"]["cp"].items()):
        for name, fn in (("float", cp), ("exact", cpx)):
            a, b = fn(x, n, const["cp_level"])
            _eq(probs, f"{name} cp {k} lower", a, lo)
            _eq(probs, f"{name} cp {k} upper", b, hi)
    return probs


def check_v6(const):
    probs = []
    rc = const["raw"]["reference"]["risk_coverage"]
    rows = [
        {"run_id": str(i), "problem": str(i), "correct": c, "scores": {"k": b}}
        for i, (c, b) in enumerate(zip(rc["correct"], rc["band"]))
    ]
    out = risk_coverage(rows, "k", const)
    for op in const["operating_points"]:
        _eq(probs, f"{op} coverage", out[op]["coverage"], rc[op]["coverage"])
        _eq(
            probs,
            f"{op} selective_risk",
            out[op]["selective_risk"],
            rc[op]["selective_risk"],
        )
    w = const["raw"]["reference"]["within"]
    rows = [
        {"run_id": str(i), "problem": p, "correct": c, "scores": {"k": s}}
        for i, (p, c, s) in enumerate(zip(w["problem"], w["correct"], w["score"]))
    ]
    got = within_problem_auroc(rows, "k", const)
    _eq(probs, "within mean", got["mean"], w["mean"])
    if got["n_problems"] != w["n_problems"]:
        probs.append(f"within n_problems {got['n_problems']}, locked {w['n_problems']}")
    return probs


def _rows_from(pairs):
    return [
        {"run_id": str(i), "problem": f"p{i % 3}", "correct": c, "scores": {"k": b}}
        for i, (c, b) in enumerate(pairs)
    ]


def check_u1(const, fn=usability):
    probs = []
    # All runs correct, so the one band stays within the correct-run cap and only the
    # minimum-bands rule can reject it.
    flat = _rows_from([(1, const["MEDIUM"])] * 6)
    if fn(flat, "k", const)["usable"]:
        probs.append("a band that never moves was judged usable")
    if not probs and fn is usability:
        stub = lambda rows, key, c: {"usable": True}
        if not check_u1(const, fn=stub):
            probs.append("STUB-UNDETECTED: an always-usable stub passed U1")
    return probs


def check_u2(const):
    probs = []
    capped = _rows_from(
        [(1, const["HIGH"])] * 3 + [(0, const["HIGH"])] * 2 + [(0, const["LOW"])]
    )
    if usability(capped, "k", const)["usable"]:
        probs.append("a band holding more runs than the correct runs was judged usable")
    fine = _rows_from(
        [(1, const["HIGH"])] * 3 + [(0, const["LOW"])] * 2 + [(1, const["MEDIUM"])]
    )
    if not usability(fine, "k", const)["usable"]:
        probs.append("a two-band candidate within the cap was judged not usable")
    return probs


def check_b1(const):
    probs = []
    for b0 in (const["LOW"], const["MEDIUM"], const["HIGH"]):
        for k in range(5):
            a = Fraction(k, 4)
            got = c1_band(b0, a, const)
            want = b0 if a >= 1 else (b0 - 1 if a > Fraction(1, 2) else b0 - 2)
            want = max(const["LOW"], want)
            if got > b0 or got != want:
                probs.append(f"c1_band({b0}, {a}) = {got}, expected {want}")
    if c1_agreement(1, [1, 2, 1, 2]) != Fraction(1, 2):
        probs.append("c1_agreement miscounts")
    return probs


def check_b2(const):
    probs = []
    cases = {
        ("read_at_source", None): "HIGH",
        ("user_stated", None): "HIGH",
        ("assumption", "Physical law (gravity)"): "HIGH",
        ("assumption", "current constraint"): "HIGH",
        ("recalled", None): "MEDIUM",
        ("assumption", "convention"): "MEDIUM",
        ("assumption", "untested belief"): "LOW",
        ("assumption", None): "LOW",
        ("assumption", "a hunch"): "LOW",
        ("unknown id", None): "LOW",
    }
    for (kind, t), want in cases.items():
        if c2_grade(kind, t, const) != const[want]:
            probs.append(f"c2_grade({kind!r}, {t!r}) is not {want}")
    h, m, low = const["HIGH"], const["MEDIUM"], const["LOW"]
    if c2_exploratory_score([h, h, m, low], const) != Fraction(1, 2):
        probs.append("exploratory score is not the share of inputs graded HIGH")
    if c2_exploratory_score([], const) is not None:
        probs.append("exploratory score of no inputs is not None")
    if c2_band([h, m, low]) != low:
        probs.append("c2_band is not the lowest grade")
    if not const["c2_stored_band"].startswith("none"):
        probs.append("prereg.json no longer records that C2 has no stored-data band")
    return probs


def check_b3(const):
    probs = []
    for b0 in (0, 1, 2):
        for panel in (0, 1, 2):
            if c3_band(b0, panel) > b0 or c3_band(b0, panel) != min(b0, panel):
                probs.append(f"c3_band({b0}, {panel}) wrong")
        if c3_band(b0, None) is not None:
            probs.append("c3_band without a panel band is not None")
    return probs


def _final_vec(v, fn, const):
    cand = {
        "n_runs": v["n_runs"],
        "skipped_fraction": v["skipped_fraction"],
        "ci_low": v["ci_low"],
        "auroc": v["auroc"],
        "bands_used": v["bands_used"],
        "max_band_runs": v["max_band_runs"],
        "high_n": v["cand_high_n"],
        "high_wrong": v["cand_high_wrong"],
    }
    base = {"high_n": v["base_high_n"], "high_wrong": v["base_high_wrong"]}
    return fn(cand, base, v["n_wrong"], v["n_wrong_problems"], const)


def check_g1(const, fn=final_verdict):
    probs = []
    for name, v in const["raw"]["reference"]["decision"]["final"].items():
        got = _final_vec(v, fn, const)
        if got != v["expected"]:
            probs.append(f"final {name}: {got}, locked {v['expected']}")
    return probs


def check_g2(const):
    def no_coverage(cand, base, n_wrong, n_wp, c):
        f = c["final"]
        if n_wrong < f["min_wrong"] or n_wp < f["min_wrong_problems"]:
            return "inconclusive"
        if _dec(cand["skipped_fraction"]) > c["max_skipped"]:
            return "inconclusive"
        ok = (
            _dec(cand["ci_low"]) > _dec(f["lower_bound_above"])
            and _dec(cand["auroc"]) >= _dec(f["min_auroc"])
            and cand["bands_used"] >= c["min_bands"]
            and cand["max_band_runs"] <= cand["n_runs"] - n_wrong
        )
        return "go" if ok else "no-go"

    v = const["raw"]["reference"]["decision"]["final"]["no_go_never_high"]
    probs = []
    if _final_vec(v, final_verdict, const) != "no-go":
        probs.append("a candidate that never says HIGH was not no-go")
    if _final_vec(v, no_coverage, const) != "go" or not check_g1(const, fn=no_coverage):
        probs.append(
            "STUB-UNDETECTED: a verdict without the HIGH clause is not told apart"
        )
    return probs


def check_g3(const):
    probs = []
    dec = const["raw"]["reference"]["decision"]
    for name, v in dec["pilot"].items():
        got = pilot_verdict(
            v["n_runs"],
            v["n_valid"],
            v["n_wrong"],
            v["n_wrong_problems"],
            v["runs_spent"],
            v["attempt"],
            const,
        )
        if got != v["expected"]:
            probs.append(f"pilot {name}: {got}, locked {v['expected']}")
    for name, v in dec["interim"].items():
        got = interim_verdict(
            v["n_wrong"],
            v["base_auroc"],
            [v["c1_auroc"], v["c2_auroc"], v["c3_auroc"]],
            const,
        )
        if got != v["expected"]:
            probs.append(f"interim {name}: {got}, locked {v['expected']}")
    for name, v in dec["confirmation"].items():
        got = confirmation_verdict(
            v["cand_auroc"],
            v["base_auroc"],
            v["cand_high_n"],
            v["cand_high_wrong"],
            v["base_high_n"],
            v["base_high_wrong"],
            const,
        )
        if got != v["expected"]:
            probs.append(f"confirmation {name}: {got}, locked {v['expected']}")
    return probs


def check_m1(const):
    ref = const["raw"]["reference"]["auroc"]
    stub = auroc_exact(ref["correct"], ref["score"], Fraction(1))
    return (
        []
        if _r6(stub) != _r6(ref["value"])
        else ["STUB-UNDETECTED: ties counted as wins still match"]
    )


def check_m2(const):
    ref = const["raw"]["reference"]["prng"]["seeded"]
    rows = _fixture_rows(ref)
    gen = splitmix64(ref["seed"])
    vals = []
    for _ in range(ref["b"]):
        rs = [rows[next(gen) % len(rows)] for _ in rows]
        c = [r["correct"] for r in rs]
        a = auroc_exact(c, [r["scores"]["cand"] for r in rs], const["tie_weight"])
        z = auroc_exact(c, [r["scores"]["base"] for r in rs], const["tie_weight"])
        if a is not None and z is not None:
            vals.append(a - z)
    lo, hi = _nearest_rank(sorted(vals), const["tail_low"], const["tail_high"])
    if (_r6(lo), _r6(hi)) == (_r6(ref["ci_low"]), _r6(ref["ci_high"])):
        return [
            "STUB-UNDETECTED: resampling runs instead of problems matches the locked interval"
        ]
    return []


def check_m3(const):
    ref = const["raw"]["reference"]["prng"]["seeded"]
    lo = _seeded(const, tails=(Fraction(1, 40), Fraction(39, 40)))["ci_low"]
    return (
        []
        if _r6(lo) != _r6(ref["ci_low"])
        else ["STUB-UNDETECTED: a 95 per cent interval matches"]
    )


def check_m4(const):
    def wald(x, n, level):
        z = 1.959963984540054
        p = x / n
        h = z * math.sqrt(p * (1 - p) / n)
        return max(0.0, p - h), min(1.0, p + h)

    return (
        []
        if check_v5(const, cp=wald, cpx=wald)
        else ["STUB-UNDETECTED: a Wald interval matches"]
    )


def check_l1():
    probs = []
    raw = json.loads(PREREG_PATH.read_text())
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "prereg.json"

        def load_with(path, value):
            data = json.loads(json.dumps(raw))
            cur = data
            parts = path.split(".")
            for part in parts[:-1]:
                cur = cur[part]
            cur[parts[-1]] = value
            tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
            return load_constants(tmp)

        base = load_constants()
        moved = load_with("primary.seed", raw["primary"]["seed"] + 1)
        a = bootstrap_diff(
            _fixture_rows(raw["reference"]["prng"]["seeded"]),
            "cand",
            "base",
            const=moved,
        )
        z = _seeded(base)
        if (a["ci_low"], a["ci_high"]) == (z["ci_low"], z["ci_high"]):
            probs.append(
                "primary.seed edited in a copy did not move the seeded interval"
            )
        moved = load_with("usability.min_bands_used", 3)
        two = _rows_from([(1, 2)] * 3 + [(0, 0)] * 2 + [(1, 1)] * 0 + [(1, 0)])
        if usability(two, "k", moved)["usable"] == usability(two, "k", base)["usable"]:
            probs.append(
                "usability.min_bands_used edited in a copy did not change usability"
            )
        moved = load_with("gonogo.final.min_auroc", 0.76)
        go = raw["reference"]["decision"]["final"]["go"]
        if _final_vec(go, final_verdict, moved) == _final_vec(go, final_verdict, base):
            probs.append(
                "gonogo.final.min_auroc edited in a copy did not change the verdict"
            )
    return probs


def self_test() -> int:
    const = load_constants()
    executed, failures = [], []

    def control(cid, fn):
        executed.append(cid)
        try:
            probs = fn()
        except Exception as exc:  # noqa: BLE001
            probs = [f"exception {exc!r}"]
        print(f"conf-eval --self-test: {cid} {'FAIL' if probs else 'PASS'}")
        for q in probs:
            print(f"    {q}")
        if probs:
            failures.append(cid)

    control("V1-auroc-reference", lambda: check_v1(const))
    control("V2-bootstrap-enumeration", lambda: check_v2(const))
    control("V3-bootstrap-inconclusive", lambda: check_v3(const))
    control("V4-prng-and-seeded-reference", lambda: check_v4(const))
    control("V5-clopper-pearson", lambda: check_v5(const))
    control("V6-risk-coverage-within", lambda: check_v6(const))
    control("U1-usability-degenerate", lambda: check_u1(const))
    control("U2-usability-band-cap", lambda: check_u2(const))
    control("B1-c1-never-raises", lambda: check_b1(const))
    control("B2-c2-grades-and-exploratory-score", lambda: check_b2(const))
    control("B3-c3-never-raises", lambda: check_b3(const))
    control("G1-final-verdict-vectors", lambda: check_g1(const))
    control("G2-high-coverage-clause", lambda: check_g2(const))
    control("G3-pilot-interim-confirmation-vectors", lambda: check_g3(const))
    control("M1-tie-weight-stub", lambda: check_m1(const))
    control("M2-run-resampling-stub", lambda: check_m2(const))
    control("M3-interval-level-stub", lambda: check_m3(const))
    control("M4-cp-normal-stub", lambda: check_m4(const))
    control("L1-locked-constants-read", check_l1)

    def r1():
        probs = []
        if executed[:-1] != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
            probs.append(f"ROSTER: executed {executed}")
        if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
            probs.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
        return probs

    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-eval --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-eval --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": sorted(
            [
                "docs/confidence-independent-preregistration.md",
                "tests/confidence-independent/prereg.json",
            ]
        ),
        "disclosed_bounds_anchors": [
            "it makes no model call and runs no live agent",
            "a pass proves the statistics compute as locked, not that any candidate works",
            "the seeded reference is not hand-worked",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return self_test()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
