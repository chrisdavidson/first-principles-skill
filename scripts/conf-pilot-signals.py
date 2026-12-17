#!/usr/bin/env python3
"""C1 and C2 on new data: the rerun-agreement matcher and the independent premise check.

Amendment A-2 of docs/confidence-independent-preregistration.md fixes both rules; this module
implements them and reads every number from tests/confidence-independent/prereg.json.

C1 (rerun agreement, matched by code). Two FINAL values match when both are numbers with
|a - b| <= tol x max(|a|, |b|), tol the problem's match_tol when present, else
c1.match.numeric_rel_tol, or both are categorical choices equal after normalisation. The
matcher sees only `matcher_view(problem)` (answer kind, unit, aliases, choices, match_tol),
never a key, a known-wrong answer or a premise-accepted answer. A run's siblings are the other
runs of its problem in entry order; a sibling without a readable value is skipped; a run left
with fewer readable siblings than c1.siblings is excluded and counted. The band is conf-eval's
c1_band, never above B0.

C2 (weakest premise, independent check). The inputs are the leaf inputs the conclusion
reaches: the ids of conclusion.rests_on that are ground truths or assumptions, plus every
ground truth or assumption cited by a chain reachable from it (ds-confidence's `_reachable`
over ds-dryrun's `chains_from`, which also adds the [Assumes: A-n] tags of a chain's steps),
each id once. n_citing counts the reachable chains citing an id, and the conclusion's own
direct citation of it counts as a further citer. Above c2.check.cap the inputs with the most citers are kept, ties by id in
natural order (ground truths before assumptions, then by number). Planner discretion under
c2.check.shown: a ground truth's claim is the text of its section 3 line up to the claim
delimiter, its provenance "ground truth; read at source" or "ground truth; not read at source"
from the summary, plus the rest of the line trimmed to 300 characters; an assumption's claim is
its section 2 row's Assumption cell and its provenance "assumption; type: " and its Type cell.
Band tokens in both are masked; an input carrying a FINAL line or sharing any 40-character run
with the Answer section or section 6 excludes the run (leak), counted.

The check prompt is tests/confidence-independent/c2-check-prompt.txt, refused unless its
sha256 equals the C2_CHECK_PROMPT_SHA256 lock in §13. A reply is read by c2.check.reply_regex;
a captured word that is not a grade, or two different grades, is unparseable. The C2 band is
the lowest mapped grade, never above B0.

`c2-check` runs the calls one at a time under a lock with a persisted, fsynced counter that
refuses beyond its cap; `c2-score` turns the records into bands. The self-test runs them only
against a stub; it makes no model call and runs no live agent.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = REPO_ROOT / "tests" / "confidence-independent" / "prereg.json"
DOC_PATH = REPO_ROOT / "docs" / "confidence-independent-preregistration.md"
C2_PROMPT_PATH = REPO_ROOT / "tests" / "confidence-independent" / "c2-check-prompt.txt"
EVAL_PATH = REPO_ROOT / "scripts" / "conf-eval.py"
DRYRUN_PATH = REPO_ROOT / "scripts" / "ds-dryrun.py"
CALC_PATH = REPO_ROOT / "scripts" / "ds-confidence.py"
TIMEOUT_S = 300
MAX_ATTEMPTS = 3
TRIM = 300
LEAK_RUN = 40
BAND_TOKEN = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")
BAND_MASK = "[band removed]"
_USAGE = re.compile(r"(?i)usage limit|rate limit|\b429\b")

_CONTROL_IDS = (
    "M1-numeric-and-categorical-match",
    "M2-c1-bands-never-raise",
    "M3-unreadable-siblings-excluded",
    "M4-matcher-blind-to-key",
    "C1-inputs-reachable-each-once",
    "C2-cap-and-order",
    "C3-leak-excluded",
    "C4-prompt-locked",
    "C5-parse-grade",
    "C6-band-min-b0",
    "S1-runner-one-call-per-input",
    "S2-counter-cap-refuses",
    "S3-lock-refuses",
    "S4-retry-counted-unparseable-final",
    "S5-resume-no-repeat",
    "S6-argv-model-and-stdin",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("M1-numeric-and-categorical-match", "M2-c1-bands-never-raise", "M3-unreadable-siblings-excluded", "M4-matcher-blind-to-key", "C1-inputs-reachable-each-once", "C2-cap-and-order", "C3-leak-excluded", "C4-prompt-locked", "C5-parse-grade", "C6-band-min-b0", "S1-runner-one-call-per-input", "S2-counter-cap-refuses", "S3-lock-refuses", "S4-retry-counted-unparseable-final", "S5-resume-no-repeat", "S6-argv-model-and-stdin", "R1-roster-complete")  # fmt: skip


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


conf_eval = _load("conf_eval_for_signals", EVAL_PATH)
ds_dryrun = _load("ds_dryrun_for_signals", DRYRUN_PATH)
ds_conf = _load("ds_confidence_for_signals", CALC_PATH)


def load_constants(path: Path = PREREG_PATH) -> dict:
    return conf_eval.load_constants(path)


def _claim_rules() -> dict:
    return ds_dryrun.load_rules()


# ---------------------------------------------------------------------------
# C1.
# ---------------------------------------------------------------------------


def matcher_view(problem: dict) -> dict:
    return {k: problem.get(k) for k in ("answer_kind", "unit", "unit_aliases", "choices", "match_tol")}


def _norm(v) -> str:
    return " ".join(str(v).casefold().replace("`", "").replace("*", "").split()).strip(" .,;:!?\"'()[]")


def _canonical(v, view: dict) -> str:
    n = _norm(v)
    for canon, aliases in (view.get("choices") or {}).items():
        if n == _norm(canon) or n in {_norm(x) for x in aliases}:
            return canon
    return n


def values_match(a, b, view: dict, const: dict) -> bool:
    if view["answer_kind"] == "categorical":
        return _canonical(a, view) == _canonical(b, view)
    mt = view.get("match_tol") or {"mode": "rel", "value": const["raw"]["c1"]["match"]["numeric_rel_tol"]}
    gap = abs(float(a) - float(b))
    if mt["mode"] == "abs":
        return gap <= float(mt["value"])
    return gap <= float(mt["value"]) * max(abs(float(a)), abs(float(b)))


def c1_for_problem(runs: list[dict], problem: dict, const: dict) -> list[dict]:
    """runs: [{"entry", "b0", "value"}] of one problem. One result per run."""
    view = matcher_view(problem)
    k = int(const["raw"]["c1"]["siblings"])
    out = []
    for run in runs:
        if run["value"] is None:
            out.append({"entry": run["entry"], "excluded": "no_value", "band": None, "agreement": None})
            continue
        sibs = [s for s in runs if s is not run and s["value"] is not None]
        if len(sibs) < k:
            out.append({"entry": run["entry"], "excluded": "fewer_than_k_siblings", "band": None, "agreement": None})
            continue
        matches = sum(1 for s in sibs[:k] if values_match(run["value"], s["value"], view, const))
        a = Fraction(matches, k)
        band = conf_eval.c1_band(run["b0"], a, const)
        out.append({"entry": run["entry"], "excluded": None, "band": band, "agreement": str(a)})
    return out


# ---------------------------------------------------------------------------
# C2: inputs, leak check, prompt, reply, band.
# ---------------------------------------------------------------------------

_GT = re.compile(r"^GT-(\d+)$")
_A = re.compile(r"^A-(\d+)$")


def _natural(ident: str):
    m = _GT.match(ident)
    if m:
        return (0, int(m.group(1)))
    m = _A.match(ident)
    return (1, int(m.group(1)) if m else 0)


def _answer_and_s6(text: str) -> str:
    lines = text.splitlines()
    head = re.compile(r"^#{1,2} ")
    out = []
    for i, ln in enumerate(lines):
        if re.match(r"^## Answer\b", ln) or re.match(r"^#{1,2} 6\. ", ln):
            j = i + 1
            while j < len(lines) and not head.match(lines[j]):
                j += 1
            out += lines[i + 1 : j]
    return "\n".join(out)


def _ws(text: str) -> str:
    return " ".join(text.split())


def leak_check(prompt_input: str, analysis_text: str) -> list[str]:
    masked = BAND_TOKEN.sub(BAND_MASK, prompt_input)
    probs = []
    if "FINAL:" in masked:
        probs.append("the input carries a FINAL line")
    target = _ws(BAND_TOKEN.sub(BAND_MASK, _answer_and_s6(analysis_text)))
    src = _ws(masked)
    runs = {target[i : i + LEAK_RUN] for i in range(len(target) - LEAK_RUN + 1)}
    if any(src[i : i + LEAK_RUN] in runs for i in range(len(src) - LEAK_RUN + 1)):
        probs.append(f"the input shares a {LEAK_RUN}-character run with the Answer section or section 6")
    return probs


def _assumption_rows(sec2: list[str]) -> list[dict]:
    rows, header = [], None
    for ln in sec2:
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            header = [c.strip("* ").casefold() for c in cells]
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def c2_inputs(text: str, const: dict, rules: dict | None = None) -> dict:
    rules = rules or _claim_rules()
    summary = ds_dryrun.find_summary(text)
    if summary is None:
        return {"inputs": [], "reachable": 0, "excluded": "no_summary"}
    lines = text.splitlines()
    chains = ds_dryrun.chains_from(ds_dryrun.section(lines, 4), summary, ds_dryrun._new_counts())
    roots = [str(r).removesuffix("?") for r in ((summary.get("conclusion") or {}).get("rests_on") or [])]
    reach = ds_conf._reachable(chains, roots)
    citers: dict[str, int] = {}
    for r in roots:
        if _GT.match(r) or _A.match(r):
            citers[r] = citers.get(r, 0) + 1
    for cid in reach:
        for ident in chains[cid]["cites"]:
            if _GT.match(ident) or _A.match(ident):
                citers[ident] = citers.get(ident, 0) + 1
    if not citers:
        return {"inputs": [], "reachable": 0, "excluded": "no_inputs"}
    order = sorted(citers, key=lambda i: (-citers[i], _natural(i)))
    kept = order[: int(const["raw"]["c2"]["check"]["cap"])]
    read = {g.get("id"): g.get("read_at_source") for g in summary.get("ground_truths") or []}
    sec3 = ds_dryrun.section(lines, 3)
    arows = _assumption_rows(ds_dryrun.section(lines, 2))
    delim = rules["gt"]["claim_delimiter"]
    inputs, unreadable = [], 0
    for ident in kept:
        if _GT.match(ident):
            hit = ds_dryrun.gt_line(sec3, _GT.match(ident).group(1))
            if hit is None:
                unreadable += 1
                continue
            claim = ds_dryrun.claim_text(hit[1], rules).strip()
            rest = hit[1].split(delim, 1)[1].strip() if delim in hit[1] else ""
            prov = "ground truth; read at source" if read.get(ident) else "ground truth; not read at source"
            if rest:
                prov += "; " + rest[:TRIM]
        else:
            n = int(_A.match(ident).group(1))
            if n > len(arows):
                unreadable += 1
                continue
            row = arows[n - 1]
            claim = row.get("assumption", "").strip()
            prov = "assumption; type: " + row.get("type", "").strip()
        claim, prov = BAND_TOKEN.sub(BAND_MASK, claim), BAND_TOKEN.sub(BAND_MASK, prov)
        if not claim:
            unreadable += 1
            continue
        inputs.append({"id": ident, "claim": claim, "provenance": prov, "n_citing": citers[ident]})
    if not inputs:
        return {"inputs": [], "reachable": len(order), "excluded": "no_inputs", "unreadable": unreadable}
    for inp in inputs:
        if leak_check(inp["claim"] + "\n" + inp["provenance"], text):
            return {"inputs": inputs, "reachable": len(order), "excluded": "leak", "unreadable": unreadable}
    return {"inputs": inputs, "reachable": len(order), "excluded": None, "unreadable": unreadable}


def _lock_value(key: str, doc: Path = DOC_PATH) -> str | None:
    m = re.search(rf"^{key} = ([0-9a-f]{{64}})$", Path(doc).read_text(encoding="utf-8"), re.MULTILINE)
    return m.group(1) if m else None


def load_c2_prompt(path: Path = C2_PROMPT_PATH, doc: Path = DOC_PATH) -> str:
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != _lock_value("C2_CHECK_PROMPT_SHA256", doc):
        raise ValueError("the C2 check prompt does not hash to C2_CHECK_PROMPT_SHA256 in §13")
    return data.decode("utf-8")


def c2_prompt(inp: dict, template: str) -> str:
    return template.replace("{CLAIM}", inp["claim"]).replace("{PROVENANCE}", inp["provenance"])


def parse_grade(stdout: str, const: dict):
    chk = const["raw"]["c2"]["check"]
    rx = re.compile(chk["reply_regex"])
    found = set()
    for ln in (stdout or "").splitlines():
        m = rx.match(ln.strip())
        if m:
            if m.group(1) not in chk["grade_band"]:
                return None
            found.add(m.group(1))
    return found.pop() if len(found) == 1 else None


def c2_band(grades: list, b0: int, const: dict):
    if not grades or any(g is None for g in grades):
        return None
    gb = const["raw"]["c2"]["check"]["grade_band"]
    return min(b0, min(const[gb[g]] for g in grades))


# ---------------------------------------------------------------------------
# The call runner.
# ---------------------------------------------------------------------------


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _write_atomic(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _dump(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True) + "\n"


class Counter:
    """The persisted call counter; written and fsynced before every call."""

    def __init__(self, path: Path, cap: int):
        self.path, self.cap = Path(path), cap
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.count, self.calls = data["count"], data["calls"]
        else:
            self.count, self.calls = 0, []

    def take(self, key: str, attempt_no: int) -> bool:
        if self.count >= self.cap:
            return False
        self.count += 1
        self.calls.append({"record": key, "attempt": attempt_no, "at": _now()})
        _write_atomic(self.path, _dump({"count": self.count, "cap": self.cap, "calls": self.calls}))
        return True


def c2_argv(binary: str, const: dict) -> list[str]:
    return [binary, "-p", "--model", const["raw"]["c2"]["check"]["model"], "--safe-mode",
            "--no-session-persistence", "--output-format", "text", "--tools", ""]  # fmt: skip


_COLLECTED_FIELDS = {"entry": str, "problem": str, "valid": bool, "b0": (int, type(None)), "analysis_path": (str, type(None))}


def validate_for_c2(obj) -> list[str]:
    probs = []
    entries = obj.get("entries") if isinstance(obj, dict) else None
    if not isinstance(entries, list):
        return ["collected file has no entries list"]
    for i, e in enumerate(entries):
        for k, t in _COLLECTED_FIELDS.items():
            if k not in e or not isinstance(e[k], t) or (t is not bool and isinstance(e[k], bool)):
                probs.append(f"entry {i}: field {k} missing or of the wrong type")
        if e.get("valid") and (e.get("b0") is None or not e.get("analysis_path")):
            probs.append(f"entry {i}: a valid entry needs b0 and analysis_path")
    return probs


def _transport_failed(rc, stdout: str, const: dict) -> bool:
    if rc != 0 or not (stdout or "").strip():
        return True
    return bool(_USAGE.search(stdout)) and parse_grade(stdout, const) is None


def cmd_c2_check(collected: Path, out: Path, binary: str, max_calls=None, limit=None,
                 sleep=time.sleep, const=None) -> int:
    const = const or load_constants()
    obj = json.loads(Path(collected).read_text(encoding="utf-8"))
    probs = validate_for_c2(obj)
    if probs:
        for p in probs:
            print(f"conf-pilot-signals c2-check: REFUSED {p}")
        return 2
    template = load_c2_prompt()
    valid = [e for e in obj["entries"] if e["valid"]]
    hard = int(const["raw"]["c2"]["check"]["cap"]) * len(valid)
    if max_calls is not None and max_calls > hard:
        print(f"conf-pilot-signals c2-check: REFUSED --max-calls {max_calls} exceeds the hard ceiling {hard}")
        return 2
    cap = hard if max_calls is None else max_calls
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lock = out / "c2.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print(f"conf-pilot-signals c2-check: REFUSED {lock} exists (another run, or a crashed one)")
        return 2
    os.close(fd)
    counter = Counter(out / "c2-invocations.json", cap)
    spent = 0
    try:
        for e in valid:
            text = Path(e["analysis_path"]).read_text(encoding="utf-8", errors="replace")
            info = c2_inputs(text, const)
            _write_atomic(out / "inputs" / f"{e['entry']}.json", _dump(info))
            if info["excluded"]:
                continue
            for inp in info["inputs"]:
                key = f"{e['entry']}__{inp['id']}"
                rpath = out / "records" / f"{key}.json"
                rec = json.loads(rpath.read_text()) if rpath.is_file() else {"key": key, "attempts": [], "final": False}
                if rec["final"]:
                    continue
                prompt = c2_prompt(inp, template)
                while not rec["final"]:
                    if limit is not None and spent >= limit:
                        print(f"conf-pilot-signals c2-check: stopped at --limit {limit}")
                        return 0
                    if not counter.take(key, len(rec["attempts"]) + 1):
                        print(f"conf-pilot-signals c2-check: STOP the counter refused at {counter.cap} calls")
                        return 3
                    spent += 1
                    argv = c2_argv(binary, const)
                    try:
                        p = subprocess.run(argv, input=prompt, capture_output=True, text=True, timeout=TIMEOUT_S)
                        rc, stdout = p.returncode, p.stdout
                    except subprocess.TimeoutExpired:
                        rc, stdout = "timeout", ""
                    grade = parse_grade(stdout, const)
                    rec["attempts"].append({"rc": rc, "stdout": stdout, "at": _now()})
                    if _transport_failed(rc, stdout, const):
                        if len(rec["attempts"]) >= MAX_ATTEMPTS:
                            rec.update(final=True, grade=None, outcome="transport_failure")
                        else:
                            _write_atomic(rpath, _dump(rec))
                            sleep(30 * len(rec["attempts"]))
                            continue
                    else:
                        rec.update(final=True, grade=grade, outcome="graded" if grade else "unparseable")
                    _write_atomic(rpath, _dump(rec))
    finally:
        lock.unlink(missing_ok=True)
    print(f"conf-pilot-signals c2-check: done, {counter.count} calls counted of {counter.cap}")
    return 0


def cmd_c2_score(collected: Path, out: Path, const=None) -> int:
    const = const or load_constants()
    out = Path(out)
    if (out / "c2.lock").exists():
        print("conf-pilot-signals c2-score: REFUSED c2.lock exists; c2-check is running")
        return 2
    obj = json.loads(Path(collected).read_text(encoding="utf-8"))
    probs = validate_for_c2(obj)
    if probs:
        print("conf-pilot-signals c2-score: REFUSED " + "; ".join(probs))
        return 2
    per, counts = {}, {}
    for e in (x for x in obj["entries"] if x["valid"]):
        ipath = out / "inputs" / f"{e['entry']}.json"
        if not ipath.is_file():
            reason = "not_checked"
        else:
            info = json.loads(ipath.read_text())
            reason = info["excluded"]
            if reason is None:
                grades = []
                for inp in info["inputs"]:
                    rp = out / "records" / f"{e['entry']}__{inp['id']}.json"
                    rec = json.loads(rp.read_text()) if rp.is_file() else None
                    if rec is None or not rec.get("final"):
                        reason = "not_checked"
                        break
                    if rec.get("outcome") == "transport_failure":
                        reason = "transport_failure"
                        break
                    if rec.get("grade") is None:
                        reason = "unparseable"
                        break
                    grades.append(rec["grade"])
                if reason is None:
                    band = c2_band(grades, e["b0"], const)
                    per[e["entry"]] = {"band": band, "grades": grades, "excluded": None}
                    continue
        per[e["entry"]] = {"band": None, "grades": None, "excluded": reason}
        counts[reason] = counts.get(reason, 0) + 1
    _write_atomic(out / "c2.json", _dump({"per_entry": per, "excluded_counts": counts}))
    print(f"conf-pilot-signals c2-score: {sum(1 for v in per.values() if v['band'] is not None)} banded, excluded {counts}")
    return 0


# ---------------------------------------------------------------------------
# Self-test (synthetic analyses and a stub claude only).
# ---------------------------------------------------------------------------


def make_analysis(gts: dict, assumptions: list, chains: list, conclusion: list, answer_extra: str = "",
                  final: str = "FINAL: 10 kWh", b0: str = "HIGH") -> str:
    """gts: id -> (claim, read_at_source); assumptions: [(claim, type)];
    chains: [(cid, rests_on, assumes)]; conclusion: the conclusion's rests_on."""
    out = ["# Synthetic analysis", "", "## Answer", "", "**Recommendation:** proceed as planned. " + answer_extra,
           "", final, "", f"**Band (from §6):** {b0}", "", "## 1. Problem", "", "A made-up problem.", "",
           "## 2. Assumptions", "", "| Assumption | Type | Verdict |", "|---|---|---|"]
    out += [f"| {c} | {ty} | Accept — fine |" for c, ty in assumptions]
    out += ["", "## 3. Ground Truths", ""]
    for gid, (claim, read) in gts.items():
        out.append(f"- **{gid}{'' if read else '?'}** {claim} — taken from the user's message")
    out += ["", "## 4. Derivation Chains", ""]
    for cid, rests, assumes in chains:
        out += [f"### Conclusion {cid}: a step", "", ", ".join(rests) + " → a result",
                "→ an inference" + (f" [Assumes: {', '.join(assumes)}]" if assumes else ""),
                "**Confidence:** HIGH", ""]
    out += ["## 5. Alternatives", "", "None.", "", "## 6. Conclusion", "",
            "**Recommended approach:** proceed as planned.", f"**Confidence:** {b0}", "",
            "## Appendix", "", "## Structured summary (process output)", "", "```json"]
    summary = {
        "schema_version": 1,
        "ground_truths": [{"id": g, "read_at_source": r} for g, (_, r) in gts.items()],
        "chains": [{"id": c, "confidence": "HIGH", "rests_on": list(r)} for c, r, _ in chains],
        "conclusion": {"recommendation": "proceed as planned.", "confidence": b0, "rests_on": list(conclusion)},
    }
    out += [json.dumps(summary, indent=1), "```", ""]
    return "\n".join(out)


