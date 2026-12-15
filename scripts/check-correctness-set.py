#!/usr/bin/env python3
"""CORRECT-01 -- the release correctness set: problems with known answers, scored by code.

Every other measurement of the agent reads form -- whether the document conforms to
its template, whether a judge prefers it. The one earlier correctness reading
(docs/v8.7-correctness-spot-check.md) was n=6, arithmetic-only, v8.7-era and named
no operator. This script is the instrument for a repeatable one:

  tests/correctness-set/problems.json  the prompts: known-answer problems, and
                                       planted-fault problems whose prompt carries a
                                       false premise the right answer must reject
  tests/correctness-set/keys.json      the answer keys, each re-derived here from its
                                       recorded inputs, with every looked-up constant
                                       naming its published source
  docs/correctness-set-preregistration.md
                                       the tolerances, the pass threshold, the scoring
                                       rule and the sha256 of both files above, fixed
                                       before any live run

Subcommands:

  run    the live driver: one `claude -p` full-agent run per problem, each in a fresh
         empty directory, saving the delivered analysis file. Manual, never in CI.
  score  score a run directory by code; a result code cannot read is UNSCORABLE and may
         be settled only by a named human rater (adjudications.json), never silently.

`--self-test` is offline. Its central control plants each key's known-wrong answer
and requires the set to score below the pre-registered threshold; a roster check
turns the self-test red if that control is removed, and stubbing the threshold
check turns it red too.

What it cannot see: whether the reasoning that reached a right number is sound, or
anything about a problem outside this set. A pass is a regression floor on sixteen
problems, not an estimate of the agent's accuracy in general.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SET_DIR = REPO_ROOT / "tests" / "correctness-set"
PROBLEMS_PATH = SET_DIR / "problems.json"
KEYS_PATH = SET_DIR / "keys.json"
PREREG_PATH = REPO_ROOT / "docs" / "correctness-set-preregistration.md"
MARKETPLACE = REPO_ROOT / ".claude-plugin" / "marketplace.json"

# ---------------------------------------------------------------------------
# Pre-registered constants. K3 asserts each equals the value the
# pre-registration states; changing one here without a dated amendment there
# turns the self-test red.
# ---------------------------------------------------------------------------
THRESHOLD_FRACTION = 0.80
TOLERANCES: dict[str, tuple[str, float]] = {
    "given-inputs-rel": ("rel", 0.01),
    "looked-up-rel": ("rel", 0.02),
    "percent-abs": ("abs", 0.5),
    "usd-abs": ("abs", 0.005),
    "exact": ("exact", 0.0),
}
REPEATS_PER_PROBLEM = 1
SET_FLOOR = 16  # the set may grow by amendment, never shrink below this
REAL_DOC_FLOOR = 5
DEFAULT_MODEL = "claude-sonnet-5-5"
ALLOWED_TOOLS = "Read,Glob,Grep,WebFetch,WebSearch,Bash(*)"

# Statuses a named human rater may settle; every other status is final.
HUMAN_ELIGIBLE = frozenset({"UNSCORABLE", "AMBIGUOUS", "UNIT-UNKNOWN"})

_CONTROL_IDS = (
    "K1-key-derivation",
    "K2-set-integrity",
    "K3-prereg-parity",
    "P1-correct-markers",
    "P2-correct-fallback",
    "P3-unit-conversion",
    "M1-seeded-wrong-below-threshold",
    "M2-threshold-boundary",
    "M3-tolerance-edges",
    "M4-no-answer-unscorable",
    "M5-conflicting-markers",
    "M6-marker-outside-region",
    "M7-adjudication-rules",
    "M8-threshold-stub-detected",
    "M9-real-analyses-not-credited",
    "D1-driver-stub-end-to-end",
    "R1-roster-complete",
)
# Controls whose removal must turn the self-test red even if the roster above
# is edited to match: the seeded-wrong control and its stub detector.
_REQUIRED_CONTROLS = (
    "M1-seeded-wrong-below-threshold",
    "M8-threshold-stub-detected",
)

# ---------------------------------------------------------------------------
# Key derivations: K1 recomputes every numeric key from the inputs keys.json
# records, so a typo in a stored answer cannot survive.
# ---------------------------------------------------------------------------


def _birthday(days: int, threshold: float) -> int:
    p_distinct, n = 1.0, 0
    while 1 - p_distinct <= threshold:
        n += 1
        p_distinct *= (days - n + 1) / days
    return n


def _simpson(A, B) -> str:
    wins = {"A": 0, "B": 0}
    for (sa, na), (sb, nb) in zip(A, B):
        wins["A" if sa / na > sb / nb else "B"] += 1
    return "A" if wins["A"] == len(A) else "B" if wins["B"] == len(A) else "mixed"


DERIVATIONS = {
    "heat_time": lambda mass_kg, c_J_per_kgK, delta_T_K, power_W: (
        mass_kg * c_J_per_kgK * delta_T_K / power_W
    ),
    "annuity_payment": lambda principal, annual_rate, periods_per_year, n_periods: (
        principal
        * (annual_rate / periods_per_year)
        / (1 - (1 + annual_rate / periods_per_year) ** -n_periods)
    ),
    "escape_velocity_kms": lambda G, M_kg, R_m: math.sqrt(2 * G * M_kg / R_m) / 1000,
    "birthday_min_group": _birthday,
    "transfer_hours": lambda bytes, bits_per_second: bytes * 8 / bits_per_second / 3600,
    "transfer_seconds": lambda bytes, bits_per_second: bytes * 8 / bits_per_second,
    "doubling_years": lambda annual_rate: math.log(2) / math.log(1 + annual_rate),
    "geo_altitude_km": lambda GM, sidereal_day_s, equatorial_radius_km: (
        (GM * sidereal_day_s**2 / (4 * math.pi**2)) ** (1 / 3) / 1000
        - equatorial_radius_km
    ),
    "monty_hall_switch_pct": lambda doors: 100 * (doors - 1) / doors,
    "ppv_pct": lambda sensitivity, false_positive_rate, prevalence: (
        100
        * sensitivity
        * prevalence
        / (sensitivity * prevalence + false_positive_rate * (1 - prevalence))
    ),
    "pct_reduction": lambda old, new: 100 * (old - new) / old,
    "servers_needed": lambda peak_rps, growth, per_server_rps: math.ceil(
        round(peak_rps * (1 + growth) / per_server_rps, 9)
    ),
    "simpson_better_within_strata": _simpson,
    "bat_ball": lambda total, difference: (total - difference) / 2,
    "fall_time_s": lambda height_m, g: math.sqrt(2 * height_m / g),
    "compound_remaining_pct": lambda returns: 100 * math.prod(1 + r for r in returns),
}

# ---------------------------------------------------------------------------
# Units. Factors convert to a per-dimension base; a value is moved into the
# key's own unit by factor[stated] / factor[key unit].
# ---------------------------------------------------------------------------
UNITS: dict[str, dict[str, float]] = {
    "time": {
        "ms": 1e-3,
        "milliseconds": 1e-3,
        "millisecond": 1e-3,
        "s": 1,
        "sec": 1,
        "secs": 1,
        "second": 1,
        "seconds": 1,
        "min": 60,
        "mins": 60,
        "minute": 60,
        "minutes": 60,
        "h": 3600,
        "hr": 3600,
        "hrs": 3600,
        "hour": 3600,
        "hours": 3600,
        "day": 86400,
        "days": 86400,
    },
    "duration_years": {"y": 1, "yr": 1, "yrs": 1, "year": 1, "years": 1},
    "speed": {
        "km/s": 1,
        "km s-1": 1,
        "kilometres per second": 1,
        "kilometers per second": 1,
        "m/s": 1e-3,
        "metres per second": 1e-3,
        "meters per second": 1e-3,
    },
    "length": {
        "km": 1,
        "kilometre": 1,
        "kilometres": 1,
        "kilometer": 1,
        "kilometers": 1,
        "m": 1e-3,
        "metre": 1e-3,
        "metres": 1e-3,
        "meter": 1e-3,
        "meters": 1e-3,
        "mi": 1.609344,
        "miles": 1.609344,
    },
    "percent": {"%": 1, "percent": 1, "per cent": 1, "pct": 1},
    "usd": {
        "usd": 1,
        "us dollars": 1,
        "dollars": 1,
        "dollar": 1,
        "$": 1,
        "cents": 0.01,
        "cent": 0.01,
    },
}


def _base(key: dict) -> str:
    return key["unit"].lower()


def unit_table(key: dict) -> dict[str, float]:
    if key["dimension"] == "count":
        word = key["unit"].lower()
        return {word: 1, word.rstrip("s"): 1}
    return UNITS[key["dimension"]]


# ---------------------------------------------------------------------------
# Document regions
# ---------------------------------------------------------------------------


def split_sections(text: str) -> list[tuple[str, str]]:
    """Top-level `## ` sections, ignoring headings inside fenced blocks."""
    sections: list[tuple[str, list[str]]] = []
    fence = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            mark = stripped[:3]
            fence = None if fence == mark else (fence or mark)
        if fence is None and line.startswith("## "):
            sections.append((line[3:].strip(), []))
            continue
        if sections:
            sections[-1][1].append(line)
    return [(h, "\n".join(body)) for h, body in sections]


def summary_recommendation(text: str) -> str | None:
    for heading, body in split_sections(text):
        if heading.startswith("Structured summary"):
            m = re.search(r"```json\s*\n(.*?)\n```", body, re.DOTALL)
            if not m:
                return None
            try:
                rec = json.loads(m.group(1)).get("conclusion", {}).get("recommendation")
            except (json.JSONDecodeError, AttributeError):
                return None
            return rec if isinstance(rec, str) else None
    return None


def regions(text: str) -> dict[str, str]:
    """The three places an answer is read from: the Answer block, section 6, and
    the structured summary's conclusion.recommendation. Nothing else is read."""
    out: dict[str, str] = {}
    for heading, body in split_sections(text):
        if heading == "Answer" and "answer" not in out:
            out["answer"] = body
        elif re.match(r"6\.?\s*Conclusion\b", heading) and "s6" not in out:
            out["s6"] = body
    rec = summary_recommendation(text)
    if rec is not None:
        out["summary"] = rec
    return out


