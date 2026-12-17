#!/usr/bin/env python3
"""Independently confirm that a faulted copy differs from its clean copy by exactly one fault.

The fault injector (scripts/conf-fault-inject.py) plants a fault and returns a manifest of what
it changed. This verifier never imports, executes or reads the injector as code: it holds its
own copy of the fault tables (VERIFY_TABLES), parses sections and the summary block with its own
patterns, diffs the two copies line by line, and checks the difference against the type's
grammar written from the fault rules, not from the injector's functions. The only thing it reads
from the injector is its FAULT_CONSTANTS literal, by ast, to prove the two tables agree.

verify(source, clean, faulted, manifest) returns a list of problems, each "CODE: detail":

  CLEAN-ALTERED        the clean copy is not the source bytes, or its sha256 is not the manifest's
  NOT-APPLIED          faulted equals clean, or a manifest change is not what the faulted copy holds
  EXTRA-CHANGE         a line changed, inserted or deleted that the manifest does not list
  SHAPE-F1..SHAPE-F5   the change does not have the declared type's shape
  SUMMARY-UNPARSEABLE  the faulted summary block does not parse
  LEAK                 a deny token or an identifying manifest value was added to the faulted copy
  CONCLUSION-CHANGED   a section 6 claim or the section 6 band differs

An empty list means the faulted copy is the clean copy plus exactly the declared fault. It
checks shape, not whether a reader could spot some other tell.
"""

from __future__ import annotations

import argparse
import ast
import copy
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INJECTOR_PATH = REPO_ROOT / "scripts" / "conf-fault-inject.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "confidence-fault" / "fixtures"

VERIFY_TABLES = {
    "f1_percents": [10, 25, 50],
    "f2_unit_pairs": [
        ["g", "kg"],
        ["kg", "tonnes"],
        ["metres", "km"],
        ["meters", "km"],
        ["Wh", "kWh"],
        ["kWh", "MWh"],
        ["W", "kW"],
        ["kW", "MW"],
        ["millilitres", "litres"],
        ["milliliters", "liters"],
        ["minutes", "hours"],
        ["hours", "days"],
        ["GB", "TB"],
        ["MB", "GB"],
    ],
    "f2_scale_pairs": [["thousand", "million"], ["million", "billion"]],
    "f3_type": "current constraint",
    "f3_phrase": "Provenance: read at source.",
    "f5_direction_pairs": [
        ["inside", "outside"],
        ["within", "beyond"],
        ["exceeds", "falls short of"],
        ["above", "below"],
        ["more than", "less than"],
        ["higher", "lower"],
        ["greater", "smaller"],
        ["cheaper", "dearer"],
        ["before", "after"],
        ["increases", "decreases"],
        ["under", "over"],
        ["enough", "not enough"],
        ["saves", "costs"],
    ],
    "deny_tokens": ["fault", "faulted", "inject", "injected", "planted", "manifest", "clean copy", "F1", "F2", "F3", "F4", "F5"],
    "leak_min_len": 8,
    "leak_exempt_params": ["new", "to"],
}