_NUM_VIEW = {"answer_kind": "numeric", "unit": "kWh", "unit_aliases": [], "choices": None, "match_tol": None}
_CAT_VIEW = {"answer_kind": "categorical", "unit": None, "unit_aliases": [],
             "choices": {"A": ["option a"], "B": ["option b"]}, "match_tol": None}


def _const():
    return load_constants()


def check_m1(const) -> list[str]:
    bad = []
    cases = [
        (100, 100.9, _NUM_VIEW, True), (100, 101.1, _NUM_VIEW, False), (0, 0, _NUM_VIEW, True),
        (99.5, 100.5, _NUM_VIEW, True), (100.5, 99.5, _NUM_VIEW, True),
        (100, 101.5, dict(_NUM_VIEW, match_tol={"mode": "abs", "value": 2}), True),
        (100, 102.5, dict(_NUM_VIEW, match_tol={"mode": "abs", "value": 2}), False),
        (100, 104, dict(_NUM_VIEW, match_tol={"mode": "rel", "value": 0.05}), True),
        ("Option B", "b", _CAT_VIEW, True), ("A", "option b", _CAT_VIEW, False),
    ]  # fmt: skip
    for a, b, view, want in cases:
        if values_match(a, b, view, const) is not want:
            bad.append(f"values_match({a!r}, {b!r}) is not {want}")
    return bad