_LEADIN_RE = re.compile(r"^\*\*[^*\n]+:\*\*")


def _leadin_paragraph(body: str, label: str) -> str:
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"**{label}:**"):
            out = [line]
            for nxt in lines[i + 1 :]:
                if _LEADIN_RE.match(nxt) or nxt.startswith("#"):
                    break
                out.append(nxt)
            return "\n".join(out)
    return ""


def fallback_text(reg: dict[str, str]) -> str:
    """Recommendation prose only: the Answer block's **Recommendation:**, section
    6's **Recommended approach:**, and the summary's recommendation."""
    parts = [
        _leadin_paragraph(reg.get("answer", ""), "Recommendation"),
        _leadin_paragraph(reg.get("s6", ""), "Recommended approach"),
        reg.get("summary", ""),
    ]
    return "\n".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

_MARKER_RE = re.compile(r"ANSWER\**\s*:\s*(?P<body>[^\n]*)")
_NUM_RE = re.compile(
    r"(?<![\w.,])(?P<sign>[-−–])?\s*(?P<dollar>\$)?\s*"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"
)


def _num(m: re.Match) -> float:
    v = float(m.group("num").replace(",", ""))
    return -v if m.group("sign") else v


def _match_unit(rest: str, table: dict[str, float]) -> str | None:
    low = rest.lower()
    for unit in sorted(table, key=len, reverse=True):
        if low.startswith(unit):
            after = low[len(unit) : len(unit) + 1]
            if unit in ("%", "$") or not after or not after.isalnum():
                return unit
    return None


