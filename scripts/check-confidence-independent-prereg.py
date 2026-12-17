#!/usr/bin/env python3
"""CONF-PREREG2 -- the independent-signals pre-registration is binding, not advisory.

The pre-registration (docs/confidence-independent-preregistration.md) fixes every number
that decides the independent-signals test before any new data exists. This script makes
that mechanical. It pins, using the standard library only, these files:

  tests/confidence-independent/prereg.json          the canonical locked constants
  docs/confidence-independent-preregistration.md    its binding tables, pinned prose
                                                    numbers and the sha256 block
  tests/confidence-independent/grouping-prompt.txt  the answer-grouping prompt, byte for byte
  tests/confidence-independent/handcheck.md         the hand-check, committed before the lock
  tests/confidence-independent/c2-check-prompt.txt  the C2 independent-check prompt (A-2)

It holds the reference answer-grouping functions (`answer_section`, `grouping_input`,
`parse_grouping`) that later phases import, and locks their source by a fingerprint. It
recomputes, with code of its own that imports no other project script, every reference
value and decision vector of the document, the C2 grade mapping against the earlier
calculator's masses, the stored-ledger input census, the hand-check's five runs from the
ledger filenames, and the restated stored counts. Any digit-number in the document's
running text that no pinned phrase covers is a failure.

`--self-test` is offline; it makes no model call and runs no live agent. Its must-fail
controls edit every locked leaf, every binding-table cell, every pinned prose number, each
lock line, the prompt and the hand-check in temporary copies, and insert an unpinned
number, requiring a failure each time; an AUROC stub that always answers one half must be
caught, and a roster lock catches a removed control.

What it cannot see: whether any candidate band works -- a pass proves the numbers are
locked, nothing more. The stored answers and the reviewer records are re-read only where
the local run backup exists, and it says so when that leg is skipped. Number words are
pinned only where a phrase pins them.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import itertools
import json
import math
import re
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = REPO_ROOT / "docs" / "confidence-independent-preregistration.md"
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"
PROMPT_PATH = REPO_ROOT / "tests" / "confidence-independent" / "grouping-prompt.txt"
HANDCHECK_PATH = REPO_ROOT / "tests" / "confidence-independent" / "handcheck.md"
C2_PROMPT_PATH = REPO_ROOT / "tests" / "confidence-independent" / "c2-check-prompt.txt"
PILOT_PROBLEMS_PATH = REPO_ROOT / "tests" / "confidence-pilot" / "problems.json"
PILOT_SCORER_PATH = REPO_ROOT / "scripts" / "conf-pilot-score.py"
LEDGER_DIR = REPO_ROOT / "tests" / "confidence-ds" / "g97" / "ledgers"
V923_PREREG = REPO_ROOT / "tests" / "confidence-ds" / "prereg.json"
EXTRACT_REPORT = REPO_ROOT / "tests" / "confidence-ds" / "g97" / "extract-report.json"
ROWS_PATH = REPO_ROOT / "tests" / "confidence-ds" / "baseline-rows.json"
BACKUP_RUNS = REPO_ROOT / ".claude" / "bench-backup" / "runs"

_CONTROL_IDS = (
    "A1-prereg-json-sha",
    "B1-tables-equal-json",
    "B2-prose-pins",
    "B3-no-unpinned-number",
    "C1-grouping-prompt-and-input",
    "C2-check-prompt-locked",
    "L2-pilot-set-locked",
    "H1-handcheck-locked",
    "D1-population-crosscheck",
    "E1-reference-vectors",
    "E2-decision-vectors",
    "E3-c2-mapping-census-dropped",
    "M1-grouping-input-masked",
    "P1-grouping-parse",
    "F1-locked-constant-mutation",
    "G1-auroc-stub-detected",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("A1-prereg-json-sha", "B1-tables-equal-json", "B2-prose-pins", "B3-no-unpinned-number", "C1-grouping-prompt-and-input", "C2-check-prompt-locked", "L2-pilot-set-locked", "H1-handcheck-locked", "D1-population-crosscheck", "E1-reference-vectors", "E2-decision-vectors", "E3-c2-mapping-census-dropped", "M1-grouping-input-masked", "P1-grouping-parse", "F1-locked-constant-mutation", "G1-auroc-stub-detected", "R1-roster-complete")  # fmt: skip

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_LOCK_KEYS = (
    "PREREG_JSON_SHA256",
    "GROUPING_PROMPT_SHA256",
    "C2_CHECK_PROMPT_SHA256",
    "PILOT_PROBLEMS_SHA256",
    "PILOT_SCORER_SHA256",
    "HANDCHECK_SHA256",
    "GROUPING_INPUT_SHA256",
)


class Paths:
    def __init__(
        self,
        doc=DOC_PATH,
        prereg=PREREG_PATH,
        prompt=PROMPT_PATH,
        handcheck=HANDCHECK_PATH,
        c2prompt=C2_PROMPT_PATH,
        pilot_problems=PILOT_PROBLEMS_PATH,
        pilot_scorer=PILOT_SCORER_PATH,
    ):
        self.doc, self.prereg, self.prompt, self.handcheck, self.c2prompt = (
            doc,
            prereg,
            prompt,
            handcheck,
            c2prompt,
        )
        self.pilot_problems, self.pilot_scorer = pilot_problems, pilot_scorer


# ---------------------------------------------------------------------------
# Reference answer-grouping functions. Later phases import these; their source and the
# constants they read are fingerprinted as GROUPING_INPUT_SHA256, so the fence keeps a
# formatter from changing them.
# ---------------------------------------------------------------------------

# fmt: off
ANSWER_HEAD = "## Answer"
SECTION_HEAD = re.compile(r"^#{1,2} ")
GROUPING_DROP_PREFIXES = ("**Confidence:**", "**Pre-check:**", "**Band (from §6):**")
BAND_TOKEN = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")
BAND_MASK = "[band removed]"
GROUPING_LINE = re.compile(r"^G(\d+):\s*(\d+(?:\s*,\s*\d+)*)\s*$")


def answer_section(text):
    """The text after the `## Answer` heading line up to, not including, the next
    level-one or level-two heading, with the dropped prefixes removed, band tokens
    masked and blank lines stripped from both ends. None when there is no Answer
    heading."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip() == ANSWER_HEAD), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if SECTION_HEAD.match(lines[j])), len(lines))
    kept = [ln for ln in lines[start + 1:end] if not ln.startswith(GROUPING_DROP_PREFIXES)]
    return BAND_TOKEN.sub(BAND_MASK, "\n".join(kept)).strip("\n").strip()


def grouping_input(answers, seed, prompt):
    """answers: run_id -> analysis text. Returns (prompt text, numbering), numbering
    mapping answer number -> run_id; the numbering is never part of the text. Runs
    without an Answer section are left out (the caller counts them)."""
    bodies = {rid: answer_section(t) for rid, t in answers.items()}
    order = sorted((rid for rid, b in bodies.items() if b is not None),
                   key=lambda rid: hashlib.sha256(f"{seed}|{rid}".encode()).hexdigest())
    numbering = {i: rid for i, rid in enumerate(order, 1)}
    blocks = [f"Answer {i}:\n{bodies[rid]}" for i, rid in numbering.items()]
    text = prompt.replace("{COUNT}", str(len(order))).replace("{ANSWERS}", "\n\n".join(blocks))
    return text, numbering