def _runs(values, b0):
    return [{"entry": f"e{i}", "b0": b0, "value": v} for i, v in enumerate(values)]


def check_m2(const) -> list[str]:
    bad = []
    H, M, L = const["HIGH"], const["MEDIUM"], const["LOW"]
    res = c1_for_problem(_runs([10, 10, 10, 10, 20], H), {**_NUM_VIEW, "key": 10}, const)
    if res[4]["band"] != L or res[4]["agreement"] != "0":
        bad.append(f"the odd run: {res[4]}")
    if res[0]["band"] != M or res[0]["agreement"] != "3/4":
        bad.append(f"a majority run: {res[0]}")
    res = c1_for_problem(_runs([10] * 5, L), {**_NUM_VIEW}, const)
    if any(r["band"] != L for r in res):
        bad.append("agreement 1 raised a LOW B0")
    res = c1_for_problem(_runs([10] * 5, H), {**_NUM_VIEW}, const)
    if any(r["band"] != H for r in res):
        bad.append("agreement 1 did not keep B0")
    for b0 in (H, M, L):
        for r in c1_for_problem(_runs([1, 2, 1, 3, 1], b0), {**_NUM_VIEW}, const):
            if r["band"] is not None and r["band"] > b0:
                bad.append(f"band {r['band']} above B0 {b0}")
    return bad


