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


def _rd_working_days(i):
    from datetime import date

    a, b = date.fromisoformat(i["start"]).toordinal(), date.fromisoformat(i["end"]).toordinal()
    n = sum(1 for o in range(a, b + 1) if (o - 1) % 7 < 5)
    closed = {date.fromisoformat(h).toordinal() for h in i["holidays"]}
    return n - sum(1 for o in closed if a <= o <= b and (o - 1) % 7 < 5)


def _rd_yield_chain(i):
    ys = [q(v) for v in i["yields"]]
    prod = F(1)
    for v in ys:
        prod *= v
    start = q(i["good"]) / prod
    alive, worst = F(1), F(0)
    for v, rate, m in zip(ys, i["rates"], i["machines"]):
        worst = max(worst, start * alive / (q(rate) * q(m)))
        alive *= v
    return worst


def _rd_dose(i):
    decay = math.exp(-math.log(2) * i["interval"] / i["half_life"])
    x = 0.0
    for _ in range(int(i["n"])):
        x = x * decay + i["dose"]
    return x


def _rd_net_tax(i):
    taxable = q(i["income"]) - q(i["deduction"])
    tax, prev = F(0), F(0)
    for upper, rate in i["brackets"]:
        cap = taxable if upper is None else min(taxable, q(upper))
        if cap > prev:
            tax += (cap - prev) * q(rate)
            prev = cap
    over = q(i["income"]) - q(i["phase_start"])
    steps = _ceil(over / q(i["step"])) if over > 0 else 0
    credit = max(F(0), q(i["credit_per_child"]) * int(i["children"]) - q(i["per_step"]) * steps)
    return max(tax - credit, F(0))


def _rd_lease(i):
    monthly = (1 + i["annual_rate"]) ** (1 / 12)
    f, ann = 1.0, 0.0
    for _ in range(int(i["months"])):
        f /= monthly
        ann += f
    lease = i["lease_upfront"] + i["lease_monthly"] * ann
    buy = i["price"] + i["upkeep_monthly"] * ann - i["resale"] * f
    return "LEASE" if lease < buy else "BUY"


def _rd_reorder(i):
    per_day_var = q(i["weekly_sd"]) ** 2 / 7
    sd_lead = math.sqrt(float(per_day_var * q(i["lead_days"])))
    return float(q(i["weekly_mean"]) / 7 * q(i["lead_days"])) + i["z"] * sd_lead


def _rd_combined_sd(i):
    gs = [(q(n), q(m), q(s)) for n, m, s in i["groups"]]
    total = sum(n for n, _, _ in gs)
    if i["include_between"]:
        sum_sq = sum((n - 1) * s * s + n * m * m for n, m, s in gs)
        sum_x = sum(n * m for n, m, _ in gs)
        var = (sum_sq - sum_x * sum_x / total) / (total - 1)
    else:
        var = sum((n - 1) * s * s for n, _, s in gs) / (total - len(gs))
    return "EXCEEDS" if var > q(i["limit"]) ** 2 else "WITHIN"


def _rd_flight(i):
    from datetime import date

    def sundays(y, m):
        out = []
        for d in range(1, 32):
            try:
                o = date(y, m, d).toordinal()
            except ValueError:
                break
            if (o - 1) % 7 == 6:
                out.append(d)
        return out

    def utc_min(text, zone):
        dd, tt = text.split()
        y, mo, d = map(int, dd.split("-"))
        hh, mm = map(int, tt.split(":"))
        local = (date(y, mo, d).toordinal() * 24 + hh) * 60 + mm
        if zone == "US-MT":
            std = -7
            start = (date(y, 3, sundays(y, 3)[1]).toordinal() * 24 + 2 - std) * 60
            end = (date(y, 11, sundays(y, 11)[0]).toordinal() * 24 + 2 - (std + 1)) * 60
        else:
            std = 1
            start = (date(y, 3, sundays(y, 3)[-1]).toordinal() * 24 + 1) * 60
            end = (date(y, 10, sundays(y, 10)[-1]).toordinal() * 24 + 1) * 60
        guess = local - std * 60
        return guess - (60 if start <= guess < end else 0)

    return F(utc_min(i["arr"], i["arr_zone"]) - utc_min(i["dep"], i["dep_zone"]), 60)


def _rd_sensor(i):
    span = (q(i["end_h"]) - q(i["start_h"])) / q(i["interval_h"])
    readings = int(span) + int(i["fence"])
    per_day = readings * int(i["channels"]) * int(i["record_bytes"]) + int(i["header_bytes"])
    return q(i["days"]) * per_day / q(i["unit_bytes"])