def parse_grouping(output, n):
    """Groups (lists of answer numbers) from the reply, or None when no valid line exists
    or any number from 1 to n is missing, repeated or out of range. Lines that do not
    match the locked pattern are ignored."""
    groups = []
    for line in output.splitlines():
        m = GROUPING_LINE.match(line.strip())
        if m:
            groups.append([int(x) for x in re.split(r"\s*,\s*", m.group(2))])
    if not groups:
        return None
    flat = [x for g in groups for x in g]
    if sorted(flat) != list(range(1, n + 1)):
        return None
    return groups
# fmt: on


def grouping_input_fingerprint() -> str:
    parts = [
        inspect.getsource(f) for f in (answer_section, grouping_input, parse_grouping)
    ]
    parts += [
        repr(ANSWER_HEAD),
        repr(SECTION_HEAD.pattern),
        repr(GROUPING_DROP_PREFIXES),
        repr(BAND_TOKEN.pattern),
        repr(BAND_MASK),
        repr(GROUPING_LINE.pattern),
    ]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Shared helpers (copied from the earlier pre-registration checker, not imported).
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
    out: dict = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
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
    lines = doc_text.splitlines()
    cells: list[dict] = []
    i = 0
    while i < len(lines):
        if (
            lines[i].lstrip().startswith("|")
            and _clean(_split_row(lines[i])[0]) == "Key"
        ):
            header = [_clean(c) for c in _split_row(lines[i])]
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                row = _split_row(lines[j])
                path = _clean(row[0])
                cells.append(
                    {"kind": "path", "line": j, "col": 0, "path": path, "value": path}
                )
                for col in range(2, min(len(header), len(row))):
                    raw = row[col]
                    if raw == "":
                        continue
                    leaf = (
                        path
                        if header[col] == "Value" and len(header) == 3
                        else f"{path}.{header[col]}"
                    )
                    cells.append(
                        {
                            "kind": "value",
                            "line": j,
                            "col": col,
                            "path": leaf,
                            "value": _clean(raw),
                        }
                    )
                j += 1
            i = j
        else:
            i += 1
    return cells


def _as_number(text: str):
    try:
        return float(text)
    except ValueError:
        return None


def _get_path(obj, path: str):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def _normalise(text: str) -> str:
    return " ".join(text.split())


# Each entry: an exact phrase of the document (whitespace-normalised) and, for each
# number in it, the prereg.json leaf it restates, the number as written, and the decimals
# the leaf is rounded to before comparison (None: compared as is).
_PROSE_PINS = (
    ("262 stored runs, 252 correct and 10 wrong, in 24 problems, after 16 runs were cut off", (
        ("population.stored_runs", "262", None),
        ("population.stored_n_correct", "252", None),
        ("population.stored_n_wrong", "10", None),
        ("population.stored_problems", "24", None),
        ("population.stored_excluded_cut_off", "16", None))),
    ("4 runs with no structured summary have no ledger, leaving 258 scored runs", (
        ("population.stored_no_summary", "4", None),
        ("population.stored_scored", "258", None))),
    ("the wrong answers sit in 3 problems", (
        ("population.stored_wrong_problems", "3", None),)),
    ("The baseline rows carry 56 review-on rows, and 8 stored analysis files have no Answer section", (
        ("population.stored_review_on_rows", "56", None),
        ("population.stored_answer_missing_files", "8", None))),
    ("HIGH = 2, MEDIUM = 1 and LOW = 0, and a tied correct-wrong pair counts half (weight 0.5)", (
        ("bands.HIGH", "2", None),
        ("bands.MEDIUM", "1", None),
        ("bands.LOW", "0", None),
        ("bands.auroc_tie_weight", "0.5", None))),
    ("LOW on all 5 hand-checked runs", (
        ("c2.handcheck_low_runs", "5", None),)),
    ("Each run takes 4 sibling runs", (
        ("c1.siblings", "4", None),)),
    ("the other four of 5 runs per problem", (
        ("c1.new_data_runs_per_problem", "5", None),)),
    ("lowered one level if the agreement is below 1 and two levels if it is at most 0.5", (
        ("c1.lower_one_if_agreement_below", "1", None),
        ("c1.lower_two_if_agreement_at_most", "0.5", None))),
    ("HIGH at 0.80 or above and MEDIUM from 0.50", (
        ("c2.grade_high_min", "0.80", None),
        ("c2.grade_medium_min", "0.50", None))),
    ("1327 of the 3753 stored ledger inputs", (
        ("c2.input_census.untested_belief", "1327", None),
        ("c2.input_census.total", "3753", None))),
    ("62 reviewer records, 54 of them on scored runs, of which 18 have an established pre-review band (17 with a panel band and 1 with a reviewer error) and 36 do not", (
        ("c3.stored_records", "62", None),
        ("c3.stored_records_on_scored_runs", "54", None),
        ("c3.stored_prereview_established", "18", None),
        ("c3.stored_measurable", "17", None),
        ("c3.stored_record_error_among_established", "1", None),
        ("c3.stored_not_established", "36", None))),
    ("B = 10000 resamples with seed 20261216", (
        ("primary.bootstrap_b", "10000", None),
        ("primary.seed", "20261216", None))),
    ("at the 98.3 per cent level, a family error rate of 0.05 split over 3 candidates", (
        ("primary.level_rounded_pct", "98.3", None),
        ("primary.family_alpha", "0.05", None),
        ("primary.n_candidates", "3", None))),
    ("with more than 0.05 of the resamples skipped", (
        ("primary.max_skipped_fraction", "0.05", None),)),
    ("Clopper-Pearson intervals at 0.95", (
        ("secondary.cp_level", "0.95", None),)),
    ("a candidate must use at least 2 bands", (
        ("usability.min_bands_used", "2", None),)),
    ("at least 0.90 of the pilot's analyses valid and at least 20 distinct problems with a wrong answer in the pilot", (
        ("gonogo.pilot.min_valid_fraction", "0.90", None),
        ("gonogo.pilot.min_wrong_problems", "20", None))),
    ("Only one rewrite and re-pilot is allowed", (
        ("gonogo.pilot.max_rewrites", "one", None),)),
    ("the target of 80 wrong answers", (
        ("gonogo.pilot.target_wrong", "80", None),)),
    ("After 40 wrong answers", (
        ("gonogo.interim.after_wrong", "40", None),)),
    ("at least 80 wrong answers over at least 25 distinct problems", (
        ("gonogo.final.min_wrong", "80", None),
        ("gonogo.final.min_wrong_problems", "25", None))),
    ("the lower end of the interval above 0", (
        ("gonogo.final.lower_bound_above", "0", None),)),
    ("a candidate AUROC of at least 0.70", (
        ("gonogo.final.min_auroc", "0.70", None),)),
    ("HIGH coverage at least 0.5 times the baseline's", (
        ("gonogo.final.high_coverage_min_ratio", "0.5", None),)),
    ("a ceiling of 400 agent runs, at most 80, 220 and 100", (
        ("ceiling.total", "400", None),
        ("ceiling.phase103", "80", None),
        ("ceiling.phase104", "220", None),
        ("ceiling.phase105", "100", None))),
    ("The problem set holds 44 problems", (
        ("runs.n_problems", "44", None),)),
    ("differ by at most a relative tolerance of 0.01 of the larger magnitude", (
        ("c1.match.numeric_rel_tol", "0.01", None),)),
    ("at most 6 of them per run", (
        ("c2.check.cap", "6", None),)),
    ("expected to need about 4 check calls", (
        ("c2.check.expected_calls_per_run", "4", None),)),
)  # fmt: skip