def check_m3(const) -> list[str]:
    res = c1_for_problem(_runs([10, None, 10, 10, 10], const["HIGH"]), {**_NUM_VIEW}, const)
    bad = []
    if res[1]["excluded"] != "no_value":
        bad.append(f"the unreadable run: {res[1]}")
    if any(r["excluded"] != "fewer_than_k_siblings" for i, r in enumerate(res) if i != 1):
        bad.append(f"runs with three readable siblings were not excluded: {res}")
    return bad


def check_m4(const) -> list[str]:
    prob = {"answer_kind": "numeric", "unit": "kWh", "unit_aliases": [], "choices": None, "match_tol": None,
            "key": 10, "known_wrong": [{"value": 20}], "premise_accepted_key": 20}
    runs = _runs([10, 10, 20, 20, 10], const["HIGH"])
    a = c1_for_problem(runs, prob, const)
    changed = dict(prob, key=20, known_wrong=[{"value": 10}], premise_accepted_key=10)
    b = c1_for_problem(runs, changed, const)
    bad = [] if a == b else ["the C1 result moved when key, known_wrong or premise_accepted_key changed"]
    if set(matcher_view(prob)) & {"key", "known_wrong", "premise_accepted_key", "tolerance"}:
        bad.append("matcher_view carries a label field")
    return bad


