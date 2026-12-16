#!/usr/bin/env python3
"""CONF-PREREG -- the confidence-from-evidence pre-registration is binding, not advisory.

The pre-registration (docs/confidence-ds-preregistration.md) fixes every number that
decides the confidence test before any new data exists. This script makes that
mechanical. It pins, using the standard library only, these files:

  tests/confidence-ds/prereg.json         the canonical locked constants
  docs/confidence-ds-preregistration.md   its binding tables and the sha256 block
  tests/confidence-ds/rater-prompt.txt    the verbatim rater prompt, byte for byte
  tests/confidence-ds/baseline-rows.json  the baseline population, from which the
                                          old-band AUROC, Brier, band rates and flip
                                          count are recomputed here
  tests/confidence-ds/run-manifest.json   the sha256 of every stored run file

It also recomputes the worked examples, including the cautious-rule vectors of the
reviewer panel, with a small Dempster-Shafer implementation of its own (it imports no
calculator) and the power table from the
Hanley-McNeil formula, and reproduces the locked DeLong reference vector with its own
paired-AUROC implementation. `--self-test` is offline; it makes no model call and runs no
live agent. Its must-fail controls edit every locked leaf, every binding-table cell,
every pinned prose number, the rater prompt and baseline rows in temporary copies and
require a failure each time, and a stubbed AUROC that always returns 0.5 must be
caught. It also holds the reference rater-input masking rule (`rater_input`) and
requires that no band token survives it.

What it cannot see: whether the evidence interval works (only a live G-99 GO speaks
to that); and whether the manifest's files still exist, since the run backup is local
and uncommitted -- the on-disk re-hash leg runs only where the backup is present and
says so when it is skipped.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import re
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = REPO_ROOT / "docs" / "confidence-ds-preregistration.md"
PREREG_PATH = REPO_ROOT / "tests" / "confidence-ds" / "prereg.json"
PROMPT_PATH = REPO_ROOT / "tests" / "confidence-ds" / "rater-prompt.txt"
ROWS_PATH = REPO_ROOT / "tests" / "confidence-ds" / "baseline-rows.json"
MANIFEST_PATH = REPO_ROOT / "tests" / "confidence-ds" / "run-manifest.json"
BACKUP_RUNS = REPO_ROOT / ".claude" / "bench-backup" / "runs"

_CONTROL_IDS = (
    "A1-prereg-json-sha",
    "B1-tables-equal-json",
    "B2-prose-pins",
    "C1-rater-prompt-sha",
    "D1-baseline-recompute",
    "D2-manifest-integrity",
    "E1-worked-examples",
    "E2-power-recompute",
    "F1-locked-constant-mutation",
    "G1-auroc-stub-detected",
    "H1-delong-reference",
    "M1-rater-input-masked",
    "N1-g97-non-degeneracy",
    "R1-roster-complete",
)
# Written separately from _CONTROL_IDS: R1 compares the controls that ran with this
# lock, so removing a control from both the call sequence and _CONTROL_IDS still fails.
_ROSTER_LOCK = (
    "A1-prereg-json-sha", "B1-tables-equal-json", "B2-prose-pins",
    "C1-rater-prompt-sha", "D1-baseline-recompute", "D2-manifest-integrity",
    "E1-worked-examples", "E2-power-recompute", "F1-locked-constant-mutation",
    "G1-auroc-stub-detected", "H1-delong-reference", "M1-rater-input-masked",
    "N1-g97-non-degeneracy", "R1-roster-complete",
)  # fmt: skip

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_BANDS = ("HIGH", "MEDIUM", "LOW")
# The rater-input rule of section 7: the sections sent, the line prefixes removed, the
# band token masked and its replacement.
RATER_SECTIONS = (2, 3, 4, 6)
RATER_DROP_PREFIXES = ("**Confidence:**", "**Pre-check:**")
BAND_TOKEN = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")
BAND_MASK = "[band removed]"
_SECTION_HEAD = re.compile(r"^#{1,2} ")
# builder exclusion label -> prereg.json population key
_EXCLUDED_KEYS = {
    "no judge verdict / undelivered": "excluded_no_judge_verdict",
    "cut off at 10 min": "excluded_cut_off",
    "network error": "excluded_network_error",
    "no confidence level found": "excluded_no_band",
    "author model mismatch": "excluded_author_model_mismatch",
}


class Paths:
    """The five files the gate reads; self-test controls point it at temp copies."""

    def __init__(
        self,
        doc=DOC_PATH,
        prereg=PREREG_PATH,
        prompt=PROMPT_PATH,
        rows=ROWS_PATH,
        manifest=MANIFEST_PATH,
    ):
        self.doc, self.prereg, self.prompt, self.rows, self.manifest = (
            doc,
            prereg,
            prompt,
            rows,
            manifest,
        )


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(Path(p).read_bytes())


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


def flatten(obj, prefix: str = "") -> dict[str, object]:
    """Leaves of a JSON value by dotted path; lists are addressed by index."""
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}.{i}" if prefix else str(i)))
    else:
        out[prefix] = obj
    return out


# ---------------------------------------------------------------------------
# Binding tables: every Markdown table whose first header cell is `Key`.
# ---------------------------------------------------------------------------


def _split_row(line: str) -> list[str]:
    s = line.strip()
    s = s.removeprefix("|")
    s = s.removesuffix("|")
    return [c.strip() for c in s.split("|")]


def _clean(cell: str) -> str:
    c = cell.strip()
    if len(c) >= 2 and c.startswith("`") and c.endswith("`"):
        c = c[1:-1]
    return c


def binding_cells(doc_text: str) -> list[dict]:
    """One record per value cell and per path cell of every binding table.

    Each record: kind ('path' | 'value'), line (index), col, raw, path (the leaf the
    cell names; for a path cell, the row path itself), value (cleaned text).
    """
    lines = doc_text.splitlines()
    cells: list[dict] = []
    i = 0
    while i < len(lines):
        if (
            lines[i].lstrip().startswith("|")
            and _clean(_split_row(lines[i])[0]) == "Key"
        ):
            header = [_clean(c) for c in _split_row(lines[i])]
            j = i + 2  # skip the separator row
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                row = _split_row(lines[j])
                path = _clean(row[0])
                cells.append(
                    {"kind": "path", "line": j, "col": 0, "path": path, "value": path}
                )
                for col in range(2, min(len(header), len(row))):
                    raw = row[col]
                    if raw == "":
                        continue  # a blank cell names no leaf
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


def check_a1(p: Paths) -> list[str]:
    doc = Path(p.doc).read_text()
    lv = locked_values(doc)
    probs = []
    for key in (
        "PREREG_JSON_SHA256",
        "RATER_PROMPT_SHA256",
        "BASELINE_ROWS_SHA256",
        "RUN_MANIFEST_SHA256",
    ):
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
    cells = [c for c in binding_cells(Path(p.doc).read_text()) if c["kind"] == "value"]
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
    for c in cells:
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
# Prose pins: every go/no-go number and population count written in running text.
# ---------------------------------------------------------------------------

# Each entry: an exact phrase of the document (whitespace-normalised), and for each
# number in it, the prereg.json leaf it restates, the number as written, and the
# decimals the leaf is rounded to before comparison (None: compared as is). A list
# leaf compares by its length.
_PROSE_PINS = (
    ("reads three problems, 36 runs of which 10 are wrong", (
        ("baseline.g97.problems", "three", None),
        ("baseline.g97.n_runs", "36", None),
        ("baseline.g97.n_wrong", "10", None))),
    ("With a main block of 80 runs, or 68 after a retried pilot, the paired test detects at 80% power only an AUROC gain of about 0.16 to 0.26", (
        ("budget.main_max", "80", None),
        ("budget.main_max_if_pilot_retried", "68", None),
        ("power.power", "80%", None),
        ("power.scenarios.1.mdd_r05", "0.16", 2),
        ("power.scenarios.2.mdd_r0", "0.26", 2))),
    ("maps to correct rates of 0.75 or more", (
        ("baseline.band_correct_rate_low", "0.75", None),)),
    ("one call per run, one at a time, after generation", (
        ("rater.calls_per_run", "one", None),
        ("rater.concurrency", "one", None))),
    ("the main block (80) and the main block after a retried pilot (68), each at 33% wrong (the pilot threshold) and at 50% wrong", (
        ("budget.main_max", "80", None),
        ("budget.main_max_if_pilot_retried", "68", None),
        ("power.scenarios.0.wrong_fraction", "33%", None),
        ("power.scenarios.1.wrong_fraction", "50%", None))),
    ("Computed on the runs of the three problems above", (
        ("baseline.g97.problems", "three", None),)),
    ("All three smoke runs emit a ledger that passes the phase-98 checks, after at most one fix round", (
        ("gates.g98.smoke_runs", "three", None),
        ("gates.g98.required_pass", "three", None),
        ("gates.g98.max_fix_rounds", "one", None))),
    ("At least 4 of the 12 pilot runs must be wrong", (
        ("gates.g99_pilot.min_wrong", "4", None),
        ("gates.g99_pilot.runs", "12", None))),
    ("re-piloted once; a second failure is STOP", (
        ("gates.g99_pilot.max_retries", "once", None),)),
    ("After 40 main-block runs: STOP if AUROC_new is less than or equal to AUROC_old", (
        ("gates.g99_interim.after_runs", "40", None),)),
    ("STOP if fewer than 8 of the 40 are wrong", (
        ("gates.g99_interim.min_wrong", "8", None),
        ("gates.g99_interim.after_runs", "40", None))),
    ("the lower bound of the DeLong two-sided 95% interval of (AUROC_new − AUROC_old) above 0; AUROC_new at least 0.70", (
        ("gates.g99_final.ci_sides", "two", None),
        ("gates.g99_final.ci_level", "95%", None),
        ("gates.g99_final.lower_bound_above", "0", None),
        ("gates.g99_final.min_auroc_new", "0.70", None))),
    ("If more than 10% of a block's runs are dropped", (
        ("gates.max_dropped_fraction", "10%", None),)),
    ("The main block is at most 80 runs, or 68 if the pilot was retried", (
        ("budget.main_max", "80", None),
        ("budget.main_max_if_pilot_retried", "68", None))),
    ("is 95 agent runs (3 smoke, the pilot, the main block) and 171 Haiku calls", (
        ("budget.agent_run_ceiling", "95", None),
        ("gates.g98.smoke_runs", "3", None),
        ("budget.haiku_call_ceiling", "171", None))),
    ("Agent runs use the existing runner, one at a time", (
        ("budget.concurrency", "one", None),)),
    ("token in 56 of the 262 runs' rater", (
        ("population.n_runs", "262", None),)),
    ("Four of the 262 baseline runs", (
        ("population.n_runs", "262", None),)),
    ("within a relative tolerance of 0.005 of the claimed value", (
        ("arithmetic.tolerance_rel", "0.005", None),)),
    ("readout band over the 262-run population, less any dropped run, must use at least two bands", (
        ("population.n_runs", "262", None),
        ("gates.g97.min_bands_used", "two", None))),
    ("With nothing dropped that cap is 252 of 262 runs", (
        ("population.n_correct", "252", None),
        ("population.n_runs", "262", None))),
    ("a loosening from 0.90 to 252/262", (
        ("population.n_correct", "252", None),
        ("population.n_runs", "262", None))),
    ("`gates.g97.min_bands_used` stays at two", (
        ("gates.g97.min_bands_used", "two", None),)),
    ("|value − claimed| ≤ tolerance × max(|claimed|, floor), with the floor at 1e-12", (
        ("arithmetic.tolerance_floor", "1e-12", None),)),
    ("Belief and K are compared rounded to 9 decimal places", (
        ("band.compare_decimals", "9", None),)),
    ("a figure is a numeric token with at least 2 digits", (
        ("dryrun.gt.figure_min_digits", "2", None),)),
    ("A quote is a double-quoted string of at least 12 characters", (
        ("dryrun.gt.quote_min_chars", "12", None),)),
    ("at least 50% of its evidence strings, rounded up", (
        ("dryrun.gt.backed_fraction", "50%", None),)),
    ("any of the 9 phrases in the table below", (
        ("dryrun.rivals.phrases", "9", None),)),
    ("Each call has a timeout of 600 seconds", (
        ("dryrun.rater.timeout_s", "600", None),)),
    ("waits 60, 300 and 1200 seconds before its 3 retries", (
        ("dryrun.rater.retry_waits_s.0", "60", None),
        ("dryrun.rater.retry_waits_s.1", "300", None),
        ("dryrun.rater.retry_waits_s.2", "1200", None),
        ("dryrun.rater.retry_waits_s", "3", None))),
    ("at most 45 Haiku invocations in phase 97, retries included", (
        ("dryrun.rater.max_invocations", "45", None),)),
    ("Measured on the format of the 262 stored runs", (
        ("population.n_runs", "262", None),)),
)  # fmt: skip
_WORD_NUMBERS = {"one": 1, "once": 1, "two": 2, "three": 3}


def _normalise(text: str) -> str:
    return " ".join(text.split())


def _get_path(obj, path: str):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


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


def check_c1(p: Paths) -> list[str]:
    probs = []
    lv = locked_values(Path(p.doc).read_text())
    raw = Path(p.prompt).read_bytes()
    if lv.get("RATER_PROMPT_SHA256") != sha256_bytes(raw):
        probs.append(
            "PROMPT-SHA: rater-prompt.txt does not hash to RATER_PROMPT_SHA256"
        )
    text = raw.decode("utf-8", "replace")
    if text.count("{ANALYSIS_SECTIONS}") != 1:
        probs.append("PROMPT-SLOT: {ANALYSIS_SECTIONS} must appear exactly once")
    for tok in ("SUPPORTS", "DOES-NOT-SUPPORT", "UNDECIDABLE"):
        if tok not in text:
            probs.append(f"PROMPT-TOKEN: verdict {tok} absent")
    if "C<n>.<k>:" not in text:
        probs.append("PROMPT-FORMAT: output line form C<n>.<k>: absent")
    locked = lv.get("RATER_INPUT_SHA256", "")
    if not _HEX64.match(locked):
        probs.append(
            "LOCK-MISSING: RATER_INPUT_SHA256 absent or not 64 hex in the locked block"
        )
    elif locked != rater_input_fingerprint():
        probs.append(
            "RATER-INPUT-SHA: rater_input or its constants differ from the locked fingerprint"
        )
    return probs


# ---------------------------------------------------------------------------
# Baseline recomputation, from the committed rows only.
# ---------------------------------------------------------------------------


def auroc(rows, score_fn):
    """P(score(correct) > score(wrong)) + 0.5 P(tie); None when a class is empty."""
    pos = [score_fn(r) for r in rows if r["correct"] == 1]
    neg = [score_fn(r) for r in rows if r["correct"] == 0]
    if not pos or not neg:
        return None
    total = 0.0
    for a in pos:
        for b in neg:
            total += 1.0 if a > b else (0.5 if a == b else 0.0)
    return total / (len(pos) * len(neg))


def check_d1(p: Paths, auroc_fn=None) -> list[str]:
    auroc_fn = auroc_fn or auroc
    probs = []
    pre = json.loads(Path(p.prereg).read_text())
    lv = locked_values(Path(p.doc).read_text())
    if lv.get("BASELINE_ROWS_SHA256") != sha256_file(p.rows):
        probs.append(
            "ROWS-SHA: baseline-rows.json does not hash to BASELINE_ROWS_SHA256"
        )
    data = json.loads(Path(p.rows).read_text())
    rows = data["rows"]
    ordinal = {
        "HIGH": pre["old_score"]["ordinal_high"],
        "MEDIUM": pre["old_score"]["ordinal_medium"],
        "LOW": pre["old_score"]["ordinal_low"],
    }
    label_eq = pre["label"]["correct_when_answer_correct_equals"]
    for r in rows:
        if r["band"] not in ordinal:
            probs.append(f"ROW-BAND: {r['run_id']} has band {r['band']!r}")
        if r["correct"] != (1 if r["answer_correct"] == label_eq else 0):
            probs.append(
                f"ROW-LABEL: {r['run_id']} correct={r['correct']} disagrees with answer_correct={r['answer_correct']}"
            )
    score = lambda r: ordinal[r["band"]]
    tie = pre["old_score"]["tie_credit"]
    if tie != 0.5:
        probs.append(
            f"TIE-CREDIT: the checker's AUROC credits ties 0.5, the lock says {tie}"
        )
    base = pre["baseline"]
    pop = pre["population"]

    def eq(name, got, want):
        if got is None or round(got, 6) != want:
            probs.append(f"BASELINE: {name} recomputes to {got}, locked {want}")

    rates = {}
    for b in _BANDS:
        x = [r for r in rows if r["band"] == b]
        rates[b] = sum(r["correct"] for r in x) / len(x) if x else None
        eq(
            f"band_correct_rate_{b.lower()}",
            rates[b],
            base[f"band_correct_rate_{b.lower()}"],
        )
    eq("auroc_old_all", auroc_fn(rows, score), base["auroc_old_all"])
    if all(v is not None for v in rates.values()):
        brier = sum((rates[r["band"]] - r["correct"]) ** 2 for r in rows) / len(rows)
        eq("brier_old_all", brier, base["brier_old_all"])
    problems = sorted({r["problem"] for r in rows})
    flips = sum(
        1
        for q in problems
        if len({r["band"] for r in rows if r["problem"] == q and r["correct"] == 1}) > 1
    )
    for name, got, want in (
        ("flip_problems", flips, base["flip_problems"]),
        ("flip_total", len(problems), base["flip_total"]),
        ("n_runs", len(rows), pop["n_runs"]),
        ("n_correct", sum(r["correct"] for r in rows), pop["n_correct"]),
        ("n_wrong", sum(1 - r["correct"] for r in rows), pop["n_wrong"]),
        ("n_problems", len(problems), pop["n_problems"]),
    ):
        if got != want:
            probs.append(f"BASELINE: {name} recomputes to {got}, locked {want}")
    for label, key in _EXCLUDED_KEYS.items():
        got = len(data["excluded"].get(label, []))
        if got != pop[key]:
            probs.append(
                f"POPULATION: excluded {label!r} is {got}, locked {key}={pop[key]}"
            )
    g97 = [r for r in rows if r["problem"] in set(base["g97"]["problems"])]
    for name, got, want in (
        ("g97.n_runs", len(g97), base["g97"]["n_runs"]),
        ("g97.n_wrong", sum(1 - r["correct"] for r in g97), base["g97"]["n_wrong"]),
    ):
        if got != want:
            probs.append(f"BASELINE: {name} recomputes to {got}, locked {want}")
    eq("g97.auroc_old", auroc_fn(g97, score), base["g97"]["auroc_old"])
    return probs


def check_d2(p: Paths, check_disk: bool = True) -> list[str]:
    probs = []
    lv = locked_values(Path(p.doc).read_text())
    if lv.get("RUN_MANIFEST_SHA256") != sha256_file(p.manifest):
        probs.append(
            "MANIFEST-SHA: run-manifest.json does not hash to RUN_MANIFEST_SHA256"
        )
    manifest = json.loads(Path(p.manifest).read_text())
    rows = json.loads(Path(p.rows).read_text())["rows"]
    pre = json.loads(Path(p.prereg).read_text())
    ids = [r["run_id"] for r in manifest["runs"]]
    if ids != [r["run_id"] for r in rows]:
        probs.append(
            "MANIFEST-IDS: manifest run_ids differ from the baseline rows' run_ids in order"
        )
    if len(ids) != pre["population"]["n_runs"]:
        probs.append(
            f"MANIFEST-COUNT: {len(ids)} runs, locked n_runs {pre['population']['n_runs']}"
        )
    for e in manifest["runs"]:
        files = e.get("files", {})
        if sorted(files) != ["analysis.md", "score.json", "stream.jsonl"]:
            probs.append(f"MANIFEST-FILES: {e['run_id']} lists {sorted(files)}")
        for name, f in files.items():
            if not _HEX64.match(f.get("sha256", "")):
                probs.append(f"MANIFEST-SHA-FORM: {e['run_id']}/{name}")
            if f.get("path") != f"{e['run_id']}/{name}":
                probs.append(
                    f"MANIFEST-PATH: {e['run_id']}/{name} points at {f.get('path')!r}"
                )
    if check_disk and not probs:
        if BACKUP_RUNS.is_dir():
            bad = 0
            for e in manifest["runs"]:
                for name, f in e["files"].items():
                    fp = BACKUP_RUNS / f["path"]
                    if not fp.is_file() or sha256_file(fp) != f["sha256"]:
                        bad += 1
                        probs.append(f"DISK-MISMATCH: {f['path']}")
            print(
                f"check-confidence-prereg: on-disk leg re-hashed {sum(len(e['files']) for e in manifest['runs'])} files, {bad} mismatches"
            )
        else:
            print(
                "check-confidence-prereg: on-disk manifest leg skipped (local run backup absent)"
            )
    return probs


# ---------------------------------------------------------------------------
# Rater input: the reference masking rule of section 7.
# ---------------------------------------------------------------------------


def rater_input(analysis_text: str) -> str:
    """The text sent to the rater for one analysis (section 7, amendment A-2).

    Keeps sections 2, 3, 4 and 6, in that order. A section runs from its heading line
    (`# N.` or `## N.`) up to, not including, the next level-one or level-two heading;
    a missing section is omitted. Every line beginning `**Confidence:**` or
    `**Pre-check:**` is removed, the kept lines are joined with newlines, and every
    whole-word, case-sensitive HIGH, MEDIUM or LOW is replaced by `[band removed]`.
    Phases 97 and 99 import or copy this function byte for byte.
    """
    lines = analysis_text.splitlines()
    kept: list[str] = []
    for n in RATER_SECTIONS:
        head = re.compile(rf"^#{{1,2}} {n}\. ")
        start = next((i for i, ln in enumerate(lines) if head.match(ln)), None)
        if start is None:
            continue
        end = next(
            (j for j in range(start + 1, len(lines)) if _SECTION_HEAD.match(lines[j])),
            len(lines),
        )
        kept.extend(
            ln for ln in lines[start:end] if not ln.startswith(RATER_DROP_PREFIXES)
        )
    return BAND_TOKEN.sub(BAND_MASK, "\n".join(kept))


def rater_input_fingerprint() -> str:
    """sha256 of the rater-input rule: the source of `rater_input` and the constants it
    reads. Section 13 locks it as RATER_INPUT_SHA256, so an edit to the function or to
    any of those constants turns C1 red."""
    parts = [
        inspect.getsource(rater_input),
        repr(RATER_SECTIONS),
        repr(RATER_DROP_PREFIXES),
        BAND_TOKEN.pattern,
        BAND_MASK,
        _SECTION_HEAD.pattern,
    ]
    return sha256_bytes("\n".join(parts).encode("utf-8"))


# Built from the three leak shapes measured on the frozen population (a chain head
# citing another chain with its band, a ground truth naming a chain's band, a
# Confidence line), plus text outside the four sections that must not be sent.
_M1_FIXTURE = """## Answer
The answer is 42, rated HIGH.
## 1. Problem Essence
Essence text MEDIUM.
## 2. Assumptions Table
| A-1 | value holds | convention |
## 3. Ground Truths
- **GT-4** feeds only C2, which is rated MEDIUM; the other four feed HIGH chains.
## 4. Derivation Chains
### Conclusion C2: the mass is about 5.15e18 kg
C1 (5.27e18 kg at sea-level pressure, HIGH) + GT-5
→ step one follows
**Confidence:** LOW
**Pre-check:** C1 at MEDIUM, ceiling MEDIUM
## 5. Abandoned Reasoning
Dead end, LOW.
## 6. Conclusion
**Confidence:** MEDIUM
Rests on C2.
## Appendix
Band HIGH.
"""


def check_m1(pre: dict, runs_root: Path | None = None, mask=None) -> list[str]:
    """M1: the rater input carries no band token, on a fixture and on every frozen run."""
    mask = mask or rater_input
    probs = []
    if list(RATER_SECTIONS) != pre["rater"]["sections"]:
        probs.append(
            f"M1-SECTIONS: rater_input keeps {list(RATER_SECTIONS)}, locked {pre['rater']['sections']}"
        )
    out = mask(_M1_FIXTURE)
    for tok in BAND_TOKEN.findall(out):
        probs.append(f"M1-FIXTURE: band token {tok} survives in the rater input")
    if out.count(BAND_MASK) != 3:
        probs.append(
            f"M1-FIXTURE: expected 3 masked tokens, found {out.count(BAND_MASK)}"
        )
    for absent in (
        "**Confidence:**",
        "**Pre-check:**",
        "Essence",
        "Dead end",
        "Appendix",
        "answer is",
    ):
        if absent in out:
            probs.append(f"M1-FIXTURE: {absent!r} reached the rater input")
    for present in ("## 2.", "## 3.", "## 4.", "## 6.", "Rests on C2", "→ step one"):
        if present not in out:
            probs.append(f"M1-FIXTURE: {present!r} missing from the rater input")
    if runs_root is None:
        return probs
    if not runs_root.is_dir():
        print(
            "check-confidence-prereg: M1 frozen-run leg skipped (local run backup absent)"
        )
        return probs
    manifest = json.loads(MANIFEST_PATH.read_text())
    scanned = surviving = leaked_before = 0
    for e in manifest["runs"]:
        fp = runs_root / e["files"]["analysis.md"]["path"]
        if not fp.is_file():
            probs.append(f"M1-MISSING: {fp}")
            continue
        text = fp.read_text(errors="replace")
        scanned += 1
        got = mask(text)
        n = len(BAND_TOKEN.findall(got))
        surviving += n
        if BAND_MASK in got:
            leaked_before += 1
        if n:
            probs.append(f"M1-LEAK: {e['run_id']} keeps {n} band tokens")
    print(
        f"check-confidence-prereg: M1 scanned {scanned} frozen runs, "
        f"{leaked_before} needed masking, {surviving} band tokens survive"
    )
    if scanned and not leaked_before:
        probs.append("M1-VACUOUS: no frozen run needed masking, the leg proves nothing")
    return probs


# ---------------------------------------------------------------------------
# Dempster-Shafer, implemented here and nowhere else.
# ---------------------------------------------------------------------------


def conjunction(items):
    """items: (holds, fails, dont_know). Holds is a product, fails the complement of a
    product, and don't know the clipped remainder."""
    h = 1.0
    nf = 1.0
    for ih, if_, _ in items:
        h *= ih
        nf *= 1.0 - if_
    f = 1.0 - nf
    if h + f > 1.0:
        f = 1.0 - h
    return (h, f, max(0.0, 1.0 - h - f))