# ---------------------------------------------------------------------------
# A1, B1: locked block and binding tables.
# ---------------------------------------------------------------------------


def check_a1(p: Paths) -> list[str]:
    lv = locked_values(Path(p.doc).read_text())
    probs = []
    for key in _LOCK_KEYS:
        if not _HEX64.match(lv.get(key, "")):
            probs.append(
                f"LOCK-MISSING: {key} absent or not 64 hex in the locked block"
            )
    if _HEX64.match(lv.get("PREREG_JSON_SHA256", "")) and lv[
        "PREREG_JSON_SHA256"
    ] != sha256_file(p.prereg):
        probs.append("PREREG-SHA: prereg.json does not hash to PREREG_JSON_SHA256")
    try:
        reg = json.loads(Path(p.prereg).read_text())["registration"]["registered"]
        if lv.get("REGISTERED") != reg:
            probs.append(
                f"REGISTERED: block says {lv.get('REGISTERED')!r}, prereg.json says {reg!r}"
            )
    except (ValueError, KeyError) as e:
        probs.append(f"PREREG-READ: {e}")
    return probs


def check_b1(p: Paths) -> list[str]:
    probs = []
    leaves = flatten(json.loads(Path(p.prereg).read_text()))
    all_cells = binding_cells(Path(p.doc).read_text())
    if not all_cells:
        return [
            "NO-BINDING-TABLE: the document has no table whose first header cell is Key"
        ]
    for c in all_cells:
        if c["kind"] == "path" and not any(
            k == c["path"] or k.startswith(c["path"] + ".") for k in leaves
        ):
            probs.append(
                f"UNKNOWN-PATH: row path {c['path']!r} names nothing in prereg.json"
            )
    seen: dict[str, int] = {}
    for c in (c for c in all_cells if c["kind"] == "value"):
        if c["path"] not in leaves:
            probs.append(
                f"UNKNOWN-LEAF: cell names {c['path']!r}, absent from prereg.json"
            )
            continue
        seen[c["path"]] = seen.get(c["path"], 0) + 1
        want = leaves[c["path"]]
        if isinstance(want, bool) or want is None:
            probs.append(f"LEAF-TYPE: {c['path']} is neither a number nor a string")
        elif isinstance(want, (int, float)):
            got = _as_number(c["value"])
            if got is None or got != float(want):
                probs.append(
                    f"VALUE: {c['path']} table says {c['value']!r}, prereg.json says {want!r}"
                )
        elif c["value"] != want:
            probs.append(
                f"VALUE: {c['path']} table says {c['value']!r}, prereg.json says {want!r}"
            )
    for k in leaves:
        n = seen.get(k, 0)
        if n != 1:
            probs.append(
                f"COVERAGE: leaf {k} appears in {n} table cells, expected exactly 1"
            )
    return probs


# ---------------------------------------------------------------------------
# B2, B3: prose pins and unpinned numbers.
# ---------------------------------------------------------------------------

_WORD_NUMBERS = {"one": 1, "once": 1, "two": 2, "three": 3}


def _written_value(written: str) -> float:
    if written in _WORD_NUMBERS:
        return float(_WORD_NUMBERS[written])
    if written.endswith("%"):
        return float(written[:-1]) / 100
    return float(written)


def _token_re(written: str):
    return re.compile(rf"(?<![\w.]){re.escape(written)}(?![\w]|\.\d)")


def check_b2(p: Paths) -> list[str]:
    probs = []
    doc = _normalise(Path(p.doc).read_text())
    pre = json.loads(Path(p.prereg).read_text())
    for phrase, numbers in _PROSE_PINS:
        n = len(_token_re(phrase).findall(doc))
        if n != 1:
            probs.append(f"PROSE-PHRASE: {phrase!r} appears {n} times, expected 1")
        for path, written, decimals in numbers:
            if not _token_re(written).search(phrase):
                probs.append(f"PROSE-PIN: {written!r} is not a number in {phrase!r}")
                continue
            try:
                leaf = _get_path(pre, path)
            except (KeyError, IndexError, ValueError):
                probs.append(f"PROSE-PATH: {path} is not in prereg.json")
                continue
            got = float(len(leaf) if isinstance(leaf, list) else leaf)
            if decimals is not None:
                got = round(got, decimals)
            if abs(got - _written_value(written)) > 1e-9:
                probs.append(
                    f"PROSE-VALUE: {phrase!r} writes {written}, {path} is {leaf!r}"
                )
    return probs


def _mutate_written(written: str) -> str:
    if written in _WORD_NUMBERS:
        return "seven"
    if written.endswith("%"):
        return f"{int(written[:-1]) + 1}%"
    return written + "1"


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")
_PHASE_ID = re.compile(r"(?i)\bphases?\s+\d+(?:\s*(?:to|and|-)\s*\d+)*")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_URL = re.compile(r"https?://\S+")
_LINK_TARGET = re.compile(r"\]\([^)]*\)")


def running_text(doc_text: str) -> str:
    """Running text: everything before the Appendix, less fenced blocks, table lines and
    heading lines, with code spans, link targets and URLs blanked, whitespace normalised."""
    body = doc_text.split("\n## Appendix", 1)[0]
    body = re.sub(r"```.*?```", " ", body, flags=re.DOTALL)
    kept = [ln for ln in body.splitlines() if not ln.lstrip().startswith(("|", "#"))]
    text = re.sub(r"`[^`]*`", " ", "\n".join(kept))
    text = _URL.sub(" ", _LINK_TARGET.sub("] ", text))
    return _normalise(text)


def check_b3(p: Paths) -> list[str]:
    text = running_text(Path(p.doc).read_text())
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
            continue  # an identifier: C1, D-05, §13, v9.24.0, sha256
        if any(a <= m.start() and m.end() <= b for a, b in covered):
            continue
        ctx = text[max(0, m.start() - 40) : m.end() + 20]
        probs.append(f"UNPINNED-NUMBER: {m.group(0)!r} in ...{ctx}...")
    return probs