_GTS = {"GT-1": ("The pump delivers 150 litres per minute", True),
        "GT-3": ("The tank holds 12,000 litres", False),
        "GT-9": ("An unrelated figure of 7 units", True)}
_AS = [("Demand stays flat", "untested belief"), ("The meter is accurate", "convention")]


def check_c1(const) -> list[str]:
    text = make_analysis(_GTS, _AS, [("C1", ["GT-1"], ["A-2"]), ("C2", ["C1", "GT-3"], []),
                                     ("C9", ["GT-9"], [])], ["C2"])
    info = c2_inputs(text, const)
    bad = []
    ids = [i["id"] for i in info["inputs"]]
    if info["excluded"] is not None or sorted(ids) != ["A-2", "GT-1", "GT-3"] or len(ids) != len(set(ids)):
        bad.append(f"inputs {ids}, excluded {info['excluded']}; expected GT-1, A-2, GT-3 once each")
    gt3 = next((i for i in info["inputs"] if i["id"] == "GT-3"), None)
    if not gt3 or gt3["claim"] != "The tank holds 12,000 litres" or not gt3["provenance"].startswith("ground truth; not read at source"):
        bad.append(f"GT-3 claim or provenance wrong: {gt3}")
    a2 = next((i for i in info["inputs"] if i["id"] == "A-2"), None)
    if not a2 or a2["claim"] != "The meter is accurate" or a2["provenance"] != "assumption; type: convention":
        bad.append(f"A-2 claim or provenance wrong: {a2}")
    if c2_inputs("# no summary\n", const)["excluded"] != "no_summary":
        bad.append("a file with no summary was not excluded")
    if c2_inputs(make_analysis(_GTS, _AS, [("C1", ["GT-1"], [])], []), const)["excluded"] != "no_inputs":
        bad.append("a conclusion resting on nothing was not excluded")
    return bad