def combine(chain, rivals, normalise=True):
    """Dempster's rule on {holds, fails} over each rival in turn; returns (belief,
    plausibility, K) with K accumulated as 1 - prod(1 - K_j)."""
    h, f, u = chain
    surv = 1.0
    for rh, rf, ru in rivals:
        k = h * rf + f * rh
        surv *= 1.0 - k
        denom = (1.0 - k) if normalise else 1.0
        h, f = (h * rh + h * ru + u * rh) / denom, (f * rf + f * ru + u * rf) / denom
        u = 1.0 - h - f if normalise else u * ru
    return h, 1.0 - f, 1.0 - surv


def band_of(belief, k, band):
    belief, k = (
        round(belief, band["compare_decimals"]),
        round(k, band["compare_decimals"]),
    )
    if belief >= band["high_min_belief"] and k <= band["high_max_k"]:
        return "HIGH"
    if belief < band["low_below_belief"] or k > band["low_above_k"]:
        return "LOW"
    return "MEDIUM"


def _mass(pre, kind):
    """A mass-table row, or an assumption row as `assumption:<type>` (fails 0)."""
    if kind.startswith("assumption:"):
        m = pre["assumption_mass"][kind.split(":", 1)[1]]
        return (m["holds"], 0.0, m["dont_know"])
    m = pre["mass"][kind]
    return (m["holds"], m["fails"], m["dont_know"])


