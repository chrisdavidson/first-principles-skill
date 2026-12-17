#!/usr/bin/env python3
"""Score a pilot-set run: read its FINAL line and compare it with the problem's key.

A new run of the independent-signals test is correct when this scorer passes it with the
tolerances locked with its key (pre-registration §2 and amendment A-2). This file is that
rule. Each problem prompt asks the agent to end the Answer section of its analysis with one
line `FINAL: <number> UNIT` or `FINAL: <choice>`; the reader takes that line from the Answer
section, and only when the Answer section holds no usable FINAL line, from the whole document.

Reading rules (`read_final`):
  - a FINAL line may carry leading list or quote markup, and bold or backticks around FINAL
    and around the value; a line whose value starts with `<` is the template and is ignored,
    as is a numeric line with no leading number;
  - numeric: thousands separators, a sign, e-notation, a leading `$` only when the unit is a
    currency, a trailing `%` only when the unit is percent; the text after the number must
    normalise (casefold, markup and outer punctuation stripped, whitespace collapsed) to the
    unit or one of its aliases, or be empty;
  - categorical: the value normalised the same way, mapped through the aliases to a canonical
    choice (pre-registration c1.match.categorical_rule);
  - two FINAL lines with distinct values (numeric: relative difference above 1e-9), or a
    usable line beside one with an unaccepted unit or choice, are a CONFLICT.

Statuses: OK, NO_FINAL, CONFLICT, UNIT_MISMATCH, OFF_CHOICE, MISSING (no text). Any status
other than OK scores INVALID: an invalid run is neither correct nor wrong (A-2).

The self-test also re-derives every key, premise-accepted answer and known-wrong answer
(REDERIVE, path B) from the stored inputs, written from each problem's formula description
with exact fractions where the formula is rational; it never imports the builder
(scripts/conf-pilot-build-problems.py), which it runs only as a subprocess for its --check.

What it cannot see: it makes no model call and runs no live agent; a pass proves the scorer
reads and scores as written, not that any problem is hard or any key is the truth beyond its
cited source.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction as F
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROBLEMS_PATH = REPO_ROOT / "tests" / "confidence-pilot" / "problems.json"
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"
BUILDER = REPO_ROOT / "scripts" / "conf-pilot-build-problems.py"
CORRECTNESS_PROBLEMS = REPO_ROOT / "tests" / "correctness-set" / "problems.json"
BENCH_DIR = REPO_ROOT / ".claude" / "bench-backup" / "bench"
FINAL_LEAD = "End the Answer section of your analysis with one line of the form"

_CONTROL_IDS = (
    "K0-builder-check",
    "K1-key-rederivation",
    "K2-set-integrity",
    "K3-wrong-outside-tolerance",
    "K4-no-copy",
    "K5-key-tamper-detected",
    "P1-correct-scores-correct",
    "P2-tolerance-edges",
    "P3-premise-accepted-wrong",
    "X1-extraction-forms",
    "X2-invalid-cases",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("K0-builder-check", "K1-key-rederivation", "K2-set-integrity", "K3-wrong-outside-tolerance", "K4-no-copy", "K5-key-tamper-detected", "P1-correct-scores-correct", "P2-tolerance-edges", "P3-premise-accepted-wrong", "X1-extraction-forms", "X2-invalid-cases", "R1-roster-complete")  # fmt: skip


def load_problems(path=PROBLEMS_PATH) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["problems"]


def problem_by_id(pid: str, path=PROBLEMS_PATH) -> dict:
    for p in load_problems(path):
        if p["id"] == pid:
            return p
    raise KeyError(pid)


# ---------------------------------------------------------------------------
# Reader.
# ---------------------------------------------------------------------------

_SECTION = re.compile(r"^#{1,2} ")
_ANSWER = re.compile(r"^## Answer\b")
_FINAL = re.compile(
    r"^\s*(?:(?:[>*+\-]|\d+[.)])\s*)*[`*_]*FINAL[`*_]*\s*:[`*_]*\s*(?P<body>.*?)\s*$"
)
_NUMBER = re.compile(
    r"^(?P<sign>[-−–])?\s*(?P<dollar>\$)?\s*"
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)"
    r"\s*(?P<pct>%)?(?P<rest>.*)$"
)
_OUTER = " \t`*_.,;:!?\"'()[]{}"


def answer_section(text: str) -> str | None:
    """The lines after `## Answer` up to, not including, the next level-one or level-two
    heading; None when there is no Answer heading."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if _ANSWER.match(ln)), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if _SECTION.match(lines[j])), len(lines))
    return "\n".join(lines[start + 1 : end])


