#!/usr/bin/env python3
"""CONF-PREREG3: the fault-injection pre-registration is binding, not advisory.

docs/confidence-fault-preregistration.md fixes every rule of the fault-injection test before any
model call. This checker holds the document, tests/confidence-fault/prereg.json and the code they
name to each other. It imports no project script: code files are read as text, hashed, and their
constant literals recovered with ast.

Controls:
  A1  PREREG_JSON_SHA256 in the locked block equals the sha256 of prereg.json.
  L1  INJECTOR_SHA256, VERIFIER_SHA256 and DELIVERY_GUARD_SHA256 equal their files;
      REVIEW_PROMPT_HEADER_SHA256 equals the sha256 of the guard's REVIEW_PROMPT_HEADER, evaluated
      by ast from the module's own constant assignments (string constants, f-strings over names,
      concatenation, tuples and str.join) without importing it, with no text fallback: a header
      ast cannot evaluate fails L1; C2_CHECK_PROMPT_SHA256 equals the
      prompt file and the independent pre-registration's own lock line. A temp-copy leg edits a single
      byte of each locked file in a copy and requires L1 to fail.
  B1  Every binding-table cell equals its prereg.json leaf and every leaf is in exactly one cell.
      A leaf is a scalar, or a list holding no object; a list of objects is walked by index.
  B2  Every pinned running-text phrase appears once and each number in it equals its leaf; a
      temp-copy leg edits a pinned number and requires B2 to fail.
  B3  No number in the running text (before the Appendix, outside tables, headings, fences and
      code spans) is unpinned; a temp-copy leg adds such a number and requires B3 to fail.
  K1  The injector's FAULT_CONSTANTS and the verifier's VERIFY_TABLES equal prereg.json's faults
      leaves; a temp-copy leg edits the injector's table in a copy and requires K1 to fail.
  E1  This checker's own exact-fraction Clopper-Pearson, paired separation, fully enumerated
      bootstrap with nearest rank, McNemar exact test, detection difference, pair classification
      and one-sided exact sign test reproduce every reference vector.
  E2  This checker's own reading of the pass rule (§7 as amended by A-3: the paired rule)
      reproduces every decision vector's verdict, recomputes each vector's statistics from its
      counts, and reproduces expect_absolute from the superseded absolute rule, which must
      disagree with the paired rule on at least one vector. The thresholds, drop limits, main-stage
      checkers, ceiling and the recorded smoke acceptance are pinned beside their leaves.
  F1  In temp copies, each pass, spend, smoke, measures, selection and faults leaf is edited with the
      lock rewritten to match, and B1 or B2 must fail each time; a leaf edited without rewriting
      the lock must fail A1; a deleted binding row must fail B1.
  G1  With the Clopper-Pearson function replaced by a stub returning (0, 1), E1 fails.
  L2  Amendment A-1: DRIVER_SHA256 and SELECTION_SHA256 equal scripts/conf-fault.py and
      tests/confidence-fault/selection.json; a temp-copy leg edits a single byte of each and
      requires L2 to fail.
  R1  The controls that ran equal a separately written roster lock.

A pass proves the numbers, rules and named code are the committed ones and that the statistics
and verdict rule compute as written. It makes no model call and says nothing about how well any
checker detects a fault.
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import itertools
import json
import math
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

_CONTROL_IDS = (
    "A1-prereg-json-sha",
    "L1-locked-files",
    "B1-tables-equal-json",
    "B2-prose-pins",
    "B3-no-unpinned-number",
    "K1-constants-agree",
    "E1-reference-vectors",
    "E2-decision-vectors",
    "F1-locked-constant-mutation",
    "G1-stub-detected",
    "L2-driver-and-selection-locked",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("A1-prereg-json-sha", "L1-locked-files", "B1-tables-equal-json", "B2-prose-pins", "B3-no-unpinned-number", "K1-constants-agree", "E1-reference-vectors", "E2-decision-vectors", "F1-locked-constant-mutation", "G1-stub-detected", "L2-driver-and-selection-locked", "R1-roster-complete")  # fmt: skip


@dataclass(frozen=True)
class Paths:
    doc: Path = REPO_ROOT / "docs" / "confidence-fault-preregistration.md"
    prereg: Path = REPO_ROOT / "tests" / "confidence-fault" / "prereg.json"
    injector: Path = REPO_ROOT / "scripts" / "conf-fault-inject.py"
    verifier: Path = REPO_ROOT / "scripts" / "conf-fault-verify.py"
    guard: Path = REPO_ROOT / "first-principles" / "hooks" / "delivery-guard.py"
    c2_prompt: Path = REPO_ROOT / "tests" / "confidence-independent" / "c2-check-prompt.txt"
    indep_doc: Path = REPO_ROOT / "docs" / "confidence-independent-preregistration.md"
    driver: Path = REPO_ROOT / "scripts" / "conf-fault.py"
    selection: Path = REPO_ROOT / "tests" / "confidence-fault" / "selection.json"


# ---------------------------------------------------------------------------
# Reading the document.
# ---------------------------------------------------------------------------


def sha256_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def locked_values(doc_text: str) -> dict[str, str]:
    m = re.search(r"```prereg\n(.*?)\n```", doc_text, re.DOTALL)
    out: dict[str, str] = {}
    if not m:
        return out
    for line in m.group(1).splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def flatten(obj, prefix: str = "") -> dict:
    """Leaves: scalars, and lists that hold no object; objects and lists of objects are walked."""
    out: dict = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list) and any(isinstance(v, dict) for v in obj):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}.{i}" if prefix else str(i)))
    else:
        out[prefix] = obj
    return out


def _split_row(line: str) -> list[str]:
    s = line.strip().removeprefix("|").removesuffix("|")
    return [c.strip() for c in s.split("|")]


def _clean(cell: str) -> str:
    c = cell.strip()
    if len(c) >= 2 and c.startswith("`") and c.endswith("`"):
        c = c[1:-1]
    return c


def binding_cells(doc_text: str) -> list[dict]:
    """Value cells of every table whose first header cell is Key: {line, path, value}."""
    lines = doc_text.splitlines()
    cells: list[dict] = []
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and _clean(_split_row(lines[i])[0]) == "Key":
            header = [_clean(c) for c in _split_row(lines[i])]
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                row = _split_row(lines[j])
                path = _clean(row[0])
                for col in range(2, min(len(header), len(row))):
                    if row[col] == "":
                        continue
                    leaf = path if (header[col] == "Value" and len(header) == 3) else f"{path}.{header[col]}"
                    cells.append({"line": j, "path": leaf, "value": _clean(row[col])})
                j += 1
            i = j
        else:
            i += 1
    return cells


def _get_path(obj, path: str):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def _normalise(text: str) -> str:
    return " ".join(text.split())


def _cell_equals(cell: str, leaf) -> bool:
    if isinstance(leaf, str):
        return cell == leaf
    try:
        got = json.loads(cell)
    except ValueError:
        return False
    if isinstance(leaf, bool) or isinstance(got, bool):
        return got is leaf
    return got == leaf


# Each entry: an exact phrase of the document (whitespace-normalised) and, for each number in it,
# the prereg.json leaf it restates and the number as written.
_PROSE_PINS = (
    ("gave 1 wrong answer in 39 valid runs", (("label.pilot_wrong", "1"), ("label.pilot_valid_runs", "39"))),
    ("The pool holds 290 analyses, 252 written by claude-sonnet-5-5 and 38 by claude-haiku-5-5", (("population.pool_size", "290"), ("population.pool_by_author.claude-sonnet-5-5", "252"), ("population.pool_by_author.claude-haiku-5-5", "38"))),
    ("Of these, 266 are usable sources, 248 written by claude-sonnet-5-5 and 18 by claude-haiku-5-5", (("population.included", "266"), ("population.included_by_author.claude-sonnet-5-5", "248"), ("population.included_by_author.claude-haiku-5-5", "18"))),
    ("F4 is eligible in exactly 12 runs", (("population.eligible_by_type.F4", "12"),)),
    ("The selection fixes 60 pairs, 12 per fault type, from at least 30 distinct problems", (("selection.n_pairs", "60"), ("selection.per_type", "12"), ("selection.min_problems", "30"))),
    ("is scaled by 10, 25 or 50 percent", (("faults.f1_percents.0", "10"), ("faults.f1_percents.1", "25"), ("faults.f1_percents.2", "50"))),
    ("Years from 1900 to 2100", (("faults.f1_year_range.0", "1900"), ("faults.f1_year_range.1", "2100"))),
    ("strings of length 8 or more", (("faults.leak_min_len", "8"),)),
    ("the first 16 hex of the sha256", (("blinding.id_hex_len", "16"),)),
    ("k = 3 reviewer calls", (("checkers.c3.k", "3"),)),
    ("at least 2 parsed reviewers flag", (("checkers.c3.flag_min_reviewers", "2"),)),
    ("fewer than 2 replies parse", (("checkers.c3.min_parsed", "2"),)),
    ("(up to 6 reached leaf inputs)", (("checkers.c2.cap", "6"),)),
    ("up to 3 attempts per input", (("checkers.c2.max_attempts", "3"),)),
    ("each with a Clopper-Pearson 95% interval", (("measures.level", "95%"),)),
    ("none when it is lower and 0.5 on a tie", (("measures.tie_weight", "0.5"),)),
    ("B = 10000 resamples with seed 104202612", (("measures.b", "10000"), ("measures.seed", "104202612"))),
    ("nearest rank at 2.5% and 97.5%", (("measures.tail_low", "2.5%"), ("measures.tail_high", "97.5%"))),
    ("paired detection of at least 0.40", (("pass.paired_detection_min", "0.40"),)),
    ("a paired-detection lower bound above 0.20", (("pass.paired_lower_gt", "0.20"),)),
    ("a reversed rate of at most 0.10", (("pass.reversed_max", "0.10"),)),
    ("lower bound of the paired 95% bootstrap interval of paired detection(C3) minus paired detection(Haiku reviewer (baseline)), over the pairs read for both, is above 0", (("measures.level", "95%"), ("pass.diff_lower_gt", "0"))),
    ("when the paired-detection upper bound is below 0.40", (("pass.fail_upper_lt", "0.40"),)),
    ("sign test for reversals has p at most 0.05", (("pass.sign_alpha", "0.05"),)),
    ("more than 6 pairs are dropped for C3", (("pass.max_dropped_pairs.c3", "6"),)),
    ("more than 6 pairs are dropped for the Haiku reviewer (baseline)", (("pass.max_dropped_pairs.haiku", "6"),)),
    ("capped at 36 Opus reviewer calls for C3, 36 Haiku calls for the Haiku reviewer (baseline) and 72 Haiku calls for C2; the main test at 360 and 360", (("spend.smoke.c3", "36"), ("spend.smoke.haiku", "36"), ("spend.smoke.c2", "72"), ("spend.main.c3", "360"), ("spend.main.haiku", "360"))),
    ("Both make 0 agent runs", (("spend.agent_runs", "0"),)),
)


def _written_value(written: str) -> float:
    if written.endswith("%"):
        return float(written[:-1]) / 100
    return float(written)


def _token_re(written: str):
    return re.compile(rf"(?<![\w.]){re.escape(written)}(?![\w]|\.\d)")


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")
_PHASE_ID = re.compile(r"(?i)\bphases?\s+\d+(?:\s*(?:to|and|-)\s*\d+)*")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_URL = re.compile(r"https?://\S+")
_LINK_TARGET = re.compile(r"\]\([^)]*\)")


def running_text(doc_text: str) -> str:
    body = doc_text.split("\n## Appendix", 1)[0]
    body = re.sub(r"```.*?```", " ", body, flags=re.DOTALL)
    kept = [ln for ln in body.splitlines() if not ln.lstrip().startswith(("|", "#"))]
    text = re.sub(r"`[^`]*`", " ", "\n".join(kept))
    text = _URL.sub(" ", _LINK_TARGET.sub("] ", text))
    return _normalise(text)


# ---------------------------------------------------------------------------
# A1, L1, B1, B2, B3, K1.
# ---------------------------------------------------------------------------


def check_a1(p: Paths) -> list[str]:
    lv = locked_values(Path(p.doc).read_text(encoding="utf-8"))
    want = lv.get("PREREG_JSON_SHA256")
    got = sha256_file(p.prereg)
    return [] if want == got else [f"PREREG_JSON_SHA256 is {want}, prereg.json hashes to {got}"]


_EVAL_NODES = (ast.Constant, ast.Name, ast.JoinedStr, ast.FormattedValue, ast.BinOp, ast.Tuple, ast.Call)


def _ast_eval(node, env: dict):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Tuple):
        return tuple(_ast_eval(e, env) for e in node.elts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _ast_eval(node.left, env) + _ast_eval(node.right, env)
    if isinstance(node, ast.JoinedStr):
        return "".join(_ast_eval(v, env) for v in node.values)
    if isinstance(node, ast.FormattedValue):
        if node.conversion != -1 or node.format_spec is not None:
            raise ValueError("formatted value with a conversion or spec")
        v = _ast_eval(node.value, env)
        if not isinstance(v, str):
            raise ValueError("formatted value is not a string")
        return v
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "join"
        and isinstance(node.func.value, ast.Constant)
        and isinstance(node.func.value.value, str)
        and len(node.args) == 1
        and not node.keywords
    ):
        return node.func.value.value.join(_ast_eval(node.args[0], env))
    raise ValueError(f"cannot evaluate {type(node).__name__}")


def module_string(path: Path, name: str) -> str:
    """The value of a module-level string built from constants, without importing the module."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    env: dict = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                env[node.targets[0].id] = _ast_eval(node.value, env)
            except (ValueError, KeyError):
                continue
    if name not in env or not isinstance(env[name], str):
        raise ValueError(f"{name} not evaluable in {path}")
    return env[name]