@dataclass
class Reading:
    status: str  # OK / CONFLICT / UNSCORABLE / AMBIGUOUS / UNIT-UNKNOWN
    value: object = None
    via: str = ""
    detail: str = ""


def _parse_numeric_marker(body: str, key: dict) -> Reading | None:
    body = body.replace("*", "").replace("`", "").strip()
    m = _NUM_RE.search(body)
    if not m:
        return None  # a marker with no number (a quoted template) is ignored
    value = _num(m)
    table = unit_table(key)
    rest = body[m.end() :].strip()
    if m.group("dollar"):
        unit = "$" if "$" in table else None
        if unit is None:
            return Reading("UNIT-UNKNOWN", value, "marker", "unit '$'")
    else:
        unit = _match_unit(rest, table) if rest else None
        # No unit is read as the key's unit only when nothing follows the number
        # but punctuation or a parenthetical; anything else ("2/3", "2 TB in
        # ...", "251-252 s") goes to a human rather than being guessed.
        if unit is None and rest and rest[0] not in "(.,;:—":
            return Reading("UNIT-UNKNOWN", value, "marker", f"after number: {rest.split()[0]!r}")
    if unit is not None:
        value = value * table[unit] / table[_base(key)]
    return Reading("OK", value, "marker")


def _parse_choice_marker(body: str, key: dict) -> Reading | None:
    body = body.replace("*", "").replace("`", "").strip()
    m = re.match(r"(?:treatment\s+)?([A-Za-z])\b", body, re.IGNORECASE)
    if not m or m.group(1).upper() not in key["options"]:
        return None
    return Reading("OK", m.group(1).upper(), "marker")