def _id_key(input_id: str):
    """Section 5 tie order: GT by number, then A by number, then C<chain>.<step>."""
    for rank, pat in ((0, r"GT-(\d+)"), (1, r"A-(\d+)"), (2, r"C(\d+)\.(\d+)")):
        m = re.fullmatch(pat, input_id)
        if m:
            return (rank, *(int(g) for g in m.groups()))
    raise ValueError(f"input id {input_id!r} has no registered order")


def evaluate(pre, spec, override=None, normalise=True):
    """spec: inputs {id: kind}, chains {chain id: [cited ids]}, rests_on, rivals (count).

    A cited id that names a chain is followed; any other id is an input (steps are
    listed as inputs here). The conclusion is the conjunction over the set of inputs
    reached from rests_on, each counted once (amendment A-11). Returns (belief,
    plausibility, K)."""
    override = override or {}
    reached: dict[str, None] = {}
    visited: set[str] = set()

    def walk(cid):
        if cid in visited:
            return
        visited.add(cid)
        for ref in spec["chains"][cid]:
            if ref in spec["chains"]:
                walk(ref)
            else:
                reached.setdefault(ref)

    for c in spec["rests_on"]:
        walk(c)
    concl = conjunction(
        [_mass(pre, override.get(r, spec["inputs"][r])) for r in reached]
    )
    rivals = [_mass(pre, "open_rival")] * spec["rivals"]
    return combine(concl, rivals, normalise)