# ---------------------------------------------------------------------------
# C1, H1, P1: prompt, hand-check, parser.
# ---------------------------------------------------------------------------

_FORBIDDEN_CI = re.compile(r"(?i)\b(correct|incorrect|key|score|confidence|run_id)\b")


def check_c1(p: Paths) -> list[str]:
    probs = []
    lv = locked_values(Path(p.doc).read_text())
    if lv.get("GROUPING_PROMPT_SHA256") != sha256_file(p.prompt):
        probs.append(
            "PROMPT-SHA: grouping-prompt.txt does not hash to GROUPING_PROMPT_SHA256"
        )
    if lv.get("GROUPING_INPUT_SHA256") != grouping_input_fingerprint():
        probs.append(
            "INPUT-SHA: the grouping-input fingerprint differs from GROUPING_INPUT_SHA256"
        )
    t = Path(p.prompt).read_text()
    for slot in ("{COUNT}", "{ANSWERS}"):
        if t.count(slot) != 1:
            probs.append(f"PROMPT-SLOT: {slot} appears {t.count(slot)} times")
    if not re.search(r"^G1: ", t, re.MULTILINE):
        probs.append("PROMPT-FORM: the G<n>: output form is not shown")
    if _FORBIDDEN_CI.search(t) or BAND_TOKEN.search(t):
        probs.append("PROMPT-WORD: the prompt names a forbidden word or a band")
    g = json.loads(Path(p.prereg).read_text())["grouping"]
    if list(GROUPING_DROP_PREFIXES) != g["drop_prefixes"]:
        probs.append(
            "CONST: GROUPING_DROP_PREFIXES differs from grouping.drop_prefixes"
        )
    if BAND_MASK != g["band_mask"]:
        probs.append("CONST: BAND_MASK differs from grouping.band_mask")
    if GROUPING_LINE.pattern != g["line_regex"]:
        probs.append("CONST: GROUPING_LINE differs from grouping.line_regex")
    return probs


_C2_FORBIDDEN_CI = re.compile(
    r"(?i)\b(correct|incorrect|key|score|confidence|conclusion|draft|answer|run_id)\b"
)
_C2_GRADE_BAND = {"HOLDS": "HIGH", "DOUBTFUL": "MEDIUM", "FAILS": "LOW"}


def c2_prompt_words(text: str) -> list[str]:
    """Forbidden vocabulary in a C2 check prompt: label, outcome or band words."""
    found = [m.group(0) for m in _C2_FORBIDDEN_CI.finditer(text)]
    found += [m.group(0) for m in BAND_TOKEN.finditer(text)]
    return found


def check_l2(p: Paths) -> list[str]:
    """Amendment A-3: the pilot problem set and its scorer are locked by sha256."""
    lv = locked_values(Path(p.doc).read_text())
    bad = []
    for key, path in (("PILOT_PROBLEMS_SHA256", p.pilot_problems), ("PILOT_SCORER_SHA256", p.pilot_scorer)):
        if lv.get(key) != sha256_file(path):
            bad.append(f"L2-SHA: {Path(path).name} does not hash to {key}")
    return bad


def check_c2prompt(p: Paths) -> list[str]:
    probs = []
    lv = locked_values(Path(p.doc).read_text())
    if lv.get("C2_CHECK_PROMPT_SHA256") != sha256_file(p.c2prompt):
        probs.append(
            "C2-PROMPT-SHA: c2-check-prompt.txt does not hash to C2_CHECK_PROMPT_SHA256"
        )
    t = Path(p.c2prompt).read_text()
    for slot in ("{CLAIM}", "{PROVENANCE}"):
        if t.count(slot) != 1:
            probs.append(f"C2-PROMPT-SLOT: {slot} appears {t.count(slot)} times")
    chk = json.loads(Path(p.prereg).read_text())["c2"]["check"]
    try:
        rx = re.compile(chk["reply_regex"])
    except re.error as e:
        return probs + [f"C2-REGEX: c2.check.reply_regex does not compile: {e}"]
    if chk["grade_band"] != _C2_GRADE_BAND:
        probs.append(f"C2-MAP: c2.check.grade_band is {chk['grade_band']}")
    shown = {m.group(1) for ln in t.splitlines() if (m := rx.match(ln))}
    if shown != set(_C2_GRADE_BAND):
        probs.append(f"C2-PROMPT-FORM: reply lines shown {sorted(shown)}, expected every grade")
    good = rx.match("GRADE: FAILS")
    if not good or good.group(1) not in chk["grade_band"]:
        probs.append("C2-REGEX: the reply pattern does not read GRADE: FAILS")
    bad = rx.match("GRADE: maybe")
    if bad and bad.group(1) in chk["grade_band"]:
        probs.append("C2-REGEX: the reply pattern reads GRADE: maybe as a grade")
    if not (isinstance(chk["cap"], int) and not isinstance(chk["cap"], bool) and chk["cap"] > 0):
        probs.append(f"C2-CAP: c2.check.cap is not a positive integer: {chk['cap']!r}")
    words = c2_prompt_words(t)
    if words:
        probs.append(f"C2-PROMPT-WORD: the prompt names {sorted(set(words))}")
    for fixture in ("Judge the conclusion below.", "Say HIGH when it holds."):
        if not c2_prompt_words(fixture):
            probs.append(f"C2-WORD-CHECK-BLIND: {fixture!r} was not flagged")
    return probs


def _select_five(ids):
    """The hand-check rule, written independently of the packet builder."""
    out, probs = [], set()
    for h, rid in sorted(
        (hashlib.sha256(r.encode("utf-8")).hexdigest(), r) for r in ids
    ):
        prob = rid.split("/", 1)[1]
        if prob not in probs:
            probs.add(prob)
            out.append(rid)
        if len(out) == 5:
            break
    return out


def _hc_table(text):
    if "## Hand-check table" not in text:
        return []
    t = text.split("## Hand-check table", 1)[1]
    return [ln for ln in t.splitlines() if ln.startswith("|")][:7]


def check_h1(p: Paths) -> list[str]:
    probs = []
    lv = locked_values(Path(p.doc).read_text())
    if lv.get("HANDCHECK_SHA256") != sha256_file(p.handcheck):
        probs.append("HANDCHECK-SHA: handcheck.md does not hash to HANDCHECK_SHA256")
    tab = _hc_table(Path(p.handcheck).read_text())
    if len(tab) != 7 or "\n".join(tab) not in Path(p.doc).read_text():
        probs.append(
            "HANDCHECK-TABLE: the hand-check table is not verbatim in the document"
        )
    ids = [f.stem.replace("__", "/") for f in LEDGER_DIR.glob("*.json")]
    want = json.loads(Path(p.prereg).read_text())["handcheck"]["run_ids"]
    if _select_five(ids) != want:
        probs.append(
            f"HANDCHECK-SELECTION: recomputed {_select_five(ids)}, locked {want}"
        )
    return probs