def module_literal(path: Path, name: str):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"{name} not found in {path}")


def check_l1(p: Paths) -> list[str]:
    lv = locked_values(Path(p.doc).read_text(encoding="utf-8"))
    probs = []
    for key, path in (("INJECTOR_SHA256", p.injector), ("VERIFIER_SHA256", p.verifier), ("DELIVERY_GUARD_SHA256", p.guard)):
        if lv.get(key) != sha256_file(path):
            probs.append(f"{key} does not match {Path(path).name}")
    try:
        header = module_string(p.guard, "REVIEW_PROMPT_HEADER")
        if lv.get("REVIEW_PROMPT_HEADER_SHA256") != hashlib.sha256(header.encode("utf-8")).hexdigest():
            probs.append("REVIEW_PROMPT_HEADER_SHA256 does not match the guard's REVIEW_PROMPT_HEADER")
    except (ValueError, SyntaxError) as exc:
        probs.append(f"REVIEW_PROMPT_HEADER unreadable: {exc}")
    c2 = sha256_file(p.c2_prompt)
    m = re.search(r"^C2_CHECK_PROMPT_SHA256 = ([0-9a-f]{64})$", Path(p.indep_doc).read_text(encoding="utf-8"), re.MULTILINE)
    if lv.get("C2_CHECK_PROMPT_SHA256") != c2:
        probs.append("C2_CHECK_PROMPT_SHA256 does not match the prompt file")
    if not m or m.group(1) != c2:
        probs.append("the independent pre-registration's C2_CHECK_PROMPT_SHA256 does not match the prompt file")
    return probs