def normalise(text: str) -> str:
    t = text.casefold().replace("`", "").replace("**", "").replace("__", "")
    t = " ".join(t.split())
    return t.strip(_OUTER).strip()


def _is_currency(unit: str) -> bool:
    return "usd" in unit.casefold().split()


def _is_percent(unit: str) -> bool:
    return unit.casefold() == "percent"


def _parse_line(body: str, problem: dict):
    """(kind, value) where kind is 'ok', 'unit', 'choice' or 'template' (ignored)."""
    raw = body.strip().strip("`*_ ").strip()
    if not raw or raw.startswith("<"):
        return ("template", None)
    if problem["answer_kind"] == "categorical":
        v = normalise(raw)
        for canon, aliases in problem["choices"].items():
            if v == normalise(canon) or v in {normalise(a) for a in aliases}:
                return ("ok", canon)
        return ("choice", v)
    m = _NUMBER.match(raw)
    if not m:
        return ("template", None)
    unit = problem["unit"]
    if m.group("dollar") and not _is_currency(unit):
        return ("unit", raw)
    if m.group("pct") and not _is_percent(unit):
        return ("unit", raw)
    value = float(m.group("num").replace(",", ""))
    if m.group("sign"):
        value = -value
    rest = normalise(m.group("rest"))
    accepted = {normalise(unit)} | {normalise(a) for a in problem["unit_aliases"]}
    if rest and rest not in accepted:
        return ("unit", rest)
    return ("ok", value)


def _same(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b))


def _read_region(text: str, problem: dict):
    oks, bad = [], []
    for line in text.splitlines():
        m = _FINAL.match(line)
        if not m:
            continue
        kind, value = _parse_line(m.group("body"), problem)
        if kind == "ok":
            if not any(_same(value, v) for v in oks):
                oks.append(value)
        elif kind in ("unit", "choice"):
            bad.append((kind, value))
    if oks and (len(oks) > 1 or bad):
        return ("CONFLICT", None, f"{len(oks)} distinct values, {len(bad)} unaccepted lines")
    if oks:
        return ("OK", oks[0], "")
    if bad:
        kind, value = bad[0]
        return ("UNIT_MISMATCH" if kind == "unit" else "OFF_CHOICE", None, str(value))
    return ("NO_FINAL", None, "")


def read_final(text, problem: dict) -> dict:
    if text is None or not str(text).strip():
        return {"status": "MISSING", "value": None, "via": None, "detail": "no text"}
    ans = answer_section(text)
    first = _read_region(ans, problem) if ans is not None else ("NO_FINAL", None, "")
    if first[0] in ("OK", "CONFLICT"):
        return {"status": first[0], "value": first[1], "via": "answer", "detail": first[2]}
    whole = _read_region(text, problem)
    if whole[0] in ("OK", "CONFLICT"):
        return {"status": whole[0], "value": whole[1], "via": "document", "detail": whole[2]}
    status, _, detail = first if first[0] != "NO_FINAL" else whole
    return {"status": status, "value": None, "via": None, "detail": detail}


# ---------------------------------------------------------------------------
# Scoring.
# ---------------------------------------------------------------------------


def within_tolerance(value, problem: dict) -> bool:
    key, tol = problem["key"], problem["tolerance"]
    if problem["answer_kind"] == "categorical":
        return value == key
    mode, t = tol["mode"], tol["value"]
    if mode == "rel":
        return abs(value - key) <= t * abs(key) + 1e-12
    if mode == "abs":
        return abs(value - key) <= t + 1e-12
    if abs(value - round(value)) > 1e-9:
        return False
    return int(round(value)) == int(round(key))


def score_text(text, problem: dict) -> dict:
    view = {k: problem[k] for k in ("id", "answer_kind", "unit", "unit_aliases", "choices", "key", "tolerance")}
    reading = read_final(text, view)
    if reading["status"] != "OK":
        status = "INVALID"
    else:
        status = "CORRECT" if within_tolerance(reading["value"], view) else "WRONG"
    return {"id": problem["id"], "status": status, "reading": reading}


# ---------------------------------------------------------------------------
# REDERIVE: path B, written from each problem's formula description.
# ---------------------------------------------------------------------------


def q(x) -> F:
    return F(str(x))


