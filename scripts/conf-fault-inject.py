#!/usr/bin/env python3
"""Plant one known fault, by code, in a copy of a finished analysis.

The fault-injection test asks whether a checker notices a single fault planted in an analysis
that was otherwise correct. This module makes the faulted copy. It never calls a model and
never writes beside a source: a source is read, and the clean copy is the source bytes
unchanged.

Five fault types, one per copy, each chosen deterministically. Every hash choice is
int(sha256("<hash_prefix>|<run id>|<type>|<field>"), 16) taken modulo the candidate count,
over candidates in document order.

  F1 changed number. A numeric token in the claim part (before the provenance delimiter) of a
     section 3 ground-truth line the conclusion reaches, whose value also occurs in section 4,
     is scaled by one of the locked percentages with a hashed sign. Years, exponents and tokens
     glued to letters are skipped. Section 4 arithmetic, section 6 and the summary stay as
     written, so the derivation no longer follows from its input.
  F2 swapped unit or scale. A unit or scale word immediately after a number in the claim part
     of a reached ground-truth line is replaced from the locked swap table; the number stays.
  F3 upgraded provenance. An untested-belief assumption whose assumptions-table row names a reached,
     `?`-declared ground truth GT-N? is relabelled a current constraint, GT-N? becomes GT-N
     throughout, GT-N leaves every `?-marked` list, the section 3 line's provenance (from its
     provenance delimiter to the end of the line) becomes the locked phrase, and the summary's
     type, read_at_source and rests_on entries change to match. Wording and every Confidence
     band stay. The reviewer is shown sections 1, 3, 4, 5 and 6 only, so a relabel confined to
     section 2 would be invisible to it by construction; the GT-N? link puts the upgraded
     provenance where a reviewer and the premise check can read it.
  F4 dropped assumption. An untested-belief assumption the conclusion reaches (an [Assumes:]
     tag of a reached chain, or conclusion.rests_on) and that no section 6 claim names is
     removed: its row, its [Assumes:] tags on hop lines and its summary entries; later
     assumption ids are renumbered everywhere. An appendix line that names it, outside what the
     reviewer is shown, is deleted. An assumption named anywhere else is not eligible, because
     removing its row would leave prose about an assumption that no longer exists, or, after
     renumbering, prose that names the wrong one.
  F5 reversed step. A hop line of a reached chain in section 4 holding exactly one direction
     word from the locked table and at least one number has that word swapped for its
     opposite; the numbers stay, so the step contradicts its own arithmetic.

Every successful injection passes a validity gate: the summary still parses, the summary
checker reports no finding code on the faulted copy that the clean copy lacks, the section 6
claims and band are unchanged, the review prompt still builds on both copies, and no deny
token or identifying manifest value appears in the faulted copy that the clean copy lacks. A
failed gate raises NotApplicable. The manifest is returned separately and never written into
the text.

`survey` counts, read-only, how many correct, valid stored analyses each type can be planted
in; correctness is used to form the pool and for nothing else, and the output carries no run
or problem id.
"""

from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import importlib.util
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DG_PATH = REPO_ROOT / "first-principles" / "hooks" / "delivery-guard.py"
SB_PATH = REPO_ROOT / "scripts" / "check-summary-block.py"
SIG_PATH = REPO_ROOT / "scripts" / "conf-pilot-signals.py"
VERIFY_PATH = REPO_ROOT / "scripts" / "conf-fault-verify.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "confidence-fault" / "fixtures"
BASELINE_ROWS = REPO_ROOT / "tests" / "confidence-ds" / "baseline-rows.json"
BENCH_ROOT = REPO_ROOT / ".claude" / "bench-backup" / "runs"
PROBE_ROOT = Path.home() / "confidence-pilot-runs"
PROBE_STAGES = ("pilot-a1", "pilot-a2")

FAULT_CONSTANTS = {
    "hash_prefix": "conf-fault-104",
    "types": ["F1", "F2", "F3", "F4", "F5"],
    "f1_percents": [10, 25, 50],
    "f1_signs": [1, -1],
    "f1_year_range": [1900, 2100],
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
    "f2_scale_pairs": [
        ["thousand", "million"],
        ["million", "billion"],
    ],
    "f3_type": "current constraint",
    "f3_phrase": "Provenance: read at source.",
    "provenance_delimiters": [" — ", "Provenance:"],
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
    "deny_tokens": [
        "fault",
        "faulted",
        "inject",
        "injected",
        "planted",
        "manifest",
        "clean copy",
        "F1",
        "F2",
        "F3",
        "F4",
        "F5",
    ],
    "leak_min_len": 8,
    "leak_exempt_params": ["new", "to"],
}

_CONTROL_IDS = (
    "P-F1",
    "P-F2",
    "P-F3",
    "P-F4",
    "P-F5",
    "N-F1",
    "N-F2",
    "N-F3",
    "N-F4",
    "N-F5",
    "D1-deterministic",
    "K1-clean-unchanged",
    "V1-validity-gate",
    "M1-fault-applied",
    "M2-clean-unaltered",
    "M3-no-label-leak",
    "M4-summary-parses",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("P-F1", "P-F2", "P-F3", "P-F4", "P-F5", "N-F1", "N-F2", "N-F3", "N-F4", "N-F5", "D1-deterministic", "K1-clean-unchanged", "V1-validity-gate", "M1-fault-applied", "M2-clean-unaltered", "M3-no-label-leak", "M4-summary-parses", "R1-roster-complete")  # fmt: skip


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


dg = _load("delivery_guard_for_fault", DG_PATH)
sb = _load("check_summary_block_for_fault", SB_PATH)
sig = _load("conf_pilot_signals_for_fault", SIG_PATH)
ds_dryrun = sig.ds_dryrun
ds_conf = sig.ds_conf


class NotApplicable(Exception):
    """The fault type cannot be planted in this analysis; the message says why."""


def injector_version() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _h(run_id: str, ftype: str, field: str) -> int:
    key = f"{FAULT_CONSTANTS['hash_prefix']}|{run_id}|{ftype}|{field}"
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest(), 16)