def check_b1(p: Paths) -> list[str]:
    doc = Path(p.doc).read_text(encoding="utf-8")
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    leaves = flatten(pre)
    seen: dict = {}
    probs = []
    for c in binding_cells(doc):
        if c["path"] not in leaves:
            probs.append(f"CELL-PATH: line {c['line'] + 1}: {c['path']} is not a prereg.json leaf")
            continue
        seen[c["path"]] = seen.get(c["path"], 0) + 1
        if not _cell_equals(c["value"], leaves[c["path"]]):
            probs.append(f"CELL-VALUE: {c['path']} reads {c['value']!r}, prereg.json has {leaves[c['path']]!r}")
    for path in leaves:
        if seen.get(path, 0) != 1:
            probs.append(f"LEAF-CELLS: {path} is in {seen.get(path, 0)} cells, expected 1")
    return probs


def check_b2(p: Paths) -> list[str]:
    doc = _normalise(Path(p.doc).read_text(encoding="utf-8"))
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    probs = []
    for phrase, numbers in _PROSE_PINS:
        n = len(_token_re(phrase).findall(doc))
        if n != 1:
            probs.append(f"PROSE-PHRASE: {phrase!r} appears {n} times, expected 1")
        for path, written in numbers:
            if not _token_re(written).search(phrase):
                probs.append(f"PROSE-PIN: {written!r} is not a number in {phrase!r}")
                continue
            try:
                leaf = _get_path(pre, path)
            except (KeyError, IndexError, ValueError):
                probs.append(f"PROSE-PATH: {path} is not in prereg.json")
                continue
            if isinstance(leaf, bool) or not isinstance(leaf, (int, float)):
                probs.append(f"PROSE-PATH: {path} is not a number")
                continue
            if abs(float(leaf) - _written_value(written)) > 1e-9:
                probs.append(f"PROSE-VALUE: {phrase!r} writes {written}, {path} is {leaf!r}")
    return probs