def check_p1() -> list[str]:
    cases = (
        ("G1: 1, 3\nG2: 2", 3, [[1, 3], [2]]),
        ("G1: 1\nG2: 2", 3, None),
        ("G1: 1, 2\nG2: 2, 3", 3, None),
        ("G1: 1, 2, 4", 3, None),
        ("Here are the groups:\nG1: 1,2\nG2: 3\nThat is all.", 3, [[1, 2], [3]]),
        ("Answers 1 and 2 match; 3 differs.", 3, None),
    )
    return [
        f"PARSE: {o!r} with n={n} gave {parse_grouping(o, n)!r}, expected {w!r}"
        for o, n, w in cases
        if parse_grouping(o, n) != w
    ]


# ---------------------------------------------------------------------------
# D1: restated stored counts.
# ---------------------------------------------------------------------------


def _review_counts():
    scored = {f.stem.replace("__", "/") for f in LEDGER_DIR.glob("*.json")}
    recs = sorted(BACKUP_RUNS.glob("*/*/.first-principles/independent-review-*.json"))
    c = {
        "records": len(recs),
        "on_scored": 0,
        "established": 0,
        "error": 0,
        "not_established": 0,
    }
    for r in recs:
        rid = "/".join(r.parts[-4:-2])
        if rid not in scored:
            continue
        c["on_scored"] += 1
        d = r.parent.parent
        rec = json.loads(r.read_text())
        hashes = set()
        for f in [d / "analysis.md", *sorted(r.parent.glob("analysis-*.md"))]:
            if f.is_file():
                hashes.add(
                    hashlib.sha256(
                        f.read_text(encoding="utf-8", errors="replace").encode()
                    ).hexdigest()
                )
        lowered = any("lowered from" in n for n in (rec.get("enforced") or []))
        if rec.get("analysis_sha256") in hashes or lowered:
            c["established"] += 1
            c["error"] += bool((rec.get("aggregate") or {}).get("error"))
        else:
            c["not_established"] += 1
    return c


def check_d1(p: Paths, backup=BACKUP_RUNS) -> list[str]:
    probs = []
    pre = json.loads(Path(p.prereg).read_text())
    pop, c3 = pre["population"], pre["c3"]
    old = json.loads(V923_PREREG.read_text())["population"]
    for mine, theirs in (
        ("stored_runs", "n_runs"),
        ("stored_excluded_cut_off", "excluded_cut_off"),
        ("stored_n_correct", "n_correct"),
        ("stored_n_wrong", "n_wrong"),
        ("stored_problems", "n_problems"),
    ):
        if pop[mine] != old[theirs]:
            probs.append(
                f"POPULATION: {mine} {pop[mine]} differs from the earlier {theirs} {old[theirs]}"
            )
    n_ledgers = len(list(LEDGER_DIR.glob("*.json")))
    if pop["stored_scored"] != n_ledgers:
        probs.append(
            f"POPULATION: stored_scored {pop['stored_scored']}, ledger files {n_ledgers}"
        )
    drops = json.loads(EXTRACT_REPORT.read_text())["drops"]["no_summary"]
    if (
        pop["stored_no_summary"] != len(drops)
        or pop["stored_runs"] - len(drops) != n_ledgers
    ):
        probs.append(
            "POPULATION: stored_no_summary does not match the dry-run drop list"
        )
    rows = json.loads(ROWS_PATH.read_text())["rows"]
    n_review = sum(
        1 for r in rows if r.get("review") is True
    )  # reads the review flag only
    if pop["stored_review_on_rows"] != n_review:
        probs.append(
            f"POPULATION: stored_review_on_rows {pop['stored_review_on_rows']}, rows {n_review}"
        )
    if backup.is_dir():
        missing = sum(
            1
            for f in backup.glob("*/*/analysis.md")
            if not re.search(
                r"^## Answer",
                f.read_text(encoding="utf-8", errors="replace"),
                re.MULTILINE,
            )
        )
        if pop["stored_answer_missing_files"] != missing:
            probs.append(
                f"POPULATION: stored_answer_missing_files {pop['stored_answer_missing_files']}, backup {missing}"
            )
        rc = _review_counts()
        want = {
            "records": c3["stored_records"],
            "on_scored": c3["stored_records_on_scored_runs"],
            "established": c3["stored_prereview_established"],
            "error": c3["stored_record_error_among_established"],
            "not_established": c3["stored_not_established"],
        }
        if rc != want:
            probs.append(f"C3-COUNTS: recomputed {rc}, locked {want}")
        if (
            c3["stored_measurable"]
            != c3["stored_prereview_established"]
            - c3["stored_record_error_among_established"]
        ):
            probs.append("C3-COUNTS: stored_measurable is not established less errors")
    else:
        print(
            "check-confidence-independent-prereg: backup legs of D1 skipped (local run backup absent)"
        )
    return probs


# ---------------------------------------------------------------------------
# E1, E2, E3: reference values, decision vectors, C2 mapping, recomputed here.
# ---------------------------------------------------------------------------


def _f(x) -> Fraction:
    return Fraction(str(x))


def _auroc(correct, score, w):
    """Pairwise AUROC in exact fractions."""
    pos = [s for s, c in zip(score, correct) if c == 1]
    neg = [s for s, c in zip(score, correct) if c == 0]
    if not pos or not neg:
        return None
    total = sum(
        (Fraction(1) if a > b else w if a == b else Fraction(0))
        for a in pos
        for b in neg
    )
    return total / (len(pos) * len(neg))


def _sm64(seed):
    m = 1 << 64
    s = seed % m
    while True:
        s = (s + 0x9E3779B97F4A7C15) % m
        z = s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) % m
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) % m
        yield z ^ (z >> 31)


def _problems(fx):
    return sorted(
        k for k, v in fx.items() if isinstance(v, list) and v and isinstance(v[0], dict)
    )


def _diff(fx, res, w, auroc_fn):
    runs = [r for p in res for r in fx[p]]
    c = [r["correct"] for r in runs]
    a = auroc_fn(c, [r["cand"] for r in runs], w)
    b = auroc_fn(c, [r["base"] for r in runs], w)
    return None if a is None or b is None else a - b


def _interval(diffs, tl, th):
    d = sorted(diffs)
    n = len(d)
    return d[math.ceil(n * tl) - 1], d[math.ceil(n * th) - 1]


def _cp(x, n, level):
    a = (1 - _f(level)) / 2
    tol = Fraction(1, 10**9)

    def tail(k_from, k_to, q):
        return sum(
            math.comb(n, k) * q**k * (1 - q) ** (n - k) for k in range(k_from, k_to + 1)
        )

    def solve(f):
        lo, hi = Fraction(0), Fraction(1)
        while hi - lo > tol:
            mid = (lo + hi) / 2
            if f(mid) < a:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    low = Fraction(0) if x == 0 else solve(lambda q: tail(x, n, q))
    high = Fraction(1) if x == n else 1 - solve(lambda q: tail(0, x, 1 - q))
    return low, high