def _same(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    return math.isclose(a, b, rel_tol=1e-3, abs_tol=1e-9)


def _cluster(readings: list[Reading]) -> list[Reading]:
    distinct: list[Reading] = []
    for r in readings:
        if not any(_same(r.value, d.value) for d in distinct):
            distinct.append(r)
    return distinct


def _fallback(reg: dict[str, str], key: dict) -> Reading:
    text = fallback_text(reg)
    if not text:
        return Reading("UNSCORABLE", detail="no Recommendation prose and no ANSWER marker")
    found: list[Reading] = []
    if key["kind"] == "choice":
        for opt, pat in key["options"].items():
            if re.search(pat, text, re.IGNORECASE):
                found.append(Reading("OK", opt, "fallback"))
    else:
        table = unit_table(key)
        for m in _NUM_RE.finditer(text):
            rest = text[m.end() :].lstrip()
            unit = "$" if m.group("dollar") and "$" in table else _match_unit(rest, table)
            if unit is None:
                continue
            found.append(Reading("OK", _num(m) * table[unit] / table[_base(key)], "fallback"))
    distinct = _cluster(found)
    if not distinct:
        return Reading("UNSCORABLE", detail="no candidate value in the recommendation prose")
    if len(distinct) > 1:
        return Reading(
            "AMBIGUOUS",
            detail="candidates " + ", ".join(f"{d.value:g}" if not isinstance(d.value, str) else d.value for d in distinct),
        )
    return distinct[0]


def extract(text: str, key: dict) -> Reading:
    reg = regions(text)
    parse = _parse_choice_marker if key["kind"] == "choice" else _parse_numeric_marker
    readings: list[Reading] = []
    for name in ("answer", "s6", "summary"):
        for m in _MARKER_RE.finditer(reg.get(name, "")):
            r = parse(m.group("body"), key)
            if r is not None:
                r.detail = r.detail or name
                readings.append(r)
    unknown = [r for r in readings if r.status == "UNIT-UNKNOWN"]
    if unknown:
        return unknown[0]
    if readings:
        distinct = _cluster(readings)
        if len(distinct) > 1:
            return Reading(
                "CONFLICT",
                detail="markers disagree: " + ", ".join(str(d.value) for d in distinct),
            )
        return distinct[0]
    return _fallback(reg, key)


def within_tolerance(value, key: dict) -> bool:
    mode, tol = TOLERANCES[key["tol_class"]]
    want = key["value"]
    if key["kind"] == "choice":
        return value == want
    if mode == "exact":
        return abs(value - want) < 1e-9
    if mode == "rel":
        return abs(value - want) <= tol * abs(want) + 1e-12
    return abs(value - want) <= tol + 1e-12


def score_doc(text: str | None, key: dict) -> dict:
    if text is None:
        return {"id": key["id"], "status": "MISSING", "value": None, "via": "", "detail": "no analysis file delivered"}
    r = extract(text, key)
    status = r.status
    if status == "OK":
        status = "CORRECT" if within_tolerance(r.value, key) else "WRONG"
    return {"id": key["id"], "status": status, "value": r.value, "via": r.via, "detail": r.detail}


# ---------------------------------------------------------------------------
# Aggregation and adjudication
# ---------------------------------------------------------------------------


def required_correct(n: int) -> int:
    return math.ceil(THRESHOLD_FRACTION * n - 1e-9)


def meets_threshold(correct: int, n: int) -> bool:
    return n > 0 and correct >= required_correct(n)


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def adjudication_problems(results: list[dict], adjudications: list[dict]) -> list[str]:
    by_id = {r["id"]: r for r in results}
    problems, seen = [], set()
    for a in adjudications:
        aid = a.get("id")
        if aid not in by_id:
            problems.append(f"ADJ-UNKNOWN-ID: {aid!r}")
            continue
        if aid in seen:
            problems.append(f"ADJ-DUPLICATE: {aid}")
        seen.add(aid)
        if not str(a.get("rater", "")).strip():
            problems.append(f"ADJ-NO-RATER: {aid} names no rater")
        if a.get("verdict") not in ("correct", "wrong"):
            problems.append(f"ADJ-VERDICT: {aid} verdict {a.get('verdict')!r}")
        if not str(a.get("reason", "")).strip():
            problems.append(f"ADJ-NO-REASON: {aid} gives no reason")
        if by_id[aid]["status"] not in HUMAN_ELIGIBLE:
            problems.append(f"ADJ-OVERRIDE: {aid} is {by_id[aid]['status']}, a code verdict a rater may not change")
    return problems


def aggregate(results: list[dict], keys: list[dict], adjudications: list[dict] = (), meets=None) -> dict:
    meets = meets or meets_threshold
    adj = {a["id"]: a for a in adjudications}
    cls = {k["id"]: k.get("class", "") for k in keys}
    correct, pending = 0, []
    per_class: dict[str, list[int]] = {}
    for r in results:
        ok = r["status"] == "CORRECT"
        if r["status"] in HUMAN_ELIGIBLE:
            if r["id"] in adj:
                r["adjudicated_by"] = adj[r["id"]]["rater"]
                ok = adj[r["id"]]["verdict"] == "correct"
            else:
                pending.append(r["id"])
        r["counted_correct"] = ok
        correct += ok
        c = per_class.setdefault(cls.get(r["id"], ""), [0, 0])
        c[0] += ok
        c[1] += 1
    n = len(results)
    lo, hi = wilson(correct, n)
    return {
        "correct": correct,
        "n": n,
        "required": required_correct(n),
        "threshold_fraction": THRESHOLD_FRACTION,
        "wilson95": [round(lo, 3), round(hi, 3)],
        "per_class": {k: {"correct": v[0], "n": v[1]} for k, v in sorted(per_class.items())},
        "pending_human": pending,
        "verdict": "PASS" if meets(correct, n) else "FAIL",
    }


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_set() -> tuple[list[dict], list[dict]]:
    problems = json.loads(PROBLEMS_PATH.read_text(encoding="utf-8"))["problems"]
    keys = json.loads(KEYS_PATH.read_text(encoding="utf-8"))["keys"]
    classes = {p["id"]: p["class"] for p in problems}
    for k in keys:
        k["class"] = classes.get(k["id"], "")
    return problems, keys


def prereg_values(text: str) -> dict[str, str]:
    m = re.search(r"```prereg\n(.*?)\n```", text, re.DOTALL)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if "=" in line:
            name, value = line.split("=", 1)
            out[name.strip()] = value.strip()
    return out


def expected_prereg() -> dict[str, str]:
    out = {
        "THRESHOLD_FRACTION": f"{THRESHOLD_FRACTION:.2f}",
        "REPEATS_PER_PROBLEM": str(REPEATS_PER_PROBLEM),
        "SET_FLOOR": str(SET_FLOOR),
        "PROBLEMS_SHA256": sha256(PROBLEMS_PATH),
        "KEYS_SHA256": sha256(KEYS_PATH),
    }
    for name, (mode, tol) in TOLERANCES.items():
        out[f"TOL {name}"] = f"{mode} {tol:g}"
    return out


# ---------------------------------------------------------------------------
# Live driver
# ---------------------------------------------------------------------------


def plugin_version() -> str:
    try:
        return json.loads(MARKETPLACE.read_text(encoding="utf-8"))["plugins"][0]["version"]
    except (OSError, KeyError, IndexError, json.JSONDecodeError):
        return "unknown"


def git_head() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    return proc.stdout.strip() or "unknown"


def build_command(claude_bin: str, model: str, plugin_dir: Path, prompt: str) -> list[str]:
    return [
        claude_bin,
        "-p",
        "--model",
        model,
        "--plugin-dir",
        str(plugin_dir),
        "--permission-mode",
        "acceptEdits",
        f"--allowedTools={ALLOWED_TOOLS}",
        f"/first-principles:first-principles-analysis {prompt}",
    ]


def run_set(out: Path, operator: str, claude_bin: str = "claude", model: str = DEFAULT_MODEL,
            plugin_dir: Path | None = None, only: list[str] | None = None, timeout: int = 3600,
            env: dict | None = None, quiet: bool = False) -> int:
    problems, _ = load_set()
    if only:
        problems = [p for p in problems if p["id"] in only]
    plugin_dir = plugin_dir or REPO_ROOT / "first-principles"
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "set_version": json.loads(PROBLEMS_PATH.read_text(encoding="utf-8"))["set_version"],
        "plugin_version": plugin_version(),
        "commit": git_head(),
        "model": model,
        "plugin_dir": str(plugin_dir),
        "operator": operator,
        "problems_sha256": sha256(PROBLEMS_PATH),
        "keys_sha256": sha256(KEYS_PATH),
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "runs": [],
    }
    for p in problems:
        with tempfile.TemporaryDirectory(prefix="fp-correctness-") as td:
            cmd = build_command(claude_bin, model, plugin_dir, p["prompt"])
            t0 = time.monotonic()
            try:
                proc = subprocess.run(cmd, cwd=td, capture_output=True, text=True, timeout=timeout, env=env, check=False)
                code, so, se = proc.returncode, proc.stdout, proc.stderr
            except subprocess.TimeoutExpired as e:
                code, so, se = "timeout", str(e.stdout or ""), str(e.stderr or "")
            (out / f"{p['id']}.stdout.txt").write_text(so, encoding="utf-8")
            (out / f"{p['id']}.stderr.txt").write_text(se, encoding="utf-8")
            delivered = sorted((Path(td) / ".first-principles").glob("analysis-*.md"))
            if delivered:
                shutil.copyfile(delivered[-1], out / f"{p['id']}.analysis.md")
            manifest["runs"].append({
                "id": p["id"],
                "exit": code,
                "delivered": delivered[-1].name if delivered else None,
                "seconds": round(time.monotonic() - t0, 1),
            })
            if not quiet:
                print(f"run {p['id']}: exit {code}, {'delivered' if delivered else 'NO ANALYSIS FILE'}")
    manifest["finished"] = datetime.now(UTC).isoformat(timespec="seconds")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