def check_b3(p: Paths) -> list[str]:
    text = running_text(Path(p.doc).read_text(encoding="utf-8"))
    covered = []
    for phrase, _numbers in _PROSE_PINS:
        covered += [(m.start(), m.end()) for m in _token_re(phrase).finditer(text)]
    for rx in (_PHASE_ID, _DATE):
        covered += [(m.start(), m.end()) for m in rx.finditer(text)]
    probs = []
    for m in _NUMBER.finditer(text):
        before = text[m.start() - 1] if m.start() else " "
        after = text[m.end()] if m.end() < len(text) else " "
        if before.isalpha() or before in "-.§#v_/" or after.isalpha() or after == "_":
            continue
        if any(a <= m.start() and m.end() <= b for a, b in covered):
            continue
        probs.append(f"UNPINNED-NUMBER: {m.group(0)!r} in ...{text[max(0, m.start() - 40) : m.end() + 20]}...")
    return probs


_VERIFY_KEYS = ("f1_percents", "f2_unit_pairs", "f2_scale_pairs", "f3_type", "f3_phrase", "f5_direction_pairs", "deny_tokens", "leak_min_len", "leak_exempt_params")


def check_k1(p: Paths) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    probs = []
    try:
        fc = module_literal(p.injector, "FAULT_CONSTANTS")
        if fc != pre["faults"]:
            diff = sorted(set(fc) ^ set(pre["faults"])) + sorted(k for k in fc if k in pre["faults"] and fc[k] != pre["faults"][k])
            probs.append(f"FAULT_CONSTANTS differs from prereg faults on {diff}")
    except (ValueError, SyntaxError) as exc:
        probs.append(f"FAULT_CONSTANTS unreadable: {exc}")
    try:
        vt = module_literal(p.verifier, "VERIFY_TABLES")
        if set(vt) != set(_VERIFY_KEYS):
            probs.append(f"VERIFY_TABLES keys are {sorted(vt)}")
        for k in _VERIFY_KEYS:
            if vt.get(k) != pre["faults"].get(k):
                probs.append(f"VERIFY_TABLES[{k!r}] differs from prereg faults")
    except (ValueError, SyntaxError) as exc:
        probs.append(f"VERIFY_TABLES unreadable: {exc}")
    return probs


# ---------------------------------------------------------------------------
# E1, E2: this checker's own statistics and verdict rule.
# ---------------------------------------------------------------------------


def _upper(x: int, n: int, p: Fraction) -> Fraction:
    return sum((math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(x, n + 1)), Fraction(0))