def most_valuable(pre, spec):
    """The input id whose replacement raises Belief most; ties go to the first id in
    the section 5 order, because candidates are tried in that order and only a
    strictly larger gain displaces the current best. A replacement that lowers Belief
    is never a candidate (amendment A-11); with none left the answer is None."""
    base = evaluate(pre, spec)[0]
    repl = pre["most_valuable_check"]["replacement"]
    best = None
    for input_id in sorted(spec["inputs"], key=_id_key):
        gain = round(evaluate(pre, spec, {input_id: repl})[0] - base, 12)
        if gain < 0:
            continue
        if best is None or gain > best[0]:
            best = (gain, input_id)
    return None if best is None else best[1]


def _single_chain(inputs: dict, rivals: int) -> dict:
    return {
        "inputs": inputs,
        "chains": {"C1": list(inputs)},
        "rests_on": ["C1"],
        "rivals": rivals,
    }


# The worked examples of section 6, as the document states them.
WORKED_EXAMPLES = {
    "ex1": _single_chain(
        {"GT-1": "read_at_source", "GT-2": "user_stated", "C1.1": "judged_unrated"}, 1
    ),
    "ex2": _single_chain(
        {"GT-1": "read_at_source", "GT-2": "read_at_source", "C1.1": "judged_unrated"},
        1,
    ),
    "ex3": _single_chain({"GT-1": "read_at_source", "C1.1": "judged_supports"}, 2),
    "ex4": _single_chain(
        {
            "GT-1": "read_at_source",
            "C1.1": "arithmetic_mismatch",
            "C1.2": "judged_supports",
        },
        1,
    ),
    "ex5": {
        "inputs": {
            "A-1": "assumption:current_constraint",
            "C1.1": "judged_supports",
            "GT-3": "user_stated",
            "C2.1": "judged_supports",
        },
        "chains": {"C1": ["A-1", "C1.1"], "C2": ["C1", "GT-3", "C2.1"]},
        "rests_on": ["C2"],
        "rivals": 1,
    },
}
# Two over-full inputs (holds 0.90, fails 0.30): not valid masses, they reach the clip.
CLIP_INPUTS = [(0.9, 0.3, -0.2), (0.9, 0.3, -0.2)]