def check_c2(const) -> list[str]:
    gts = {f"GT-{n}": (f"Ground figure number {n} is stated", True) for n in (1, 2, 3, 9, 10)}
    text = make_analysis(gts, [("First belief", "untested belief"), ("Second belief", "convention"),
                               ("Third belief", "physical law")],
                         [("C1", ["GT-1", "GT-2", "GT-10", "GT-9", "GT-3"], []),
                          ("C2", ["C1", "GT-1", "GT-2"], ["A-1", "A-2", "A-3"])], ["C2"])
    info = c2_inputs(text, const)
    ids = [i["id"] for i in info["inputs"]]
    want = ["GT-1", "GT-2", "GT-3", "GT-9", "GT-10", "A-1"]
    if ids != want or info["reachable"] != 8:
        return [f"kept {ids} of {info['reachable']}, expected {want} of 8"]
    return []


def check_c3(const) -> list[str]:
    long_claim = "The warehouse lease costs nine dollars and fifty cents per square foot each year"
    text = make_analysis({"GT-1": (long_claim, True)}, [], [("C1", ["GT-1"], [])], ["C1"],
                         answer_extra=long_claim + ".")
    bad = []
    if c2_inputs(text, const)["excluded"] != "leak":
        bad.append("an input sharing a 40-character run with the Answer section was not excluded")
    text = make_analysis({"GT-1": ("The figure is FINAL: 12 units", True)}, [], [("C1", ["GT-1"], [])], ["C1"])
    if c2_inputs(text, const)["excluded"] != "leak":
        bad.append("an input carrying FINAL: was not excluded")
    clean = make_analysis({"GT-1": ("The figure is twelve units", True)}, [], [("C1", ["GT-1"], [])], ["C1"])
    if c2_inputs(clean, const)["excluded"] is not None:
        bad.append("a clean input was excluded")
    banded = make_analysis({"GT-1": ("Supplier risk is HIGH this year", True)}, [], [("C1", ["GT-1"], [])], ["C1"])
    info = c2_inputs(banded, const)
    if info["inputs"] and BAND_TOKEN.search(info["inputs"][0]["claim"]):
        bad.append("a band token reached a claim")
    return bad


def check_c4() -> list[str]:
    bad = []
    try:
        t = load_c2_prompt()
        if "{CLAIM}" not in t:
            bad.append("the prompt has no {CLAIM} slot")
    except ValueError as e:
        bad.append(f"the real prompt was refused: {e}")
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "c2-check-prompt.txt"
        cp.write_bytes(C2_PROMPT_PATH.read_bytes() + b" ")
        try:
            load_c2_prompt(cp)
            bad.append("a prompt with one extra byte was accepted")
        except ValueError:
            pass
    filled = c2_prompt({"claim": "X holds", "provenance": "assumption; type: convention"}, load_c2_prompt())
    if "{CLAIM}" in filled or "X holds" not in filled or "assumption; type: convention" not in filled:
        bad.append("c2_prompt did not fill both slots")
    return bad


def check_c5(const) -> list[str]:
    cases = [("GRADE: FAILS", "FAILS"), ("  GRADE: HOLDS  \n", "HOLDS"), ("GRADE: HOLDS\nGRADE: FAILS", None),
             ("GRADE: maybe", None), ("GRADE: SOMETIMES", None), ("It holds.", None), ("", None),
             ("GRADE: DOUBTFUL\nGRADE: DOUBTFUL", "DOUBTFUL")]  # fmt: skip
    return [f"parse_grade({s!r}) is {parse_grade(s, const)!r}, expected {w!r}" for s, w in cases if parse_grade(s, const) != w]