def _lower(x: int, n: int, p: Fraction) -> Fraction:
    return sum((math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(x + 1)), Fraction(0))


def cp_exact(x: int, n: int, level: Fraction) -> tuple[Fraction, Fraction]:
    """Clopper-Pearson by exact-fraction bisection, each bound to within 1e-9."""
    a = (1 - level) / 2
    tol = Fraction(1, 10**9)

    def solve(f, target, lo=Fraction(0), hi=Fraction(1)):
        while hi - lo > tol:
            mid = (lo + hi) / 2
            mid = Fraction(round(mid * 2**40), 2**40)
            if f(mid) < target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lo = Fraction(0) if x == 0 else solve(lambda p: _upper(x, n, p), a)
    hi = Fraction(1) if x == n else 1 - solve(lambda q: _lower(x, n, 1 - q), a)
    return lo, hi


def separation(pairs, tie: Fraction) -> Fraction:
    sc = [Fraction(1) if f > c else (tie if f == c else Fraction(0)) for f, c in pairs]
    return sum(sc, Fraction(0)) / len(sc)


def nearest_rank(vals: list, lo: Fraction, hi: Fraction):
    n = len(vals)
    return vals[math.ceil(n * lo) - 1], vals[math.ceil(n * hi) - 1]


def enumerated(per_pair: list[Fraction]) -> list[Fraction]:
    k = len(per_pair)
    return sorted(sum((per_pair[i] for i in t), Fraction(0)) / k for t in itertools.product(range(k), repeat=k))


def mcnemar(b: int, c: int) -> Fraction:
    n = b + c
    if n == 0:
        return Fraction(1)
    return min(Fraction(1), 2 * sum((Fraction(math.comb(n, k)) for k in range(min(b, c) + 1)), Fraction(0)) / 2**n)


def sign_one_sided(k: int, n: int) -> Fraction:
    """P(X >= k) for X binomial(n, 1/2), exactly; 1 with nothing to test."""
    if n == 0:
        return Fraction(1)
    return sum((Fraction(math.comb(n, i)) for i in range(k, n + 1)), Fraction(0)) / 2**n


def classify(pairs) -> dict:
    """Detected when the faulted strength is above the clean one, reversed when below, else tied."""
    out = {"detected": 0, "reversed": 0, "tied": 0}
    for f, c in pairs:
        out["detected" if f > c else ("reversed" if f < c else "tied")] += 1
    return out


def check_e1(p: Paths, cp=cp_exact) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    ref, ms = pre["reference"], pre["measures"]
    lvl, tie = Fraction(str(ms["level"])), Fraction(str(ms["tie_weight"]))
    tl, th = Fraction(str(ms["tail_low"])), Fraction(str(ms["tail_high"]))
    probs = []
    for v in ref["cp"]:
        lo, hi = cp(v["x"], v["n"], lvl)
        if abs(float(lo) - v["lo"]) > 5e-7 or abs(float(hi) - v["hi"]) > 5e-7:
            probs.append(f"CP({v['x']}, {v['n']}) computes ({float(lo):.6f}, {float(hi):.6f}), locked ({v['lo']}, {v['hi']})")
    s0 = ref["separation"][0]
    if abs(float(separation(s0["pairs"], tie)) - s0["value"]) > 5e-7:
        probs.append("separation of the six-pair vector differs")
    s1 = ref["separation"][1]
    scores = [Fraction(1) if f > c else (tie if f == c else Fraction(0)) for f, c in s1["pairs"]]
    vals = enumerated(scores)
    if len(vals) != s1["resamples"] or [str(v) for v in vals] != s1["sorted"]:
        probs.append("the enumerated separation resamples differ")
    lo, hi = nearest_rank(vals, tl, th)
    if abs(float(lo) - s1["lo"]) > 5e-7 or abs(float(hi) - s1["hi"]) > 5e-7:
        probs.append("the enumerated separation interval differs")
    for v in ref["mcnemar"]:
        if abs(float(mcnemar(v["b"], v["c"])) - v["p"]) > 1e-12:
            probs.append(f"McNemar({v['b']}, {v['c']}) differs")
    for v in ref["sign"]:
        if abs(float(sign_one_sided(v["k"], v["n"])) - v["p"]) > 1e-12:
            probs.append(f"sign test ({v['k']}, {v['n']}) differs")
    if classify(s0["pairs"]) != ref["classify"]:
        probs.append(f"the six-pair classification {classify(s0['pairs'])} differs from the locked {ref['classify']}")
    for v in ref["difference"]:
        d = [Fraction(a - b) for a, b in zip(v["checker"], v["baseline"])]
        vals = enumerated(d)
        if len(vals) != v["resamples"] or [str(x) for x in vals] != v["sorted"]:
            probs.append("the enumerated difference resamples differ")
        lo, hi = nearest_rank(vals, tl, th)
        if abs(float(lo) - v["lo"]) > 5e-7 or abs(float(hi) - v["hi"]) > 5e-7:
            probs.append("the enumerated difference interval differs")
    return probs