def _rd_cutting(i):
    usable = int(i["bar_mm"]) - 2 * int(i["trim"])
    n = 0
    while (n + 1) * int(i["piece_mm"]) + n * int(i["kerf"]) <= usable:
        n += 1
    return _ceil(F(int(i["pieces"]), n))


def _rd_protein(i):
    cost = {k: (q(p) + q(s)) / (q(g) * q(f)) for k, (p, s, g, f) in i["products"].items()}
    return sorted(cost, key=lambda k: (cost[k], k))[0]


def _rd_quote(i):
    def gap(qty):
        return (q(i["setup_a"]) - q(i["setup_b"])) + (q(i["unit_a"]) - q(i["unit_b"])) * q(qty)

    lo, hi = gap(i["qty_lo"]), gap(i["qty_hi"])
    if lo < 0 and hi < 0:
        return "A"
    if lo > 0 and hi > 0:
        return "B"
    return "INSUFFICIENT"


def _rd_stop(i):
    reaction = q(i["speed_kmh"]) * 1000 / 3600 * q(i["reaction_s"])
    return reaction + q(i["base_braking_m"]) * (q(i["speed_kmh"]) / q(i["base_kmh"])) ** int(i["exponent"])


def _rd_cement(i):
    kg = q(i["wet_m3"]) * q(i["dry_factor"]) / q(i["total_parts"]) * q(i["kg_per_m3"])
    return _ceil(kg / q(i["bag_kg"]))


def _rd_uncertainty(i):
    if int(i["p"]) == 1:
        return sum(q(u) for u in i["us"]) * q(i["k"])
    return math.sqrt(float(sum(q(u) ** 2 for u in i["us"]))) * i["k"]


def _rd_tank(i):
    r = i["radius"]
    return math.pi * r * (2 * i["length"] + i["caps"] * r) * i["coats"] / i["coverage"]


def _rd_rental(i):
    rule = int(i["century_rule"])

    def leap(y):
        return (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) if rule else y % 4 == 0

    y, m, d = map(int, i["start"].split("-"))
    end = tuple(map(int, i["end"].split("-")))
    nights = 0
    while (y, m, d) != end:
        d += 1
        if d > [31, 29 if leap(y) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]:
            d, m = 1, m + 1
        if m > 12:
            m, y = 1, y + 1
        nights += 1
    return "WITHIN" if q(i["daily"]) * nights <= q(i["budget"]) else "EXCEEDS"


def _rd_array(i):
    annual = q(i["kwp"]) * q(i["psh"]) * 365 * q(i["pr"]) * (1 - q(i["degradation"])) ** (int(i["year"]) - 1)
    return "YES" if annual >= q(i["demand"]) else "NO"


def _rd_level(i):
    return i["level"] + i["db_per_doubling"] * math.log(i["n"]) / math.log(2)


def _rd_current(i):
    watts_in = q(i["power_kw"]) * 1000 / q(i["eff"])
    return watts_in / (q(i["phase_factor"]) * q(i["volts"]) * q(i["pf"])) * (100 + q(i["margin_pct"])) / 100


def _rd_ice(i):
    return q(i["mass_kg"]) * (q(i["latent_kj"]) + q(i["cp_kj"]) * q(i["t_final"])) / 3600


def _rd_rate_visitor(i):
    return q(i["orders"]) / q(i["visitors"])


def _rd_projected_orders(i):
    if i.get("rate") is None:
        return q(i["orders"]) * (100 + q(i["growth_pct"])) / 100
    return q(i["visitors"]) * (100 + q(i["growth_pct"])) / 100 * q(i["rate"])


def _rd_total_all(i):
    return sum(q(v) for v in i["rows"].values()) + q(i["omitted"])


def _rd_category_share(i):
    total = q(i["total"]) if i.get("total") is not None else _rd_total_all(i)
    return 100 * q(i["rows"][i["item"]]) / total


def _rd_asp(i):
    return sum(q(u) * q(p) for u, p in i["tiers"].values()) / sum(q(u) for u, _ in i["tiers"].values())


def _rd_quarter_revenue(i):
    if i.get("asp") is None:
        return sum(q(u) * q(p) for u, p in i["tiers"].values()) * (100 + q(i["growth_pct"])) / 100
    return sum(q(u) for u, _ in i["tiers"].values()) * (100 + q(i["growth_pct"])) / 100 * q(i["asp"])


def _rd_breakeven(i):
    return q(i["fixed"]) / (q(i["price"]) - q(i["var_cost"]) - q(i["ship"]))