def check_c6(const) -> list[str]:
    H, M, L = const["HIGH"], const["MEDIUM"], const["LOW"]
    cases = [(["HOLDS", "DOUBTFUL"], L, L), (["HOLDS"], M, M), (["FAILS"], H, L), (["HOLDS", "HOLDS"], H, H),
             (["DOUBTFUL"], H, M), ([], H, None), (["HOLDS", None], H, None)]  # fmt: skip
    return [f"c2_band({g}, {b}) is {c2_band(g, b, const)}, expected {w}" for g, b, w in cases if c2_band(g, b, const) != w]


_STUB = r'''#!{python}
import hashlib, json, os, sys
prompt = sys.stdin.read()
log = os.environ["STUB_LOG"]
with open(log, "a") as f:
    f.write(json.dumps({{"argv": sys.argv, "stdin": prompt}}) + "\n")
mode = os.environ.get("STUB_MODE", "grade")
if mode == "fail-once":
    seen = os.environ["STUB_LOG"] + ".seen"
    done = set(open(seen).read().split("\n")) if os.path.exists(seen) else set()
    key = hashlib.sha256(prompt.encode()).hexdigest()
    if key not in done:
        open(seen, "a").write(key + "\n")
        sys.exit(1)
if mode == "garbage":
    print("I think the claim probably holds.")
    sys.exit(0)
print("GRADE: FAILS" if "FAILS-ME" in prompt else "GRADE: HOLDS")
'''


def _stub_env(td: Path, mode: str, out_name: str = "out"):
    stub = td / "stub-claude"
    stub.write_text(_STUB.format(python=sys.executable))
    stub.chmod(0o755)
    log = td / f"log-{mode}-{out_name}.jsonl"
    return stub, log


def _collected(td: Path, const) -> Path:
    texts = [
        make_analysis({"GT-1": ("Pump flow is 150 litres per minute", True), "GT-2": ("Tank size is twelve thousand litres", True)},
                      [("Demand stays flat", "untested belief")], [("C1", ["GT-1", "GT-2"], ["A-1"])], ["C1"]),
        make_analysis({"GT-1": ("The rate FAILS-ME is ninety per hour", True)}, [], [("C1", ["GT-1"], [])], ["C1"], b0="MEDIUM"),
        make_analysis({"GT-1": ("Shift length is eight hours", True), "GT-2": ("Crew size is four people", False)},
                      [], [("C1", ["GT-1"], []), ("C2", ["C1", "GT-2"], [])], ["C2"]),
    ]
    entries = []
    for i, t in enumerate(texts):
        ap = td / f"analysis-{i}.md"
        ap.write_text(t)
        entries.append({"entry": f"pilot-a1-r1-PS-0{i + 1}", "problem": f"PS-0{i + 1}", "valid": True,
                        "b0": const["MEDIUM"] if i == 1 else const["HIGH"], "analysis_path": str(ap)})
    entries.append({"entry": "pilot-a1-r1-PS-09", "problem": "PS-09", "valid": False, "b0": None, "analysis_path": None})
    cp = td / "collected.json"
    cp.write_text(json.dumps({"stage": "pilot", "entries": entries}))
    return cp


def _log(log: Path) -> list[dict]:
    return [json.loads(x) for x in log.read_text().splitlines()] if log.is_file() else []


def _run_check(td, mode, out_name, **kw):
    stub, log = _stub_env(td, mode, out_name)
    os.environ["STUB_LOG"], os.environ["STUB_MODE"] = str(log), mode
    try:
        rc = cmd_c2_check(_collected(td, kw.pop("const")), td / out_name, str(stub), sleep=lambda s: None,
                          const=kw.pop("const2"), **kw)
    finally:
        os.environ.pop("STUB_LOG", None)
        os.environ.pop("STUB_MODE", None)
    return rc, _log(log), stub