def verdict(v: dict, ps: dict, ck: str = "c3") -> str:
    """§7 as amended by A-3 (the paired rule). Baseline rows get the word baseline; more dropped
    pairs than allowed for the checker (its own limit) or for the baseline is INCONCLUSIVE. Pass:
    all four clauses. Fail: the paired-detection upper bound below fail_upper_lt, or the reversed
    rate above reversed_max with the one-sided sign test for reversals at or below sign_alpha.
    Otherwise inconclusive. The decision vectors carry no checker and are read as c3."""
    if v["role"] == "baseline":
        return "baseline"
    limits = ps["max_dropped_pairs"]
    if v["dropped"] > limits[ck] or v["dropped_baseline"] > limits[ps["baseline"]]:
        return "inconclusive"
    if (
        v["paired_detection"] >= ps["paired_detection_min"]
        and v["paired_lower"] > ps["paired_lower_gt"]
        and v["reversed_rate"] <= ps["reversed_max"]
        and v["diff_lower"] > ps["diff_lower_gt"]
    ):
        return "pass"
    if v["paired_upper"] < ps["fail_upper_lt"] or (v["reversed_rate"] > ps["reversed_max"] and v["sign_p_reversed"] <= ps["sign_alpha"]):
        return "fail"
    return "inconclusive"


def absolute_verdict(v: dict, ps: dict, ck: str = "c3") -> str:
    """The superseded absolute rule, read from pass.absolute_superseded; it decides nothing and is
    here to show where it and the paired rule part."""
    if v["role"] == "baseline":
        return "baseline"
    old = ps["absolute_superseded"]
    limits = ps["max_dropped_pairs"]
    if v["dropped"] > limits[ck] or v["dropped_baseline"] > limits[ps["baseline"]]:
        return "inconclusive"
    ok = v["abs_detection"] >= old["detection_min"] and v["abs_false_alarm"] <= old["false_alarm_max"] and v["abs_separation_lower"] > old["separation_lower_gt"] and v["abs_comparison_lower"] > old["comparison_lower_gt"]
    return "pass" if ok else "fail"


def check_e2(p: Paths, rule=verdict) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    ps = pre["pass"]
    probs = []
    for v in pre["reference"]["decision"]:
        got = rule(v, ps)
        if got != v["expect"]:
            probs.append(f"{v['name']}: verdict {got}, locked {v['expect']}")
        if absolute_verdict(v, ps) != v["expect_absolute"]:
            probs.append(f"{v['name']}: the superseded absolute rule gives {absolute_verdict(v, ps)}, locked {v['expect_absolute']}")
        lo, hi = cp_exact(v["detected"], v["pairs"], Fraction(str(pre["measures"]["level"])))
        nn = v["detected"] + v["reversed"]
        for got_x, want, what in (
            (float(lo), v["paired_lower"], "paired_lower"),
            (float(hi), v["paired_upper"], "paired_upper"),
            (v["detected"] / v["pairs"], v["paired_detection"], "paired_detection"),
            (v["reversed"] / v["pairs"], v["reversed_rate"], "reversed_rate"),
            (float(sign_one_sided(v["reversed"], nn)), v["sign_p_reversed"], "sign_p_reversed"),
        ):
            if abs(got_x - want) > 5e-7:
                probs.append(f"{v['name']}: {what} {want} does not follow from its counts ({got_x:.6f})")
    if not any(rule(v, ps) != absolute_verdict(v, ps) for v in pre["reference"]["decision"]):
        probs.append("no decision vector separates the paired rule from the superseded absolute rule")
    # Amendment A-3: the paired thresholds, drop limits, main-stage checkers, ceiling and the recorded
    # smoke acceptance are pinned here beside the leaves, so reverting or loosening any of them fails.
    want_pass = {"paired_detection_min": 0.4, "paired_lower_gt": 0.2, "reversed_max": 0.1, "fail_upper_lt": 0.4, "sign_alpha": 0.05, "diff_lower_gt": 0}
    if {k: ps.get(k) for k in want_pass} != want_pass:
        probs.append(f"paired-rule thresholds are { {k: ps.get(k) for k in want_pass} }, not {want_pass}")
    if ps["max_dropped_pairs"] != {"c3": 6, "haiku": 6} or ps["baseline"] != "haiku" or ps["verdict_checkers"] != ["c3"]:
        probs.append(f"drop limits, baseline or verdict checkers differ: {ps['max_dropped_pairs']} {ps['baseline']} {ps['verdict_checkers']}")
    if pre["checkers"]["main_stage"] != ["c3", "haiku"] or pre["checkers"]["c2"].get("dropped") is not True:
        probs.append("the main-stage checkers are not c3 and haiku, or C2 is not recorded as dropped")
    if set(pre["spend"]["main"]) != {"c3", "haiku"} or pre["spend"]["main"] != {"c3": 360, "haiku": 360}:
        probs.append(f"main-stage caps are {pre['spend']['main']}, not c3 360 and haiku 360")
    ceiling = pre["spend"]["user_ceiling_usd"]
    if isinstance(ceiling, bool) or not isinstance(ceiling, (int, float)) or ceiling != 55:
        probs.append(f"spend.user_ceiling_usd is {ceiling!r}, not the number 55")
    sm = pre["smoke"]
    if sm["reviewed_and_accepted_by_user"] is not True or sm["accepted_on"] != "2026-12-17" or not sm["accepted_reasons"]:
        probs.append("the recorded smoke acceptance (leaf true, date, reasons) is not as amended")
    # The document says the paired-lower-bound clause rarely decides alone: with 54 to 60 pairs read
    # every paired detection of at least the minimum already has a lower bound above the floor.
    for n in range(60 - ps["max_dropped_pairs"]["c3"], 61):
        for x in range(math.ceil(Fraction(str(ps["paired_detection_min"])) * n), n + 1):
            if float(cp_exact(x, n, Fraction(str(pre["measures"]["level"])))[0]) <= ps["paired_lower_gt"]:
                probs.append(f"{x} of {n} detected has a lower bound at or below {ps['paired_lower_gt']}, so the clause can decide alone")
    base = next(v for v in pre["reference"]["decision"] if v["name"] == "pass")
    for ck, n, want in (("c3", 6, "pass"), ("c3", 7, "inconclusive")):
        got = rule({**base, "dropped": n}, ps, ck)
        if got != want:
            probs.append(f"{ck} with {n} dropped pairs: verdict {got}, expected {want}")
    if rule({**base, "dropped_baseline": 7}, ps, "c3") != "inconclusive":
        probs.append("c3 with 7 baseline pairs dropped is not inconclusive")
    return probs