def _close(got, want):
    return got is not None and round(float(got), 6) == round(float(want), 6)


def check_e1(p: Paths, auroc_fn=_auroc) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text())
    ref = pre["reference"]
    w = _f(pre["bands"]["auroc_tie_weight"])
    half = _f(pre["primary"]["family_alpha"]) / pre["primary"]["n_candidates"] / 2
    tl, th = half, 1 - half
    probs = []

    def eq(name, got, want):
        if not _close(got, want):
            probs.append(f"REF: {name} recomputed {got}, locked {want}")

    a = ref["auroc"]
    eq("auroc", auroc_fn(a["correct"], a["score"], w), a["value"])
    for key in ("enum", "enum_inconclusive"):
        fx = ref[key]
        ps = _problems(fx)
        ds = [_diff(fx, r, w, auroc_fn) for r in itertools.product(ps, repeat=len(ps))]
        ok = [x for x in ds if x is not None]
        eq(f"{key} point_diff", _diff(fx, ps, w, auroc_fn), fx["point_diff"])
        if (len(ds), ds.count(None)) != (fx["n_resamples"], fx["n_skipped"]):
            probs.append(f"REF: {key} resamples {len(ds)} skipped {ds.count(None)}")
        if key == "enum":
            lo, hi = _interval(ok, tl, th)
            eq("enum ci_low", lo, fx["ci_low"])
            eq("enum ci_high", hi, fx["ci_high"])
            eq(
                "enum resample (P1,P1,P2)",
                _diff(fx, ["P1", "P1", "P2"], w, auroc_fn),
                fx["resample_check_2"],
            )
        else:
            frac = Fraction(ds.count(None), len(ds))
            eq("enum_inconclusive skipped_fraction", frac, fx["skipped_fraction"])
            status = (
                "inconclusive"
                if frac > _f(pre["primary"]["max_skipped_fraction"])
                else "ok"
            )
            if status != fx["status"]:
                probs.append(f"REF: enum_inconclusive status {status}")
    g = _sm64(pre["primary"]["seed"])
    if [str(next(g)) for _ in range(3)] != ref["prng"]["first_outputs"]:
        probs.append("REF: splitmix64 first outputs differ")
    s = ref["prng"]["seeded"]
    ps = _problems(s)
    g = _sm64(s["seed"])
    ds = []
    for _ in range(s["b"]):
        ds.append(_diff(s, [ps[next(g) % len(ps)] for _ in ps], w, auroc_fn))
    ok = [x for x in ds if x is not None]
    lo, hi = _interval(ok, tl, th)
    eq("seeded point_diff", _diff(s, ps, w, auroc_fn), s["point_diff"])
    eq("seeded ci_low", lo, s["ci_low"])
    eq("seeded ci_high", hi, s["ci_high"])
    eq(
        "seeded ci_low_95",
        _interval(ok, Fraction(1, 40), Fraction(39, 40))[0],
        s["ci_low_95"],
    )
    if ds.count(None) != s["n_skipped"]:
        probs.append(f"REF: seeded skipped {ds.count(None)}")
    for k, (x, n, lo, hi) in ref["cp"].items():
        a, b = _cp(x, n, pre["secondary"]["cp_level"])
        eq(f"cp {k} lower", a, lo)
        eq(f"cp {k} upper", b, hi)
    rc = ref["risk_coverage"]
    n = len(rc["correct"])
    for op, ok_band in (
        ("HIGH", lambda b: b == 2),
        ("HIGH_MEDIUM", lambda b: b >= 1),
        ("ALL", lambda b: True),
    ):
        sel = [c for c, b in zip(rc["correct"], rc["band"]) if ok_band(b)]
        eq(f"{op} coverage", Fraction(len(sel), n), rc[op]["coverage"])
        eq(
            f"{op} selective_risk",
            Fraction(sel.count(0), len(sel)),
            rc[op]["selective_risk"],
        )
    wi = ref["within"]
    vals = []
    for prob in sorted(set(wi["problem"])):
        idx = [i for i, q in enumerate(wi["problem"]) if q == prob]
        v = auroc_fn([wi["correct"][i] for i in idx], [wi["score"][i] for i in idx], w)
        if v is not None:
            vals.append(v)
    eq("within mean", sum(vals) / len(vals), wi["mean"])
    if len(vals) != wi["n_problems"]:
        probs.append(f"REF: within n_problems {len(vals)}")
    return probs


def _high_ok(cn, cw, bn, bw, n_runs, ratio):
    if cn == 0:
        return bn == 0
    if bn == 0:
        return True
    if Fraction(cw, cn) > Fraction(bw, bn):
        return False
    return ratio is None or Fraction(cn, n_runs) >= ratio * Fraction(bn, n_runs)