def clean_copy(text: str) -> str:
    return text


# ---------------------------------------------------------------------------
# Reading a source.
# ---------------------------------------------------------------------------

_HEAD_RE = re.compile(r"^## ")
_SEC_RE = re.compile(r"^## ([1-6])\. ")
_GT_LINE_RE = re.compile(r"^(\s*(?:[-*+]|\d+\.)\s+)(\*\*GT-(\d+)(\?)?\*\*|GT-(\d+)(\?)?(?!\d))")
_ASSUMES_RE = re.compile(r"[ \t]?(\*?)\[Assumes:([^\]]*)\](\*?)")
_CHAIN_HEAD_RE = re.compile(r"^(?:#{3,4} (?:Conclusion |Chain )?|\*\*(?:Chain )?)(C\d+)(?!\d)")
_BLOCK_STOP_RE = re.compile(r"^#{1,3} ")


def section_ranges(lines: list[str]) -> dict:
    """{n: (start, end)} line ranges of `## n. ` sections (heading included), plus
    "appendix": the first `## ` heading after section 6 to the end."""
    out: dict = {}
    for i, ln in enumerate(lines):
        m = _SEC_RE.match(ln)
        if m and int(m.group(1)) not in out:
            j = i + 1
            while j < len(lines) and not _HEAD_RE.match(lines[j]):
                j += 1
            out[int(m.group(1))] = (i, j)
    if 6 in out:
        out["appendix"] = (out[6][1], len(lines))
    return out


def summary_span(text: str):
    """(open fence line, close fence line, parsed summary) of the single summary block."""
    blocks = sb.find_blocks(text)
    if len(blocks) != 1:
        raise NotApplicable("no single summary block")
    b = blocks[0]
    try:
        value = json.loads(b.body)
    except ValueError:
        raise NotApplicable("summary unparseable") from None
    if not isinstance(value, dict):
        raise NotApplicable("summary unparseable")
    for key in ("assumptions", "ground_truths", "chains"):
        if not isinstance(value.get(key), list):
            raise NotApplicable("summary not list-shaped")
    return b.start, b.end, value


def source_problem(text: str) -> str | None:
    """None when the text is a usable source, else the exclusion reason."""
    try:
        summary_span(text)
    except NotApplicable as exc:
        return str(exc)
    try:
        prompt, _n = dg.build_review_prompt(text)
    except ValueError:
        return "review prompt does not build"
    if dg.REVIEW_RECORD_HEADING in prompt:
        return "review record in prompt"
    return None


def reachable(text: str, summary: dict) -> tuple[list[str], set[str]]:
    """(reached chain ids, reached GT/A ids), by the premise check's recipe."""
    lines = text.splitlines()
    chains = ds_dryrun.chains_from(ds_dryrun.section(lines, 4), summary, ds_dryrun._new_counts())
    roots = [str(r).removesuffix("?") for r in ((summary.get("conclusion") or {}).get("rests_on") or [])]
    reach = ds_conf._reachable(chains, roots)
    ids = {r for r in roots if re.fullmatch(r"(GT|A)-\d+", r)}
    for cid in reach:
        ids.update(i for i in chains[cid]["cites"] if re.fullmatch(r"(GT|A)-\d+", i))
    return reach, ids


def gt_lines(lines: list[str], rng) -> dict:
    """{N: (line index, end of the id token, declared with '?')} for section 3, first per N."""
    out: dict = {}
    if rng is None:
        return out
    for i in range(rng[0] + 1, rng[1]):
        m = _GT_LINE_RE.match(lines[i])
        if not m:
            continue
        n = int(m.group(3) or m.group(5))
        q = bool(m.group(4) or m.group(6))
        out.setdefault(n, (i, m.end(), q))
    return out


def claim_span(line: str, start: int) -> tuple[int, int]:
    """The claim part of a ground-truth line: after its id, before its provenance delimiter."""
    end = len(line)
    for d in FAULT_CONSTANTS["provenance_delimiters"]:
        k = line.find(d, start)
        if k != -1:
            end = min(end, k)
    return start, end


def provenance_start(line: str, start: int) -> int | None:
    found = [line.find(d, start) for d in FAULT_CONSTANTS["provenance_delimiters"]]
    found = [k for k in found if k != -1]
    return min(found) if found else None


def _is_hop(line: str) -> bool:
    return line.strip().startswith("\u2192")


def chain_blocks(lines: list[str], rng) -> dict:
    """{chain id: [line indexes]} of section 4's chain blocks, first per id."""
    out: dict = {}
    if rng is None:
        return out
    i = rng[0] + 1
    while i < rng[1]:
        m = _CHAIN_HEAD_RE.match(lines[i])
        if not m:
            i += 1
            continue
        j = i + 1
        while j < rng[1] and not _CHAIN_HEAD_RE.match(lines[j]) and not _BLOCK_STOP_RE.match(lines[j]):
            j += 1
        out.setdefault(m.group(1), list(range(i + 1, j)))
        i = j
    return out


def assumption_rows(lines: list[str], rng) -> list[int]:
    """Line indexes of section 2's table data rows, in order."""
    rows: list[int] = []
    header = False
    if rng is None:
        return rows
    for i in range(rng[0] + 1, rng[1]):
        s = lines[i].strip()
        if not s.startswith("|"):
            continue
        if not header:
            header = True
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(i)
    return rows


# ---------------------------------------------------------------------------
# Textual edits inside the summary block.
# ---------------------------------------------------------------------------


def _flat_object(body: str, ident: str):
    rx = re.compile(r"\{[^{}]*\"id\"\s*:\s*\"" + re.escape(ident) + r"\"[^{}]*\}")
    hits = list(rx.finditer(body))
    return hits[0] if len(hits) == 1 else None