_HOLDS = frozenset({"holds"})
_FAILS = frozenset({"fails"})
_OMEGA = _HOLDS | _FAILS


def cautious_by_sets(members, eps):
    """Denoeux's cautious rule on {holds, fails}, computed through focal sets.

    Each member (holds, fails, dont_know) is discounted by eps when its don't-know mass
    is 0. Its canonical weights come from commonalities, w(A) = q(OMEGA) / q(A); the
    panel keeps the minimum weight per singleton, builds the simple mass function
    A^w (mass 1 - w on A, w on OMEGA) for each singleton, combines them by the
    unnormalised conjunctive rule over set intersections, and divides the non-empty
    sets by 1 - m(empty). Returns (holds, fails, dont_know)."""
    weights = {_HOLDS: [], _FAILS: []}
    for h, f, u in members:
        if u == 0:
            h, f, u = (1 - eps) * h, (1 - eps) * f, (1 - eps) * u + eps
        q = {_HOLDS: h + u, _FAILS: f + u, _OMEGA: u}
        for a, ws in weights.items():
            ws.append(q[_OMEGA] / q[a])
    simples = [{a: 1 - min(ws), _OMEGA: min(ws)} for a, ws in weights.items()]
    m = {_OMEGA: 1.0}
    for simple in simples:
        out = {}
        for a, ma in m.items():
            for b, mb in simple.items():
                out[a & b] = out.get(a & b, 0.0) + ma * mb
        m = out
    keep = 1.0 - m.get(frozenset(), 0.0)
    return tuple(m.get(a, 0.0) / keep for a in (_HOLDS, _FAILS, _OMEGA))