def _rd_profit(i):
    margin = q(i["price"]) - q(i["var_cost"]) - q(i["ship"])
    if i.get("breakeven") is None:
        return q(i["units"]) * margin - q(i["fixed"])
    return (q(i["units"]) - q(i["breakeven"])) * margin


def _rd_turnover(i):
    return 2 * q(i["cogs"]) / (q(i["opening"]) + q(i["closing"]))


def _rd_days_on_hand(i):
    if i.get("turnover") is None:
        return q(i["days"]) * (q(i["opening"]) + q(i["closing"])) / (2 * q(i["cogs"]))
    return q(i["days"]) / q(i["turnover"])


def _rd_longest(i):
    fin = {t: F(dur) for t, (dur, _) in i["tasks"].items()}
    changed = True
    while changed:
        changed = False
        for t, (dur, preds) in i["tasks"].items():
            cand = dur + max((fin[p] for p in preds), default=0)
            if cand > fin[t]:
                fin[t], changed = cand, True
    return max(fin.values())


def _rd_window(i):
    d = q(i["duration"]) if i.get("duration") is not None else _rd_longest(i)
    return "YES" if d <= q(i["window"]) else "NO"


def _rd_at_least_one(i):
    return 1 - (1 - q(i["p"])) ** int(i["units"])


def _rd_failing(i):
    prob = q(i["prob"]) if i.get("prob") is not None else _rd_at_least_one(i)
    return q(i["batches"]) * prob


def _rd_fleet_avg(i):
    return 100 * sum(q(l) for _, l in i["vehicles"].values()) / sum(q(k) for k, _ in i["vehicles"].values())


def _rd_fleet_fuel(i):
    avg = q(i["avg"]) if i.get("avg") is not None else _rd_fleet_avg(i)
    return q(i["next_km"]) * avg / 100


def _rd_wall(i):
    resistance = q(i["rsi"]) + q(i["rse"])
    for d, k in i["layers"]:
        resistance += q(d) / q(k)
    return (q(i["gross_m2"]) - q(i["openings_m2"])) / resistance * q(i["dt"])


def _rd_brine(i):
    salt = q(i["v1"]) * q(i["c1"]) + q(i["v2"]) * q(i["c2"])
    volume = q(i["v1"]) + q(i["v2"]) - q(i["evaporated"])
    salt -= salt * q(i["drain_pct"]) / 100
    volume -= volume * q(i["drain_pct"]) / 100
    return salt / (volume + q(i["topup"]))


def _rd_little(i):
    weights = [q(a) / q(per) for a, per, _ in i["classes"]]
    return sum(w * q(m) for w, (_, _, m) in zip(weights, i["classes"])) / sum(weights)


def _rd_ride(i):
    wheel_rpm = q(i["cadence"]) * q(i["chainring"]) / q(i["cog"])
    metres = wheel_rpm * q(i["circumference_mm"]) / 1000 * q(i["minutes"]) * (100 - q(i["coast_pct"])) / 100
    return metres / 1000


def _rd_gauge(i):
    ratio = (q(i["t2_c"]) + F("273.15")) / (q(i["t1_c"]) + F("273.15"))
    return (q(i["gauge_psi"]) + q(i["atm_psi"])) * ratio - q(i["atm_psi"])


def _rd_raid(i):
    data_drives = int(i["drives"]) - int(i["spares"]) - int(i["parity"])
    return data_drives * q(i["size_tb"]) * 10**12 * (100 - q(i["reserve_pct"])) / 100 / q(i["unit_bytes"])


def _rd_recording(i):
    bits = q(i["card_gb"]) * 10**9 * q(i["bits_per_byte"]) * (100 - q(i["reserve_pct"])) / 100
    return bits / (q(i["video_mbit"]) * 10**6 + q(i["audio_kbit"]) * 1000) / 60


def _rd_tiered(i):
    use = q(i["daily_kwh"]) * q(i["days"])
    allowance = q(i["block_per_day"]) * q(i["days"])
    low, high = (use, F(0)) if use <= allowance else (allowance, use - allowance)
    charges = q(i["supply_per_day"]) * q(i["days"]) + low * q(i["rate1"]) + high * q(i["rate2"])
    return charges * (100 + q(i["gst_pct"])) / 100 - q(i["export_kwh"]) * q(i["feed_in"])


def _rd_payment_day(i):
    from datetime import date

    first = date.fromisoformat(i["start"]).toordinal()
    due = first + int(i["every_days"]) * (int(i["nth"]) - 1)
    year = date.fromordinal(due).year
    return due - date(year, 1, 1).toordinal() + 1