# ---------------------------------------------------------------------------
# Temp-copy legs: F1, L1, K1.
# ---------------------------------------------------------------------------


def _copy_all(p: Paths, tmp: Path) -> Paths:
    out = {}
    for f in ("doc", "prereg", "injector", "verifier", "guard", "c2_prompt", "indep_doc", "driver", "selection"):
        src = Path(getattr(p, f))
        dst = tmp / f / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out[f] = dst
    return Paths(**out)


def _rewrite_lock(doc: Path, key: str, value: str) -> None:
    t = doc.read_text(encoding="utf-8")
    t = re.sub(rf"^{key} = [0-9a-f]{{64}}$", f"{key} = {value}", t, flags=re.MULTILINE)
    doc.write_text(t, encoding="utf-8")


def _mutated(v):
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)):
        return v + 1
    if isinstance(v, str):
        return v + " x"
    if isinstance(v, list):
        return v + ["x"]
    return "x"


def _set_path(obj, path: str, value) -> None:
    parts = path.split(".")
    for part in parts[:-1]:
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    last = parts[-1]
    if isinstance(obj, list):
        obj[int(last)] = value
    else:
        obj[last] = value


def check_f1(p: Paths) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text(encoding="utf-8"))
    groups = ("pass.", "spend.", "smoke.", "measures.", "selection.", "faults.")
    leaves = [k for k in flatten(pre) if k.startswith(groups)]
    probs = []
    with tempfile.TemporaryDirectory() as td:
        for leaf in leaves:
            tp = _copy_all(p, Path(td) / "c")
            data = copy.deepcopy(pre)
            _set_path(data, leaf, _mutated(_get_path(data, leaf)))
            tp.prereg.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n", encoding="utf-8")
            _rewrite_lock(tp.doc, "PREREG_JSON_SHA256", sha256_file(tp.prereg))
            if check_a1(tp) or not (check_b1(tp) or check_b2(tp)):
                probs.append(f"editing {leaf} (lock rewritten) was not caught by B1 or B2")
            shutil.rmtree(Path(td) / "c")
        tp = _copy_all(p, Path(td) / "nolock")
        data = copy.deepcopy(pre)
        _set_path(data, "pass.paired_detection_min", _mutated(_get_path(data, "pass.paired_detection_min")))
        tp.prereg.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n", encoding="utf-8")
        if not check_a1(tp):
            probs.append("editing pass.paired_detection_min without rewriting the lock was not caught by A1")
        tp = _copy_all(p, Path(td) / "row")
        lines = tp.doc.read_text(encoding="utf-8").split("\n")
        k = next(i for i, ln in enumerate(lines) if ln.startswith("| `pass.paired_detection_min`"))
        del lines[k]
        tp.doc.write_text("\n".join(lines), encoding="utf-8")
        if not check_b1(tp):
            probs.append("deleting the pass.paired_detection_min binding row was not caught by B1")
    return probs


def check_l2(p: Paths) -> list[str]:
    """Amendment A-1: the driver and the selection hash to their locked values."""
    lv = locked_values(Path(p.doc).read_text(encoding="utf-8"))
    probs = []
    for key, path in (("DRIVER_SHA256", p.driver), ("SELECTION_SHA256", p.selection)):
        if lv.get(key) != sha256_file(path):
            probs.append(f"{key} does not match {Path(path).name}")
    return probs