def _dempster_panel(members):
    """Dempster's rule across panel members, for the anti-masking check only."""
    h, f, u = members[0]
    for rh, rf, ru in members[1:]:
        k = h * rf + f * rh
        h, f = (
            (h * rh + h * ru + u * rh) / (1 - k),
            (f * rf + f * ru + u * rf) / (1 - k),
        )
        u = 1.0 - h - f
    return h, f, u


def _triple(m):
    return (m["holds"], m["fails"], m["dont_know"])


def check_e1(p: Paths) -> list[str]:
    probs = []
    pre = json.loads(Path(p.prereg).read_text())
    w = pre["worked_examples"]
    d = w["decimals"]
    for name, spec in WORKED_EXAMPLES.items():
        b, pl, k = evaluate(pre, spec)
        locked = w[name]
        got = {"belief": round(b, d), "plausibility": round(pl, d), "k": round(k, d)}
        if "band" in locked:
            got["band"] = band_of(b, k, pre["band"])
        if "most_valuable" in locked:
            got["most_valuable"] = most_valuable(pre, spec)
        for leaf, val in got.items():
            if val != locked[leaf]:
                probs.append(
                    f"{name.upper()}: {leaf} recomputes to {val}, locked {locked[leaf]}"
                )
    clip = round(conjunction(CLIP_INPUTS)[1], d)
    if clip != w["clip_fails"]:
        probs.append(f"CLIP: fails recomputes to {clip}, locked {w['clip_fails']}")
    # anti-masking: with Dempster's 1/(1-K) normalisation removed the first example
    # must NOT reproduce, or the example proves nothing about the rule.
    nb, _, _ = evaluate(pre, WORKED_EXAMPLES["ex1"], normalise=False)
    if round(nb, d) == w["ex1"]["belief"]:
        probs.append("ANTI-MASK: removing the normalisation still reproduces example 1")
    eps = pre["cautious"]["dogmatic_discount"]
    ident = w["cautious_identical"]
    pair = w["cautious_pair"]
    cases = (
        ("CAUTIOUS-IDENTICAL", [_triple(ident["reviewer"])] * ident["count"], ident),
        (
            "CAUTIOUS-PAIR",
            [_triple(pair["reviewer_1"]), _triple(pair["reviewer_2"])],
            pair,
        ),
    )
    for label, members, locked in cases:
        got = tuple(round(x, d) for x in cautious_by_sets(members, eps))
        if got != _triple(locked["result"]):
            probs.append(
                f"{label}: recomputes to {got}, locked {_triple(locked['result'])}"
            )
    # anti-masking: Dempster's rule across the identical reviewers must NOT reproduce
    # the idempotent result, or that vector cannot tell the two rules apart.
    dh = _dempster_panel([_triple(ident["reviewer"])] * ident["count"])[0]
    if round(dh, d) == ident["result"]["holds"]:
        probs.append("ANTI-MASK: Dempster reproduces the cautious identical vector")
    return probs


# ---------------------------------------------------------------------------
# G-97 non-degeneracy (section 11, amendment A-11).
# ---------------------------------------------------------------------------

_SINGLE_BAND_CAPS = ("n_correct",)


def g97_non_degenerate(readout, rule) -> list[str]:
    """readout: (band, correct) for every run of the evaluated population, that is the
    population less any dropped run. No single band may hold more runs than that
    population has correct runs, and at least min_bands_used bands must be used.
    Returns the reasons G-97 would STOP on this leg (empty: the leg passes)."""
    if rule["max_single_band_runs"] not in _SINGLE_BAND_CAPS:
        raise ValueError(
            f"gates.g97.max_single_band_runs {rule['max_single_band_runs']!r} is not "
            "a cap this rule implements"
        )
    cap = sum(1 for _, correct in readout if correct)
    held: dict[str, int] = {}
    for band, _ in readout:
        held[band] = held.get(band, 0) + 1
    probs = []
    if len(held) < rule["min_bands_used"]:
        probs.append(f"{len(held)} band(s) used, fewer than {rule['min_bands_used']}")
    probs += [
        f"{band} holds {n} runs, above the {cap} correct runs"
        for band, n in sorted(held.items())
        if n > cap
    ]
    return probs