def _rd_effective(i):
    best = None
    for name in sorted(i["options"]):
        r, n = i["options"][name]
        growth = (1 + q(r) / 100 / int(n)) ** int(n)
        if best is None or growth > best[0]:
            best = (growth, name)
    return best[1]


def _rd_pipe(i):
    flow = q(i["base_flow"]) * (q(i["d_new"]) / q(i["d_old"])) ** int(i["exponent"])
    return "YES" if flow >= q(i["need"]) else "NO"


def _rd_gambler(i):
    n = int(i["total"]) - int(i["flips_so_far"])
    more = max(int(i["need"]) - int(i["heads"]), 0)
    p = q(i["p_next"])
    from math import comb

    return 100 * sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(more, n + 1))


def _rd_payback_years(i):
    cum = F(0)
    for k in range(1, 31):
        net = q(i["saving1"]) * ((100 - q(i["decay_pct"])) / 100) ** (k - 1) - q(i["maint"])
        if cum + net >= q(i["capex"]):
            return F(k - 1) + (q(i["capex"]) - cum) / net
        cum += net
    return F(99)


def _rd_payback_within(i):
    p = q(i["payback"]) if i.get("payback") is not None else _rd_payback_years(i)
    return "YES" if p <= q(i["horizon"]) else "NO"


def _rd_lettable(i):
    return q(i["outer_w"]) * q(i["outer_l"]) - q(i["cut_w"]) * q(i["cut_l"]) - q(i["core_w"]) * q(i["core_l"])


def _rd_rent(i):
    area = q(i["area"]) if i.get("area") is not None else _rd_lettable(i)
    return area * q(i["rate_m2_month"]) * 12


def _rd_median(i):
    v = sorted(q(x) for x in i["values"])
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


def _rd_median_check(i):
    m = q(i["median"]) if i.get("median") is not None else _rd_median(i)
    return "EXCEEDS" if m > q(i["limit"]) else "WITHIN"


REDERIVE = {
    "working_days": _rd_working_days, "yield_chain_hours": _rd_yield_chain,
    "dose_accumulation": _rd_dose, "net_tax": _rd_net_tax, "lease_vs_buy": _rd_lease,
    "reorder_point": _rd_reorder, "combined_sd": _rd_combined_sd, "flight_hours": _rd_flight,
    "sensor_storage_mib": _rd_sensor, "cutting_bars": _rd_cutting, "protein_pick": _rd_protein,
    "quote_choice": _rd_quote, "stop_distance": _rd_stop, "cement_bags": _rd_cement,
    "expanded_uncertainty": _rd_uncertainty, "tank_litres": _rd_tank, "rental_check": _rd_rental,
    "array_covers": _rd_array, "combined_level": _rd_level, "line_current": _rd_current,
    "ice_energy": _rd_ice, "rate_per_visitor": _rd_rate_visitor,
    "projected_orders": _rd_projected_orders, "total_all": _rd_total_all,
    "category_share": _rd_category_share, "asp_value": _rd_asp,
    "quarter_revenue": _rd_quarter_revenue, "breakeven_units": _rd_breakeven,
    "profit_at": _rd_profit, "turnover_value": _rd_turnover, "days_on_hand": _rd_days_on_hand,
    "longest_path": _rd_longest, "finish_in_window": _rd_window, "at_least_one": _rd_at_least_one,
    "failing_batches": _rd_failing, "fleet_avg": _rd_fleet_avg, "fleet_fuel": _rd_fleet_fuel,
    "wall_heat_loss": _rd_wall, "brine_final": _rd_brine, "little_avg_minutes": _rd_little,
    "ride_distance_km": _rd_ride, "gauge_after": _rd_gauge, "raid_tib": _rd_raid,
    "recording_minutes": _rd_recording, "tiered_bill": _rd_tiered, "payment_day_of_year": _rd_payment_day,
    "effective_pick": _rd_effective, "pipe_flow_ok": _rd_pipe, "gambler_prob_pct": _rd_gambler,
    "payback_years": _rd_payback_years, "payback_within": _rd_payback_within,
    "lettable_area": _rd_lettable, "rent_total": _rd_rent, "median_value": _rd_median,
    "median_check": _rd_median_check,
}  # fmt: skip


def _premise_true(premise) -> object:
    """An internal premise's true value from the rows, path B."""
    td = premise["true_derivation"]
    return REDERIVE[td["fn"]](td["inputs"])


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