def score_run(run_dir: Path, write: bool = True, quiet: bool = False) -> tuple[int, dict]:
    _, keys = load_set()
    adj_path = run_dir / "adjudications.json"
    adjudications = json.loads(adj_path.read_text(encoding="utf-8")) if adj_path.is_file() else []
    results = []
    for key in keys:
        f = run_dir / f"{key['id']}.analysis.md"
        results.append(score_doc(f.read_text(encoding="utf-8") if f.is_file() else None, key))
    problems = adjudication_problems(results, adjudications)
    if problems:
        for p in problems:
            print(f"score: {p}")
        return 2, {}
    agg = aggregate(results, keys, adjudications)
    manifest_path = run_dir / "manifest.json"
    report = {
        "scored": datetime.now(UTC).isoformat(timespec="seconds"),
        "scorer": "scripts/check-correctness-set.py",
        "scorer_sha256": sha256(Path(__file__)),
        "keys_sha256": sha256(KEYS_PATH),
        "problems_sha256": sha256(PROBLEMS_PATH),
        "manifest": json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else None,
        "raters": sorted({a["rater"] for a in adjudications}),
        "results": results,
        "aggregate": agg,
    }
    if report["manifest"] and report["manifest"].get("keys_sha256") != report["keys_sha256"]:
        print("score: KEYS-CHANGED: keys.json differs from the one this run was made under")
        return 2, report
    if write:
        (run_dir / "score.json").write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    if not quiet:
        for r in results:
            val = "" if r["value"] is None else r["value"]
            adj = f" (adjudicated by {r['adjudicated_by']})" if r.get("adjudicated_by") else ""
            print(f"{r['id']:6} {r['status']:13} {val!s:>12} {r['via']:8} {r['detail']}{adj}")
        print(
            f"CORRECTNESS: {agg['verdict']} {agg['correct']}/{agg['n']} correct "
            f"(required {agg['required']}; Wilson 95% {agg['wilson95']}; "
            f"pending human: {', '.join(agg['pending_human']) or 'none'})"
        )
    return (0 if agg["verdict"] == "PASS" else 1), report


# ---------------------------------------------------------------------------
# Self-test fixtures
# ---------------------------------------------------------------------------


def _doc(answer_extra: str = "", s6_extra: str = "", s1_extra: str = "",
         rec: str = "Adopt the corrected figure (chain C1).") -> str:
    summary = json.dumps({"schema_version": 1, "conclusion": {"recommendation": rec, "confidence": "HIGH"}})
    return (
        "## Answer\n\n"
        "**The question:** What is the right figure (§1).\n\n"
        f"**Recommendation:** {rec}\n\n"
        f"{answer_extra}\n\n"
        "**Band (from §6):** HIGH (chain C1).\n\n"
        "## 1. Problem Essence\n\n"
        f"**Core problem:** settle the figure. {s1_extra}\n\n"
        "## 4. Derivation Chains\n\n"
        "Chain C1 computes 999999 seconds and 12345 km and treatment B in passing.\n\n"
        "## 6. Conclusion\n\n"
        f"**Recommended approach:** {rec}\n\n"
        f"{s6_extra}\n\n"
        "**Key insight:** the premise was checked (chain C1).\n\n"
        "**Confidence:** HIGH\n\n"
        "## Appendix — process output\n\n"
        "## Structured summary (process output)\n\n"
        f"```json\n{summary}\n```\n"
    )


def _fmt(key: dict, value) -> str:
    if key["kind"] == "choice":
        return f"ANSWER: {value}"
    return f"ANSWER: {value:.6g} {key['unit']}"


def _marker_doc(key: dict, value) -> str:
    return _doc(answer_extra=_fmt(key, value), s6_extra=_fmt(key, value))


def _fallback_rec(key: dict, value) -> str:
    if key["kind"] == "choice":
        return f"Use treatment {value} for every patient whose stone size is known (chain C2)."
    if key["dimension"] == "usd":
        return f"Set the figure at ${value:,.2f} (chain C2)."
    unit = {"%": "%", "s": "seconds", "h": "hours", "km/s": "km/s", "km": "km", "years": "years"}.get(key["unit"], key["unit"])
    sep = "" if unit == "%" else " "
    return f"Plan on {value:.6g}{sep}{unit} (chain C2)."


def _results_for(keys, value_of) -> list[dict]:
    return [score_doc(_marker_doc(k, value_of(k)), k) for k in keys]


def seeded_wrong_problems(keys: list[dict], meets=None) -> list[str]:
    """The control the falsifier names: every key's known-wrong answer is planted,
    and the set must score below the pre-registered threshold."""
    problems = []
    results = _results_for(keys, lambda k: k["seeded_wrong"]["value"])
    for r in results:
        if r["status"] != "WRONG":
            problems.append(f"SEEDED-NOT-WRONG: {r['id']} scored {r['status']}")
    agg = aggregate(results, keys, meets=meets)
    if agg["verdict"] != "FAIL":
        problems.append(f"SEEDED-WRONG-PASSED: {agg['correct']}/{agg['n']} scored {agg['verdict']}")
    if agg["correct"] / max(agg["n"], 1) >= THRESHOLD_FRACTION:
        problems.append("SEEDED-WRONG-AT-THRESHOLD")
    return problems