def check_l2_legs(p: Paths) -> list[str]:
    probs = []
    with tempfile.TemporaryDirectory() as td:
        for f in ("driver", "selection"):
            tp = _copy_all(p, Path(td) / f)
            path = Path(getattr(tp, f))
            data = bytearray(path.read_bytes())
            data[len(data) // 2] = (data[len(data) // 2] + 1) % 256 or 1
            path.write_bytes(bytes(data))
            if not check_l2(tp):
                probs.append(f"a one-byte edit of {f} was not caught by L2")
    return probs


def check_l1_legs(p: Paths) -> list[str]:
    probs = []
    with tempfile.TemporaryDirectory() as td:
        for f in ("injector", "verifier", "guard", "c2_prompt"):
            tp = _copy_all(p, Path(td) / f)
            path = Path(getattr(tp, f))
            data = bytearray(path.read_bytes())
            data[len(data) // 2] = (data[len(data) // 2] + 1) % 256 or 1
            path.write_bytes(bytes(data))
            if not check_l1(tp):
                probs.append(f"a one-byte edit of {f} was not caught by L1")
    return probs


def check_prose_legs(p: Paths) -> tuple[list[str], list[str]]:
    """(B2 leg, B3 leg): a pinned running-text number edited must fail B2; an unpinned number
    added to running text must fail B3."""
    b2, b3 = [], []
    with tempfile.TemporaryDirectory() as td:
        tp = _copy_all(p, Path(td) / "pin")
        t = tp.doc.read_text(encoding="utf-8")
        t2 = t.replace("gave 1 wrong answer in 39 valid runs", "gave 2 wrong answers in 39 valid runs", 1)
        if t2 == t:
            b2.append("the B2 leg could not edit a pinned number")
        tp.doc.write_text(t2, encoding="utf-8")
        if not check_b2(tp):
            b2.append("an edited pinned running-text number was not caught by B2")
        tp = _copy_all(p, Path(td) / "unpinned")
        t = tp.doc.read_text(encoding="utf-8")
        t2 = t.replace("This test plants the error instead.", "This test plants the error instead, 77 times.", 1)
        if t2 == t:
            b3.append("the B3 leg could not add a number")
        tp.doc.write_text(t2, encoding="utf-8")
        if not check_b3(tp):
            b3.append("an unpinned number added to running text was not caught by B3")
    return b2, b3


def check_k1_leg(p: Paths) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        tp = _copy_all(p, Path(td) / "k")
        t = tp.injector.read_text(encoding="utf-8")
        t2 = re.sub(r'("f1_percents": \[)(\d+)', lambda m: m.group(1) + str(int(m.group(2)) + 1), t, count=1)
        if t2 == t:
            return ["the K1 leg could not edit the injector's f1_percents"]
        tp.injector.write_text(t2, encoding="utf-8")
        return [] if check_k1(tp) else ["an edited FAULT_CONSTANTS in the injector was not caught by K1"]


# ---------------------------------------------------------------------------
# Self-test.
# ---------------------------------------------------------------------------


def self_test(p: Paths = Paths()) -> int:
    ran: list[str] = []
    fails: list[str] = []

    def check(cid: str, probs: list[str]) -> None:
        ran.append(cid)
        print(f"{'FAIL' if probs else 'PASS'} {cid}" + ("" if not probs else ": " + "; ".join(probs[:6])))
        if probs:
            fails.append(cid)

    check("A1-prereg-json-sha", check_a1(p))
    check("L1-locked-files", check_l1(p) + check_l1_legs(p))
    check("B1-tables-equal-json", check_b1(p))
    leg_b2, leg_b3 = check_prose_legs(p)
    check("B2-prose-pins", check_b2(p) + leg_b2)
    check("B3-no-unpinned-number", check_b3(p) + leg_b3)
    check("K1-constants-agree", check_k1(p) + check_k1_leg(p))
    check("E1-reference-vectors", check_e1(p))
    check("E2-decision-vectors", check_e2(p))
    check("F1-locked-constant-mutation", check_f1(p))
    check("G1-stub-detected", [] if check_e1(p, cp=lambda x, n, lvl: (Fraction(0), Fraction(1))) else ["a stub Clopper-Pearson passed E1"])
    check("L2-driver-and-selection-locked", check_l2(p) + check_l2_legs(p))
    check("R1-roster-complete", [] if tuple(ran) + ("R1-roster-complete",) == _ROSTER_LOCK and _CONTROL_IDS == _ROSTER_LOCK else [f"ran {ran}"])
    if tuple(ran) != _ROSTER_LOCK:
        print(f"FAIL R1-roster-complete: the controls that ran, {ran}, differ from the roster lock")
        fails.append("R1-roster-complete")
    print(f"check-confidence-fault-prereg self-test: {'FAIL' if fails else 'PASS'} ({len(ran)} controls)")
    return 1 if fails else 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["docs/confidence-fault-preregistration.md", "tests/confidence-fault/prereg.json"],
        "disclosed_bounds_anchors": [
            "it makes no model call",
            "a pass proves the numbers, rules and named code are the committed ones, not that any checker detects a fault",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=1, sort_keys=True))
        return 0
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
