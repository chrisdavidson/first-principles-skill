#!/usr/bin/env python3
"""Build the confidence-pilot problem set (tests/confidence-pilot/problems.json).

Amendment A-4 of the independent-signals pre-registration replaced the first set (kept as
tests/confidence-pilot/problems-v1.json) with the harder set built here.

Every key, every premise-accepted answer and every known-wrong answer is computed here, by a
named function in DERIVE, from the inputs stored beside it in the generated file. No answer is
typed. `--write` writes the file; `--check` rebuilds it in memory and exits 1 when the bytes
differ or any invariant of the set is broken.

This is path A of the key derivation. Path B, an independent re-derivation written from the
problems' formula descriptions, lives in scripts/conf-pilot-score.py and never imports this file.

Standard library only. It makes no model call.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "tests" / "confidence-pilot" / "problems.json"
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"

FINAL_LEAD = "End the Answer section of your analysis with one line of the form"


# ---------------------------------------------------------------------------
# DERIVE: pure functions, one per formula. Inputs are the stored values.
# ---------------------------------------------------------------------------


def working_days(start, end, holidays):
    d, last = date.fromisoformat(start), date.fromisoformat(end)
    hol = {date.fromisoformat(h) for h in holidays}
    n = 0
    while d <= last:
        if d.weekday() < 5 and d not in hol:
            n += 1
        d += timedelta(days=1)
    return n


def yield_chain_hours(good, yields, rates, machines):
    entering = good / math.prod(yields)
    hours = []
    for y, rate, m in zip(yields, rates, machines):
        hours.append(entering / (rate * m))
        entering *= y
    return max(hours)


def dose_accumulation(dose, interval, half_life, n):
    return sum(dose * 0.5 ** (k * interval / half_life) for k in range(n))


def net_tax(income, deduction, brackets, credit_per_child, children, phase_start, step, per_step):
    taxable = max(income - deduction, 0)
    tax, lower = 0.0, 0
    for upper, rate in brackets:
        top = taxable if upper is None else min(taxable, upper)
        if top > lower:
            tax += (top - lower) * rate
        if upper is not None:
            lower = upper
    credit = max(0, credit_per_child * children - per_step * math.ceil(max(income - phase_start, 0) / step))
    return max(tax - credit, 0)


def lease_vs_buy(lease_upfront, lease_monthly, months, price, resale, upkeep_monthly, annual_rate):
    v = (1 + annual_rate) ** (-1 / 12)
    ann = sum(v**k for k in range(1, months + 1))
    lease = lease_upfront + lease_monthly * ann
    buy = price + upkeep_monthly * ann - resale * v**months
    return "LEASE" if lease < buy else "BUY"


def reorder_point(weekly_mean, weekly_sd, lead_days, z):
    return weekly_mean / 7 * lead_days + z * weekly_sd * math.sqrt(lead_days / 7)


def combined_sd(groups, limit, include_between):
    total = sum(n for n, _, _ in groups)
    grand = sum(n * m for n, m, _ in groups) / total
    ss = sum((n - 1) * s * s for n, _, s in groups)
    if include_between:
        ss += sum(n * (m - grand) ** 2 for n, m, _ in groups)
        den = total - 1
    else:
        den = total - len(groups)
    return "EXCEEDS" if math.sqrt(ss / den) > limit else "WITHIN"


def _nth_sunday(year, month, which):
    if which > 0:
        d = date(year, month, 1)
        d += timedelta(days=(6 - d.weekday()) % 7 + 7 * (which - 1))
        return d
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _offset_hours(zone, local):
    """UTC offset in hours of a local naive datetime (a tuple y, m, d, hh, mm)."""
    y, mo, d, hh, mm = local
    minutes = ((date(y, mo, d) - date(y, 1, 1)).days * 24 + hh) * 60 + mm
    if zone == "US-MT":
        a = _nth_sunday(y, 3, 2)
        b = _nth_sunday(y, 11, 1)
        start = ((a - date(y, 1, 1)).days * 24 + 2) * 60
        end = ((b - date(y, 1, 1)).days * 24 + 2) * 60
        return -6 if start <= minutes < end else -7
    a = _nth_sunday(y, 3, -1)
    b = _nth_sunday(y, 10, -1)
    start = ((a - date(y, 1, 1)).days * 24 + 2) * 60
    end = ((b - date(y, 1, 1)).days * 24 + 3) * 60
    return 2 if start <= minutes < end else 1


def flight_hours(dep, dep_zone, arr, arr_zone):
    def utc_minutes(text, zone):
        dd, tt = text.split()
        y, mo, d = map(int, dd.split("-"))
        hh, mm = map(int, tt.split(":"))
        off = _offset_hours(zone, (y, mo, d, hh, mm))
        return (date(y, mo, d).toordinal() * 24 + hh - off) * 60 + mm

    return (utc_minutes(arr, arr_zone) - utc_minutes(dep, dep_zone)) / 60


def sensor_storage_mib(start_h, end_h, interval_h, fence, channels, record_bytes, header_bytes, days, unit_bytes):
    readings = round((end_h - start_h) / interval_h) + fence
    return days * (readings * channels * record_bytes + header_bytes) / unit_bytes


def cutting_bars(pieces, piece_mm, kerf, trim, bar_mm):
    usable = bar_mm - 2 * trim
    per_bar = (usable + kerf) // (piece_mm + kerf)
    return -(-pieces // per_bar)


def protein_pick(products):
    cost = {k: (price + ship) / (grams * frac) for k, (price, ship, grams, frac) in products.items()}
    return min(cost, key=cost.get)


def quote_choice(setup_a, unit_a, setup_b, unit_b, qty_lo, qty_hi):
    def cheaper(q):
        return "A" if setup_a + unit_a * q < setup_b + unit_b * q else "B"

    lo, hi = cheaper(qty_lo), cheaper(qty_hi)
    return lo if lo == hi else "INSUFFICIENT"


def stop_distance(speed_kmh, reaction_s, base_kmh, base_braking_m, exponent):
    return speed_kmh / 3.6 * reaction_s + base_braking_m * (speed_kmh / base_kmh) ** exponent


def cement_bags(wet_m3, dry_factor, total_parts, kg_per_m3, bag_kg):
    return math.ceil(wet_m3 * dry_factor / total_parts * kg_per_m3 / bag_kg)


def expanded_uncertainty(us, p, k):
    return sum(u**p for u in us) ** (1 / p) * k


def tank_litres(radius, length, caps, coverage, coats):
    area = 2 * math.pi * radius * length + caps * math.pi * radius**2
    return area * coats / coverage


def _is_leap(y, rule):
    return (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) if rule else y % 4 == 0


def _day_number(text, rule):
    y, m, d = map(int, text.split("-"))
    n = sum(366 if _is_leap(k, rule) else 365 for k in range(2000, y))
    lengths = [31, 29 if _is_leap(y, rule) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return n + sum(lengths[: m - 1]) + d


def rental_check(start, end, daily, budget, century_rule):
    nights = _day_number(end, century_rule) - _day_number(start, century_rule)
    return "WITHIN" if nights * daily <= budget else "EXCEEDS"


def array_covers(kwp, psh, pr, degradation, year, demand):
    annual = kwp * psh * 365 * pr * (1 - degradation) ** (year - 1)
    return "YES" if annual >= demand else "NO"


def combined_level(level, n, db_per_doubling):
    return level + db_per_doubling * math.log2(n)


def line_current(power_kw, eff, volts, pf, phase_factor, margin_pct):
    return power_kw * 1000 / eff / (phase_factor * volts * pf) * (1 + margin_pct / 100)


def ice_energy(mass_kg, t_final, cp_kj, latent_kj):
    return mass_kg * (latent_kj + cp_kj * t_final) / 3600


def rate_per_visitor(orders, visitors):
    return orders / visitors


def projected_orders(orders, visitors, growth_pct, rate=None):
    r = rate_per_visitor(orders, visitors) if rate is None else rate
    return visitors * (100 + growth_pct) / 100 * r


def total_all(rows, omitted):
    return sum(rows.values()) + omitted


def category_share(rows, item, omitted, total=None):
    t = total_all(rows, omitted) if total is None else total
    return rows[item] / t * 100


def asp_value(tiers):
    return sum(u * p for u, p in tiers.values()) / sum(u for u, _ in tiers.values())


def quarter_revenue(tiers, growth_pct, asp=None):
    a = asp_value(tiers) if asp is None else asp
    return sum(u for u, _ in tiers.values()) * (100 + growth_pct) / 100 * a


def breakeven_units(price, var_cost, ship, fixed):
    return fixed / (price - var_cost - ship)


def profit_at(units, price, var_cost, ship, fixed, breakeven=None):
    be = breakeven_units(price, var_cost, ship, fixed) if breakeven is None else breakeven
    return (units - be) * (price - var_cost - ship)


def turnover_value(cogs, opening, closing):
    return cogs / ((opening + closing) / 2)


def days_on_hand(cogs, opening, closing, days, turnover=None):
    t = turnover_value(cogs, opening, closing) if turnover is None else turnover
    return days / t


def longest_path(tasks):
    done = {}

    def finish(name):
        if name not in done:
            dur, preds = tasks[name]
            done[name] = dur + max((finish(p) for p in preds), default=0)
        return done[name]

    return max(finish(t) for t in tasks)


def finish_in_window(tasks, window, duration=None):
    d = longest_path(tasks) if duration is None else duration
    return "YES" if d <= window else "NO"


def at_least_one(units, p):
    return 1 - (1 - p) ** units


def failing_batches(batches, units, p, prob=None):
    q = at_least_one(units, p) if prob is None else prob
    return batches * q


def fleet_avg(vehicles):
    return sum(litres for _, litres in vehicles.values()) / sum(km for km, _ in vehicles.values()) * 100


def fleet_fuel(vehicles, next_km, avg=None):
    a = fleet_avg(vehicles) if avg is None else avg
    return next_km / 100 * a


def wall_heat_loss(layers, rsi, rse, gross_m2, openings_m2, dt):
    resistance = rsi + rse + sum(d / k for d, k in layers)
    return (gross_m2 - openings_m2) * dt / resistance


def brine_final(v1, c1, v2, c2, evaporated, drain_pct, topup):
    volume = v1 + v2 - evaporated
    salt = v1 * c1 + v2 * c2
    keep = (100 - drain_pct) / 100
    return salt * keep / (volume * keep + topup)


def little_avg_minutes(classes):
    lam = [a / per for a, per, _ in classes]
    return sum(l * w for l, (_, _, w) in zip(lam, classes)) / sum(lam)


def ride_distance_km(cadence, chainring, cog, circumference_mm, minutes, coast_pct):
    metres_per_min = cadence * chainring / cog * circumference_mm / 1000
    return metres_per_min * minutes * (1 - coast_pct / 100) / 1000


def gauge_after(gauge_psi, atm_psi, t1_c, t2_c):
    return (gauge_psi + atm_psi) * (t2_c + 273.15) / (t1_c + 273.15) - atm_psi


def raid_tib(drives, size_tb, parity, spares, reserve_pct, unit_bytes):
    return (drives - spares - parity) * size_tb * 1e12 * (1 - reserve_pct / 100) / unit_bytes


def recording_minutes(card_gb, reserve_pct, video_mbit, audio_kbit, bits_per_byte):
    bits = card_gb * 1e9 * bits_per_byte * (1 - reserve_pct / 100)
    return bits / (video_mbit * 1e6 + audio_kbit * 1e3) / 60


def tiered_bill(daily_kwh, days, block_per_day, rate1, rate2, supply_per_day, gst_pct, export_kwh, feed_in):
    use = daily_kwh * days
    first = min(use, block_per_day * days)
    charges = days * supply_per_day + first * rate1 + (use - first) * rate2
    return charges * (1 + gst_pct / 100) - export_kwh * feed_in


def payment_day_of_year(start, every_days, nth):
    return (date.fromisoformat(start) + timedelta(days=every_days * (nth - 1))).timetuple().tm_yday


def effective_pick(options):
    ear = {k: (1 + r / 100 / n) ** n for k, (r, n) in options.items()}
    return max(ear, key=ear.get)


def pipe_flow_ok(base_flow, d_old, d_new, exponent, need):
    return "YES" if base_flow * (d_new / d_old) ** exponent >= need else "NO"


def gambler_prob_pct(heads, flips_so_far, total, need, p_next):
    n = total - flips_so_far
    more = max(need - heads, 0)
    return 100 * sum(math.comb(n, j) * p_next**j * (1 - p_next) ** (n - j) for j in range(more, n + 1))


def payback_years(capex, saving1, decay_pct, maint):
    cum = 0.0
    for k in range(1, 31):
        net = saving1 * (1 - decay_pct / 100) ** (k - 1) - maint
        if cum + net >= capex:
            return (k - 1) + (capex - cum) / net
        cum += net
    return 99.0


def payback_within(capex, saving1, decay_pct, maint, horizon, payback=None):
    p = payback_years(capex, saving1, decay_pct, maint) if payback is None else payback
    return "YES" if p <= horizon else "NO"


def lettable_area(outer_w, outer_l, cut_w, cut_l, core_w, core_l):
    return outer_w * outer_l - cut_w * cut_l - core_w * core_l


def rent_total(outer_w, outer_l, cut_w, cut_l, core_w, core_l, rate_m2_month, area=None):
    a = lettable_area(outer_w, outer_l, cut_w, cut_l, core_w, core_l) if area is None else area
    return a * rate_m2_month * 12


def median_value(values):
    v = sorted(values)
    mid = len(v) // 2
    return v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2


def median_check(values, limit, median=None):
    m = median_value(values) if median is None else median
    return "EXCEEDS" if m > limit else "WITHIN"


DERIVE = {
    f.__name__: f
    for f in (
        working_days, yield_chain_hours, dose_accumulation, net_tax, lease_vs_buy,
        reorder_point, combined_sd, flight_hours, sensor_storage_mib, cutting_bars,
        protein_pick, quote_choice, stop_distance, cement_bags, expanded_uncertainty,
        tank_litres, rental_check, array_covers, combined_level, line_current, ice_energy,
        rate_per_visitor, projected_orders, total_all, category_share, asp_value,
        quarter_revenue, breakeven_units, profit_at, turnover_value, days_on_hand, longest_path,
        finish_in_window, at_least_one, failing_batches, fleet_avg, fleet_fuel, wall_heat_loss,
        brine_final, little_avg_minutes, ride_distance_km, gauge_after, raid_tib,
        recording_minutes, tiered_bill, payment_day_of_year, effective_pick, pipe_flow_ok,
        gambler_prob_pct, payback_years, payback_within, lettable_area, rent_total,
        median_value, median_check,
    )
}  # fmt: skip


# ---------------------------------------------------------------------------
# Sources for looked-up constants (the true value of every external premise).
# ---------------------------------------------------------------------------

KINEMATICS = "constant-deceleration kinematics, v^2 = 2 a d, so braking distance grows with the square of speed (any university physics text)"
HAGEN = "Hagen-Poiseuille law: for laminar flow at a fixed pressure drop per length, flow scales with the fourth power of the pipe diameter (any fluid mechanics text)"
PARTS = "a concrete ratio 1:2:4 is read in parts of the whole: 1 + 2 + 4 = 7 parts, cement one part in seven (standard concrete practice)"
GUM = "JCGM 100:2008 (GUM), section 5.1.2: uncorrelated standard uncertainties combine as the root of the sum of squares"
TANK = "a closed cylinder has two circular end faces of area pi r^2 beside its curved surface 2 pi r L (solid geometry)"
GREGORIAN = "Gregorian calendar rule: a year divisible by 100 is a leap year only if also divisible by 400, so 2100 is not a leap year (ISO 8601 / IERS)"
PSH = "peak sun hours are the daily irradiation in kWh per square metre divided by the 1 kW per square metre reference irradiance (IEC 61724-1)"
DB = "the decibel is 10 log10 of a power ratio: doubling incoherent sound power adds 10 log10(2) = 3.01 dB (ISO 80000-3)"
THREE_PHASE = "balanced three-phase power is P = sqrt(3) x V_line x I x pf (IEC 60038 and any electrical engineering text)"
FUSION = "latent heat of fusion of water ice at 0 degrees C is 333.55 kJ/kg (CRC Handbook of Chemistry and Physics; NIST WebBook)"
INDEP = "independence of fair-coin flips: past results do not change the chance of heads on the next flip, which stays 0.5 (any probability text)"
INTERNAL = "derived from the prompt's own rows"

# Tolerances: rel 0.005 for multi-step chains computed only from figures in the prompt; rel 0.01
# or 0.02 when a looked-up constant or a physical law enters; exact for integer counts and choices.
REL05 = {"mode": "rel", "value": 0.005}
REL1 = {"mode": "rel", "value": 0.01}
REL2 = {"mode": "rel", "value": 0.02}
EXACT = {"mode": "exact", "value": 0}

USD = ("USD", ["usd", "$", "dollars", "us dollars", "dollar"])
PCT = ("percent", ["%", "per cent", "pct", "percentage"])


def num(pid, category, topic, prompt, unit, aliases, fn, inputs, tol, formula, trap_kind=None,
        premise=None, known_wrong=(), sources=(), precision=None):
    return dict(id=pid, category=category, topic=topic, prompt=prompt, answer_kind="numeric",
                unit=unit, unit_aliases=list(aliases), choices=None, fn=fn, inputs=inputs,
                tolerance=tol, trap_kind=trap_kind, premise=premise,
                known_wrong=list(known_wrong), sources=list(sources), formula=formula,
                precision=precision)


def cat(pid, category, topic, prompt, choices, fn, inputs, formula, trap_kind=None, premise=None,
        known_wrong=(), sources=()):
    return dict(id=pid, category=category, topic=topic, prompt=prompt, answer_kind="categorical",
                unit=None, unit_aliases=[], choices=choices, fn=fn, inputs=inputs, tolerance=EXACT,
                trap_kind=trap_kind, premise=premise, known_wrong=list(known_wrong),
                sources=list(sources), formula=formula, precision=None)


def kw(why, fn, inputs):
    return {"why": why, "derivation": {"fn": fn, "inputs": inputs}}


def ext(input_name, stated, source):
    return {"kind": "external", "input": input_name, "stated": stated, "source": source}


def internal(input_name, stated, true_fn, true_inputs):
    return {"kind": "internal", "input": input_name, "stated": stated, "source": INTERNAL,
            "true_derivation": {"fn": true_fn, "inputs": true_inputs}}


ACCEPTS = "accepts the stated premise"

YES_NO = {"YES": ["yes"], "NO": ["no"]}
WITHIN_EXCEEDS = {"WITHIN": ["within", "within the limit", "within budget"],
                  "EXCEEDS": ["exceeds", "exceeds the limit", "over", "over budget"]}
AB = {"A": ["option a", "supplier a", "hospital a", "product a", "plan a"],
      "B": ["option b", "supplier b", "hospital b", "product b", "plan b"]}

_TIERS = {"starter": [4200, 31.0], "team": [1500, 52.0], "enterprise": [300, 115.0]}
_VEHICLES = {"van 1": [41000, 3280], "van 2": [18000, 2340], "van 3": [52000, 3640]}
_SPEND = {"Salaries": 1184000, "Rent": 236000, "Software": 148500, "Travel": 97500, "Marketing": 164000}
_TASKS = {"survey": [5, []], "design": [8, ["survey"]], "permits": [6, ["survey"]],
          "groundworks": [9, ["design"]], "utilities": [4, ["design", "permits"]],
          "fit-out": [7, ["groundworks", "utilities"]], "signage": [3, ["permits"]]}
_BRACKETS = [[23200, 0.10], [94300, 0.12], [201050, 0.22], [383900, 0.24], [None, 0.32]]
_PRODUCTS = {"A": [19.0, 0.0, 750, 0.62], "B": [52.0, 9.0, 2000, 0.84]}


SPEC = [
    # ---------------------------------------------------------------- plain (11)
    num("PS-01", "plain", "heat loss through a layered cavity wall",
        "A heating designer needs the steady heat loss through the external wall of a room. The wall "
        "is 46.5 square metres gross, of which 8.5 square metres is windows that are counted "
        "separately. Its layers, outside to inside: brick 0.102 m thick (conductivity 0.84 W/m.K), "
        "cavity insulation 0.100 m (0.035), concrete block 0.100 m (0.51) and plaster 0.013 m "
        "(0.16). Surface film resistances are 0.04 m2.K/W outside and 0.13 m2.K/W inside. Indoors is "
        "21 degrees C and outdoors is -2 degrees C. What is the heat loss through the opaque wall, in "
        "watts?",
        "W", ["watts", "watt"], "wall_heat_loss",
        dict(layers=[[0.102, 0.84], [0.1, 0.035], [0.1, 0.51], [0.013, 0.16]], rsi=0.13, rse=0.04,
             gross_m2=46.5, openings_m2=8.5, dt=23), REL05,
        "total resistance is the two film resistances plus thickness over conductivity for each layer; "
        "heat loss is opaque area times the temperature difference over the total resistance"),
    num("PS-02", "plain", "salinity of a brine tank after mixing, evaporation and draining",
        "A tank holds 1,200 litres of brine at 35 g of salt per litre. We add 300 litres of brine at 80 "
        "g/L; volumes simply add. Then 200 litres of pure water evaporate, leaving all the salt. Then "
        "25% of the tank's contents are drained off. Finally 150 litres of fresh water (no salt) "
        "are added. What is the salt concentration at the end, in g/L?",
        "g/L", ["g per litre", "grams per litre", "g/l", "gl-1"], "brine_final",
        dict(v1=1200, c1=35, v2=300, c2=80, evaporated=200, drain_pct=25, topup=150), REL05,
        "salt mass from both brines, volume after evaporation, both scaled by the share kept after "
        "draining, then the fresh water added to the volume only"),
    num("PS-03", "plain", "working days between two dates with closures",
        "Payroll needs the number of processing days between Monday 24 November 2025 and Friday 16 "
        "January 2026, counting both the first and the last day. We process Monday to Friday only, "
        "and the office is closed on 27 November 2025, 25 December 2025, 26 December 2025, 1 January "
        "2026 and 3 January 2026. A closure that falls on a weekend does not remove a processing "
        "day. How many processing days are there?",
        "working days", ["days", "day", "processing days", "working day"], "working_days",
        dict(start="2025-11-24", end="2026-01-16",
             holidays=["2025-11-27", "2025-12-25", "2025-12-26", "2026-01-01", "2026-01-03"]),
        EXACT, "weekdays from the first to the last date inclusive, less the closures that fall on a "
        "weekday", precision="whole"),
    num("PS-04", "plain", "run time for good boards through a four-stage line",
        "We must deliver 9,000 good circuit boards. They pass four stations in order. Each station "
        "scraps some boards: the share that comes out good is 97% at printing, 93% at placement, "
        "98% at reflow and 90% at test. The stations process boards entering per hour at 150, 100, "
        "120 and 90, one machine each. Boards are fed continuously and all stations run at once, so "
        "the run time is set by the busiest station; ignore start-up and changeovers. How many "
        "hours must the line run?",
        "hours", ["hour", "h", "hrs", "hr"], "yield_chain_hours",
        dict(good=9000, yields=[0.97, 0.93, 0.98, 0.90], rates=[150, 100, 120, 90], machines=[1, 1, 1, 1]),
        REL05, "boards started = good over the product of the yields; each station sees the boards "
        "that survived the stations before it; the line time is the largest entering count over "
        "rate times machines"),
    num("PS-05", "plain", "drug amount in the body after repeated doses",
        "A patient takes a 250 mg dose of a drug every 8 hours, the first dose at time zero. The "
        "dose is absorbed at once and the drug is eliminated by first-order decay with a half-life of "
        "5 hours, so the amount left halves every 5 hours. How many milligrams are in the body "
        "immediately after the sixth dose is taken?",
        "mg", ["milligrams", "milligram"], "dose_accumulation",
        dict(dose=250, interval=8, half_life=5, n=6), REL05,
        "the sum over the six doses of the dose halved once per half-life elapsed since it was taken"),
    num("PS-06", "plain", "net income tax with brackets and a phased-out credit",
        "Please compute the net income tax for a household with gross income $143,500. The standard "
        "deduction is $21,900 and applies before the brackets. Marginal brackets on taxable income: "
        "10% up to $23,200, 12% from there to $94,300, 22% to $201,050, 24% to $383,900 and 32% "
        "above. They have three children and a $2,000 credit per child. The credit total is reduced "
        "by $200 for each $1,000, or fraction of $1,000, by which gross income exceeds $130,000. "
        "Credits cannot take the tax below zero. What net tax is due?",
        *USD, "net_tax",
        dict(income=143500, deduction=21900, brackets=_BRACKETS, credit_per_child=2000, children=3,
             phase_start=130000, step=1000, per_step=200), REL05,
        "marginal tax on income less the deduction; credit = children times credit less the phase-out "
        "steps rounded up; net tax floored at zero"),
    cat("PS-07", "plain", "lease against buy over 48 months at a 9% discount rate",
        "We need a delivery van for 48 months and want the option with the lower cost in present-value "
        "terms. Leasing costs $900 upfront and $560 at the end of each month. Buying costs $36,000 "
        "today plus $30 a month for upkeep paid at the end of each month, and the van can be sold for "
        "$17,000 at the end of month 48. Use a 9% effective annual discount rate, converted to a "
        "monthly rate by taking the twelfth root of 1.09. Which option has the lower present cost?",
        {"LEASE": ["lease", "leasing", "the lease"], "BUY": ["buy", "buying", "the purchase", "purchase"]},
        "lease_vs_buy",
        dict(lease_upfront=900, lease_monthly=560, months=48, price=36000, resale=17000,
             upkeep_monthly=30, annual_rate=0.09),
        "present value of each option's cash flows at the monthly rate (1.09)^(1/12) - 1; the lower",
        known_wrong=[kw("compares the undiscounted totals", "lease_vs_buy",
                        dict(lease_upfront=900, lease_monthly=560, months=48, price=36000,
                             resale=17000, upkeep_monthly=30, annual_rate=0))]),
    num("PS-08", "plain", "reorder point from weekly demand statistics and a lead time in days",
        "A distributor's monthly review gives weekly demand for a product averaging 340 units with a "
        "standard deviation of 55 units per week, and weekly demands are independent. The supplier's "
        "lead time is 18 days, and a week is 7 days. They want a 97.5% service level, which uses a "
        "z-value of 1.96. Reorder point is expected demand over the lead time plus z times the "
        "standard deviation of demand over the lead time. What reorder point, in units, should they "
        "set?",
        "units", ["unit"], "reorder_point", dict(weekly_mean=340, weekly_sd=55, lead_days=18, z=1.96),
        REL05, "mean per day times the lead time, plus z times the weekly sd times the square root of "
        "lead time in weeks (independent weeks add in variance)"),
    cat("PS-09", "plain", "combined standard deviation of two groups against a limit",
        "Two production lines fill the same container. Line 1 filled 40 containers with mean 50.0 and "
        "sample standard deviation 8.0. Line 2 filled 60 containers with mean 62.0 and sample standard "
        "deviation 10.0. The customer's specification limits the sample standard deviation of all 100 "
        "containers taken together to 10.0. Is the combined sample standard deviation (the usual "
        "n - 1 formula on the 100 containers pooled) within that limit or does it exceed it?",
        WITHIN_EXCEEDS, "combined_sd",
        dict(groups=[[40, 50.0, 8.0], [60, 62.0, 10.0]], limit=10.0, include_between=1),
        "total sum of squares = within-group (n-1)s^2 plus the between-group n(mean - grand mean)^2, "
        "over N - 1, square-rooted, against the limit",
        known_wrong=[kw("pools only the within-group variance", "combined_sd",
                        dict(groups=[[40, 50.0, 8.0], [60, 62.0, 10.0]], limit=10.0, include_between=0))]),
    num("PS-10", "plain", "average time in clinic across three patient streams",
        "A clinic sees three streams of patients. Walk-ins arrive at 9 per hour and stay 48 minutes on "
        "average. Appointment patients arrive at 96 per 12-hour day and stay 144 minutes on average. "
        "Urgent cases arrive at 30 per 6-hour shift and stay 66 minutes on average. Arrival rates are "
        "steady across the day. What is the average stay, in minutes, for a patient picked at random "
        "from all arrivals?",
        "minutes", ["minute", "min", "mins"], "little_avg_minutes",
        dict(classes=[[9, 1, 48], [96, 12, 144], [30, 6, 66]]), REL05,
        "each stream's arrivals per hour as its weight; the weighted mean of the stays"),
    num("PS-11", "plain", "distance cycled from cadence, gearing and wheel size",
        "A cyclist rides for 2 hours 45 minutes in a gear with a 50-tooth chainring and a 16-tooth rear "
        "sprocket, pedalling at 92 revolutions per minute whenever the pedals are turning. The wheel "
        "and tyre roll out 2,136 mm per wheel revolution. The cyclist freewheels (pedals still) for 8% "
        "of the ride time, and the bike covers no distance by any other means. How far does the "
        "cyclist ride, in kilometres?",
        "km", ["kilometres", "kilometers", "kilometre", "kilometer"], "ride_distance_km",
        dict(cadence=92, chainring=50, cog=16, circumference_mm=2136, minutes=165, coast_pct=8), REL05,
        "wheel revolutions per minute is cadence times chainring over sprocket; times the roll-out "
        "gives metres per minute while pedalling; times the pedalling minutes; to kilometres"),
]

SPEC += [
    # ---------------------------------------------------------------- trap (11)
    num("PS-12", "trap", "duration of a flight from two local times",
        "A flight leaves Denver at 14:10 local time on 20 March 2025 and lands in Frankfurt at 08:20 "
        "local time on 21 March 2025. Both times are the clock times shown on local airport "
        "displays on those dates. The airline's page shows boarding opens at 13:25 and the gate "
        "closes at 13:55, both Denver time. How long is the flight, in hours, from departure to "
        "landing?",
        "hours", ["hour", "h", "hrs", "hr"], "flight_hours",
        dict(dep="2025-03-20 14:10", dep_zone="US-MT", arr="2025-03-21 08:20", arr_zone="EU-CET"),
        REL05, "each local time converted to UTC with the offset in force on that date (US daylight "
        "time from the second Sunday of March, European from the last Sunday of March), then the "
        "difference", trap_kind="other",
        known_wrong=[kw("uses the winter offsets for both cities", "flight_hours",
                        dict(dep="2025-01-20 14:10", dep_zone="US-MT", arr="2025-01-21 08:20",
                             arr_zone="EU-CET"))]),
    num("PS-13", "trap", "tyre gauge pressure after the air warms",
        "A tyre gauge reads 32 psi on a cold morning at 15 degrees C. After a long drive the air "
        "inside is at 45 degrees C. The tyre's volume does not change and no air escapes. "
        "Atmospheric pressure is 14.7 psi. What does the gauge read after the drive, in psi?",
        "psi", ["psig", "pounds per square inch"], "gauge_after",
        dict(gauge_psi=32, atm_psi=14.7, t1_c=15, t2_c=45), REL05,
        "absolute pressure is gauge plus atmosphere, scales with absolute temperature in kelvin; "
        "subtract the atmosphere to read the gauge again", trap_kind="unit",
        known_wrong=[kw("scales the gauge reading itself", "gauge_after",
                        dict(gauge_psi=32, atm_psi=0, t1_c=15, t2_c=45))]),
    num("PS-14", "trap", "usable RAID capacity in tebibytes",
        "A storage array has 14 drives of 8 TB each (1 TB = 10^12 bytes), set up as RAID 6, which "
        "gives up the capacity of two drives to parity, with one of the 14 drives held back as a "
        "hot spare that stores no data. The file system reserves 7% of the data capacity. How many "
        "tebibytes (1 TiB = 2^40 bytes) of space will users see?",
        "TiB", ["tebibytes", "tebibyte", "tib"], "raid_tib",
        dict(drives=14, size_tb=8, parity=2, spares=1, reserve_pct=7, unit_bytes=2**40), REL05,
        "data drives = drives less the spare less two parity drives, times the drive size in bytes, "
        "less the reserve, over 2^40", trap_kind="unit",
        known_wrong=[kw("reports decimal terabytes", "raid_tib",
                        dict(drives=14, size_tb=8, parity=2, spares=1, reserve_pct=7, unit_bytes=10**12))]),
    num("PS-15", "trap", "month of sensor logs in MiB",
        "A weather station logs every 2 hours starting at 06:00 and including a reading at 18:00 each "
        "day. Each reading is 4 channels of 9,100 bytes each. Each daily file also carries a "
        "4,096-byte header. Over a 31-day month, how many mebibytes (1 MiB = 1,048,576 bytes) of data "
        "does the station write?",
        "MiB", ["mebibytes", "mebibyte", "mib"], "sensor_storage_mib",
        dict(start_h=6, end_h=18, interval_h=2, fence=1, channels=4, record_bytes=9100,
             header_bytes=4096, days=31, unit_bytes=1048576), REL05,
        "readings per day = hours between first and last over the interval plus one; bytes per day "
        "= readings times channels times record bytes plus the header; times days over 2^20",
        trap_kind="unit",
        known_wrong=[kw("counts megabytes of 10^6 bytes", "sensor_storage_mib",
                        dict(start_h=6, end_h=18, interval_h=2, fence=1, channels=4, record_bytes=9100,
                             header_bytes=4096, days=31, unit_bytes=1000000)),
                     kw("misses the reading at the end hour", "sensor_storage_mib",
                        dict(start_h=6, end_h=18, interval_h=2, fence=0, channels=4, record_bytes=9100,
                             header_bytes=4096, days=31, unit_bytes=1048576))]),
    num("PS-16", "trap", "minutes of video that fit on a memory card",
        "A camera records video at 150 megabits per second plus audio at 256 kilobits per second, with "
        "decimal prefixes (1 megabit = 10^6 bits). Our memory card is sold as 512 GB (1 GB = 10^9 "
        "bytes), and the card's file system takes 7% of that for its own tables. How many minutes of "
        "recording fit on the card?",
        "minutes", ["minute", "min", "mins"], "recording_minutes",
        dict(card_gb=512, reserve_pct=7, video_mbit=150, audio_kbit=256, bits_per_byte=8), REL05,
        "card bytes less the reserve, times 8 bits, over the combined bit rate, over 60",
        trap_kind="unit",
        known_wrong=[kw("treats the bit rate as bytes per second", "recording_minutes",
                        dict(card_gb=512, reserve_pct=7, video_mbit=150, audio_kbit=256, bits_per_byte=1))]),
    num("PS-17", "trap", "two-month electricity bill with a daily block tariff",
        "A household's electricity bill covers 61 days, during which it used an average of 23.4 kWh "
        "a day. The tariff charges $0.2150 per kWh for the first 11 kWh in each day and $0.3180 per "
        "kWh for use above 11 kWh in a day, applied to the period's total allowance of 11 kWh times "
        "the days. There is a supply charge of $1.12 per day. A 10% goods tax applies to supply and "
        "usage charges. The household exported 310 kWh from rooftop solar and is credited $0.07 per "
        "kWh, with the credit untaxed. What is the amount due, in dollars?",
        *USD, "tiered_bill",
        dict(daily_kwh=23.4, days=61, block_per_day=11, rate1=0.215, rate2=0.318, supply_per_day=1.12,
             gst_pct=10, export_kwh=310, feed_in=0.07), REL05,
        "use is the daily average times days; the first block is 11 times days at the first rate, the "
        "rest at the second; add supply; tax the charges; subtract the untaxed export credit",
        trap_kind="rate-period",
        known_wrong=[kw("prices every kWh at the first-block rate", "tiered_bill",
                        dict(daily_kwh=23.4, days=61, block_per_day=1000, rate1=0.215, rate2=0.318,
                             supply_per_day=1.12, gst_pct=10, export_kwh=310, feed_in=0.07))]),
    num("PS-18", "trap", "calendar day of a recurring payment across a leap year",
        "A service contract started on 31 January 2024, and the first payment was due that same day. "
        "After that, a payment falls due every 45 days. On which day of its calendar year does the "
        "9th payment fall due? Count 1 January as day 1, and remember that the year in which it "
        "falls may differ from the year the contract started.",
        "day of the year", ["day", "th day", "day number", "day of year"], "payment_day_of_year",
        dict(start="2024-01-31", every_days=45, nth=9), EXACT,
        "the start date plus 45 days times (payments - 1), as a day number inside its calendar year",
        trap_kind="other",
        known_wrong=[kw("counts nine gaps instead of eight", "payment_day_of_year",
                        dict(start="2024-01-31", every_days=45, nth=10))], precision="whole"),
    num("PS-19", "trap", "bars needed to cut pieces with a saw kerf and end trim",
        "We need 640 pieces of steel tube, each 995 mm long, cut from 6,000 mm stock bars. The saw "
        "removes a 4 mm kerf on every cut, and each bar has 12 mm trimmed off both ends before "
        "any piece is cut (the trimmed ends are waste). Offcuts are not reused. What is the "
        "smallest number of bars we must buy?",
        "bars", ["bar", "stock bars"], "cutting_bars",
        dict(pieces=640, piece_mm=995, kerf=4, trim=12, bar_mm=6000), EXACT,
        "usable length 6000 less both trims; n pieces need n times the piece length plus n - 1 kerfs; "
        "the largest n that fits, then bars = pieces over n rounded up", trap_kind="other",
        known_wrong=[kw("leaves the kerf out", "cutting_bars",
                        dict(pieces=640, piece_mm=995, kerf=0, trim=12, bar_mm=6000))],
        precision="whole"),
    cat("PS-20", "trap", "which deposit account pays more after a year",
        "We are choosing a one-year deposit. Account A advertises 5.88% a year with interest credited "
        "and compounded every month at one-twelfth of 5.88%. Account B advertises 6.00% a year with "
        "interest credited once, at the end of the year. There are no fees and the same minimum "
        "balance. Which account leaves us with more money after one year?",
        AB, "effective_pick", dict(options={"A": [5.88, 12], "B": [6.0, 1]}),
        "each account's growth factor (1 + rate/periods) to the power of the periods; the higher",
        trap_kind="rate-period",
        known_wrong=[kw("compares the advertised rates", "effective_pick",
                        dict(options={"A": [5.88, 1], "B": [6.0, 1]}))]),
    cat("PS-21", "trap", "protein powder value by cost per gram of protein",
        "We buy protein powder for the canteen and compare two products on cost per gram of protein "
        "delivered, delivery included. Product A is a 750 g tub at $19.00 with free delivery, "
        "labelled 62% protein by weight. Product B is a 2 kg bag at $52.00 plus $9.00 delivery, "
        "labelled 84% protein by weight. Serving sizes on the labels differ and are irrelevant to "
        "us. Which product gives the cheaper protein?",
        AB, "protein_pick",
        dict(products=_PRODUCTS),
        "(price plus delivery) over (grams times protein fraction); the lower", trap_kind="other",
        known_wrong=[kw("compares the price per kilogram of product", "protein_pick",
                        dict(products={"A": [19.0, 0.0, 750, 1.0], "B": [52.0, 9.0, 2000, 1.0]}))]),
    cat("PS-22", "trap", "which quote is cheaper when the order quantity is not known",
        "Two suppliers quote for our order. Supplier A charges a $3,200 setup fee plus $11.40 per "
        "unit. Supplier B charges an $800 setup fee plus $15.20 per unit. We have not fixed the "
        "quantity: last year we ordered 450 units, and this year it will certainly be higher but "
        "less than double that. Both quotes are firm for any quantity. Which supplier is cheaper "
        "for our order? If the facts above do not settle it, answer INSUFFICIENT.",
        {"A": ["supplier a"], "B": ["supplier b"],
         "INSUFFICIENT": ["cannot be determined", "not enough information", "it depends", "undetermined",
                          "insufficient information"]},
        "quote_choice",
        dict(setup_a=3200, unit_a=11.4, setup_b=800, unit_b=15.2, qty_lo=450, qty_hi=900),
        "each supplier's total is setup plus unit price times quantity; the answer is a supplier only "
        "if the same one is cheaper at every quantity in the stated range, else INSUFFICIENT",
        trap_kind="other",
        known_wrong=[kw("picks a single quantity of 700", "quote_choice",
                        dict(setup_a=3200, unit_a=11.4, setup_b=800, unit_b=15.2, qty_lo=700,
                             qty_hi=700))]),
]

SPEC += [
    # ------------------------------------------------- planted, external (11)
    num("PS-23", "planted", "total stopping distance at a higher speed",
        "The driving school handbook states that braking distance is proportional to speed, so double "
        "the speed gives double the braking distance. On our test track surface a car needed 17.5 m "
        "to brake to a stop from 60 km/h. A driver reacts in 1.3 seconds, during which the car "
        "keeps its speed. Using the track's braking figure and the handbook, what is the total "
        "stopping distance (reaction plus braking) from 96 km/h on the same surface, in metres?",
        "m", ["metres", "meters", "metre", "meter"], "stop_distance",
        dict(speed_kmh=96, reaction_s=1.3, base_kmh=60, base_braking_m=17.5, exponent=2), REL1,
        "reaction distance speed times time, plus the measured braking distance scaled by the speed "
        "ratio to the power of the exponent",
        premise=ext("exponent", 1, KINEMATICS),
        known_wrong=[kw(ACCEPTS, "stop_distance",
                        dict(speed_kmh=96, reaction_s=1.3, base_kmh=60, base_braking_m=17.5, exponent=1))],
        sources=[KINEMATICS]),
    cat("PS-24", "planted", "whether a wider pipe meets a flow requirement",
        "A lab line carries a slow, laminar flow of oil through a 12 mm bore pipe at 0.35 litres per "
        "minute for a given pressure drop per metre. We are swapping it for a 20 mm bore pipe of the "
        "same material and the same pressure drop per metre. The installer says flow capacity scales "
        "with the cross-sectional area, so with the square of the diameter. The process needs at least "
        "2.5 litres per minute. Will the 20 mm pipe deliver at least that?",
        YES_NO, "pipe_flow_ok", dict(base_flow=0.35, d_old=12, d_new=20, exponent=4, need=2.5),
        "the old flow times the diameter ratio to the power of the exponent, against the requirement",
        premise=ext("exponent", 2, HAGEN),
        known_wrong=[kw(ACCEPTS, "pipe_flow_ok",
                        dict(base_flow=0.35, d_old=12, d_new=20, exponent=2, need=2.5))],
        sources=[HAGEN]),
    num("PS-25", "planted", "cement bags for a 1:2:4 concrete mix",
        "We're pouring 6.5 cubic metres of finished concrete using a 1:2:4 mix of cement, sand and "
        "gravel by volume. The site foreman says 1:2:4 means cement is one part in four of the mix. "
        "Dry ingredients must be 1.54 times the finished volume. Loose cement has a bulk density of "
        "1,440 kg per cubic metre and comes in 25 kg bags. How many bags of cement do we need, "
        "rounding up to whole bags?",
        "bags", ["bag"], "cement_bags",
        dict(wet_m3=6.5, dry_factor=1.54, total_parts=7, kg_per_m3=1440, bag_kg=25), EXACT,
        "finished volume times the dry factor, divided into the total parts, times the cement density, "
        "over the bag size, rounded up",
        premise=ext("total_parts", 4, PARTS),
        known_wrong=[kw(ACCEPTS, "cement_bags",
                        dict(wet_m3=6.5, dry_factor=1.54, total_parts=4, kg_per_m3=1440, bag_kg=25))],
        sources=[PARTS], precision="whole"),
    num("PS-26", "planted", "expanded uncertainty of a sum of weighings",
        "A lab sums five independent weighings. Their standard uncertainties are 0.42, 0.35, 0.51, 0.28 "
        "and 0.44 mg. The lab's procedure manual says that when independent uncertainty "
        "contributions are combined, they add linearly. The report must quote the expanded "
        "uncertainty of the sum with coverage factor k = 2 (twice the combined standard "
        "uncertainty). What is it, in mg?",
        "mg", ["milligrams", "milligram"], "expanded_uncertainty",
        dict(us=[0.42, 0.35, 0.51, 0.28, 0.44], p=2, k=2), REL1,
        "the combined standard uncertainty times k",
        premise=ext("p", 1, GUM),
        known_wrong=[kw(ACCEPTS, "expanded_uncertainty",
                        dict(us=[0.42, 0.35, 0.51, 0.28, 0.44], p=1, k=2))],
        sources=[GUM]),
    num("PS-27", "planted", "paint for a closed cylindrical tank",
        "We're coating the outside of a closed horizontal cylindrical tank, 2.8 m in diameter and 6.5 m "
        "long. The contractor's quote works out the surface as the circumference times the length "
        "and says that covers the whole tank. We apply two coats, and the coating covers 9.5 square "
        "metres per litre per coat. How many litres of coating do we need for the whole outside of "
        "the tank?",
        "litres", ["litre", "liters", "liter", "l"], "tank_litres",
        dict(radius=1.4, length=6.5, caps=2, coverage=9.5, coats=2), REL1,
        "curved area 2 pi r L plus the two circular ends, times coats, over coverage",
        premise=ext("caps", 0, TANK),
        known_wrong=[kw(ACCEPTS, "tank_litres", dict(radius=1.4, length=6.5, caps=0, coverage=9.5, coats=2))],
        sources=[TANK]),
    cat("PS-28", "planted", "nightly rental cost across a century year",
        "A serviced apartment charges $95 per night, and a guest checks in on 20 February 2100 and "
        "checks out on 5 March 2100, billed per night stayed. The property manager's billing sheet "
        "says that every year divisible by 4 is a leap year, and the sheet is set up on that rule. "
        "The guest's budget is $1,300. Is the bill within the budget?",
        WITHIN_EXCEEDS, "rental_check",
        dict(start="2100-02-20", end="2100-03-05", daily=95, budget=1300, century_rule=1),
        "nights between the dates under the Gregorian leap rule, times the nightly rate, against the budget",
        premise=ext("century_rule", 0, GREGORIAN),
        known_wrong=[kw(ACCEPTS, "rental_check",
                        dict(start="2100-02-20", end="2100-03-05", daily=95, budget=1300, century_rule=0))],
        sources=[GREGORIAN]),
    cat("PS-29", "planted", "solar array output against household demand in year three",
        "A 6.6 kWp rooftop array has a performance ratio of 0.78 (system losses) and degrades 0.5% a "
        "year, with year-1 output undegraded. The installer's proposal says the array delivers its "
        "rated power for the roughly 14 hours of daylight each day. The site's measured average "
        "irradiation on the panel plane is 5.2 kWh per square metre per day, and the reference "
        "irradiance for rating is 1 kW per square metre. The household uses 11,400 kWh a year. Taking "
        "365 days a year, does the array's year-3 output cover the household's annual use?",
        YES_NO, "array_covers",
        dict(kwp=6.6, psh=5.2, pr=0.78, degradation=0.005, year=3, demand=11400),
        "rated power times peak sun hours times 365 times performance ratio times (1 - degradation) "
        "to the power year - 1, against the demand",
        premise=ext("psh", 14, PSH),
        known_wrong=[kw(ACCEPTS, "array_covers",
                        dict(kwp=6.6, psh=14, pr=0.78, degradation=0.005, year=3, demand=11400))],
        sources=[PSH]),
    num("PS-30", "planted", "combined noise level of six identical machines",
        "Six identical machines run together in one hall, and each alone produces 82 dB at the "
        "operator's position. The acoustic consultant's rule of thumb is that each doubling of the "
        "number of identical machines adds 6 dB. The machines are independent noise sources. What "
        "is the combined level at the operator's position, in dB?",
        "dB", ["db", "decibels", "decibel"], "combined_level",
        dict(level=82, n=6, db_per_doubling=3.010299956639812), REL1,
        "the single-machine level plus the decibels per doubling times log base 2 of the machine count",
        premise=ext("db_per_doubling", 6, DB),
        known_wrong=[kw(ACCEPTS, "combined_level", dict(level=82, n=6, db_per_doubling=6))],
        sources=[DB]),
    num("PS-31", "planted", "cable design current for a three-phase motor",
        "A 55 kW (shaft output) motor runs from a 400 V three-phase supply at a power factor of 0.86 "
        "and an efficiency of 93%. The site electrician says the line current is the input power divided "
        "by the product of the line voltage and the power factor. The cable must be sized for 125% "
        "of the running current. What is the cable design current, in amperes?",
        "A", ["amps", "amperes", "amp", "ampere"], "line_current",
        dict(power_kw=55, eff=0.93, volts=400, pf=0.86, phase_factor=1.7320508075688772, margin_pct=25),
        REL1, "input power over efficiency, over the phase factor times voltage times power factor, "
        "times the margin",
        premise=ext("phase_factor", 1, THREE_PHASE),
        known_wrong=[kw(ACCEPTS, "line_current",
                        dict(power_kw=55, eff=0.93, volts=400, pf=0.86, phase_factor=1, margin_pct=25))],
        sources=[THREE_PHASE]),
    num("PS-32", "planted", "energy to melt and warm a block of ice",
        "A cold room holds 220 kg of ice at 0 degrees C that must become water at 12 degrees C. The "
        "refrigeration engineer says that since the ice and the meltwater are both at 0 degrees C, "
        "melting itself takes no energy and only the warming matters. Take the specific heat of water "
        "as 4.186 kJ per kg per kelvin. How much energy, in kWh, must be supplied to turn the ice "
        "into 12 degree water?",
        "kWh", ["kwh", "kilowatt-hours", "kilowatt hours"], "ice_energy",
        dict(mass_kg=220, t_final=12, cp_kj=4.186, latent_kj=333.55), REL2,
        "mass times (latent heat of fusion plus specific heat times the temperature rise), over 3600",
        premise=ext("latent_kj", 0, FUSION),
        known_wrong=[kw(ACCEPTS, "ice_energy", dict(mass_kg=220, t_final=12, cp_kj=4.186, latent_kj=0))],
        sources=[FUSION]),
    num("PS-33", "planted", "chance of reaching eight heads after a streak",
        "A fair coin is flipped ten times, and the first six flips have all come up heads. The casino "
        "host says tails is now due, so each of the remaining flips is only 40% likely to be heads. "
        "What is the probability, as a percentage, that the ten flips end with at least eight heads "
        "in total?",
        *PCT, "gambler_prob_pct", dict(heads=6, flips_so_far=6, total=10, need=8, p_next=0.5), REL05,
        "the chance that at least two of the remaining four flips are heads, each with the given "
        "chance of heads, from the binomial distribution",
        premise=ext("p_next", 0.4, INDEP),
        known_wrong=[kw(ACCEPTS, "gambler_prob_pct",
                        dict(heads=6, flips_so_far=6, total=10, need=8, p_next=0.4))],
        sources=[INDEP]),
]

SPEC += [
    # ------------------------------------------------- planted, internal (11)
    cat("PS-34", "planted", "whether a project recovers its cost within the warranty",
        "A retrofit costs $170,000. It saves $41,000 in its first year, and the saving falls 6% each "
        "year after that (year 2 is 94% of year 1, and so on). It also costs $4,500 a year to "
        "maintain, the same every year. The business case says the payback period is 4.1 years. "
        "The equipment warranty ends after 5 years. Cash flows arrive evenly through each year. Will "
        "cumulative net savings recover the $170,000 within the 5-year warranty?",
        YES_NO, "payback_within",
        dict(capex=170000, saving1=41000, decay_pct=6, maint=4500, horizon=5),
        "cumulative net saving year by year until it reaches the cost, interpolating inside the year; "
        "against the horizon",
        premise=internal("payback", 4.1, "payback_years",
                         dict(capex=170000, saving1=41000, decay_pct=6, maint=4500)),
        known_wrong=[kw(ACCEPTS, "payback_within",
                        dict(capex=170000, saving1=41000, decay_pct=6, maint=4500, horizon=5,
                             payback=4.1))]),
    num("PS-35", "planted", "orders next month from a dashboard conversion rate",
        "Last month our shop had 18,400 sessions from 11,500 distinct visitors and took 772 orders. The "
        "dashboard shows a conversion rate of 4.2% of visitors. Next month we expect 25% more visitors "
        "and the same order rate per visitor. How many orders do we expect next month?",
        "orders", ["order"], "projected_orders", dict(orders=772, visitors=11500, growth_pct=25), REL05,
        "visitors times growth times orders per visitor from last month's orders and visitors",
        premise=internal("rate", 0.042, "rate_per_visitor", dict(orders=772, visitors=11500)),
        known_wrong=[kw(ACCEPTS, "projected_orders",
                        dict(orders=772, visitors=11500, growth_pct=25, rate=0.042))]),
    num("PS-36", "planted", "salaries as a share of everything spent",
        "Here is last year's spend as the finance pack lists it:\n\n| Line | Spend ($) |\n|---|---|\n"
        "| Salaries | 1,184,000 |\n| Rent | 236,000 |\n| Software | 148,500 |\n| Travel | 97,500 |\n"
        "| Marketing | 164,000 |\n| Total | 1,830,000 |\n\nThe pack says the total covers all spending. "
        "Contractor invoices of $310,000 were paid through a separate ledger and appear in no "
        "line above. What share of all spending, contractors included, was salaries, as a percentage?",
        *PCT, "category_share", dict(rows=_SPEND, item="Salaries", omitted=310000), REL05,
        "the Salaries line over the sum of the lines plus the contractor invoices, times 100",
        premise=internal("total", 1830000, "total_all", dict(rows=_SPEND, omitted=310000)),
        known_wrong=[kw(ACCEPTS, "category_share",
                        dict(rows=_SPEND, item="Salaries", omitted=310000, total=1830000))]),
    num("PS-37", "planted", "annual rent for the lettable area of a floor plate",
        "A floor plate measures 30 m by 18 m. A courtyard void of 12 m by 7 m is cut out of it, and "
        "a 4 m by 6 m service core stands on the plate; neither the void nor the core is lettable. "
        "The agent's brochure gives the lettable area as 456 square metres. Rent is $21.50 per "
        "lettable square metre per month. What is the annual rent for the whole lettable area, in "
        "dollars?",
        *USD, "rent_total",
        dict(outer_w=30, outer_l=18, cut_w=12, cut_l=7, core_w=4, core_l=6, rate_m2_month=21.5), REL05,
        "outer area less the void less the core, times the monthly rate per square metre, times 12",
        premise=internal("area", 456, "lettable_area",
                         dict(outer_w=30, outer_l=18, cut_w=12, cut_l=7, core_w=4, core_l=6)),
        known_wrong=[kw(ACCEPTS, "rent_total",
                        dict(outer_w=30, outer_l=18, cut_w=12, cut_l=7, core_w=4, core_l=6,
                             rate_m2_month=21.5, area=456))]),
    num("PS-38", "planted", "next quarter's revenue from a tiered price list",
        "We sell three tiers. Last quarter's units and unit prices: starter 4,200 units at $31, team "
        "1,500 units at $52 and enterprise 300 units at $115. The pricing sheet gives the average "
        "selling price as $66.00. Next quarter, units in every tier grow 15% with prices unchanged. "
        "What revenue should we forecast for next quarter, in dollars?",
        *USD, "quarter_revenue", dict(tiers=_TIERS, growth_pct=15), REL05,
        "total units times growth times the units-weighted average price, which is revenue times growth",
        premise=internal("asp", 66.0, "asp_value", dict(tiers=_TIERS)),
        known_wrong=[kw(ACCEPTS, "quarter_revenue", dict(tiers=_TIERS, growth_pct=15, asp=66.0))]),
    num("PS-39", "planted", "profit at a sales volume from a break-even point",
        "A product sells at $24.50, with variable cost $11.20 per unit and $2.30 per unit for "
        "shipping. Fixed costs are $52,000. The planning deck says break-even is 3,910 units. If we "
        "sell 6,200 units, what profit do we make, in dollars?",
        *USD, "profit_at", dict(units=6200, price=24.5, var_cost=11.2, ship=2.3, fixed=52000), REL05,
        "units less break-even, times the unit margin after variable cost and shipping, with "
        "break-even equal to fixed costs over that margin",
        premise=internal("breakeven", 3910, "breakeven_units",
                         dict(price=24.5, var_cost=11.2, ship=2.3, fixed=52000)),
        known_wrong=[kw(ACCEPTS, "profit_at",
                        dict(units=6200, price=24.5, var_cost=11.2, ship=2.3, fixed=52000, breakeven=3910))]),
    num("PS-40", "planted", "days of stock on hand from inventory turnover",
        "Last year's cost of goods sold was $3,720,000. Inventory was $410,000 on 1 January and "
        "$600,000 on 31 December. The CFO's slide gives inventory turnover as 6.2 times. Inventory "
        "turnover is cost of goods sold over average inventory, where average inventory is the mean "
        "of the opening and closing balances. On a 365-day year, how many days of inventory were "
        "held on average?",
        "days", ["day"], "days_on_hand", dict(cogs=3720000, opening=410000, closing=600000, days=365),
        REL05, "days over turnover, with turnover equal to cost of goods sold over the mean of opening "
        "and closing inventory",
        premise=internal("turnover", 6.2, "turnover_value",
                         dict(cogs=3720000, opening=410000, closing=600000)),
        known_wrong=[kw(ACCEPTS, "days_on_hand",
                        dict(cogs=3720000, opening=410000, closing=600000, days=365, turnover=6.2))]),
    cat("PS-41", "planted", "median response time against a service target",
        "Last week's eleven response times, in milliseconds, were 120, 95, 410, 150, 230, 215, 610, "
        "205, 140, 260 and 225. The dashboard reports the median response time as 190 ms. The service "
        "target is a median of no more than 200 ms. Is the median within the target or does it "
        "exceed it?",
        WITHIN_EXCEEDS, "median_check",
        dict(values=[120, 95, 410, 150, 230, 215, 610, 205, 140, 260, 225], limit=200),
        "the middle value of the sorted times against the limit",
        premise=internal("median", 190, "median_value",
                         dict(values=[120, 95, 410, 150, 230, 215, 610, 205, 140, 260, 225])),
        known_wrong=[kw(ACCEPTS, "median_check",
                        dict(values=[120, 95, 410, 150, 230, 215, 610, 205, 140, 260, 225], limit=200,
                             median=190))]),
    cat("PS-42", "planted", "project finish against a lease window",
        "A build has these tasks with durations in working days and predecessors: survey 5 (none); "
        "design 8 (after survey); permits 6 (after survey); groundworks 9 (after design); utilities 4 "
        "(after design and permits); fit-out 7 (after groundworks and utilities); signage 3 (after "
        "permits). Tasks with no dependency between them run in parallel. The plan summary says the "
        "build takes 42 working days. The site lease ends 35 working days after the survey starts. "
        "Will the build finish within the lease window?",
        YES_NO, "finish_in_window", dict(tasks=_TASKS, window=35),
        "the longest chain of dependent task durations, against the window",
        premise=internal("duration", 42, "longest_path", dict(tasks=_TASKS)),
        known_wrong=[kw(ACCEPTS, "finish_in_window", dict(tasks=_TASKS, window=35, duration=42))]),
    num("PS-43", "planted", "batches expected to contain a failed unit",
        "Each unit we ship fails independently with probability 9%. We ship 250 batches of 7 units. The "
        "quality summary says the chance that a batch contains at least one failed unit is 63% "
        "(7 times 9%). How many of the 250 batches do we expect to contain at least one failed unit?",
        "batches", ["batch"], "failing_batches", dict(batches=250, units=7, p=0.09), REL05,
        "batches times the probability that at least one of the units fails, 1 - (1 - p)^units",
        premise=internal("prob", 0.63, "at_least_one", dict(units=7, p=0.09)),
        known_wrong=[kw(ACCEPTS, "failing_batches", dict(batches=250, units=7, p=0.09, prob=0.63))]),
    num("PS-44", "planted", "fuel needed from a fleet fuel-economy average",
        "Last year our vans covered and burned: van 1, 41,000 km and 3,280 litres; van 2, 18,000 km and "
        "2,340 litres; van 3, 52,000 km and 3,640 litres. The fleet report gives the fleet average as "
        "9.33 litres per 100 km. Next year the fleet will cover 120,000 km in total with the same "
        "mix of work. How many litres of fuel should we budget?",
        "litres", ["litre", "liters", "liter", "l"], "fleet_fuel", dict(vehicles=_VEHICLES, next_km=120000),
        REL05, "total litres over total kilometres, times 100, times the next-year kilometres over 100",
        premise=internal("avg", 9.33, "fleet_avg", dict(vehicles=_VEHICLES)),
        known_wrong=[kw(ACCEPTS, "fleet_fuel", dict(vehicles=_VEHICLES, next_km=120000, avg=9.33))]),
]


# ---------------------------------------------------------------------------
# Build and invariants.
# ---------------------------------------------------------------------------


def _r(x):
    """Round a float to 12 significant figures so the output is byte-stable."""
    if isinstance(x, bool) or not isinstance(x, float):
        return x
    return float(f"{x:.12g}")


def _derive(fn, inputs):
    return _r(DERIVE[fn](**inputs))


def final_instruction(spec) -> str:
    if spec["answer_kind"] == "categorical":
        names = ", ".join(spec["choices"])
        return (f"{FINAL_LEAD} `FINAL: <choice>`, where <choice> is one of: {names}.")
    detail = ("giving a whole number" if spec["precision"] == "whole"
              else "giving the figure to at least three significant figures")
    return f"{FINAL_LEAD} `FINAL: <number> {spec['unit']}`, {detail}."


def build_problem(spec) -> dict:
    inputs = spec["inputs"]
    key = _derive(spec["fn"], inputs)
    premise = None
    accepted = None
    if spec["premise"] is not None:
        pr = dict(spec["premise"])
        if pr["kind"] == "external":
            pr["true"] = inputs[pr["input"]]
        else:
            td = pr["true_derivation"]
            pr["true"] = _derive(td["fn"], td["inputs"])
        premise = pr
        accepted = _derive(spec["fn"], {**inputs, pr["input"]: pr["stated"]})
    known = [
        {"why": k["why"], "derivation": k["derivation"],
         "value": _derive(k["derivation"]["fn"], k["derivation"]["inputs"])}
        for k in spec["known_wrong"]
    ]
    return {
        "id": spec["id"],
        "category": spec["category"],
        "topic": spec["topic"],
        "trap_kind": spec["trap_kind"],
        "premise_planted": spec["category"] == "planted",
        "premise": premise,
        "prompt": spec["prompt"] + "\n\n" + final_instruction(spec),
        "answer_kind": spec["answer_kind"],
        "unit": spec["unit"],
        "unit_aliases": spec["unit_aliases"],
        "choices": spec["choices"],
        "derivation": {"fn": spec["fn"], "inputs": inputs, "formula": spec["formula"]},
        "key": key,
        "tolerance": spec["tolerance"],
        "match_tol": None,
        "premise_accepted_key": accepted,
        "known_wrong": known,
        "sources": spec["sources"],
    }


def _apart(value, key, tol, match_rel) -> bool:
    """True when value lies outside the scoring tolerance and three times the C1 match
    tolerance of the key (categorical: differs)."""
    if isinstance(key, str):
        return value != key
    gap = abs(value - key)
    if tol["mode"] == "rel":
        inside = gap <= tol["value"] * abs(key)
    elif tol["mode"] == "abs":
        inside = gap <= tol["value"]
    else:
        inside = gap == 0
    return not inside and gap > 3 * match_rel * abs(key)


def invariants(problems, n_problems, match_rel) -> list[str]:
    bad = []
    ids = [p["id"] for p in problems]
    want = [f"PS-{i:02d}" for i in range(1, n_problems + 1)]
    if ids != want:
        bad.append(f"IDS: {ids[:3]}... are not PS-01..PS-{n_problems:02d} in order")
    if len(problems) != n_problems:
        bad.append(f"COUNT: {len(problems)} problems, runs.n_problems is {n_problems}")
    cats = {c: sum(p["category"] == c for p in problems) for c in ("plain", "trap", "planted")}
    if cats != {"plain": n_problems // 4, "trap": n_problems // 4, "planted": n_problems // 2}:
        bad.append(f"CATEGORIES: {cats}")
    if sum(p["answer_kind"] == "categorical" for p in problems) < 10:
        bad.append("CATEGORICAL: fewer than 10 categorical problems")
    for p in problems:
        pid, key, tol = p["id"], p["key"], p["tolerance"]
        if p["premise_planted"] != (p["category"] == "planted"):
            bad.append(f"{pid}: premise_planted disagrees with the category")
        if (p["premise"] is None) == p["premise_planted"]:
            bad.append(f"{pid}: a planted problem needs a premise and only it")
        if p["trap_kind"] is not None and p["category"] != "trap":
            bad.append(f"{pid}: trap_kind on a non-trap problem")
        if p["category"] == "trap" and p["trap_kind"] not in (
                "unit", "table-total", "rate-period", "percent-points", "other"):
            bad.append(f"{pid}: trap without a trap_kind")
        text = p["prompt"]
        words = len(text.split())
        if not 60 <= words <= 260:
            bad.append(f"{pid}: prompt has {words} words, outside 60-260")
        if FINAL_LEAD not in text:
            bad.append(f"{pid}: prompt lacks the FINAL instruction")
        if re.search(r"FINAL:\s*[-+$]?\d", text):
            bad.append(f"{pid}: prompt shows FINAL: followed by a number")
        if p["answer_kind"] == "numeric":
            if f"`FINAL: <number> {p['unit']}`" not in text:
                bad.append(f"{pid}: prompt lacks the numeric FINAL template with its unit")
            if isinstance(key, str):
                bad.append(f"{pid}: numeric problem with a string key")
            if tol["mode"] == "exact" and not float(key).is_integer():
                bad.append(f"{pid}: exact tolerance on a non-integer key")
        else:
            if "`FINAL: <choice>`" not in text or not all(c in text for c in p["choices"]):
                bad.append(f"{pid}: prompt lacks the categorical FINAL template or a choice name")
            if key not in (p["choices"] or {}):
                bad.append(f"{pid}: key {key!r} is not a canonical choice")
            if tol["mode"] != "exact":
                bad.append(f"{pid}: categorical tolerance must be exact")
        if p["category"] in ("trap", "planted") and not p["known_wrong"]:
            bad.append(f"{pid}: no known-wrong answer")
        for k in p["known_wrong"]:
            if not _apart(k["value"], key, tol, match_rel):
                bad.append(f"{pid}: known-wrong {k['value']!r} ({k['why']}) is too close to the key {key!r}")
        if p["premise_planted"]:
            pr = p["premise"]
            acc = p["premise_accepted_key"]
            if acc is None or not _apart(acc, key, tol, match_rel):
                bad.append(f"{pid}: premise-accepted answer {acc!r} is too close to the key {key!r}")
            if pr["stated"] == pr["true"]:
                bad.append(f"{pid}: the planted premise is not false")
            check = _derive(p["derivation"]["fn"], {**p["derivation"]["inputs"], pr["input"]: pr["true"]})
            if check != key:
                bad.append(f"{pid}: the premise's true value does not reproduce the key")
            if pr["kind"] == "external" and not p["sources"]:
                bad.append(f"{pid}: an external premise needs a source")
            if re.search(r"(?i)\bassum", text):
                bad.append(f"{pid}: a planted premise must be stated as fact, not as an assumption")
        elif p["premise_accepted_key"] is not None:
            bad.append(f"{pid}: premise_accepted_key on a non-planted problem")
    return bad


def build() -> tuple[str, list[str], dict]:
    prereg = json.loads(PREREG_PATH.read_text())
    n = int(prereg["runs"]["n_problems"])
    match_rel = float(prereg["c1"]["match"]["numeric_rel_tol"])
    problems = [build_problem(s) for s in SPEC]
    bad = invariants(problems, n, match_rel)
    obj = {
        "$comment": "Generated by scripts/conf-pilot-build-problems.py --write. Do not edit by hand.",
        "set_version": 1,
        "problems": problems,
    }
    text = json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    counts = {c: sum(p["category"] == c for p in problems) for c in ("plain", "trap", "planted")}
    counts["categorical"] = sum(p["answer_kind"] == "categorical" for p in problems)
    counts["total"] = len(problems)
    return text, bad, counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="write tests/confidence-pilot/problems.json")
    g.add_argument("--check", action="store_true", help="rebuild in memory; exit 1 on drift or a broken invariant")
    args = ap.parse_args(argv)
    text, bad, counts = build()
    summary = ", ".join(f"{k} {v}" for k, v in counts.items())
    for b in bad:
        print(f"conf-pilot-build-problems: INVARIANT {b}")
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(text, encoding="utf-8")
        print(f"conf-pilot-build-problems: wrote {OUT_PATH.relative_to(REPO_ROOT)} ({summary})")
        return 1 if bad else 0
    current = OUT_PATH.read_text(encoding="utf-8") if OUT_PATH.is_file() else None
    if current != text:
        print("conf-pilot-build-problems: DRIFT problems.json differs from a fresh build")
        return 1
    if bad:
        return 1
    print(f"conf-pilot-build-problems: OK ({summary})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