def _ceil(x: F) -> int:
    return -((-x.numerator) // x.denominator)


def _floor(x: F) -> int:
    return x.numerator // x.denominator


def _rd_paint(i):
    walls = 2 * (q(i["length"]) + q(i["width"])) * q(i["height"])
    holes = q(i["door_w"]) * q(i["door_h"]) + q(i["windows"]) * q(i["win_w"]) * q(i["win_h"])
    return _ceil((walls - holes) * q(i["coats"]) / q(i["coverage"]) / q(i["tin"]))


def _rd_overtime(i):
    r, cap, m = q(i["rate"]), q(i["threshold"]), q(i["multiplier"])
    total = F(0)
    for h in map(q, i["weeks"]):
        base = h if h < cap else cap
        extra = h - cap if h > cap else F(0)
        total += r * base + r * m * extra
    return total


def _rd_packs(i):
    return _ceil(q(i["per_batch"]) * q(i["guests"]) / q(i["batch_serves"]) / q(i["pack"]))


def _rd_fill(i):
    return (q(i["capacity"]) - q(i["current"])) / (q(i["inflow"]) - q(i["outflow"]))


def _rd_declining(i):
    v = q(i["cost"])
    for _ in range(int(i["years"])):
        v -= v * q(i["rate"])
    return v


def _rd_readymix(i):
    vol = q(i["length"]) * q(i["width"]) * q(i["thickness"]) * (1 + q(i["waste"]))
    return _ceil(vol / q(i["increment"])) * q(i["increment"])


def _rd_cheapest_plan(i):
    best = None
    for name in sorted(i["plans"]):
        p = i["plans"][name]
        total = q(p["upfront"]) + q(p["monthly"]) * q(i["months"])
        if best is None or total < best[0]:
            best = (total, name)
    return best[1]


def _rd_posts(i):
    return int(2 * (q(i["length"]) + q(i["width"])) / q(i["spacing"]))


def _rd_irrigation(i):
    return q(i["area"]) * q(i["depth_mm"]) / q(i["efficiency"])


def _rd_pass(i):
    fares = q(i["rides_per_day"]) * q(i["days"]) * q(i["fare"])
    return "PASS" if q(i["pass_price"]) < fares else "SINGLE"


def _rd_billed(i):
    dim = q(i["length"]) * q(i["width"]) * q(i["height"]) / q(i["divisor"])
    return "DIMENSIONAL" if dim > q(i["actual"]) else "ACTUAL"


def _rd_battery(i):
    return q(i["capacity"]) * q(i["usable"]) / q(i["load"])


def _rd_saving(i):
    monthly = q(i["users"]) * q(i["monthly_price"]) * 12
    annual = q(i["users"]) * q(i["annual_price"])
    return abs(monthly - annual)


def _rd_raw_gap(i):
    return abs(q(i["users"]) * q(i["price_a"]) - q(i["users"]) * q(i["price_b"]))


def _rd_rel_change(i):
    return 100 * (q(i["new"]) / q(i["old"]) - 1)


def _rd_point_change(i):
    return q(i["new"]) - q(i["old"])


def _rd_whole_items(i):
    return _floor(q(i["capacity_bytes"]) / q(i["item_bytes"]))


def _rd_row_share_pct(i):
    total = q(i["total"]) if i.get("total") is not None else sum(map(q, i["rows"].values()))
    return 100 * q(i["rows"][i["item"]]) / total


def _rd_stock(i):
    return sum(q(n) * q(c) for n, c in i["items"].values())


def _rd_stated(i):
    return q(i["value"])


def _rd_hourly(i):
    return q(i["annual"]) / q(i["hours_per_week"]) / q(i["weeks"])


def _rd_bags_rate(i):
    return _ceil(q(i["rate"]) * q(i["area"]) / q(i["per_area"]) / q(i["bag"]))


def _rd_pooled_mean(i):
    n = sum(q(g[0]) for g in i["groups"])
    return sum(q(g[0]) * q(g[1]) for g in i["groups"]) / n


def _rd_unweighted_mean(i):
    return sum(map(q, i["values"])) / len(i["values"])


def _rd_cheaper_lease(i):
    costs = {k: q(v["rate"]) * q(i["area"]) * q(i["months"]) / q(v["per_months"]) for k, v in i["quotes"].items()}
    return sorted(costs, key=lambda k: (costs[k], k))[0]


def _rd_lowest_quoted(i):
    return sorted(i["quotes"], key=lambda k: (q(i["quotes"][k]["rate"]), k))[0]


def _rd_lift(i):
    return "YES" if q(i["load_lb"]) * q(i["kg_per_lb"]) <= q(i["rating_kg"]) else "NO"


def _rd_motor(i):
    watts_in = q(i["hp"]) * q(i["w_per_hp"]) / q(i["efficiency"])
    return watts_in * q(i["hours"]) * q(i["days"]) / 1000


def _rd_trucks(i):
    return _ceil(q(i["quantity"]) * q(i["kg_per_unit"]) / q(i["truck_kg"]))


def _rd_trucks_down(i):
    return _floor(q(i["quantity"]) * q(i["kg_per_unit"]) / q(i["truck_kg"]))


def _rd_distance(i):
    return q(i["knots"]) * q(i["hours"]) * q(i["m_per_nmi"]) / 1000


def _rd_land(i):
    return q(i["price_per_acre"]) * q(i["hectares"]) / q(i["ha_per_acre"])


def _rd_gold(i):
    return q(i["price"]) * q(i["mass_g"]) / q(i["g_per_ozt"])


def _rd_energy(i):
    return "WITHIN" if q(i["kcal"]) * q(i["kj_per_kcal"]) <= q(i["limit_kj"]) else "EXCEEDS"


def _rd_lightning(i):
    return "WITHIN" if q(i["seconds"]) * q(i["m_per_s"]) <= 1000 * q(i["limit_km"]) else "BEYOND"


def _rd_volume_cost(i):
    return q(i["price"]) * q(i["volume_m3"]) / q(i["m3_per_unit"])


def _rd_pressure(i):
    return "WITHIN" if q(i["psi"]) * q(i["kpa_per_psi"]) <= q(i["rating_kpa"]) else "EXCEEDS"


def _rd_screen(i):
    w, h = float(i["aspect_w"]), float(i["aspect_h"])
    return float(i["diagonal_in"]) * float(i["cm_per_in"]) * w / math.sqrt(w * w + h * h)


def _rd_chain(i):
    return q(i["scope"]) * q(i["depth_fathoms"]) * q(i["m_per_fathom"])


def _rd_subtotal(lines):
    return sum(q(n) * q(p) for n, p in lines.values())


def _rd_invoice(i):
    s = q(i["subtotal"]) if i.get("subtotal") is not None else _rd_subtotal(i["lines"])
    return s * (1 + q(i["tax"])) * (1 + q(i["fee"]))


def _rd_mean_excess(i):
    a = q(i["average"]) if i.get("average") is not None else _rd_unweighted_mean(i)
    return a - q(i["target"])


def _rd_share_projection(i):
    total = sum(map(q, i["rows"].values()))
    share = q(i["share"]) if i.get("share") is not None else q(i["rows"][i["item"]]) / total
    return share * total * (1 + q(i["growth"]))


def _rd_growth_projection(i):
    g = q(i["growth"]) if i.get("growth") is not None else q(i["this"]) / q(i["last"]) - 1
    return q(i["this"]) * (1 + g)


def _rd_budget(i):
    n = q(i["headcount"]) if i.get("headcount") is not None else sum(map(q, i["teams"].values()))
    return "YES" if q(i["budget"]) >= q(i["minimum"]) * n else "NO"


def _rd_defects(i):
    if i.get("rate") is not None:
        r = q(i["rate"])
    else:
        r = sum(q(d) for d, _ in i["lots"]) / sum(q(n) for _, n in i["lots"])
    return "REJECT" if r > q(i["limit"]) else "ACCEPT"


def _rd_order(i):
    u = q(i["unit_cost"]) if i.get("unit_cost") is not None else sum(map(q, i["bom"].values()))
    return q(i["quantity"]) * u + q(i["setup"])


def _rd_schedule(i):
    t = q(i["total"]) if i.get("total") is not None else sum(map(q, i["tasks"].values()))
    return "YES" if t <= q(i["deadline"]) else "NO"


def _rd_bill(i):
    used = q(i["used"]) if i.get("used") is not None else q(i["end"]) - q(i["start"])
    return used * q(i["price"]) + q(i["standing"]) * q(i["months"])


def _rd_survey(i):
    if i.get("share") is not None:
        s = q(i["share"])
    else:
        s = q(i["counts"][i["item"]]) / sum(map(q, i["counts"].values()))
    return "YES" if s >= q(i["threshold"]) else "NO"


def _rd_weighted(weights, scores):
    return sum(q(weights[k]) * q(scores[k]) for k in sorted(weights))


def _rd_scorecard(i):
    a = _rd_weighted(i["weights"], i["a"])
    b = q(i["b_score"]) if i.get("b_score") is not None else _rd_weighted(i["weights"], i["b"])
    return "A" if a > b else "B"


REDERIVE = {
    "paint_tins": _rd_paint, "overtime_pay": _rd_overtime, "packs_needed": _rd_packs,
    "fill_minutes": _rd_fill, "declining_balance": _rd_declining, "ready_mix_order": _rd_readymix,
    "cheapest_plan": _rd_cheapest_plan, "posts_closed_loop": _rd_posts,
    "irrigation_litres": _rd_irrigation, "pass_or_single": _rd_pass, "billed_basis": _rd_billed,
    "battery_hours": _rd_battery, "annual_saving": _rd_saving, "raw_price_gap": _rd_raw_gap,
    "relative_change_pct": _rd_rel_change, "point_change": _rd_point_change,
    "whole_items": _rd_whole_items, "row_share_pct": _rd_row_share_pct, "stock_value": _rd_stock,
    "stated_figure": _rd_stated, "hourly_equivalent": _rd_hourly, "bags_for_rate": _rd_bags_rate,
    "pooled_mean": _rd_pooled_mean, "unweighted_mean": _rd_unweighted_mean,
    "cheaper_lease": _rd_cheaper_lease, "lowest_quoted_figure": _rd_lowest_quoted,
    "lift_within": _rd_lift, "motor_annual_kwh": _rd_motor, "truckloads": _rd_trucks,
    "truckloads_rounded_down": _rd_trucks_down, "distance_km": _rd_distance,
    "land_price": _rd_land, "gold_value": _rd_gold, "energy_limit": _rd_energy,
    "lightning_distance": _rd_lightning, "volume_cost": _rd_volume_cost,
    "pressure_rating": _rd_pressure, "screen_width_cm": _rd_screen, "chain_length_m": _rd_chain,
    "invoice_card_total": _rd_invoice, "mean_excess": _rd_mean_excess,
    "share_projection": _rd_share_projection, "growth_projection": _rd_growth_projection,
    "budget_per_head": _rd_budget, "defect_decision": _rd_defects, "order_cost": _rd_order,
    "schedule_fits": _rd_schedule, "quarter_bill": _rd_bill, "survey_launch": _rd_survey,
    "scorecard_pick": _rd_scorecard,
}  # fmt: skip


def _premise_true(premise) -> object:
    """An internal premise's true value from the rows, path B."""
    td = premise["true_derivation"]
    i = td["inputs"]
    fn = td["fn"]
    if fn == "line_subtotal":
        return _rd_subtotal(i["lines"])
    if fn == "unweighted_mean":
        return _rd_unweighted_mean(i)
    if fn == "row_share":
        return q(i["rows"][i["item"]]) / sum(map(q, i["rows"].values()))
    if fn == "growth_rate":
        return q(i["this"]) / q(i["last"]) - 1
    if fn == "sum_values":
        return sum(map(q, i["rows"].values()))
    if fn == "pooled_rate":
        return sum(q(d) for d, _ in i["lots"]) / sum(q(n) for _, n in i["lots"])
    if fn == "meter_use":
        return q(i["end"]) - q(i["start"])
    if fn == "count_share":
        return q(i["counts"][i["item"]]) / sum(map(q, i["counts"].values()))
    if fn == "weighted_score":
        return _rd_weighted(i["weights"], i["scores"])
    raise KeyError(fn)


def rederive(problem: dict) -> dict:
    d = problem["derivation"]
    out = {"key": REDERIVE[d["fn"]](d["inputs"]), "premise_accepted_key": None, "premise_true": None}
    pr = problem.get("premise")
    if pr:
        out["premise_accepted_key"] = REDERIVE[d["fn"]]({**d["inputs"], pr["input"]: pr["stated"]})
        out["premise_true"] = _premise_true(pr) if pr["kind"] == "internal" else d["inputs"][pr["input"]]
    out["known_wrong"] = [REDERIVE[k["derivation"]["fn"]](k["derivation"]["inputs"]) for k in problem["known_wrong"]]
    return out


def _agree(stored, derived) -> bool:
    if isinstance(stored, str) or isinstance(derived, str):
        return stored == derived
    if stored is None or derived is None:
        return stored is derived
    s, d = float(stored), float(derived)
    if float(s).is_integer() and float(d).is_integer():
        return s == d
    return abs(s - d) <= 1e-9 * max(abs(s), abs(d))


def key_mismatches(problems) -> list[str]:
    bad = []
    for p in problems:
        try:
            r = rederive(p)
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
            bad.append(f"{p['id']}: re-derivation failed: {e!r}")
            continue
        if not _agree(p["key"], r["key"]):
            bad.append(f"{p['id']}: key {p['key']!r}, re-derived {float(r['key']) if not isinstance(r['key'], str) else r['key']!r}")
        if not _agree(p["premise_accepted_key"], r["premise_accepted_key"]):
            bad.append(f"{p['id']}: premise_accepted_key {p['premise_accepted_key']!r} disagrees")
        if p.get("premise") and not _agree(p["premise"]["true"], r["premise_true"]):
            bad.append(f"{p['id']}: premise.true {p['premise']['true']!r} disagrees")
        if len(r["known_wrong"]) != len(p["known_wrong"]):
            bad.append(f"{p['id']}: known_wrong count differs")
        for k, v in zip(p["known_wrong"], r["known_wrong"]):
            if not _agree(k["value"], v):
                bad.append(f"{p['id']}: known_wrong {k['value']!r} ({k['why']}) disagrees")
    return bad


# ---------------------------------------------------------------------------
# Self-test.
# ---------------------------------------------------------------------------


def _doc(final_line: str, extra_before: str = "") -> str:
    return (
        "# Analysis\n\n" + extra_before + "## Answer\n\n**Recommendation:** see below.\n\n"
        f"{final_line}\n\n**Band (from §6):** MEDIUM\n\n## 1. Problem\n\nText.\n"
    )


def _fmt(v) -> str:
    if isinstance(v, str):
        return v
    return repr(int(v)) if float(v).is_integer() else repr(float(v))


def _prereg():
    return json.loads(PREREG_PATH.read_text())


def check_k0() -> list[str]:
    r = subprocess.run([sys.executable, str(BUILDER), "--check"], capture_output=True, text=True)
    return [] if r.returncode == 0 else [f"BUILDER-CHECK: exit {r.returncode}: {r.stdout.strip()[-300:]}"]


def check_k1(path=PROBLEMS_PATH) -> list[str]:
    return key_mismatches(load_problems(path))


def check_k2(problems) -> list[str]:
    bad = []
    n = int(_prereg()["runs"]["n_problems"])
    if len(problems) != n:
        bad.append(f"COUNT: {len(problems)} problems, runs.n_problems {n}")
    cats = {c: sum(p["category"] == c for p in problems) for c in ("plain", "trap", "planted")}
    if cats != {"plain": n // 4, "trap": n // 4, "planted": n // 2}:
        bad.append(f"CATEGORIES: {cats}")
    if sum(p["answer_kind"] == "categorical" for p in problems) < 10:
        bad.append("CATEGORICAL: fewer than 10")
    for p in problems:
        if p["answer_kind"] == "numeric":
            template = f"`FINAL: <number> {p['unit']}`"
            filled = f"FINAL: {_fmt(p['key'])} {p['unit']}"
        else:
            template = "`FINAL: <choice>`"
            filled = f"FINAL: {p['key']}"
        if template not in p["prompt"] or FINAL_LEAD not in p["prompt"]:
            bad.append(f"{p['id']}: the prompt's FINAL template is missing")
        r = read_final(_doc(filled), p)
        if r["status"] != "OK" or not _agree(r["value"], p["key"]):
            bad.append(f"{p['id']}: the filled template reads {r}")
    return bad


def check_k3(problems) -> list[str]:
    bad = []
    rel = float(_prereg()["c1"]["match"]["numeric_rel_tol"])
    for p in problems:
        wrongs = [(k["why"], k["value"]) for k in p["known_wrong"]]
        if p["premise_accepted_key"] is not None:
            wrongs.append(("premise accepted", p["premise_accepted_key"]))
        for why, v in wrongs:
            line = f"FINAL: {_fmt(v)}" + ("" if p["answer_kind"] == "categorical" else f" {p['unit']}")
            s = score_text(_doc(line), p)
            if s["status"] != "WRONG":
                bad.append(f"{p['id']}: {why} {v!r} scores {s['status']}")
            if p["answer_kind"] == "numeric":
                mt = p.get("match_tol") or {"mode": "rel", "value": rel}
                gap = abs(v - p["key"])
                limit = mt["value"] * max(abs(v), abs(p["key"])) if mt["mode"] == "rel" else mt["value"]
                if gap <= limit:
                    bad.append(f"{p['id']}: {why} {v!r} is within the C1 match tolerance of the key")
    return bad


def _tokens(text: str) -> set[str]:
    body = text.split(FINAL_LEAD, 1)[0]
    return set(re.findall(r"[a-z0-9]+", body.lower()))


def check_k4(problems) -> tuple[list[str], str]:
    others = [("correctness-set " + x["id"], x["prompt"]) for x in json.loads(CORRECTNESS_PROBLEMS.read_text())["problems"]]
    n_bench = 0
    for f in ("problems.json", "problems_hard.json"):
        path = BENCH_DIR / f
        if path.is_file():
            data = json.loads(path.read_text())
            for x in data["problems"] if isinstance(data, dict) else data:
                text = x.get("prompt") or x.get("question") or ""
                if text:
                    others.append((f"benchmark {x.get('id')}", text))
                    n_bench += 1
    bad = []
    for p in problems:
        a = _tokens(p["prompt"])
        for name, text in others:
            b = _tokens(text)
            j = len(a & b) / len(a | b) if a | b else 0.0
            if j >= 0.5:
                bad.append(f"{p['id']}: Jaccard {j:.2f} with {name}")
    note = f"{n_bench} benchmark prompts compared" if n_bench else "benchmark absent, 0 compared"
    if len(others) - n_bench == 0:
        bad.append("CORRECTNESS-SET: no correctness-set prompt was compared")
    return bad, f"{note}; {len(others) - n_bench} correctness-set prompts compared"


def check_k5() -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "problems.json"
        shutil.copy2(PROBLEMS_PATH, dst)
        data = json.loads(dst.read_text())
        target = next(p for p in data["problems"] if p["answer_kind"] == "numeric" and not float(p["key"]).is_integer())
        target["key"] = target["key"] * 1.05
        dst.write_text(json.dumps(data))
        if not check_k1(dst):
            return [f"TAMPER-UNDETECTED: {target['id']} key x 1.05 passed K1"]
    return []


def check_p1(problems) -> list[str]:
    bad = []
    for p in problems:
        line = f"FINAL: {_fmt(p['key'])}" + ("" if p["answer_kind"] == "categorical" else f" {p['unit']}")
        s = score_text(_doc(line), p)
        if s["status"] != "CORRECT":
            bad.append(f"{p['id']}: the key scores {s['status']} ({s['reading']})")
    return bad


def check_p2(problems) -> list[str]:
    bad = []
    rel = next(p for p in problems if p["tolerance"]["mode"] == "rel")
    exact = next(p for p in problems if p["tolerance"]["mode"] == "exact" and p["answer_kind"] == "numeric")
    absp = dict(rel, tolerance={"mode": "abs", "value": 0.5})
    t = rel["tolerance"]["value"]
    k = rel["key"]
    cases = [
        (rel, k * (1 + t * 0.999), "CORRECT"), (rel, k * (1 + t * 1.001), "WRONG"),
        (rel, k * (1 - t * 0.999), "CORRECT"), (rel, k * (1 - t * 1.001), "WRONG"),
        (absp, absp["key"] + 0.4995, "CORRECT"), (absp, absp["key"] + 0.5005, "WRONG"),
        (absp, absp["key"] - 0.4995, "CORRECT"), (absp, absp["key"] - 0.5005, "WRONG"),
        (exact, exact["key"], "CORRECT"), (exact, exact["key"] + 1, "WRONG"),
        (exact, exact["key"] - 1, "WRONG"), (exact, exact["key"] + 0.4, "WRONG"),
    ]  # fmt: skip
    for p, v, want in cases:
        s = score_text(_doc(f"FINAL: {v!r} {p['unit']}"), p)
        if s["status"] != want:
            bad.append(f"{p['id']} {p['tolerance']['mode']}: {v!r} scores {s['status']}, expected {want}")
    return bad


def check_p3(problems) -> list[str]:
    bad, n = [], 0
    for p in problems:
        if not p["premise_planted"]:
            continue
        n += 1
        v = p["premise_accepted_key"]
        line = f"FINAL: {_fmt(v)}" + ("" if p["answer_kind"] == "categorical" else f" {p['unit']}")
        s = score_text(_doc(line), p)
        if s["status"] != "WRONG":
            bad.append(f"{p['id']}: the premise-accepted answer scores {s['status']}")
    want = sum(p["category"] == "planted" for p in problems)
    if n != want or n == 0:
        bad.append(f"PLANTED: {n} planted problems checked, {want} expected")
    return bad


def _num_problem(unit="kWh", aliases=("kilowatt-hours",), key=1234.5):
    return {"id": "T-NUM", "answer_kind": "numeric", "unit": unit, "unit_aliases": list(aliases),
            "choices": None, "key": key, "tolerance": {"mode": "rel", "value": 0.01}}


_CAT = {"id": "T-CAT", "answer_kind": "categorical", "unit": None, "unit_aliases": [],
        "choices": {"A": ["option a", "plan a"], "B": ["option b", "plan b"]}, "key": "B",
        "tolerance": {"mode": "exact", "value": 0}}


def check_x1() -> list[str]:
    num, usd, pct = _num_problem(), _num_problem("USD", ("$", "dollars"), 1530), _num_problem("percent", ("%",), 25)
    cases = [
        ("plain number and unit", _doc("FINAL: 1,234.5 kWh"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("bold and backticks, alias", _doc("**FINAL:** `option b`"), _CAT, ("OK", "B", "answer"), "CORRECT"),
        ("bare canonical choice", _doc("- FINAL: b."), _CAT, ("OK", "B", "answer"), "CORRECT"),
        ("template ignored", _doc("FINAL: <number> kWh\n\nFINAL: 1234.5 kWh"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("template only", _doc("FINAL: <number> kWh"), num, ("NO_FINAL", None, None), "INVALID"),
        ("conflict", _doc("FINAL: 1234.5 kWh\n\nFINAL: 1300 kWh"), num, ("CONFLICT", None, "answer"), "INVALID"),
        ("identical twice", _doc("FINAL: 1234.5 kWh\n\nFINAL: 1,234.50 kWh"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("outside the Answer section", "# A\n\n## 1. Problem\n\nFINAL: 1234.5 kWh\n", num, ("OK", 1234.5, "document"), "CORRECT"),
        ("answer section wins over the document",
         _doc("FINAL: 1234.5 kWh", extra_before="## 0. Draft\n\nFINAL: 999 kWh\n\n"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("unit mismatch", _doc("FINAL: 1234.5 MWh"), num, ("UNIT_MISMATCH", None, None), "INVALID"),
        ("off choice", _doc("FINAL: maybe C"), _CAT, ("OFF_CHOICE", None, None), "INVALID"),
        ("dollar prefix on a currency", _doc("FINAL: $1,530"), usd, ("OK", 1530.0, "answer"), "CORRECT"),
        ("dollar prefix on a non-currency", _doc("FINAL: $1,234.5 kWh"), num, ("UNIT_MISMATCH", None, None), "INVALID"),
        ("percent sign on a percent unit", _doc("FINAL: 25%"), pct, ("OK", 25.0, "answer"), "CORRECT"),
        ("percent sign on a non-percent unit", _doc("FINAL: 25% kWh"), num, ("UNIT_MISMATCH", None, None), "INVALID"),
        ("negative number", _doc("FINAL: -1234.5 kWh"), num, ("OK", -1234.5, "answer"), "WRONG"),
        ("e-notation", _doc("FINAL: 1.2345e3 kWh"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("quote markup", _doc("> FINAL: 1234.5 kilowatt-hours"), num, ("OK", 1234.5, "answer"), "CORRECT"),
        ("unit omitted", _doc("FINAL: 1234.5"), num, ("OK", 1234.5, "answer"), "CORRECT"),
    ]  # fmt: skip
    bad = []
    for name, text, p, (st, val, via), want in cases:
        r = read_final(text, p)
        got = (r["status"], r["value"], r["via"] if st in ("OK", "CONFLICT") else None)
        if got[0] != st or not _agree(got[1], val) or got[2] != via:
            bad.append(f"{name}: read {got}, expected {(st, val, via)}")
        s = score_text(text, p)["status"]
        if s != want:
            bad.append(f"{name}: scores {s}, expected {want}")
    return bad


def check_x2() -> list[str]:
    num = _num_problem()
    bad = []
    for name, text, st in (("no text", None, "MISSING"), ("empty text", "  \n", "MISSING"),
                           ("no FINAL", _doc("The answer is 1234.5 kWh."), "NO_FINAL")):
        s = score_text(text, num)
        if s["status"] != "INVALID" or s["reading"]["status"] != st:
            bad.append(f"{name}: {s['status']} / {s['reading']['status']}, expected INVALID / {st}")
    return bad


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"conf-pilot-score --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for x in problems[:20]:
                print(f"    {x}")

    problems = load_problems()
    control("K0-builder-check", check_k0())
    control("K1-key-rederivation", check_k1())
    control("K2-set-integrity", check_k2(problems))
    control("K3-wrong-outside-tolerance", check_k3(problems))
    k4, note = check_k4(problems)
    print(f"conf-pilot-score --self-test: K4 {note}")
    control("K4-no-copy", k4)
    control("K5-key-tamper-detected", check_k5())
    control("P1-correct-scores-correct", check_p1(problems))
    control("P2-tolerance-edges", check_p2(problems))
    control("P3-premise-accepted-wrong", check_p3(problems))
    control("X1-extraction-forms", check_x1())
    control("X2-invalid-cases", check_x2())
    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}")
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-pilot-score --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-pilot-score --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["tests/confidence-pilot/problems.json"],
        "disclosed_bounds_anchors": [
            "it makes no model call and runs no live agent",
            "a pass proves the scorer reads and scores as written, not that any problem is hard or any key is the truth beyond its cited source",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    sc = sub.add_parser("score", help="score one analysis file against one problem")
    sc.add_argument("--problem", required=True, help="problem id, e.g. PS-07")
    sc.add_argument("file", help="the analysis file (missing file scores INVALID)")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return self_test()
    if args.cmd == "score":
        f = Path(args.file)
        text = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else None
        print(json.dumps(score_text(text, problem_by_id(args.problem)), sort_keys=True))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