def check_e2(p: Paths) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text())
    g, ce = pre["gonogo"], pre["ceiling"]
    dec = pre["reference"]["decision"]
    probs = []
    for name, v in dec["final"].items():
        f = g["final"]
        if (
            v["n_wrong"] < f["min_wrong"]
            or v["n_wrong_problems"] < f["min_wrong_problems"]
            or _f(v["skipped_fraction"]) > _f(pre["primary"]["max_skipped_fraction"])
        ):
            got = "inconclusive"
        else:
            usable = (
                v["bands_used"] >= pre["usability"]["min_bands_used"]
                and v["max_band_runs"] <= v["n_runs"] - v["n_wrong"]
            )
            ok = (
                _f(v["ci_low"]) > _f(f["lower_bound_above"])
                and _f(v["auroc"]) >= _f(f["min_auroc"])
                and usable
                and _high_ok(
                    v["cand_high_n"],
                    v["cand_high_wrong"],
                    v["base_high_n"],
                    v["base_high_wrong"],
                    v["n_runs"],
                    _f(f["high_coverage_min_ratio"]),
                )
            )
            got = "go" if ok else "no-go"
        if got != v["expected"]:
            probs.append(
                f"DECISION: final {name} recomputed {got}, locked {v['expected']}"
            )
    pl = g["pilot"]
    for name, v in dec["pilot"].items():
        need = (
            -(-pl["target_wrong"] * v["n_runs"] // v["n_wrong"])
            if v["n_wrong"]
            else None
        )
        left = min(ce["total"] - v["runs_spent"] - ce["phase105"], ce["phase104"])
        if need is None or need > left:
            got = "stop"
        elif (
            Fraction(v["n_valid"], v["n_runs"]) >= _f(pl["min_valid_fraction"])
            and v["n_wrong_problems"] >= pl["min_wrong_problems"]
        ):
            got = "pass"
        else:
            got = "rewrite" if v["attempt"] <= pl["max_rewrites"] else "stop"
        if got != v["expected"]:
            probs.append(
                f"DECISION: pilot {name} recomputed {got}, locked {v['expected']}"
            )
    for name, v in dec["interim"].items():
        if v["n_wrong"] < g["interim"]["after_wrong"]:
            got = "not yet"
        else:
            cands = (v["c1_auroc"], v["c2_auroc"], v["c3_auroc"])
            got = (
                "continue"
                if any(_f(c) > _f(v["base_auroc"]) for c in cands)
                else "stop"
            )
        if got != v["expected"]:
            probs.append(
                f"DECISION: interim {name} recomputed {got}, locked {v['expected']}"
            )
    for name, v in dec["confirmation"].items():
        ok = _f(v["cand_auroc"]) > _f(v["base_auroc"]) and _high_ok(
            v["cand_high_n"],
            v["cand_high_wrong"],
            v["base_high_n"],
            v["base_high_wrong"],
            1,
            None,
        )
        got = "replicated" if ok else "not replicated"
        if got != v["expected"]:
            probs.append(
                f"DECISION: confirmation {name} recomputed {got}, locked {v['expected']}"
            )
    return probs


def check_e3(p: Paths) -> list[str]:
    pre = json.loads(Path(p.prereg).read_text())
    c2 = pre["c2"]
    old = json.loads(V923_PREREG.read_text())
    holds = {
        k: old["mass"][k]["holds"]
        for k in ("read_at_source", "user_stated", "recalled")
    }
    holds.update({k: v["holds"] for k, v in old["assumption_mass"].items()})
    probs = []
    for kind, grade in c2["proxy_grade"].items():
        h = _f(holds[kind])
        want = (
            "HIGH"
            if h >= _f(c2["grade_high_min"])
            else "MEDIUM"
            if h >= _f(c2["grade_medium_min"])
            else "LOW"
        )
        if grade != want:
            probs.append(
                f"C2-GRADE: {kind} is {grade}, the mass {holds[kind]} gives {want}"
            )
    inputs = [
        v
        for f in LEDGER_DIR.glob("*.json")
        for v in json.loads(f.read_text())["inputs"].values()
    ]
    ub = sum(
        1
        for v in inputs
        if v["kind"] in ("assumption", "unknown_assumption")
        and (v.get("type") or "").strip().lower().split("(")[0].strip()
        not in ("physical law", "current constraint", "convention")
    )
    if (ub, len(inputs)) != (
        c2["input_census"]["untested_belief"],
        c2["input_census"]["total"],
    ):
        probs.append(f"C2-CENSUS: recomputed {ub} of {len(inputs)}")
    if not c2["stored_band"].startswith("none"):
        probs.append(
            "C2-DROPPED: prereg.json no longer says C2 has no stored-data band"
        )
    doc = _normalise(Path(p.doc).read_text())
    for sentence in (
        "C2 has no stored-data band",
        "The proxy is therefore degenerate by construction and dropped",
    ):
        if sentence not in doc:
            probs.append(f"C2-DROPPED: the document no longer says {sentence!r}")
    return probs


# ---------------------------------------------------------------------------
# M1: the grouping input carries no band, band line or run id.
# ---------------------------------------------------------------------------

_M1_FIXTURE = {
    "armA/prob-x": "# T\n## Answer\n\n**Band (from §6):** HIGH because\nThe figure is 42 kg; LOW risk, MEDIUM cost.\n"
    "**Confidence:** MEDIUM\n**Pre-check:** C1 HIGH\n\n## 6. Conclusion\n**Confidence:** HIGH secret\n",
    "armB/prob-x": "## Answer\nAbout 42 kg, HIGHER than expected.\n## 1. Problem\nLOW\n",
    "armC/prob-x": "## 1. Problem\nno answer here\n",
}


def _masked_ok(text, run_ids):
    probs = []
    body = text.split("Answer 1:", 1)[-1] if "Answer 1:" in text else text
    if BAND_TOKEN.search(body):
        probs.append("a band token survives")
    if any(pfx in body for pfx in GROUPING_DROP_PREFIXES):
        probs.append("a dropped prefix survives")
    if any(rid in text for rid in run_ids):
        probs.append("a run id appears")
    return probs


def check_m1(p: Paths, backup=BACKUP_RUNS) -> list[str]:
    prompt = Path(p.prompt).read_text()
    text, numbering = grouping_input(_M1_FIXTURE, "1", prompt)
    probs = [f"FIXTURE: {q}" for q in _masked_ok(text, list(_M1_FIXTURE))]
    if sorted(numbering.values()) != ["armA/prob-x", "armB/prob-x"]:
        probs.append(f"FIXTURE: numbering {numbering}")
    if "42 kg" not in text or "HIGHER" not in text or "secret" in text:
        probs.append("FIXTURE: the Answer section was not cut as locked")
    if backup.is_dir():
        scored = sorted(f.stem.replace("__", "/") for f in LEDGER_DIR.glob("*.json"))
        by_problem: dict[str, dict] = {}
        for rid in scored:
            f = backup / rid / "analysis.md"
            if f.is_file():
                by_problem.setdefault(rid.split("/", 1)[1], {})[rid] = f.read_text(
                    encoding="utf-8", errors="replace"
                )
        for prob, answers in sorted(by_problem.items()):
            for seed in json.loads(Path(p.prereg).read_text())["grouping"][
                "pass_seeds"
            ]:
                text, _ = grouping_input(answers, seed, prompt)
                probs += [
                    f"STORED {prob} seed {seed}: {q}"
                    for q in _masked_ok(text, list(answers))
                ]
    else:
        print(
            "check-confidence-independent-prereg: stored leg of M1 skipped (local run backup absent)"
        )
    return probs


# ---------------------------------------------------------------------------
# F1: mutations in temporary copies.
# ---------------------------------------------------------------------------


def _mutate_leaf(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v + 1 if float(v).is_integer() else v + 0.001
    return str(v) + "x"


def _set_path(obj, path, value):
    parts = path.split(".")
    cur = obj
    for part in parts[:-1]:
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    if isinstance(cur, list):
        cur[int(parts[-1])] = value
    else:
        cur[parts[-1]] = value


def _copy_all(tmp: Path) -> Paths:
    out = {}
    for name, src in (
        ("doc", DOC_PATH),
        ("prereg", PREREG_PATH),
        ("prompt", PROMPT_PATH),
        ("handcheck", HANDCHECK_PATH),
        ("c2prompt", C2_PROMPT_PATH),
        ("pilot_problems", PILOT_PROBLEMS_PATH),
        ("pilot_scorer", PILOT_SCORER_PATH),
    ):
        dst = tmp / src.name
        dst.write_bytes(src.read_bytes())
        out[name] = dst
    return Paths(**out)


def _rewrite_lock(doc: Path, key: str, sha: str):
    doc.write_text(
        re.sub(rf"^{key} = .*$", f"{key} = {sha}", doc.read_text(), flags=re.MULTILINE)
    )


def check_f1() -> list[str]:
    survived: list[str] = []
    leaves = flatten(json.loads(PREREG_PATH.read_text()))
    cells = binding_cells(DOC_PATH.read_text())
    with tempfile.TemporaryDirectory() as td:
        p = _copy_all(Path(td))
        base_text = DOC_PATH.read_text()
        for path, v in leaves.items():
            data = json.loads(PREREG_PATH.read_text())
            _set_path(data, path, _mutate_leaf(v))
            p.prereg.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
            p.doc.write_text(base_text)
            _rewrite_lock(p.doc, "PREREG_JSON_SHA256", sha256_file(p.prereg))
            if not (check_a1(p) + check_b1(p)):
                survived.append(f"leaf {path}")
        data = json.loads(PREREG_PATH.read_text())
        first = next(iter(leaves))
        _set_path(data, first, _mutate_leaf(leaves[first]))
        p.prereg.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        p.doc.write_text(base_text)
        if not check_a1(p):
            survived.append("leaf edit without sha rewrite")
        p.prereg.write_bytes(PREREG_PATH.read_bytes())
        for c in cells:
            lines = base_text.splitlines()
            row = _split_row(lines[c["line"]])
            row[c["col"]] = (
                (c["value"] + "x") if c["kind"] == "path" else (c["value"] + "1")
            )
            if c["kind"] == "path":
                row[c["col"]] = f"`{row[c['col']]}`"
            lines[c["line"]] = "| " + " | ".join(row) + " |"
            p.doc.write_text("\n".join(lines) + "\n")
            if not check_b1(p):
                survived.append(f"table cell {c['path']} ({c['kind']})")
        for phrase, numbers in _PROSE_PINS:
            loose = r"\s+".join(re.escape(w) for w in phrase.split())
            m = re.search(loose, base_text)
            if not m:
                survived.append(f"prose pin not found {phrase!r}")
                continue
            for _path, written, _dp in numbers:
                seg = _token_re(written).sub(
                    _mutate_written(written), m.group(0), count=1
                )
                p.doc.write_text(base_text[: m.start()] + seg + base_text[m.end() :])
                if not check_b2(p):
                    survived.append(f"prose number {written!r} in {phrase!r}")
        p.doc.write_text(base_text)
        for key, fn in (
            ("PREREG_JSON_SHA256", check_a1),
            ("GROUPING_PROMPT_SHA256", check_c1),
            ("C2_CHECK_PROMPT_SHA256", check_c2prompt),
            ("PILOT_PROBLEMS_SHA256", check_l2),
            ("PILOT_SCORER_SHA256", check_l2),
            ("GROUPING_INPUT_SHA256", check_c1),
            ("HANDCHECK_SHA256", check_h1),
        ):
            p.doc.write_text(base_text)
            cur = locked_values(base_text)[key]
            _rewrite_lock(p.doc, key, ("0" if cur[0] != "0" else "1") + cur[1:])
            if not fn(p):
                survived.append(f"lock line {key}")
        p.doc.write_text(base_text)
        # a whole binding row deleted: only the coverage check can see a leaf go missing.
        row_line = next(c["line"] for c in cells if c["kind"] == "path")
        lines = base_text.splitlines()
        del lines[row_line]
        p.doc.write_text("\n".join(lines) + "\n")
        if not check_b1(p):
            survived.append("binding row deleted")
        p.doc.write_text(base_text)
        p.prompt.write_bytes(PROMPT_PATH.read_bytes() + b" ")
        if not check_c1(p):
            survived.append("grouping prompt byte")
        p.prompt.write_bytes(PROMPT_PATH.read_bytes())
        p.c2prompt.write_bytes(C2_PROMPT_PATH.read_bytes() + b" ")
        if not check_c2prompt(p):
            survived.append("C2 check prompt byte")
        p.c2prompt.write_bytes(C2_PROMPT_PATH.read_bytes())
        for attr, src, label in (("pilot_problems", PILOT_PROBLEMS_PATH, "pilot problem-set byte"),
                                 ("pilot_scorer", PILOT_SCORER_PATH, "pilot scorer byte")):  # fmt: skip
            getattr(p, attr).write_bytes(src.read_bytes() + b" ")
            if not check_l2(p):
                survived.append(label)
            getattr(p, attr).write_bytes(src.read_bytes())
        p.handcheck.write_bytes(HANDCHECK_PATH.read_bytes() + b" ")
        if not check_h1(p):
            survived.append("hand-check byte")
        p.handcheck.write_bytes(HANDCHECK_PATH.read_bytes())
        anchor = "\n## 1. What this test cannot show"
        p.doc.write_text(
            base_text.replace(anchor, "\nThe pilot uses 17 runs.\n" + anchor, 1)
        )
        if not check_b3(p):
            survived.append("inserted unpinned number")
    return [f"MUTATION-SURVIVED: {s}" for s in survived]


# ---------------------------------------------------------------------------
# Self-test.
# ---------------------------------------------------------------------------


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(
            f"check-confidence-independent-prereg --self-test: {cid} {'FAIL' if problems else 'PASS'}"
        )
        if problems:
            failures.append(cid)
            for q in problems:
                print(f"    {q}")

    real = Paths()
    control("A1-prereg-json-sha", check_a1(real))
    control("B1-tables-equal-json", check_b1(real))
    control("B2-prose-pins", check_b2(real))
    control("B3-no-unpinned-number", check_b3(real))
    control("C1-grouping-prompt-and-input", check_c1(real))
    control("C2-check-prompt-locked", check_c2prompt(real))
    control("L2-pilot-set-locked", check_l2(real))
    control("H1-handcheck-locked", check_h1(real))
    control("D1-population-crosscheck", check_d1(real))
    control("E1-reference-vectors", check_e1(real))
    control("E2-decision-vectors", check_e2(real))
    control("E3-c2-mapping-census-dropped", check_e3(real))
    control("M1-grouping-input-masked", check_m1(real))
    control("P1-grouping-parse", check_p1())
    control("F1-locked-constant-mutation", check_f1())
    g1 = []
    if not check_e1(real, auroc_fn=lambda *a, **k: Fraction(1, 2)):
        g1.append(
            "STUB-UNDETECTED: E1 passed with an AUROC that always returns one half"
        )
    control("G1-auroc-stub-detected", g1)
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
            f"check-confidence-independent-prereg --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})"
        )
        return 1
    print(
        f"check-confidence-independent-prereg --self-test: PASS ({len(_CONTROL_IDS)} controls)"
    )
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": sorted(
            [
                "docs/confidence-independent-preregistration.md",
                "tests/confidence-independent/c2-check-prompt.txt",
                "tests/confidence-independent/grouping-prompt.txt",
                "tests/confidence-independent/handcheck.md",
                "tests/confidence-independent/prereg.json",
                "tests/confidence-pilot/problems.json",
                "scripts/conf-pilot-score.py",
            ]
        ),
        "disclosed_bounds_anchors": [
            "it makes no model call and runs no live agent",
            "a pass proves the numbers are locked, not that any candidate works",
            "the stored answers are re-masked only where the local backup exists",
            "number words are pinned only where a phrase pins them",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    ap.add_argument(
        "--fingerprint", action="store_true", help="print grouping_input_fingerprint()"
    )
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.fingerprint:
        print(grouping_input_fingerprint())
        return 0
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