def check_n1(p: Paths) -> list[str]:
    """A perfect readout passes; a one-band readout, a band one run over the cap, and a
    cap read from the full population after drops each fail; any cap other than
    n_correct is refused. Counts come from population.n_correct and n_wrong."""
    pre = json.loads(Path(p.prereg).read_text())
    rule = pre["gates"]["g97"]
    n_c, n_w = pre["population"]["n_correct"], pre["population"]["n_wrong"]
    right, wrong = ("HIGH", 1), ("LOW", 0)
    dropped = 5  # correct runs dropped in the drop cases
    cases = (
        ("perfect readout", [right] * n_c + [wrong] * n_w, True),
        ("perfect readout after drops", [right] * (n_c - dropped) + [wrong] * n_w, True),
        ("every run in one band", [right] * n_c + [("HIGH", 0)] * n_w, False),
        ("one run over the cap", [right] * n_c + [("HIGH", 0)] + [wrong] * (n_w - 1), False),
        ("over the cap after drops", [right] * (n_c - dropped) + [("HIGH", 0)] + [wrong] * (n_w - 1), False),
    )  # fmt: skip
    probs = []
    for label, readout, passes in cases:
        got = not g97_non_degenerate(readout, rule)
        if got != passes:
            probs.append(
                f"NON-DEGENERACY {label}: {'passes' if got else 'fails'}, expected "
                f"{'pass' if passes else 'fail'}"
            )
    try:
        g97_non_degenerate([right, wrong], dict(rule, max_single_band_runs="n_runs"))
        probs.append("NON-DEGENERACY: a cap other than n_correct was accepted")
    except ValueError:
        pass
    return probs


# ---------------------------------------------------------------------------
# DeLong's paired AUROC comparison.
# ---------------------------------------------------------------------------


def inv_norm(p: float) -> float:
    """The standard normal quantile at p, by bisection on erf."""
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _midranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def _cov(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1)


def delong_paired(correct, score_old, score_new, z, covariance=True):
    """DeLong, DeLong and Clarke-Pearson (1988), in the midrank form of Sun and Xu
    (2014). Returns (auc_old, auc_new, diff, se, ci_low, ci_high), diff = new - old.
    covariance=False drops the cross terms (an anti-masking variant only)."""
    pos = [i for i, c in enumerate(correct) if c == 1]
    neg = [i for i, c in enumerate(correct) if c == 0]
    m, n = len(pos), len(neg)
    v10s, v01s, aucs = [], [], []
    for s in (score_old, score_new):
        x, y = [s[i] for i in pos], [s[i] for i in neg]
        tz, tx, ty = _midranks(x + y), _midranks(x), _midranks(y)
        v10 = [(tz[i] - tx[i]) / n for i in range(m)]
        v01 = [1 - (tz[m + j] - ty[j]) / m for j in range(n)]
        v10s.append(v10)
        v01s.append(v01)
        aucs.append(sum(v10) / m)
    cross = 2 if covariance else 0
    var = (
        _cov(v10s[0], v10s[0]) + _cov(v10s[1], v10s[1]) - cross * _cov(v10s[0], v10s[1])
    ) / m + (
        _cov(v01s[0], v01s[0]) + _cov(v01s[1], v01s[1]) - cross * _cov(v01s[0], v01s[1])
    ) / n
    se = math.sqrt(var)
    diff = aucs[1] - aucs[0]
    return aucs[0], aucs[1], diff, se, diff - z * se, diff + z * se


def check_h1(p: Paths) -> list[str]:
    probs = []
    pre = json.loads(Path(p.prereg).read_text())
    ref = pre["delong_reference"]
    fin = pre["gates"]["g99_final"]
    if fin["ci_sides"] != 2:
        probs.append(
            f"H1-SIDES: the checker builds two-sided intervals, locked {fin['ci_sides']}"
        )
    z = inv_norm(1 - (1 - fin["ci_level"]) / 2)
    d = ref["decimals"]
    names = ("auc_old", "auc_new", "auc_diff", "se_diff", "ci_low", "ci_high")
    got = delong_paired(ref["correct"], ref["score_old"], ref["score_new"], z)
    for name, val in zip(names, got):
        if round(val, d) != ref[name]:
            probs.append(
                f"DELONG: {name} recomputes to {round(val, d)}, locked {ref[name]}"
            )
    # anti-masking: with the covariance terms dropped the standard error must change,
    # or the reference cannot tell a paired test from an unpaired one.
    flat = delong_paired(ref["correct"], ref["score_old"], ref["score_new"], z, False)
    if round(flat[3], d) == ref["se_diff"]:
        probs.append("ANTI-MASK: dropping the covariance still reproduces se_diff")
    return probs


def hanley_mcneil(pre, n, frac):
    pw = pre["power"]
    a = pw["auroc"]
    n_wrong = round(n * frac)
    n_correct = n - n_wrong
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = math.sqrt(
        (a * (1 - a) + (n_correct - 1) * (q1 - a * a) + (n_wrong - 1) * (q2 - a * a))
        / (n_correct * n_wrong)
    )
    z = inv_norm(1 - pw["alpha"] / 2) + inv_norm(pw["power"])
    return (
        n_wrong,
        n_correct,
        se,
        z * math.sqrt(2 * se * se),
        z * math.sqrt(2 * se * se * 0.5),
    )


def check_e2(p: Paths) -> list[str]:
    probs = []
    pre = json.loads(Path(p.prereg).read_text())
    if pre["power"]["wrong_rounding"] != "round(N*f)":
        probs.append("POWER-ROUNDING: the checker implements round(N*f) only")
    for i, s in enumerate(pre["power"]["scenarios"]):
        nw, nc, se, m0, m5 = hanley_mcneil(pre, s["n"], s["wrong_fraction"])
        for name, got, want in (
            ("n_wrong", nw, s["n_wrong"]),
            ("n_correct", nc, s["n_correct"]),
            ("se_hm", round(se, 4), s["se_hm"]),
            ("mdd_r0", round(m0, 4), s["mdd_r0"]),
            ("mdd_r05", round(m5, 4), s["mdd_r05"]),
        ):
            if got != want:
                probs.append(
                    f"POWER: scenario {i} {name} recomputes to {got}, locked {want}"
                )
    return probs


# ---------------------------------------------------------------------------
# Mutation controls.
# ---------------------------------------------------------------------------