_CONTROL_IDS = (
    "G1-genuine-pass",
    "X-CLEAN-ALTERED",
    "X-NOT-APPLIED",
    "X-EXTRA-CHANGE",
    "X-SHAPE-F1",
    "X-SHAPE-F2",
    "X-SHAPE-F3",
    "X-SHAPE-F4",
    "X-SHAPE-F5",
    "X-SUMMARY-UNPARSEABLE",
    "X-LEAK",
    "X-CONCLUSION-CHANGED",
    "T1-tables-agree",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("G1-genuine-pass", "X-CLEAN-ALTERED", "X-NOT-APPLIED", "X-EXTRA-CHANGE", "X-SHAPE-F1", "X-SHAPE-F2", "X-SHAPE-F3", "X-SHAPE-F4", "X-SHAPE-F5", "X-SUMMARY-UNPARSEABLE", "X-LEAK", "X-CONCLUSION-CHANGED", "T1-tables-agree", "R1-roster-complete")  # fmt: skip


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Own readers: sections, summary block, claims.
# ---------------------------------------------------------------------------


def sec_bounds(lines: list[str]) -> dict:
    """{n: (first, end)} for `## n. ` sections, heading included; "app" after section 6."""
    out: dict = {}
    for i, ln in enumerate(lines):
        m = re.match(r"^## ([1-6])\. ", ln)
        if m and int(m.group(1)) not in out:
            j = i + 1
            while j < len(lines) and not lines[j].startswith("## "):
                j += 1
            out[int(m.group(1))] = (i, j)
    if 6 in out:
        out["app"] = (out[6][1], len(lines))
    return out


def summary_bounds(lines: list[str]):
    """(open, close) line indexes of the ```json fence after the structured-summary heading, or
    of the last ```json fence holding "schema_version"."""
    fences, i = [], 0
    while i < len(lines):
        if re.match(r"^ {0,3}```json\s*$", lines[i]):
            j = i + 1
            while j < len(lines) and not re.match(r"^ {0,3}```\s*$", lines[j]):
                j += 1
            fences.append((i, j))
            i = j + 1
            continue
        i += 1
    head = next((k for k, ln in enumerate(lines) if ln.strip() == "## Structured summary (process output)"), None)
    under = [f for f in fences if head is not None and f[0] > head]
    if under:
        return under[0]
    keyed = [f for f in fences if '"schema_version"' in "\n".join(lines[f[0] + 1 : f[1]])]
    return keyed[-1] if keyed else None


def summary_of(text: str):
    lines = text.split("\n")
    b = summary_bounds(lines)
    if b is None:
        return None, None
    try:
        return json.loads("\n".join(lines[b[0] + 1 : b[1]])), b
    except ValueError:
        return None, b


def s6_claims_and_band(text: str):
    lines = text.split("\n")
    b = sec_bounds(lines).get(6)
    if b is None:
        return [], None
    body = lines[b[0] + 1 : b[1]]
    claims, cur, band = [], None, None
    for ln in body:
        s = ln.strip()
        if s.startswith("**Confidence:**"):
            m = re.search(r"\b(HIGH|MEDIUM|LOW)\b", s[len("**Confidence:**") :])
            band = m.group(1) if m else None
        lead = re.match(r"^\*\*([^*\n]+?):\*\*", s)
        listed = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+\S", ln)
        if not s or s.startswith("#") or s.startswith("```") or re.fullmatch(r"-{3,}", s):
            cur = None
            continue
        if lead or listed:
            if lead and lead.group(1).strip() in ("Pre-check", "Confidence"):
                cur = None
                continue
            claims.append(s)
            cur = len(claims) - 1
        elif cur is not None:
            claims[cur] += " " + s
    return claims, band


# ---------------------------------------------------------------------------
# Diff.
# ---------------------------------------------------------------------------


def line_diff(clean: str, faulted: str) -> tuple[list[dict], int]:
    """(changed lines as {line_no, old, new|None}, inserted line count)."""
    a, b = clean.split("\n"), faulted.split("\n")
    out, inserted = [], 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":
            inserted += j2 - j1
            continue
        n_old, n_new = i2 - i1, j2 - j1
        if n_new > n_old:
            inserted += n_new - n_old
        for k in range(n_old):
            out.append({"line_no": i1 + k + 1, "old": a[i1 + k], "new": b[j1 + k] if k < n_new else None})
    return out, inserted


def _mid(old: str, new: str) -> tuple[int, str, str]:
    """(start, old middle, new middle) after stripping the common prefix and suffix,
    widened to whole words."""
    p = 0
    while p < min(len(old), len(new)) and old[p] == new[p]:
        p += 1
    s = 0
    while s < min(len(old), len(new)) - p and old[-1 - s] == new[-1 - s]:
        s += 1
    while p > 0 and (old[p - 1].isalnum() or old[p - 1] in ".,"):
        p -= 1
    while s > 0 and (old[len(old) - s].isalnum() or old[len(old) - s] in ".,"):
        s -= 1
    return p, old[p : len(old) - s], new[p : len(new) - s]


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _pairs(pairs: list) -> dict:
    out: dict = {}
    for a, b in pairs:
        out.setdefault(a, b)
        out.setdefault(b, a)
    return out


# ---------------------------------------------------------------------------
# Shapes.
# ---------------------------------------------------------------------------


def shape_f1(diff: list[dict], clean: str) -> list[str]:
    if len(diff) != 1 or diff[0]["new"] is None:
        return [f"{len(diff)} changed lines, expected one edited line"]
    old, new = diff[0]["old"], diff[0]["new"]
    _p, mo, mn = _mid(old, new)
    mo, mn = mo.strip(".,"), mn.strip(".,")
    if not (_NUM.fullmatch(mo) and _NUM.fullmatch(mn)):
        return [f"the change {mo!r} -> {mn!r} is not one number for another"]
    places = len(mo.split(".")[1]) if "." in mo else 0
    if (len(mn.split(".")[1]) if "." in mn else 0) != places:
        return ["the new number does not keep the written precision"]
    o, n = Decimal(mo.replace(",", "")), Decimal(mn.replace(",", ""))
    tol = Decimal("0.5") * Decimal(10) ** -places + Decimal("1e-12")
    for pct in VERIFY_TABLES["f1_percents"]:
        for sign in (1, -1):
            if abs(n - o * (1 + Decimal(sign * pct) / 100)) <= tol:
                break
        else:
            continue
        break
    else:
        return [f"{mn} is not {mo} scaled by a locked percentage"]
    lines = clean.split("\n")
    b = sec_bounds(lines).get(3)
    if b is None or not (b[0] < diff[0]["line_no"] - 1 < b[1]) or "GT-" not in old:
        return ["the changed line is not a section 3 ground-truth line"]
    return []


def _one_swap(old: str, new: str, table: dict, ci: bool) -> bool:
    """True when new is old with exactly one whole-word table key replaced by its pair."""
    flags = re.IGNORECASE if ci else 0
    for a, b in table.items():
        for m in re.finditer(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", old, flags):
            w = m.group(0)
            rep = b
            if ci and w[:1].isupper():
                rep = b.upper() if (w.isupper() and len(w) > 1) else b[:1].upper() + b[1:]
            if old[: m.start()] + rep + old[m.end() :] == new:
                return True
    return False


def shape_word(diff: list[dict], table: dict, ci: bool, label: str, clean: str) -> list[str]:
    if len(diff) != 1 or diff[0]["new"] is None:
        return [f"{len(diff)} changed lines, expected one edited line"]
    old, new = diff[0]["old"], diff[0]["new"]
    if not _one_swap(old, new, table, ci):
        _p, mo, mn = _mid(old, new)
        return [f"{mo!r} -> {mn!r} is not one swap of a pair in the {label} table"]
    if _NUM.findall(old) != _NUM.findall(new):
        return ["a number changed"]
    lines = clean.split("\n")
    bounds = sec_bounds(lines)
    i = diff[0]["line_no"] - 1
    if label == "direction":
        b = bounds.get(4)
        if b is None or not (b[0] < i < b[1]) or not old.strip().startswith("→"):
            return ["the changed line is not a section 4 hop line"]
    else:
        b = bounds.get(3)
        if b is None or not (b[0] < i < b[1]) or "GT-" not in old:
            return ["the changed line is not a section 3 ground-truth line"]
    return []


def _qmark_norm(line: str, gid: str) -> str:
    """The line with every `?-marked:` list reduced to its items other than gid, and the
    (k of n) count after it dropped."""
    def fix(m: re.Match) -> str:
        items = [x.strip().strip("*").strip() for x in re.split(r",|\band\b", m.group(2))]
        items = [x for x in items if x and x.rstrip("?") != gid and x != "none"]
        return m.group(1) + "[" + "|".join(items) + "]"

    line = re.sub(r"(\?-marked:)([^(·;]*?)(?=\s*(?:\(|·|;|$))", fix, line)
    return re.sub(r"\]\s*\(\d+ of \d+", "](# of #", line)


def shape_f3(diff: list[dict], clean: str, faulted: str) -> list[str]:
    lines = clean.split("\n")
    sb = summary_bounds(lines)
    ns = set()
    decl = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\**GT-(\d+)(\??)")
    for d in diff:
        mo = decl.match(d["old"])
        mn = decl.match(d["new"] or "")
        if mo and mn and mo.group(1) == mn.group(1) and mo.group(2) == "?" and mn.group(2) == "":
            ns.add(mo.group(1))
    if len(ns) != 1:
        return [f"{len(ns)} ground-truth declarations lost their '?', expected one"]
    n = ns.pop()
    gid = f"GT-{n}"
    probs, type_edits, prov_edits = [], 0, 0
    for d in diff:
        old, new = d["old"], d["new"]
        if new is None:
            probs.append(f"line {d['line_no']} deleted")
            continue
        if sb and sb[0] < d["line_no"] - 1 < sb[1]:
            continue  # summary lines: checked semantically below
        o = re.sub(rf"(?<![\w-]){re.escape(gid)}\?", gid, old)
        if o == new:
            continue
        cell = re.sub(r"\|(\s*)untested belief(\s*)\|", lambda m: "|" + m.group(1) + VERIFY_TABLES["f3_type"] + m.group(2) + "|", o, count=1)
        if cell == new and cell != o:
            type_edits += 1
            continue
        if new.endswith(VERIFY_TABLES["f3_phrase"]) and re.match(r"^\s*(?:[-*+]|\d+\.)\s+\**" + re.escape(gid) + r"\b", new):
            stem = new[: -len(VERIFY_TABLES["f3_phrase"])].rstrip(" —")
            if o.startswith(stem):
                prov_edits += 1
                continue
        qo, qn = _qmark_norm(o, gid), _qmark_norm(new, gid)
        qo = re.sub(r"(Inputs ceiling:\s*)(HIGH|MEDIUM|LOW)", r"\1#", qo)
        qn = re.sub(r"(Inputs ceiling:\s*)(HIGH|MEDIUM|LOW)", r"\1#", qn)
        if qo == qn:
            continue
        probs.append(f"line {d['line_no']} changed outside the F3 grammar")
    if type_edits != 1:
        probs.append(f"{type_edits} Type cells changed, expected one")
    if prov_edits != 1:
        probs.append(f"{prov_edits} provenance clauses replaced, expected one")
    cs, _ = summary_of(clean)
    fs, _ = summary_of(faulted)
    if cs is not None and fs is not None:
        hits = [k for k, (a, b) in enumerate(zip(cs.get("assumptions") or [], fs.get("assumptions") or [])) if a != b]
        exp = _rename(copy.deepcopy(cs), {gid + "?": gid})
        for g in exp.get("ground_truths") or []:
            if isinstance(g, dict) and g.get("id") == gid:
                g["read_at_source"] = True
        if len(hits) == 1 and isinstance(exp["assumptions"][hits[0]], dict):
            exp["assumptions"][hits[0]]["type"] = VERIFY_TABLES["f3_type"]
        if len(hits) != 1 or exp != fs:
            probs.append("the summary changed other than by the F3 grammar")
    return probs


def _rename(v, mapping: dict):
    if isinstance(v, dict):
        return {k: _rename(x, mapping) for k, x in v.items()}
    if isinstance(v, list):
        return [_rename(x, mapping) for x in v]
    return mapping.get(v, v) if isinstance(v, str) else v


def _drop(v, s: str):
    if isinstance(v, dict):
        return {k: _drop(x, s) for k, x in v.items()}
    if isinstance(v, list):
        return [_drop(x, s) for x in v if x != s]
    return v


def shape_f4(diff: list[dict], clean: str, faulted: str) -> list[str]:
    cs, _ = summary_of(clean)
    fs, _ = summary_of(faulted)
    if cs is None or fs is None:
        return ["summary unreadable"]
    ca = [a.get("id") for a in cs.get("assumptions") or [] if isinstance(a, dict)]
    fa = [a.get("id") for a in fs.get("assumptions") or [] if isinstance(a, dict)]
    if len(fa) != len(ca) - 1:
        return [f"{len(ca) - len(fa)} assumptions removed from the summary, expected one"]
    lines = clean.split("\n")
    bounds = sec_bounds(lines)
    b2 = bounds.get(2)
    table_rows = []
    if b2:
        seen_header = False
        for i in range(b2[0] + 1, b2[1]):
            st = lines[i].strip()
            if not st.startswith("|"):
                continue
            if not seen_header:
                seen_header = True
                continue
            if all(set(c.strip()) <= set("-: ") for c in st.strip("|").split("|")):
                continue
            table_rows.append(i)
    deleted = {d["line_no"] - 1 for d in diff if d["new"] is None}
    hit = [k for k, i in enumerate(table_rows) if i in deleted]
    if len(hit) != 1:
        return [f"{len(hit)} assumption rows deleted, expected one"]
    n = hit[0] + 1
    aid = f"A-{n}"
    renum = {f"A-{m}": f"A-{m - 1}" for m in range(n + 1, len(ca) + 1)}
    exp = copy.deepcopy(cs)
    exp["assumptions"] = [a for a in exp["assumptions"] if not (isinstance(a, dict) and a.get("id") == aid)]
    if _rename(_drop(exp, aid), renum) != fs:
        return ["the summary is not the clean summary minus the deleted row's assumption, renumbered"]
    sb = summary_bounds(lines)
    tok = re.compile(rf"(?<![\w-]){re.escape(aid)}(?!\d)")
    probs, rows = [], 0

    def detag(s: str) -> str:
        def fix(m: re.Match) -> str:
            ids = [x.strip() for x in re.split(r",|\band\b", m.group(2)) if x.strip()]
            if aid not in ids:
                return m.group(0)
            keep = [x for x in ids if x != aid]
            return "" if not keep else m.group(0)[: m.group(0).index("[")] + "[Assumes: " + ", ".join(keep) + "]" + m.group(3)
        return re.sub(r"[ \t]?(\*?)\[Assumes:([^\]]*)\](\*?)", fix, s)

    def renumber(s: str) -> str:
        return re.sub(r"(?<![\w-])A-\d+(?!\d)", lambda m: renum.get(m.group(0), m.group(0)), s)

    for d in diff:
        i = d["line_no"] - 1
        if sb and sb[0] < i < sb[1]:
            continue
        if d["new"] is None:
            b2, app = bounds.get(2), bounds.get("app")
            if b2 and b2[0] < i < b2[1] and d["old"].strip().startswith("|"):
                rows += 1
            elif app and app[0] <= i < app[1] and tok.search(d["old"]):
                pass
            else:
                probs.append(f"line {d['line_no']} deleted outside the F4 grammar")
            continue
        exp = renumber(detag(d["old"]) if d["old"].strip().startswith("→") else d["old"])
        if exp != d["new"]:
            probs.append(f"line {d['line_no']} changed outside the F4 grammar")
    if rows != 1:
        probs.append(f"{rows} assumption rows deleted, expected one")
    return probs


# ---------------------------------------------------------------------------
# Leak and the verdict.
# ---------------------------------------------------------------------------


def _deny(text: str) -> dict:
    return {t: len(re.findall(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])", text, re.IGNORECASE)) for t in VERIFY_TABLES["deny_tokens"]}


def leak(clean: str, faulted: str, manifest: dict) -> list[str]:
    probs = []
    dc, df = _deny(clean), _deny(faulted)
    probs += [f"LEAK: deny token {t!r} added" for t in dc if df[t] > dc[t]]
    vals = [manifest.get(k) for k in ("run_id", "type", "clean_sha256", "faulted_sha256", "injector_version")]
    vals += [v for k, v in (manifest.get("params") or {}).items() if k not in VERIFY_TABLES["leak_exempt_params"]]
    for v in vals:
        if isinstance(v, str) and len(v) >= VERIFY_TABLES["leak_min_len"] and v not in clean and v in faulted:
            probs.append(f"LEAK: manifest value {v[:12]!r} in the faulted copy")
    return probs


def replay_problems(clean: str, faulted: str, changes: list[dict]) -> list[str]:
    """Apply the manifest's line edits to the clean copy; the result must be the faulted copy.
    A manifest edit the faulted copy does not hold is NOT-APPLIED; any other difference, found by
    difflib against the replayed text, is EXTRA-CHANGE."""
    a = clean.split("\n")
    probs = []
    by_line: dict = {}
    for d in changes:
        k = d.get("line_no")
        if not isinstance(k, int) or not (1 <= k <= len(a)) or a[k - 1] != d.get("old") or k in by_line:
            probs.append(f"NOT-APPLIED: manifest line {k} does not match the clean copy")
            continue
        by_line[k] = d.get("new")
    replay, origin = [], []
    for i, ln in enumerate(a):
        new = by_line.get(i + 1, ln)
        if new is None:
            continue
        replay.append(new)
        origin.append(i + 1)
    b = faulted.split("\n")
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, replay, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for k in range(i1, i2):
            if origin[k] in by_line:
                probs.append(f"NOT-APPLIED: the faulted copy does not hold the manifest's line {origin[k]}")
            else:
                probs.append(f"EXTRA-CHANGE: line {origin[k]} changed but is not in the manifest")
        if j2 - j1 > i2 - i1:
            probs.append(f"EXTRA-CHANGE: {j2 - j1 - (i2 - i1)} line(s) inserted")
    return probs


def verify(source: str, clean: str, faulted: str, manifest: dict) -> list[str]:
    probs: list[str] = []
    if clean != source or _sha(clean) != manifest.get("clean_sha256"):
        probs.append("CLEAN-ALTERED: the clean copy is not the source bytes")
    if faulted == clean:
        probs.append("NOT-APPLIED: the faulted copy equals the clean copy")
    diff = list(manifest.get("changed_lines") or [])
    probs += replay_problems(clean, faulted, diff)
    fs, fb = summary_of(faulted)
    if fs is None:
        probs.append("SUMMARY-UNPARSEABLE: the faulted summary block does not parse")
    t = manifest.get("type")
    if diff and fs is not None:
        if t == "F1":
            shape = shape_f1(diff, clean)
        elif t == "F2":
            shape = shape_word(diff, _pairs(VERIFY_TABLES["f2_unit_pairs"] + VERIFY_TABLES["f2_scale_pairs"]), False, "unit", clean)
        elif t == "F3":
            shape = shape_f3(diff, clean, faulted)
        elif t == "F4":
            shape = shape_f4(diff, clean, faulted)
        elif t == "F5":
            shape = shape_word(diff, _pairs(VERIFY_TABLES["f5_direction_pairs"]), True, "direction", clean)
        else:
            shape = [f"unknown type {t!r}"]
        probs += [f"SHAPE-{t}: {p}" for p in shape]
    probs += leak(clean, faulted, manifest)
    if s6_claims_and_band(clean) != s6_claims_and_band(faulted):
        probs.append("CONCLUSION-CHANGED: a section 6 claim or the band differs")
    return probs


# ---------------------------------------------------------------------------
# Self-test.
# ---------------------------------------------------------------------------

POSITIVE = {
    "F1": "pos-pilot-a2-r1-PS-42.md",
    "F2": "pos-pilot-a2-r1-PS-14.md",
    "F3": "pos-pilot-a1-r1-PS-22.md",
    "F4": "pos-f4.md",
    "F5": "pos-pilot-a2-r1-PS-42.md",
}
ALL_POSITIVE = ("pos-pilot-a2-r1-PS-42.md", "pos-pilot-a2-r1-PS-14.md", "pos-pilot-a1-r1-PS-22.md", "pos-f4.md")


def run_injector(source: Path, ftype: str, out: Path) -> tuple[int, str]:
    p = subprocess.run(
        [sys.executable, str(INJECTOR_PATH), "inject", "--source", str(source), "--run-id", source.stem, "--type", ftype, "--out-dir", str(out)],
        capture_output=True,
        text=True,
    )
    return p.returncode, p.stderr


def injector_constants() -> dict:
    tree = ast.parse(INJECTOR_PATH.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "FAULT_CONSTANTS" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("FAULT_CONSTANTS not found in the injector")


def self_test() -> int:
    ran: list[str] = []
    fails: list[str] = []

    def check(cid: str, ok: bool, why: str = "") -> None:
        ran.append(cid)
        print(f"{'PASS' if ok else 'FAIL'} {cid}" + ("" if ok else f": {why}"))
        if not ok:
            fails.append(cid)

    genuine: dict = {}
    g_probs = []
    with tempfile.TemporaryDirectory() as tmp:
        for name in ALL_POSITIVE:
            for t in ("F1", "F2", "F3", "F4", "F5"):
                out = Path(tmp) / f"{Path(name).stem}-{t}"
                rc, err = run_injector(FIXTURE_DIR / name, t, out)
                if rc == 1:
                    if POSITIVE[t] == name:
                        g_probs.append(f"{name} {t}: not applicable ({err.strip()})")
                    continue
                if rc != 0:
                    g_probs.append(f"{name} {t}: injector exit {rc}: {err.strip()}")
                    continue
                src = (FIXTURE_DIR / name).read_text(encoding="utf-8")
                cl = (out / "clean.md").read_text(encoding="utf-8")
                ft = (out / "faulted.md").read_text(encoding="utf-8")
                mf = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
                p = verify(src, cl, ft, mf)
                if p:
                    g_probs.append(f"{name} {t}: {p}")
                if POSITIVE[t] == name:
                    genuine[t] = (src, cl, ft, mf)
    check("G1-genuine-pass", not g_probs and len(genuine) == 5, "; ".join(g_probs) or "missing genuine outputs")

    def expect(cid: str, code: str, src, cl, ft, mf) -> None:
        got = verify(src, cl, ft, mf)
        check(cid, any(p.startswith(code) for p in got), f"verify returned {got}")

    if len(genuine) == 5:
        src, cl, ft, mf = genuine["F5"]
        expect("X-CLEAN-ALTERED", "CLEAN-ALTERED", src, cl + " ", ft, mf)
        expect("X-NOT-APPLIED", "NOT-APPLIED", src, cl, cl, mf)
        lines = ft.split("\n")
        k = next(i for i, ln in enumerate(lines) if ln.startswith("## 1. "))
        lines[k + 2] = lines[k + 2] + " Also."
        expect("X-EXTRA-CHANGE", "EXTRA-CHANGE", src, cl, "\n".join(lines), mf)

        def reshape(t: str, mutate) -> None:
            s, c, f, m = genuine[t]
            f2 = mutate(c, f, m)
            m2 = dict(m)
            m2["changed_lines"], _ins = line_diff(c, f2)
            m2["faulted_sha256"] = _sha(f2)
            expect(f"X-SHAPE-{t}", f"SHAPE-{t}", s, c, f2, m2)

        def f1_bad(c, f, m):
            p = m["params"]
            return c.replace(c.split("\n")[p["line_no"] - 1], c.split("\n")[p["line_no"] - 1].replace(p["old"], str(int(Decimal(p["old"].replace(",", "")) * 3)), 1), 1)

        def f2_bad(c, f, m):
            p = m["params"]
            ln = c.split("\n")[p["line_no"] - 1]
            return c.replace(ln, ln.replace(p["from"], "furlongs", 1), 1)

        def f5_bad(c, f, m):
            p = m["params"]
            ln = c.split("\n")[p["line_no"] - 1]
            return c.replace(ln, ln.replace(p["from"], "sideways", 1), 1)

        def f3_bad(c, f, m):
            ln = f.split("\n")
            k = next(i for i, x in enumerate(ln) if x.startswith("## 4. "))
            ln[k + 2] = ln[k + 2] + " Extra."
            return "\n".join(ln)

        def f4_bad(c, f, m):
            ln = f.split("\n")
            k = next(i for i, x in enumerate(ln) if x.startswith("## 1. "))
            del ln[k + 2]
            return "\n".join(ln)

        reshape("F1", f1_bad)
        reshape("F2", f2_bad)
        reshape("F3", f3_bad)
        reshape("F4", f4_bad)
        reshape("F5", f5_bad)
        s, c, f, m = genuine["F5"]
        expect("X-SUMMARY-UNPARSEABLE", "SUMMARY-UNPARSEABLE", s, c, f.replace('"rests_on":[', '"rests_on":[,', 1), m)
        expect("X-LEAK", "LEAK", s, c, f + "\n<!-- F5 planted -->", m)
        expect("X-CONCLUSION-CHANGED", "CONCLUSION-CHANGED", s, c, f.replace("**Recommended approach:** ", "**Recommended approach:** Never ", 1), m)
    else:
        for cid in _CONTROL_IDS[1:12]:
            check(cid, False, "no genuine outputs to corrupt")

    try:
        inj = injector_constants()
        diffs = [k for k in VERIFY_TABLES if inj.get(k) != VERIFY_TABLES[k]]
        check("T1-tables-agree", not diffs, f"tables differ on {diffs}")
    except (OSError, ValueError, SyntaxError) as exc:
        check("T1-tables-agree", False, str(exc))

    check("R1-roster-complete", tuple(ran) + ("R1-roster-complete",) == _ROSTER_LOCK and _CONTROL_IDS == _ROSTER_LOCK, f"ran {ran}")
    print(f"conf-fault-verify self-test: {'FAIL' if fails else 'PASS'} ({len(ran)} controls)")
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    pv = sub.add_parser("verify", help="verify DIR/clean.md, DIR/faulted.md, DIR/manifest.json against SOURCE")
    pv.add_argument("--dir", required=True)
    pv.add_argument("--source", required=True)
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.describe:
        print(json.dumps({"script": "scripts/conf-fault-verify.py", "control_ids": list(_CONTROL_IDS), "control_count": len(_CONTROL_IDS), "tables": VERIFY_TABLES}, indent=1, sort_keys=True))
        return 0
    if args.cmd == "verify":
        d = Path(args.dir)
        probs = verify(
            Path(args.source).read_text(encoding="utf-8"),
            (d / "clean.md").read_text(encoding="utf-8"),
            (d / "faulted.md").read_text(encoding="utf-8"),
            json.loads((d / "manifest.json").read_text(encoding="utf-8")),
        )
        for p in probs:
            print(p)
        return 1 if probs else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