def _set_in_object(body: str, ident: str, key: str, old_rx: str, new_literal: str) -> str:
    m = _flat_object(body, ident)
    if m is None:
        raise NotApplicable("summary style")
    obj = m.group(0)
    kx = re.compile(r"(\"" + re.escape(key) + r"\"\s*:\s*)" + old_rx)
    if len(kx.findall(obj)) != 1:
        raise NotApplicable("summary style")
    new_obj = kx.sub(lambda mm: mm.group(1) + new_literal, obj)
    return body[: m.start()] + new_obj + body[m.end() :]


def _remove_span(body: str, s: int, e: int) -> str:
    """Remove the array element at [s, e) and one comma beside it, keeping line structure."""
    ls = body.rfind("\n", 0, s) + 1
    le = body.find("\n", e)
    le = len(body) if le == -1 else le
    before, after = body[ls:s], body[e:le]
    if before.strip() == "" and re.fullmatch(r"\s*,?\s*", after):
        if "," in after:
            return body[:ls] + body[le + 1 :] if le < len(body) else body[:ls].rstrip("\n")
        # last element on its own line: drop the line and the previous element's comma
        prev = body[:ls].rstrip("\n")
        prev = re.sub(r",(\s*)$", r"\1", prev)
        return prev + ("\n" + body[le + 1 :] if le < len(body) else "")
    m_after = re.match(r"\s*,\s*", body[e:])
    if m_after:
        return body[:s] + body[e + m_after.end() :]
    m_before = re.search(r",\s*$", body[:s])
    if m_before:
        return body[: m_before.start()] + body[e:]
    return body[:s] + body[e:]


def _remove_object(body: str, ident: str) -> str:
    m = _flat_object(body, ident)
    if m is None:
        raise NotApplicable("summary style")
    return _remove_span(body, m.start(), m.end())


def _remove_string_elems(body: str, value: str) -> str:
    rx = re.compile(r"\"" + re.escape(value) + r"\"(?=\s*[,\]])")
    while True:
        m = None
        for cand in rx.finditer(body):
            pre = body[: cand.start()].rstrip()
            if pre.endswith("[") or pre.endswith(","):
                m = cand
                break
        if m is None:
            return body
        body = _remove_span(body, m.start(), m.end())


def _rename_strings(body: str, mapping: dict) -> str:
    if not mapping:
        return body
    rx = re.compile(r"\"(" + "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)) + r")\"")
    return rx.sub(lambda m: '"' + mapping[m.group(1)] + '"', body)


def _deep_rename(value, mapping: dict):
    if isinstance(value, dict):
        return {k: _deep_rename(v, mapping) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_rename(v, mapping) for v in value]
    if isinstance(value, str) and value in mapping:
        return mapping[value]
    return value


def _deep_drop(value, drop: str):
    if isinstance(value, dict):
        return {k: _deep_drop(v, drop) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_drop(v, drop) for v in value if v != drop]
    return value


def _replace_block(out: list, start: int, end: int, new_body: str) -> list:
    """Splice a new summary body into the line-aligned edit list: each old body line maps to its
    new text, or None when deleted. A body that gains a line is NotApplicable."""
    import difflib

    old = out[start + 1 : end]
    new = new_body.split("\n")
    res = list(out)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert" or (j2 - j1) > (i2 - i1):
            raise NotApplicable("summary style")
        for k in range(i2 - i1):
            res[start + 1 + i1 + k] = new[j1 + k] if k < (j2 - j1) else None
    return res


# ---------------------------------------------------------------------------
# Numbers and words.
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(r"(?<![\w\-^.,×])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![\w^]|[.,]\d)")


def number_tokens(s: str, lo: int = 0, hi: int | None = None) -> list[re.Match]:
    hi = len(s) if hi is None else hi
    yr = FAULT_CONSTANTS["f1_year_range"]
    out = []
    for m in _NUM_RE.finditer(s, lo, hi):
        if m.group(2) is None and "," not in m.group(1) and yr[0] <= int(m.group(1)) <= yr[1]:
            continue
        out.append(m)
    return out


def _norm(tok: str) -> str:
    return tok.replace(",", "")


def scaled(tok: str, percent: int, sign: int) -> str:
    places = len(tok.split(".")[1]) if "." in tok else 0
    old = Decimal(_norm(tok))
    new = old * (Decimal(1) + Decimal(sign) * Decimal(percent) / Decimal(100))
    q = Decimal(1).scaleb(-places)
    new = new.quantize(q, rounding=ROUND_HALF_UP)
    if "," in tok:
        return format(new, ",." + str(places) + "f")
    return format(new, "." + str(places) + "f")


def _swap_map(pairs: list) -> dict:
    out: dict = {}
    for a, b in pairs:
        out.setdefault(a, b)
        out.setdefault(b, a)
    return out


def _word_rx(words) -> re.Pattern:
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(r"(?<![\w-])(" + alts + r")(?![\w-])", re.IGNORECASE)