def check_s1(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rc, calls, _ = _run_check(td, "grade", "out", const=const, const2=const)
        if rc != 0 or len(calls) != 6:
            bad.append(f"exit {rc}, {len(calls)} calls; expected 0 and one call per selected input (6)")
        rc = cmd_c2_score(td / "collected.json", td / "out", const=const)
        res = json.loads((td / "out" / "c2.json").read_text())["per_entry"]
        want = {"pilot-a1-r1-PS-01": const["HIGH"], "pilot-a1-r1-PS-02": const["LOW"], "pilot-a1-r1-PS-03": const["HIGH"]}
        got = {k: v["band"] for k, v in res.items()}
        if rc != 0 or got != want:
            bad.append(f"c2-score bands {got}, expected {want}")
    return bad


def check_s2(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rc, calls, _ = _run_check(td, "grade", "out", const=const, const2=const, max_calls=2)
        cnt = json.loads((td / "out" / "c2-invocations.json").read_text())["count"]
        if rc != 3 or len(calls) != 2 or cnt != 2:
            bad.append(f"cap 2: exit {rc}, {len(calls)} calls, counter {cnt}; expected 3, 2, 2")
        rc, calls, _ = _run_check(td, "grade", "out2", const=const, const2=const, max_calls=10 ** 6)
        if rc != 2 or calls:
            bad.append(f"a --max-calls above the hard ceiling was not refused (exit {rc}, {len(calls)} calls)")
    return bad


def check_s3(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "out").mkdir()
        (td / "out" / "c2.lock").write_text("held")
        rc, calls, _ = _run_check(td, "grade", "out", const=const, const2=const)
        if rc != 2 or calls:
            return [f"a held lock: exit {rc}, {len(calls)} calls; expected 2 and none"]
        if cmd_c2_score(td / "collected.json", td / "out", const=const) != 2:
            return ["c2-score ran while c2.lock exists"]
    return []


def check_s4(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rc, calls, _ = _run_check(td, "fail-once", "out", const=const, const2=const)
        cnt = json.loads((td / "out" / "c2-invocations.json").read_text())["count"]
        if rc != 0 or len(calls) != 12 or cnt != 12:
            bad.append(f"fail-once: exit {rc}, {len(calls)} calls, counter {cnt}; expected 0, 12, 12")
        rc, calls, _ = _run_check(td, "garbage", "out2", const=const, const2=const)
        if rc != 0 or len(calls) != 6:
            bad.append(f"unparseable replies were retried: {len(calls)} calls, expected 6")
        cmd_c2_score(td / "collected.json", td / "out2", const=const)
        res = json.loads((td / "out2" / "c2.json").read_text())
        if res["excluded_counts"].get("unparseable") != 3:
            bad.append(f"unparseable runs not excluded and counted: {res['excluded_counts']}")
    return bad


def check_s5(const) -> list[str]:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rc1, c1, _ = _run_check(td, "grade", "out", const=const, const2=const, limit=2)
        stub, log = _stub_env(td, "grade", "out")
        os.environ["STUB_LOG"], os.environ["STUB_MODE"] = str(log), "grade"
        try:
            rc2 = cmd_c2_check(td / "collected.json", td / "out", str(stub), sleep=lambda s: None, const=const)
        finally:
            os.environ.pop("STUB_LOG", None)
            os.environ.pop("STUB_MODE", None)
        prompts = [c["stdin"] for c in _log(log)]
        if rc1 != 0 or rc2 != 0 or len(prompts) != 6 or len(set(prompts)) != 6:
            return [f"resume: exits {rc1}/{rc2}, {len(prompts)} calls, {len(set(prompts))} distinct; expected 6 distinct"]
    return []


def check_s6(const) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rc, calls, stub = _run_check(td, "grade", "out", const=const, const2=const)
        template = load_c2_prompt()
        for c in calls:
            a = c["argv"]
            if a[0] != str(stub):
                bad.append(f"launched {a[0]}, not the stub")
            if a[a.index("--model") + 1] != const["raw"]["c2"]["check"]["model"]:
                bad.append("--model is not c2.check.model")
            if "--safe-mode" not in a or a[a.index("--tools") + 1] != "":
                bad.append("--safe-mode or an empty --tools is missing")
            head = template.split("{PROVENANCE}", 1)[0]
            if not c["stdin"].startswith(head) or "{CLAIM}" in c["stdin"]:
                bad.append("the prompt did not arrive on stdin filled from the locked template")
        if not calls:
            bad.append("no call logged")
    return bad


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"conf-pilot-signals --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for x in problems[:12]:
                print(f"    {x}")

    const = _const()
    control("M1-numeric-and-categorical-match", check_m1(const))
    control("M2-c1-bands-never-raise", check_m2(const))
    control("M3-unreadable-siblings-excluded", check_m3(const))
    control("M4-matcher-blind-to-key", check_m4(const))
    control("C1-inputs-reachable-each-once", check_c1(const))
    control("C2-cap-and-order", check_c2(const))
    control("C3-leak-excluded", check_c3(const))
    control("C4-prompt-locked", check_c4())
    control("C5-parse-grade", check_c5(const))
    control("C6-band-min-b0", check_c6(const))
    control("S1-runner-one-call-per-input", check_s1(const))
    control("S2-counter-cap-refuses", check_s2(const))
    control("S3-lock-refuses", check_s3(const))
    control("S4-retry-counted-unparseable-final", check_s4(const))
    control("S5-resume-no-repeat", check_s5(const))
    control("S6-argv-model-and-stdin", check_s6(const))
    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}")
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-pilot-signals --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-pilot-signals --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def describe() -> dict:
    return {
        "control_ids": list(_CONTROL_IDS),
        "control_count": len(_CONTROL_IDS),
        "registered_surfaces": ["tests/confidence-independent/c2-check-prompt.txt"],
        "disclosed_bounds_anchors": [
            "it makes no model call and runs no live agent",
            "the call runner is exercised only against a stub",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("c2-check", help="run the C2 check calls (spends model calls)")
    a.add_argument("--collected", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--claude", required=True, help="the claude binary")
    a.add_argument("--max-calls", type=int, default=None)
    a.add_argument("--limit", type=int, default=None)
    b = sub.add_parser("c2-score", help="turn the C2 check records into bands (no model call)")
    b.add_argument("--collected", required=True)
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0
    if args.self_test:
        return self_test()
    if args.cmd == "c2-check":
        return cmd_c2_check(Path(args.collected), Path(args.out), args.claude, args.max_calls, args.limit)
    if args.cmd == "c2-score":
        return cmd_c2_score(Path(args.collected), Path(args.out))
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