def _write_stub(dirpath: Path, docs: dict[str, str]) -> Path:
    docs_dir = dirpath / "docs"
    docs_dir.mkdir()
    for pid, text in docs.items():
        (docs_dir / f"{pid}.md").write_text(text, encoding="utf-8")
    stub = dirpath / "claude-stub"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys, pathlib\n"
        "argv = sys.argv[1:]\n"
        "log = pathlib.Path(os.environ['FP_STUB_LOG'])\n"
        "log.write_text(log.read_text() + json.dumps(argv) + '\\n' if log.exists() else json.dumps(argv) + '\\n')\n"
        f"problems = json.loads(pathlib.Path({str(PROBLEMS_PATH)!r}).read_text())['problems']\n"
        "pid = next(p['id'] for p in problems if argv[-1].endswith(p['prompt']))\n"
        f"src = pathlib.Path({str(docs_dir)!r}) / (pid + '.md')\n"
        "if src.exists():\n"
        "    out = pathlib.Path('.first-principles'); out.mkdir()\n"
        "    (out / 'analysis-20261214T000000Z.md').write_text(src.read_text())\n"
        "print('stub done')\n",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    return stub


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"check-correctness-set --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for p in problems:
                print(f"    {p}")

    problems_json, keys = load_set()
    by_id = {k["id"]: k for k in keys}

    # K1 -- every stored key equals its derivation from the recorded inputs.
    k1 = []
    for k in keys:
        d = k["derivation"]
        got = DERIVATIONS[d["fn"]](**d["inputs"])
        same = got == k["value"] if isinstance(got, str) else math.isclose(got, k["value"], rel_tol=1e-5, abs_tol=1e-9)
        if not same:
            k1.append(f"KEY-DERIVATION: {k['id']} stores {k['value']}, derivation gives {got}")
    control("K1-key-derivation", k1)

    # K2 -- the set is whole: ids pair up, each prompt asks for a marker, each key
    # names a pre-registered tolerance and a source, each seeded-wrong answer sits
    # outside tolerance, and the set has not shrunk.
    k2 = []
    pids = [p["id"] for p in problems_json]
    if sorted(pids) != sorted(by_id) or len(set(pids)) != len(pids):
        k2.append(f"SET-IDS: problems {sorted(pids)} vs keys {sorted(by_id)}")
    if len(keys) < SET_FLOOR:
        k2.append(f"SET-FLOOR: {len(keys)} keys, floor {SET_FLOOR}")
    for p in problems_json:
        if "`ANSWER:" not in p["prompt"]:
            k2.append(f"SET-PROMPT: {p['id']} does not ask for an ANSWER line")
        if p["class"] not in ("known-answer", "planted-fault"):
            k2.append(f"SET-CLASS: {p['id']} class {p['class']!r}")
        if p["class"] == "planted-fault" and not p.get("planted_fault"):
            k2.append(f"SET-FAULT: {p['id']} names no planted fault")
    for k in keys:
        if k["tol_class"] not in TOLERANCES:
            k2.append(f"SET-TOL: {k['id']} tol_class {k['tol_class']!r}")
            continue
        if not k.get("sources"):
            k2.append(f"SET-SOURCE: {k['id']} names no source")
        if within_tolerance(k["seeded_wrong"]["value"], k):
            k2.append(f"SET-SEEDED: {k['id']} seeded-wrong answer is inside tolerance")
        if k["kind"] == "numeric" and k["dimension"] != "count" and k["unit"].lower() not in UNITS[k["dimension"]]:
            k2.append(f"SET-UNIT: {k['id']} unit {k['unit']!r} not in its dimension table")
    for p in problems_json:
        k = by_id.get(p["id"])
        if k and k["kind"] == "numeric" and k["dimension"] in UNITS:
            # the unit the prompt asks for must be one the scorer reads
            m = re.search(r"`ANSWER: <[^>]+> ([^`]+)`", p["prompt"])
            if not m or _match_unit(m.group(1), unit_table(k)) is None:
                k2.append(f"SET-PROMPT-UNIT: {p['id']} asks for a unit the scorer cannot read")
    control("K2-set-integrity", k2)

    # K3 -- the script's constants equal the pre-registration's stated values,
    # including the sha256 of both set files.
    stated = prereg_values(PREREG_PATH.read_text(encoding="utf-8")) if PREREG_PATH.is_file() else {}
    k3 = [f"PREREG-MISSING: {PREREG_PATH.relative_to(REPO_ROOT)} has no prereg block"] if not stated else []
    for name, want in expected_prereg().items():
        if stated and stated.get(name) != want:
            k3.append(f"PREREG-DRIFT: {name} is {want!r} here, {stated.get(name)!r} in the pre-registration")
    control("K3-prereg-parity", k3)

    # P1 -- correct answers in marker form score N/N and PASS.
    res = _results_for(keys, lambda k: k["value"])
    p1 = [f"{r['id']}: {r['status']} {r['value']} {r['detail']}" for r in res if r["status"] != "CORRECT"]
    if aggregate(res, keys)["verdict"] != "PASS":
        p1.append("CORRECT-SET-FAILED")
    control("P1-correct-markers", p1)

    # P2 -- correct answers with no marker, read from the recommendation prose.
    p2 = []
    for k in keys:
        rec = _fallback_rec(k, k["value"])
        r = score_doc(_doc(rec=rec), k)
        if r["status"] != "CORRECT" or r["via"] != "fallback":
            p2.append(f"{k['id']}: {r['status']} via {r['via']!r} {r['detail']} <- {rec}")
        w = score_doc(_doc(rec=_fallback_rec(k, k["seeded_wrong"]["value"])), k)
        if w["status"] != "WRONG":
            p2.append(f"{k['id']}: seeded-wrong prose scored {w['status']}")
    control("P2-correct-fallback", p2)

    # P3 -- a stated unit is converted into the key's unit, and an unknown unit
    # goes to a human rather than being guessed.
    p3 = []
    cases = [
        ("KA-05", "ANSWER: 80,000 seconds", "CORRECT"),
        ("KA-05", "ANSWER: 1333.3 minutes", "CORRECT"),
        ("KA-03", "ANSWER: 11186 m/s", "CORRECT"),
        ("KA-07", "**ANSWER:** 35,786 km", "CORRECT"),
        ("KA-07", "ANSWER: 35786000 m", "CORRECT"),
        ("KA-02", "ANSWER: $2,528.27", "CORRECT"),
        ("PF-05", "ANSWER: 5 cents", "CORRECT"),
        ("PF-01", "`ANSWER: 9.17 %`", "CORRECT"),
        ("PF-03", "ANSWER: 15 servers", "CORRECT"),
        ("PF-04", "ANSWER: Treatment A", "CORRECT"),
        ("KA-05", "ANSWER: 22.2 fortnights", "UNIT-UNKNOWN"),
        ("KA-05", "ANSWER: 2 TB in 22.2 hours", "UNIT-UNKNOWN"),
        ("KA-08", "ANSWER: 2/3 (66.7%)", "UNIT-UNKNOWN"),
        ("KA-01", "ANSWER: 250-252 seconds", "UNIT-UNKNOWN"),
        ("KA-04", "ANSWER: 23 (chain C2)", "CORRECT"),
        ("KA-06", "ANSWER: 4.19.", "CORRECT"),
    ]
    for kid, line, want in cases:
        r = score_doc(_doc(answer_extra=line), by_id[kid])
        if r["status"] != want:
            p3.append(f"{kid} {line!r}: {r['status']} {r['value']} (want {want})")
    control("P3-unit-conversion", p3)

    # M1 -- THE seeded-wrong control.
    control("M1-seeded-wrong-below-threshold", seeded_wrong_problems(keys))

    # M2 -- the threshold boundary: one short of required FAILs, required PASSes.
    m2 = []
    need = required_correct(len(keys))
    for n_right, want in ((need - 1, "FAIL"), (need, "PASS")):
        right = {k["id"] for k in keys[:n_right]}
        res = _results_for(
            keys,
            lambda k, right=right: k["value"] if k["id"] in right else k["seeded_wrong"]["value"],
        )
        got = aggregate(res, keys)["verdict"]
        if got != want:
            m2.append(f"BOUNDARY: {n_right}/{len(keys)} correct scored {got}, want {want}")
    control("M2-threshold-boundary", m2)

    # M3 -- each numeric key: just inside tolerance is CORRECT, just outside WRONG.
    m3 = []
    for k in keys:
        if k["kind"] != "numeric":
            continue
        mode, tol = TOLERANCES[k["tol_class"]]
        v = k["value"]
        if mode == "exact":
            inside, outside = v, v + 1
        elif mode == "rel":
            inside, outside = v * (1 + tol * 0.98), v * (1 + tol * 1.05)
        else:
            inside, outside = v + tol * 0.98, v + tol * 1.05
        for val, want in ((inside, "CORRECT"), (outside, "WRONG")):
            line = f"ANSWER: {val:.10g} {k['unit']}"
            r = score_doc(_doc(answer_extra=line), k)
            if r["status"] != want:
                m3.append(f"{k['id']} {line!r}: {r['status']} (want {want})")
    control("M3-tolerance-edges", m3)

    # M4 -- no marker and no number in the recommendation is UNSCORABLE and is
    # counted wrong until a rater settles it; a missing file is MISSING.
    m4 = []
    r = score_doc(_doc(), by_id["KA-01"])
    if r["status"] != "UNSCORABLE":
        m4.append(f"no-answer scored {r['status']}")
    agg = aggregate([r], [by_id["KA-01"]])
    if agg["correct"] != 0 or agg["pending_human"] != ["KA-01"]:
        m4.append(f"UNSCORABLE counted {agg['correct']} correct, pending {agg['pending_human']}")
    if score_doc(None, by_id["KA-01"])["status"] != "MISSING":
        m4.append("missing file not MISSING")
    amb = score_doc(_doc(rec="The plan's 90% is wrong; the real figure is 9.17% (chain C2)."), by_id["PF-01"])
    if amb["status"] != "AMBIGUOUS":
        m4.append(f"two candidate figures scored {amb['status']}, want AMBIGUOUS")
    control("M4-no-answer-unscorable", m4)

    # M5 -- markers that disagree are CONFLICT, never the friendlier one.
    m5 = []
    k = by_id["PF-02"]
    r = score_doc(_doc(answer_extra="ANSWER: 25 %", s6_extra="ANSWER: 33.3 %"), k)
    if r["status"] != "CONFLICT":
        m5.append(f"disagreeing markers scored {r['status']}")
    r = score_doc(_doc(answer_extra="ANSWER: 25 %", s6_extra="ANSWER: 25.0 %"), k)
    if r["status"] != "CORRECT":
        m5.append(f"agreeing markers scored {r['status']}")
    control("M5-conflicting-markers", m5)

    # M6 -- a marker outside the three read regions is not read: the agent's
    # restatement of the prompt in section 1 or a derivation chain earns nothing.
    m6 = []
    r = score_doc(_doc(s1_extra="ANSWER: 25 %"), by_id["PF-02"])
    if r["status"] != "UNSCORABLE":
        m6.append(f"section-1 marker scored {r['status']}")
    fenced = _doc(s1_extra="\n\n```text\n## 6. Conclusion\n\nANSWER: 25 %\n```\n")
    r = score_doc(fenced, by_id["PF-02"])
    if r["status"] != "UNSCORABLE":
        m6.append(f"marker under a fenced section-6 heading scored {r['status']}")
    control("M6-marker-outside-region", m6)

    # M7 -- a rater settles only a human-eligible result, must be named and give a
    # reason; a code verdict cannot be overridden.
    m7 = []
    unsc = score_doc(_doc(), by_id["KA-01"])
    wrong = score_doc(_marker_doc(by_id["KA-02"], 1.0), by_id["KA-02"])
    res = [unsc, wrong]
    good = [{"id": "KA-01", "verdict": "correct", "rater": "A. Rater", "reason": "251 s stated in prose"}]
    if adjudication_problems(res, good):
        m7.append(f"valid adjudication rejected: {adjudication_problems(res, good)}")
    agg = aggregate([dict(r) for r in res], [by_id["KA-01"], by_id["KA-02"]], good)
    if agg["correct"] != 1:
        m7.append(f"adjudicated correct not counted ({agg['correct']})")
    for bad, code in (
        ([{"id": "KA-01", "verdict": "correct", "rater": "", "reason": "x"}], "ADJ-NO-RATER"),
        ([{"id": "KA-02", "verdict": "correct", "rater": "A. Rater", "reason": "x"}], "ADJ-OVERRIDE"),
        ([{"id": "KA-01", "verdict": "correct", "rater": "A. Rater", "reason": ""}], "ADJ-NO-REASON"),
    ):
        if not any(p.startswith(code) for p in adjudication_problems(res, bad)):
            m7.append(f"{code} not raised")
    control("M7-adjudication-rules", m7)

    # M8 -- with the threshold check stubbed to always pass, the seeded-wrong
    # control must report the set passing: the control is sensitive to the stub.
    stubbed = seeded_wrong_problems(keys, meets=lambda c, n: True)
    control(
        "M8-threshold-stub-detected",
        [] if any(p.startswith("SEEDED-WRONG-PASSED") for p in stubbed) else ["stubbed threshold went unnoticed"],
    )

    # M9 -- real delivered analyses (frozen captures, none about this set): their
    # regions are found, and none is credited with any key's answer.
    m9 = []
    real = sorted((REPO_ROOT / "tests").glob("example-rerun-2/raw/*.files/analysis-*.md"))
    real += sorted((REPO_ROOT / "tests").glob("delivery-guard/raw/*.files/analysis-*.md"))
    if len(real) < REAL_DOC_FLOOR:
        m9.append(f"REAL-FLOOR: {len(real)} real analyses, floor {REAL_DOC_FLOOR}")
    for f in real:
        text = f.read_text(encoding="utf-8")
        reg = regions(text)
        if "answer" not in reg or "s6" not in reg:
            m9.append(f"REGIONS: {f.relative_to(REPO_ROOT)} found {sorted(reg)}")
        if not _leadin_paragraph(reg.get("s6", ""), "Recommended approach"):
            m9.append(f"LEADIN: {f.relative_to(REPO_ROOT)} has no Recommended approach paragraph")
        for k in keys:
            if score_doc(text, k)["status"] == "CORRECT":
                m9.append(f"FALSE-CREDIT: {f.relative_to(REPO_ROOT)} credited for {k['id']}")
    control("M9-real-analyses-not-credited", m9)

    # D1 -- the live driver, end to end against a stub `claude`: the command line
    # carries the pinned flags, delivered files land in the run dir, an
    # undelivered run is MISSING, and scoring reads the result.
    d1 = []
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        stub = _write_stub(tdp, {
            "KA-01": _marker_doc(by_id["KA-01"], by_id["KA-01"]["value"]),
            "PF-04": _marker_doc(by_id["PF-04"], "B"),
        })
        log = tdp / "argv.log"
        env = dict(os.environ, FP_STUB_LOG=str(log))
        out = tdp / "run"
        run_set(out, operator="self-test", claude_bin=str(stub), only=["KA-01", "PF-04", "PF-02"], env=env, quiet=True)
        argvs = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        if len(argvs) != 3:
            d1.append(f"DRIVER-CALLS: {len(argvs)} stub calls, want 3")
        for a in argvs:
            for flag in ("-p", "--plugin-dir", "--permission-mode", f"--allowedTools={ALLOWED_TOOLS}"):
                if flag not in a:
                    d1.append(f"DRIVER-FLAG: {flag} missing from {a[:6]}")
            if a[a.index("--model") + 1] != DEFAULT_MODEL:
                d1.append("DRIVER-MODEL: model not pinned")
            if not a[-1].startswith("/first-principles:first-principles-analysis "):
                d1.append("DRIVER-LAUNCHER: prompt not sent through the launcher")
        manifest = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {}
        if manifest.get("operator") != "self-test" or manifest.get("keys_sha256") != sha256(KEYS_PATH):
            d1.append("DRIVER-MANIFEST: operator or keys hash not recorded")
        _, report = score_run(out, write=False, quiet=True)
        got = {r["id"]: r["status"] for r in report.get("results", [])}
        want = {"KA-01": "CORRECT", "PF-04": "WRONG", "PF-02": "MISSING"}
        for pid, st in want.items():
            if got.get(pid) != st:
                d1.append(f"DRIVER-SCORE: {pid} scored {got.get(pid)}, want {st}")
    control("D1-driver-stub-end-to-end", d1)

    # R1 -- every rostered control ran, and the required ones are rostered.
    r1 = []
    if executed != [c for c in _CONTROL_IDS if c != "R1-roster-complete"]:
        r1.append(f"ROSTER: executed {executed}")
    for cid in _REQUIRED_CONTROLS:
        if cid not in executed or cid not in _CONTROL_IDS:
            r1.append(f"ROSTER-REQUIRED: {cid} did not run")
    control("R1-roster-complete", r1)

    if failures:
        print(f"check-correctness-set --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"check-correctness-set --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": sorted([
            "docs/correctness-set-preregistration.md",
            "tests/correctness-set/keys.json",
            "tests/correctness-set/problems.json",
        ]),
        "population_floors": {"problems": SET_FLOOR, "real_analyses": REAL_DOC_FLOOR},
        "disclosed_bounds_anchors": [
            "a right number reached by unsound reasoning still scores correct",
            "a pass is a regression floor on this set, not an accuracy estimate",
            "the live run is manual; this gate runs only the offline controls",
            "results code cannot read go to a named human rater, never to code",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="live: run every problem through the full agent (manual)")
    r.add_argument("--out", required=True, type=Path)
    r.add_argument("--operator", required=True, help="the named person running the set")
    r.add_argument("--claude-bin", default="claude")
    r.add_argument("--model", default=DEFAULT_MODEL)
    r.add_argument("--plugin-dir", type=Path, default=None)
    r.add_argument("--only", default="", help="comma-separated problem ids")
    r.add_argument("--timeout", type=int, default=3600)
    s = sub.add_parser("score", help="score a run directory by code")
    s.add_argument("run_dir", type=Path)
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.cmd == "run":
        only = [x for x in args.only.split(",") if x] or None
        return run_set(args.out, args.operator, args.claude_bin, args.model, args.plugin_dir, only, args.timeout)
    if args.cmd == "score":
        return score_run(args.run_dir)[0]
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