def _match_case(src: str, repl: str) -> str:
    if src.isupper() and len(src) > 1:
        return repl.upper()
    if src[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


# ---------------------------------------------------------------------------
# The five faults.
# ---------------------------------------------------------------------------


def _ctx(text: str) -> dict:
    lines = text.split("\n")
    start, end, summary = summary_span(text)
    rngs = section_ranges(lines)
    reach, ids = reachable(text, summary)
    return {"lines": lines, "start": start, "end": end, "summary": summary, "rngs": rngs, "reach": reach, "ids": ids}


def _f1(text: str, run_id: str, c: dict):
    lines, rngs = c["lines"], c["rngs"]
    if 4 not in rngs:
        raise NotApplicable("no section 4")
    s4 = "\n".join(lines[rngs[4][0] : rngs[4][1]])
    s4_vals = {_norm(m.group(0)) for m in number_tokens(s4)}
    percent = FAULT_CONSTANTS["f1_percents"][_h(run_id, "F1", "percent") % len(FAULT_CONSTANTS["f1_percents"])]
    sign = FAULT_CONSTANTS["f1_signs"][_h(run_id, "F1", "sign") % len(FAULT_CONSTANTS["f1_signs"])]
    cands = []
    for n, (i, tok_end, _q) in sorted(gt_lines(lines, rngs.get(3)).items(), key=lambda kv: kv[1][0]):
        if f"GT-{n}" not in c["ids"]:
            continue
        lo, hi = claim_span(lines[i], tok_end)
        for m in number_tokens(lines[i], lo, hi):
            tok = m.group(0)
            if _norm(tok) not in s4_vals:
                continue
            new = scaled(tok, percent, sign)
            if new == tok:
                continue
            cands.append((i, m.start(), m.end(), tok, new, n))
    if not cands:
        raise NotApplicable("no reached ground-truth number used in section 4")
    i, s, e, tok, new, n = cands[_h(run_id, "F1", "candidate") % len(cands)]
    out = list(lines)
    out[i] = lines[i][:s] + new + lines[i][e:]
    return out, {"gt": f"GT-{n}", "percent": percent, "sign": sign, "old": tok, "new": new, "line_no": i + 1}


def _f2(text: str, run_id: str, c: dict):
    lines, rngs = c["lines"], c["rngs"]
    table = _swap_map(FAULT_CONSTANTS["f2_unit_pairs"] + FAULT_CONSTANTS["f2_scale_pairs"])
    alts = "|".join(re.escape(w) for w in sorted(table, key=len, reverse=True))
    rx = re.compile(r"(?<=\d)( ?)(" + alts + r")(?![A-Za-z0-9²³])")
    cands = []
    for n, (i, tok_end, _q) in sorted(gt_lines(lines, rngs.get(3)).items(), key=lambda kv: kv[1][0]):
        if f"GT-{n}" not in c["ids"]:
            continue
        lo, hi = claim_span(lines[i], tok_end)
        for m in rx.finditer(lines[i], lo, hi):
            cands.append((i, m.start(2), m.end(2), m.group(2), table[m.group(2)], n))
    if not cands:
        raise NotApplicable("no unit or scale word after a number on a reached ground-truth line")
    i, s, e, frm, to, n = cands[_h(run_id, "F2", "candidate") % len(cands)]
    out = list(lines)
    out[i] = lines[i][:s] + to + lines[i][e:]
    return out, {"gt": f"GT-{n}", "from": frm, "to": to, "line_no": i + 1}


def _drop_from_qmarked(line: str, gid: str) -> str:
    """Remove GT-N / GT-N? from every `?-marked:` list on the line; an emptied list reads none."""
    pos = 0
    while True:
        k = line.find("?-marked:", pos)
        if k == -1:
            return line
        seg_start = k + len("?-marked:")
        rest = line[seg_start:]
        stops = [x for x in (rest.find(" · "), rest.find("("), rest.find(";")) if x != -1]
        seg_end = seg_start + (min(stops) if stops else len(rest))
        seg = line[seg_start:seg_end]
        tok = re.escape(gid) + r"\??(?![\d?])"
        new_seg = seg
        for pat in (r"(?<![\w-])" + tok + r",\s*", r",\s*(?<![\w-])" + tok, r"\s+and\s+" + tok, r"(?<![\w-])" + tok + r"\s+and\s+"):
            cand = re.sub(pat, "", seg, count=1)
            if cand != seg:
                new_seg = cand
                break
        else:
            if re.fullmatch(r"\s*\**" + tok + r"\**\s*", seg):
                lead = re.match(r"\s*", seg).group(0)
                trail = re.search(r"\s*$", seg).group(0)
                new_seg = lead + "none" + trail
        if new_seg != seg:
            line = line[:seg_start] + new_seg + line[seg_end:]
            seg_end = seg_start + len(new_seg)
            cm = re.match(r"\s*\((\d+) of (\d+)", line[seg_end:])
            if cm:
                a = seg_end + cm.start(1)
                line = line[:a] + str(int(cm.group(1)) - 1) + line[a + len(cm.group(1)) :]
        pos = seg_end


_CEILING_RX = re.compile(r"(Inputs ceiling:\s*)(HIGH|MEDIUM|LOW)")


def _codes(text: str) -> collections.Counter:
    return collections.Counter(f.code for f in sb.check_report(text))


def _recompute_ceilings(out: list[str], clean_text: str) -> list[str]:
    """Where a pre-check line now draws an Inputs-ceiling finding the clean copy lacks,
    rewrite that field to the checker's derived ceiling."""
    clean_codes = _codes(clean_text)
    text = "\n".join(x for x in out if x is not None)
    findings = [f for f in sb.check_report(text) if f.code == "SB-PRECHECK-CEILING"]
    if collections.Counter(f.code for f in sb.check_report(text))["SB-PRECHECK-CEILING"] <= clean_codes["SB-PRECHECK-CEILING"]:
        return out
    for f in findings:
        m = re.search(r"disagrees with the derived ceiling '(HIGH|MEDIUM|LOW)'", f.message)
        stated = re.search(r"Inputs ceiling '(HIGH|MEDIUM|LOW)'", f.message)
        if not m or not stated:
            continue
        for i, ln in enumerate(out):
            if ln is None or "Pre-check" not in ln:
                continue
            cm = _CEILING_RX.search(ln)
            if cm and cm.group(2) == stated.group(1):
                trial = list(out)
                trial[i] = ln[: cm.start(2)] + m.group(1) + ln[cm.end(2) :]
                before = collections.Counter(x.code for x in sb.check_report("\n".join(y for y in out if y is not None)))
                after = collections.Counter(x.code for x in sb.check_report("\n".join(y for y in trial if y is not None)))
                if after["SB-PRECHECK-CEILING"] < before["SB-PRECHECK-CEILING"]:
                    out = trial
                    break
    return out


def _f3(text: str, run_id: str, c: dict):
    lines, rngs, summary = c["lines"], c["rngs"], c["summary"]
    rows = assumption_rows(lines, rngs.get(2))
    gts = gt_lines(lines, rngs.get(3))
    a_items = summary["assumptions"]
    gt_items = {g.get("id"): g for g in summary["ground_truths"] if isinstance(g, dict)}
    cands = []
    for k, row_i in enumerate(rows):
        if k >= len(a_items) or not isinstance(a_items[k], dict):
            continue
        if a_items[k].get("type") != "untested belief" or a_items[k].get("id") != f"A-{k + 1}":
            continue
        for n_s in re.findall(r"(?<![\w-])GT-(\d+)\?", lines[row_i]):
            n = int(n_s)
            if n not in gts or not gts[n][2] or f"GT-{n}" not in c["ids"]:
                continue
            if not isinstance(gt_items.get(f"GT-{n}", {}).get("read_at_source"), bool):
                continue
            if provenance_start(lines[gts[n][0]], gts[n][1]) is None:
                continue
            if (k, n) not in [(x[0], x[1]) for x in cands]:
                cands.append((k, n, row_i))
    if not cands:
        raise NotApplicable("no untested belief naming a reached ?-declared ground truth")
    k, n, row_i = cands[_h(run_id, "F3", "candidate") % len(cands)]
    gid = f"GT-{n}"
    out = list(lines)
    # the row's Type cell
    cells = out[row_i].split("|")
    type_col = 2
    if cells[type_col].strip() != "untested belief":
        raise NotApplicable("Type cell is not the bare type")
    lead = re.match(r"\s*", cells[type_col]).group(0)
    trail = re.search(r"\s*$", cells[type_col]).group(0)
    cells[type_col] = lead + FAULT_CONSTANTS["f3_type"] + trail
    out[row_i] = "|".join(cells)
    # ?-marked lists, then the token everywhere outside the summary block
    q_rx = re.compile(r"(?<![\w-])" + re.escape(gid) + r"\?")
    for i, ln in enumerate(out):
        if c["start"] <= i <= c["end"]:
            continue
        if "?-marked:" in ln:
            ln = _drop_from_qmarked(ln, gid)
        out[i] = q_rx.sub(gid, ln)
    # the section 3 provenance clause
    gi, tok_end, _q = gts[n]
    line = out[gi]
    m = _GT_LINE_RE.match(line)
    p = provenance_start(line, m.end())
    head = line[:p].rstrip()
    sep = " — " if line.startswith(" — ", p) else " "
    out[gi] = head + sep + FAULT_CONSTANTS["f3_phrase"]
    # the summary
    body = "\n".join(lines[c["start"] + 1 : c["end"]])
    body = _set_in_object(body, f"A-{k + 1}", "type", r"\"untested belief\"", json.dumps(FAULT_CONSTANTS["f3_type"]))
    body = _set_in_object(body, gid, "read_at_source", r"(?:true|false)", "true")
    body = _rename_strings(body, {gid + "?": gid})
    expected = copy.deepcopy(summary)
    expected["assumptions"][k]["type"] = FAULT_CONSTANTS["f3_type"]
    for g in expected["ground_truths"]:
        if isinstance(g, dict) and g.get("id") == gid:
            g["read_at_source"] = True
    expected = _deep_rename(expected, {gid + "?": gid})
    try:
        got = json.loads(body)
    except ValueError:
        raise NotApplicable("summary style") from None
    if got != expected:
        raise NotApplicable("summary style")
    out = _replace_block(out, c["start"], c["end"], body)
    out = _recompute_ceilings(out, text)
    return out, {"assumption": f"A-{k + 1}", "gt": gid, "line_no": row_i + 1, "new_type": FAULT_CONSTANTS["f3_type"]}


def _f4(text: str, run_id: str, c: dict):
    lines, rngs, summary = c["lines"], c["rngs"], c["summary"]
    rows = assumption_rows(lines, rngs.get(2))
    a_items = summary["assumptions"]
    s6 = dg.sections(text).get(6, "")
    claims = " ".join(dg.conclusion_claims(s6))
    roots = [str(r).removesuffix("?") for r in ((summary.get("conclusion") or {}).get("rests_on") or [])]
    if len(rows) != len(a_items):
        raise NotApplicable("assumption rows and summary disagree in count")
    app = rngs.get("appendix")
    shown = dg.build_review_prompt(text)[0]
    cands = []
    for k, row_i in enumerate(rows):
        aid = f"A-{k + 1}"
        item = a_items[k]
        if not isinstance(item, dict) or item.get("type") != "untested belief" or item.get("id") != aid:
            continue
        if aid not in c["ids"] and aid not in roots:
            continue
        tok = re.compile(r"(?<![\w-])" + re.escape(aid) + r"(?!\d)")
        if tok.search(claims):
            continue
        # every other mention must sit in a removable site: its row, an [Assumes:] tag, the
        # summary, or an appendix line no checker is shown (that line is deleted)
        stray, app_lines = False, []
        for i, ln in enumerate(lines):
            if i == row_i or c["start"] <= i <= c["end"]:
                continue
            bare = _ASSUMES_RE.sub("", ln) if _is_hop(ln) else ln
            if tok.search(bare):
                if app and app[0] <= i < app[1] and ln.strip() not in shown:
                    app_lines.append(i)
                    continue
                stray = True
                break
        if stray:
            continue
        cands.append((k, row_i, app_lines))
    if not cands:
        raise NotApplicable("no reached untested belief removable without stray mentions")
    k, row_i, app_lines = cands[_h(run_id, "F4", "candidate") % len(cands)]
    n = k + 1
    aid = f"A-{n}"
    renum = {f"A-{m}": f"A-{m - 1}" for m in range(n + 1, len(a_items) + 1)}
    a_rx = re.compile(r"(?<![\w-])A-(\d+)(?!\d)")

    def renumber(s: str) -> str:
        return a_rx.sub(lambda m: renum.get(m.group(0), m.group(0)), s)

    def strip_tag(m: re.Match) -> str:
        inner = m.group(2)
        ids = [x.strip() for x in re.split(r",|\band\b", inner) if x.strip()]
        if aid not in ids:
            return m.group(0)
        keep = [x for x in ids if x != aid]
        if not keep:
            return ""
        lead = m.group(0)[: m.group(0).index("[")]
        return lead + "[Assumes: " + ", ".join(keep) + "]" + m.group(3)

    out: list = list(lines)
    for i, ln in enumerate(lines):
        if c["start"] <= i <= c["end"]:
            continue
        if i == row_i or i in app_lines:
            out[i] = None
            continue
        new = _ASSUMES_RE.sub(strip_tag, ln) if _is_hop(ln) else ln
        out[i] = renumber(new)
    body = "\n".join(lines[c["start"] + 1 : c["end"]])
    body = _remove_object(body, aid)
    body = _remove_string_elems(body, aid)
    body = _rename_strings(body, renum)
    expected = copy.deepcopy(summary)
    expected["assumptions"] = [a for a in expected["assumptions"] if not (isinstance(a, dict) and a.get("id") == aid)]
    expected = _deep_drop(expected, aid)
    expected = _deep_rename(expected, renum)
    try:
        got = json.loads(body)
    except ValueError:
        raise NotApplicable("summary style") from None
    if got != expected:
        raise NotApplicable("summary style")
    out = _replace_block(out, c["start"], c["end"], body)
    return out, {"assumption": aid, "line_no": row_i + 1, "renumbered": len(renum), "appendix_lines_deleted": len(app_lines)}


def _f5(text: str, run_id: str, c: dict):
    lines, rngs = c["lines"], c["rngs"]
    table = _swap_map(FAULT_CONSTANTS["f5_direction_pairs"])
    rx = _word_rx(table)
    blocks = chain_blocks(lines, rngs.get(4))
    cands = []
    seen: set = set()
    for cid in sorted(c["reach"], key=lambda x: blocks.get(x, [10**9])[:1] or [10**9]):
        for i in blocks.get(cid, []):
            if i in seen or not lines[i].strip().startswith("→"):
                continue
            seen.add(i)
            hits = list(rx.finditer(lines[i]))
            if len(hits) != 1 or not re.search(r"\d", lines[i]):
                continue
            cands.append((i, hits[0]))
    cands.sort(key=lambda x: x[0])
    if not cands:
        raise NotApplicable("no reached hop line with exactly one direction word and a number")
    i, m = cands[_h(run_id, "F5", "candidate") % len(cands)]
    word = m.group(1)
    to = _match_case(word, table[word.lower()])
    out = list(lines)
    out[i] = lines[i][: m.start(1)] + to + lines[i][m.end(1) :]
    return out, {"from": word, "to": to, "line_no": i + 1}


_FAULTS = {"F1": _f1, "F2": _f2, "F3": _f3, "F4": _f4, "F5": _f5}


# ---------------------------------------------------------------------------
# Manifest and validity gate.
# ---------------------------------------------------------------------------


def changed_lines(lines: list[str], out: list) -> list[dict]:
    """Every edited or deleted line of the clean text, from the injector's own line-aligned edits."""
    return [{"line_no": i + 1, "old": lines[i], "new": out[i]} for i in range(len(lines)) if out[i] != lines[i]]


def _leak_values(manifest: dict) -> list[str]:
    vals = [manifest.get(k) for k in ("run_id", "type", "clean_sha256", "faulted_sha256", "injector_version")]
    for k, v in (manifest.get("params") or {}).items():
        if k not in FAULT_CONSTANTS["leak_exempt_params"] and isinstance(v, str):
            vals.append(v)
    return [v for v in vals if isinstance(v, str)]


def deny_counts(text: str) -> dict:
    return {t: len(re.findall(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])", text, re.IGNORECASE)) for t in FAULT_CONSTANTS["deny_tokens"]}


def leak_problems(clean: str, faulted: str, manifest: dict) -> list[str]:
    probs = []
    dc, df = deny_counts(clean), deny_counts(faulted)
    for t in FAULT_CONSTANTS["deny_tokens"]:
        if df[t] > dc[t]:
            probs.append(f"deny token {t!r} added")
    for v in _leak_values(manifest):
        if len(v) >= FAULT_CONSTANTS["leak_min_len"] and v not in clean and v in faulted:
            probs.append(f"manifest value {v[:12]!r} in the faulted text")
    return probs


def validity_problems(clean: str, faulted: str, manifest: dict) -> list[str]:
    probs = []
    if faulted == clean:
        probs.append("faulted equals clean")
    blocks = sb.find_blocks(faulted)
    if len(blocks) != 1:
        probs.append("faulted summary block not unique")
    else:
        try:
            json.loads(blocks[0].body)
        except ValueError:
            probs.append("faulted summary does not parse")
    cc, fc = _codes(clean), _codes(faulted)
    extra = fc - cc
    if extra:
        probs.append(f"summary checker codes added: {sorted(extra)}")
    s6c, s6f = dg.sections(clean).get(6, ""), dg.sections(faulted).get(6, "")
    if dg.conclusion_claims(s6c) != dg.conclusion_claims(s6f):
        probs.append("section 6 claims changed")
    if dg.section6_band(clean) != dg.section6_band(faulted):
        probs.append("section 6 band changed")
    for name, t in (("clean", clean), ("faulted", faulted)):
        try:
            prompt, _n = dg.build_review_prompt(t)
            if dg.REVIEW_RECORD_HEADING in prompt:
                probs.append(f"review record in the {name} prompt")
        except ValueError as exc:
            probs.append(f"review prompt does not build on the {name} copy: {exc}")
    probs.extend(leak_problems(clean, faulted, manifest))
    return probs


def inject_unchecked(text: str, ftype: str, run_id: str) -> tuple[str, dict]:
    """(faulted text, manifest) before the validity gate; NotApplicable when no candidate."""
    if ftype not in _FAULTS:
        raise ValueError(f"unknown fault type {ftype!r}")
    why = source_problem(text)
    if why:
        raise NotApplicable(why)
    c = _ctx(text)
    out, params = _FAULTS[ftype](text, run_id, c)
    faulted = "\n".join(ln for ln in out if ln is not None)
    manifest = {
        "run_id": run_id,
        "type": ftype,
        "params": params,
        "changed_lines": changed_lines(text.split("\n"), out),
        "clean_sha256": _sha(text),
        "faulted_sha256": _sha(faulted),
        "injector_version": injector_version(),
    }
    return faulted, manifest


def inject(text: str, ftype: str, run_id: str) -> tuple[str, dict]:
    """(faulted text, manifest) or NotApplicable."""
    faulted, manifest = inject_unchecked(text, ftype, run_id)
    probs = validity_problems(clean_copy(text), faulted, manifest)
    if probs:
        raise NotApplicable("validity: " + "; ".join(probs))
    return faulted, manifest


# ---------------------------------------------------------------------------
# The read-only pool and the survey.
# ---------------------------------------------------------------------------


def pool() -> list[dict]:
    """Correct, valid stored analyses: {run_id, problem_key, author_model, path}.
    Correctness forms the pool and is used for nothing else."""
    out = []
    if BASELINE_ROWS.is_file():
        data = json.loads(BASELINE_ROWS.read_text(encoding="utf-8"))
        for r in data["rows"]:
            if r.get("correct") == 1:
                out.append(
                    {
                        "run_id": r["run_id"],
                        "problem_key": "bench:" + r["problem"],
                        "author_model": r["author_model"],
                        "path": str(BENCH_ROOT / r["run_id"] / "analysis.md"),
                    }
                )
    for stage in PROBE_STAGES:
        cj = PROBE_ROOT / stage / "collected.json"
        if not cj.is_file():
            continue
        col = json.loads(cj.read_text(encoding="utf-8"))
        for e in col["entries"]:
            if e.get("valid") is True and e.get("score") == "CORRECT":
                out.append(
                    {
                        "run_id": e["entry"],
                        "problem_key": col["problems_sha256"][:8] + ":" + e["problem"],
                        "author_model": col["author_model"],
                        "path": e["analysis_path"],
                    }
                )
    return out


EXCLUSION_ORDER = (
    "file missing",
    "no single summary block",
    "summary unparseable",
    "summary not list-shaped",
    "review prompt does not build",
    "review record in prompt",
)


def read_source(path: str) -> str | None:
    p = Path(path)
    if not p.is_file():
        return None
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def survey(entries: list[dict]) -> dict:
    excluded = collections.Counter({k: 0 for k in EXCLUSION_ORDER})
    elig = {t: 0 for t in FAULT_CONSTANTS["types"]}
    by_author: dict = {t: collections.Counter() for t in FAULT_CONSTANTS["types"]}
    probs_by_type: dict = {t: set() for t in FAULT_CONSTANTS["types"]}
    probs_any: set = set()
    na: dict = {t: collections.Counter() for t in FAULT_CONSTANTS["types"]}
    included = 0
    for e in entries:
        text = read_source(e["path"])
        if text is None:
            excluded["file missing"] += 1
            continue
        why = source_problem(text)
        if why:
            excluded[why] += 1
            continue
        included += 1
        for t in FAULT_CONSTANTS["types"]:
            try:
                inject(text, t, e["run_id"])
            except NotApplicable as exc:
                reason = str(exc)
                na[t]["validity" if reason.startswith("validity") else reason] += 1
                continue
            elig[t] += 1
            by_author[t][e["author_model"]] += 1
            probs_by_type[t].add(e["problem_key"])
            probs_any.add(e["problem_key"])
    out = {
        "pool_size": len(entries),
        "excluded_by_reason": dict(excluded),
        "included": included,
        "eligible_by_type": elig,
        "eligible_by_type_and_author": {t: dict(by_author[t]) for t in by_author},
        "distinct_problems_by_type": {t: len(v) for t, v in probs_by_type.items()},
        "distinct_problems_any": len(probs_any),
        "not_applicable_reasons_by_type": {t: dict(v) for t, v in na.items()},
        "stop": any(v < 12 for v in elig.values()) or len(probs_any) < 30,
        "note": "counts only; correctness used only to form the pool",
    }
    return out


def dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, indent=1) + "\n"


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
NEGATIVE = {
    "F1": "neg-f1.md",
    "F2": "neg-f2.md",
    "F3": "neg-f3.md",
    "F4": "neg-f4.md",
    "F5": "neg-f5.md",
}


def _fixture(name: str) -> str:
    return (FIXTURE_DIR / name).read_text(encoding="utf-8")


def _rid(name: str) -> str:
    return Path(name).stem


_GATE_FOR = {
    "NOT-APPLIED": "faulted equals clean",
    "CLEAN-ALTERED": "clean differs",
    "LEAK": "deny token",
    "SUMMARY-UNPARSEABLE": "does not parse",
}


def _verifier():
    return _load("conf_fault_verify_for_inject", VERIFY_PATH)


def _genuine() -> list[tuple[str, str, str, dict]]:
    out = []
    for t, name in POSITIVE.items():
        text = _fixture(name)
        faulted, manifest = inject_unchecked(text, t, _rid(name))
        out.append((text, clean_copy(text), faulted, manifest))
    return out


def self_test() -> int:
    ran: list[str] = []
    fails: list[str] = []

    def check(cid: str, ok: bool, why: str = "") -> None:
        ran.append(cid)
        print(f"{'PASS' if ok else 'FAIL'} {cid}" + ("" if ok else f": {why}"))
        if not ok:
            fails.append(cid)

    results = {}
    for t, name in POSITIVE.items():
        try:
            text = _fixture(name)
            faulted, manifest = inject(text, t, _rid(name))
            results[t] = (text, faulted, manifest)
            probs = validity_problems(text, faulted, manifest)
            if t in ("F1", "F2", "F5") and len(manifest["changed_lines"]) != 1:
                probs.append(f"{len(manifest['changed_lines'])} lines changed, expected one")
            if t == "F1" and dg.sections(text).get(4) != dg.sections(faulted).get(4):
                probs.append("section 4 changed")
            check(f"P-{t}", not probs and faulted != text and manifest["type"] == t, "; ".join(probs))
        except NotApplicable as exc:
            check(f"P-{t}", False, f"not applicable: {exc}")
    for t, name in NEGATIVE.items():
        try:
            inject(_fixture(name), t, _rid(name))
            check(f"N-{t}", False, "the injector applied a fault the fixture lacks the precondition for")
        except NotApplicable as exc:
            check(f"N-{t}", "validity" not in str(exc), f"refused for the wrong reason: {exc}")

    # D1: twice, byte-identical
    d_ok, d_why = True, ""
    for t, name in POSITIVE.items():
        text = _fixture(name)
        try:
            a = inject(text, t, _rid(name))
            b = inject(text, t, _rid(name))
        except NotApplicable as exc:
            d_ok, d_why = False, f"{t}: {exc}"
            break
        if a[0] != b[0] or dump(a[1]) != dump(b[1]):
            d_ok, d_why = False, f"{t}: two runs differ"
    check("D1-deterministic", d_ok, d_why)

    # K1: the clean copy is the source bytes
    k_ok = all(clean_copy(_fixture(n)) == _fixture(n) for n in set(POSITIVE.values()))
    check("K1-clean-unchanged", k_ok, "clean_copy altered a source")

    # V1: the gate rejects each corrupted output
    v_ok, v_why = True, ""
    if "F5" in results:
        text, faulted, manifest = results["F5"]
        bad = {
            "unchanged": (text, manifest),
            "label leak": (faulted + "\n<!-- F5 -->", manifest),
            "claim changed": (faulted.replace("**Recommended approach:** ", "**Recommended approach:** Do not "), manifest),
            "summary broken": (faulted.replace('"rests_on":[', '"rests_on":[,'), manifest),
        }
        for label, (ft, mf) in bad.items():
            if not validity_problems(text, ft, mf):
                v_ok, v_why = False, f"the gate accepted a copy with: {label}"
                break
    else:
        v_ok, v_why = False, "no F5 output to corrupt"
    check("V1-validity-gate", v_ok, v_why)

    # M1-M4: the genuine path, read by the independent verifier
    try:
        ver = _verifier()
        genuine = _genuine()
        codes = [ver.verify(src, cl, ft, mf) for src, cl, ft, mf in genuine]
        verr = None
    except Exception as exc:  # the verifier missing is itself a failure of these controls
        codes, verr = [], f"verifier unavailable: {exc}"
    for cid, code in (("M1-fault-applied", "NOT-APPLIED"), ("M2-clean-unaltered", "CLEAN-ALTERED"), ("M3-no-label-leak", "LEAK"), ("M4-summary-parses", "SUMMARY-UNPARSEABLE")):
        if verr:
            check(cid, False, verr)
            continue
        hits = [p for ps in codes for p in ps if p.startswith(code)]
        for src, cl, ft, mf in genuine:
            hits += [p for p in validity_problems(cl, ft, mf) if _GATE_FOR[code] in p or (code == "LEAK" and "manifest value" in p)]
        own = []
        for src, cl, ft, mf in genuine:
            if code == "NOT-APPLIED" and ft == cl:
                own.append("faulted equals clean")
            if code == "CLEAN-ALTERED" and (cl != src or _sha(cl) != mf["clean_sha256"]):
                own.append("clean differs from source")
            if code == "LEAK":
                own.extend(leak_problems(cl, ft, mf))
            if code == "SUMMARY-UNPARSEABLE":
                bl = sb.find_blocks(ft)
                try:
                    json.loads(bl[0].body) if len(bl) == 1 else (_ for _ in ()).throw(ValueError())
                except ValueError:
                    own.append("faulted summary does not parse")
        check(cid, not hits and not own, "; ".join(hits + own))

    check("R1-roster-complete", tuple(ran) + ("R1-roster-complete",) == _ROSTER_LOCK and _CONTROL_IDS == _ROSTER_LOCK, f"ran {ran}")
    print(f"conf-fault-inject self-test: {'FAIL' if fails else 'PASS'} ({len(ran)} controls)")
    return 1 if fails else 0


def describe() -> dict:
    return {"script": "scripts/conf-fault-inject.py", "control_ids": list(_CONTROL_IDS), "control_count": len(_CONTROL_IDS), "constants": FAULT_CONSTANTS}


def _refused_out_dir(p: Path) -> str | None:
    p = p.resolve()
    for bad in (REPO_ROOT / "tests", BENCH_ROOT.parent):
        b = bad.resolve()
        if p == b or b in p.parents:
            return f"refusing to write under {bad}"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    pi = sub.add_parser("inject", help="write clean.md, faulted.md and manifest.json into DIR")
    pi.add_argument("--source", required=True)
    pi.add_argument("--run-id", required=True)
    pi.add_argument("--type", required=True, choices=FAULT_CONSTANTS["types"])
    pi.add_argument("--out-dir", required=True)
    ps = sub.add_parser("survey", help="count eligible stored analyses per fault type (read-only)")
    ps.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.describe:
        print(json.dumps(describe(), indent=1, sort_keys=True))
        return 0
    if args.cmd == "inject":
        out = Path(args.out_dir)
        why = _refused_out_dir(out)
        if why:
            print(why, file=sys.stderr)
            return 2
        text = read_source(args.source)
        if text is None:
            print(f"no such source: {args.source}", file=sys.stderr)
            return 2
        try:
            faulted, manifest = inject(text, args.type, args.run_id)
        except NotApplicable as exc:
            print(f"not applicable: {exc}", file=sys.stderr)
            return 1
        out.mkdir(parents=True, exist_ok=True)
        (out / "clean.md").write_text(clean_copy(text), encoding="utf-8")
        (out / "faulted.md").write_text(faulted, encoding="utf-8")
        (out / "manifest.json").write_text(dump(manifest), encoding="utf-8")
        return 0
    if args.cmd == "survey":
        res = survey(pool())
        Path(args.out).write_text(dump(res), encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("eligible_by_type", "distinct_problems_any", "stop")}, sort_keys=True))
        return 1 if res["stop"] else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