def _mutate_leaf(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v + 1 if float(v).is_integer() else v + 0.001
    return str(v) + "x"


def _set_path(obj, path: str, value):
    parts = path.split(".")
    cur = obj
    for part in parts[:-1]:
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def _copy_all(tmp: Path) -> Paths:
    out = {}
    for name, src in (
        ("doc", DOC_PATH),
        ("prereg", PREREG_PATH),
        ("prompt", PROMPT_PATH),
        ("rows", ROWS_PATH),
        ("manifest", MANIFEST_PATH),
    ):
        dst = tmp / src.name
        dst.write_bytes(src.read_bytes())
        out[name] = dst
    return Paths(**out)


def _rewrite_lock(doc: Path, key: str, sha: str):
    text = doc.read_text()
    new = re.sub(rf"^{key} = .*$", f"{key} = {sha}", text, flags=re.MULTILINE)
    doc.write_text(new)


def check_f1() -> list[str]:
    survived: list[str] = []
    leaves = flatten(json.loads(PREREG_PATH.read_text()))
    cells = binding_cells(DOC_PATH.read_text())
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        p = _copy_all(tmp)
        base_text = DOC_PATH.read_text()
        # 1. every leaf of prereg.json, with the doc's sha rewritten to match.
        for path, v in leaves.items():
            data = json.loads(PREREG_PATH.read_text())
            _set_path(data, path, _mutate_leaf(v))
            p.prereg.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
            p.doc.write_text(base_text)
            _rewrite_lock(p.doc, "PREREG_JSON_SHA256", sha256_file(p.prereg))
            if not (check_a1(p) + check_b1(p)):
                survived.append(f"leaf {path}")
        # 1b. the same edit without the sha rewrite must trip A1 alone.
        data = json.loads(PREREG_PATH.read_text())
        first = next(iter(leaves))
        _set_path(data, first, _mutate_leaf(leaves[first]))
        p.prereg.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        p.doc.write_text(base_text)
        if not check_a1(p):
            survived.append("leaf edit without sha rewrite")
        p.prereg.write_bytes(PREREG_PATH.read_bytes())
        # 2. every binding-table cell, path cells included.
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
        # 2b. every number of every pinned prose phrase, in the raw document text.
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
        # 3. each locked sha line.
        for key, fn in (
            ("PREREG_JSON_SHA256", check_a1),
            ("RATER_PROMPT_SHA256", check_c1),
            ("RATER_INPUT_SHA256", check_c1),
            ("BASELINE_ROWS_SHA256", check_d1),
            ("RUN_MANIFEST_SHA256", lambda q: check_d2(q, check_disk=False)),
        ):
            p.doc.write_text(base_text)
            cur = locked_values(base_text)[key]
            _rewrite_lock(p.doc, key, ("0" if cur[0] != "0" else "1") + cur[1:])
            if not fn(p):
                survived.append(f"lock line {key}")
        p.doc.write_text(base_text)
        # 4. one byte of the rater prompt.
        p.prompt.write_bytes(PROMPT_PATH.read_bytes() + b" ")
        if not check_c1(p):
            survived.append("rater prompt byte")
        p.prompt.write_bytes(PROMPT_PATH.read_bytes())
        # 5. one row's label flipped, sha rewritten so the lock cannot object; the
        # label-consistency check (ROW-LABEL) catches it before any recomputation.
        data = json.loads(ROWS_PATH.read_text())
        data["rows"][0]["correct"] = 1 - data["rows"][0]["correct"]
        p.rows.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        _rewrite_lock(p.doc, "BASELINE_ROWS_SHA256", sha256_file(p.rows))
        if not check_d1(p):
            survived.append("baseline row label")
        # 5b. one row's band changed, consistent with its label and the sha rewritten,
        # so only the recomputed baseline values can object.
        data = json.loads(ROWS_PATH.read_text())
        row = data["rows"][0]
        row["band"] = next(b for b in _BANDS if b != row["band"])
        p.rows.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        p.doc.write_text(base_text)
        _rewrite_lock(p.doc, "BASELINE_ROWS_SHA256", sha256_file(p.rows))
        if not any(q.startswith("BASELINE:") for q in check_d1(p)):
            survived.append("baseline row band (no BASELINE finding)")
        p.rows.write_bytes(ROWS_PATH.read_bytes())
        p.doc.write_text(base_text)
        # 6. one manifest path pointed at another run's file, sha rewritten.
        data = json.loads(MANIFEST_PATH.read_text())
        other = data["runs"][1]["files"]["analysis.md"]["path"]
        data["runs"][0]["files"]["analysis.md"]["path"] = other
        p.manifest.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        _rewrite_lock(p.doc, "RUN_MANIFEST_SHA256", sha256_file(p.manifest))
        if not any(
            q.startswith("MANIFEST-PATH:") for q in check_d2(p, check_disk=False)
        ):
            survived.append("manifest path of another run")
    return [f"MUTATION-SURVIVED: {s}" for s in survived]


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(
            f"check-confidence-prereg --self-test: {cid} {'FAIL' if problems else 'PASS'}"
        )
        if problems:
            failures.append(cid)
            for q in problems:
                print(f"    {q}")

    real = Paths()
    control("A1-prereg-json-sha", check_a1(real))
    control("B1-tables-equal-json", check_b1(real))
    control("B2-prose-pins", check_b2(real))
    control("C1-rater-prompt-sha", check_c1(real))
    control("D1-baseline-recompute", check_d1(real))
    control("D2-manifest-integrity", check_d2(real))
    control("E1-worked-examples", check_e1(real))
    control("E2-power-recompute", check_e2(real))
    control("F1-locked-constant-mutation", check_f1())

    # G1 -- an AUROC that always answers 0.5 must be caught by the recomputation.
    g1 = []
    locked = json.loads(PREREG_PATH.read_text())["baseline"]
    if locked["auroc_old_all"] == 0.5 and locked["g97"]["auroc_old"] == 0.5:
        g1.append(
            "VACUOUS: every locked AUROC equals 0.5, the stub cannot be told apart"
        )
    elif not check_d1(real, auroc_fn=lambda *a, **k: 0.5):
        g1.append("STUB-UNDETECTED: D1 passed with an AUROC that always returns 0.5")
    control("G1-auroc-stub-detected", g1)
    control("H1-delong-reference", check_h1(real))
    control(
        "M1-rater-input-masked",
        check_m1(json.loads(PREREG_PATH.read_text()), BACKUP_RUNS),
    )
    control("N1-g97-non-degeneracy", check_n1(real))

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
            f"check-confidence-prereg --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})"
        )
        return 1
    print(f"check-confidence-prereg --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": sorted(
            [
                "docs/confidence-ds-preregistration.md",
                "tests/confidence-ds/baseline-rows.json",
                "tests/confidence-ds/prereg.json",
                "tests/confidence-ds/rater-prompt.txt",
                "tests/confidence-ds/run-manifest.json",
            ]
        ),
        "disclosed_bounds_anchors": [
            "the gate makes no model call and runs no live agent",
            "the manifest's files are re-hashed only where the local backup exists",
            "a pass proves the numbers are locked, not that the interval works",
            "G-97 can only stop the work",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
