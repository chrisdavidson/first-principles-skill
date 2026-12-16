#!/usr/bin/env python3
"""Build the frozen baseline population for the confidence test, and today's band baseline.

What it builds, from runs already scored and with no model call:

  tests/confidence-ds/baseline-rows.json  a row for each population run (band, label,
                                          problem) plus every exclusion listed by run id
                                          under its reason
  tests/confidence-ds/run-manifest.json   relative path plus sha256 of analysis.md,
                                          score.json and stream.jsonl for every
                                          population run, so a later run set can be held
                                          to exactly this frozen population

It reads the gitignored, local-only `.claude/bench-backup/runs/`. The raw transcripts
there are never committed; only the two derived files above are. The CONF-PREREG gate
never runs this builder (the backup does not exist in CI): it recomputes the baseline
from the committed rows. `--check` is the local falsifier: it exits 1 when either
committed file differs from a fresh build.

Modes:

  --write      write both files
  --check      build fresh; exit 1 naming any file whose bytes differ, 0 when equal
  --values     print the baseline values as sorted-key JSON
  --self-test  offline controls on synthetic rows (no filesystem)
  (no flag)    print the exclusions by reason and the values
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_ROOT = os.path.join(REPO_ROOT, ".claude", "bench-backup", "runs")
OUT_DIR = os.path.join(REPO_ROOT, "tests", "confidence-ds")
ROWS_FILE = os.path.join(OUT_DIR, "baseline-rows.json")
MANIFEST_FILE = os.path.join(OUT_DIR, "run-manifest.json")

AUTHOR_MODEL = "claude-sonnet-5-5"
# The judge model is not recorded per run: .claude/bench-backup/runner.py lines 21-22 set
# GEN_MODEL = "claude-sonnet-5-5" and JUDGE_MODEL = "claude-opus-5-5" for every stored run.
JUDGE_MODEL = "claude-opus-5-5"
G97_PROBLEMS = ("h-coffee-cart", "h-vendor-tco-table", "marathon-pace")
ORDINAL = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
BANDS = ("HIGH", "MEDIUM", "LOW")

R_NO_VERDICT = "no judge verdict / undelivered"
R_CUT_OFF = "cut off at 10 min"
R_NETWORK = "network error"
R_NO_BAND = "no confidence level found"
R_MODEL = "author model mismatch"
REASONS = (R_NO_VERDICT, R_CUT_OFF, R_NETWORK, R_NO_BAND, R_MODEL)

SOURCE_RULE = (
    "exclusion order, reason labels and band reader copied verbatim from "
    ".claude/bench-backup/calib.py (D-01), plus the author-model check (D-11); "
    "label: correct when answer_correct == 1.0, else wrong (D-02)"
)

# --- copied verbatim from .claude/bench-backup/calib.py (D-01) ---
# fmt: off
KILL = re.compile(r'"status"\s*:\s*"killed"')
def band(a):
    m = re.search(r"^\*\*Band \(from §6\):\*\*\s*(.*)$", a, re.M)
    if m:
        b = re.search(r"\b(HIGH|MEDIUM|LOW)\b", m.group(1))
        if b: return b.group(1), "answer"
    s6 = re.search(r"^## 6\. .*?(?=^## (?:Appendix|7\.|Answer)|\Z)", a, re.M | re.S)
    if s6:
        c = re.findall(r"^\*\*Confidence:\*\*\s*(.*)$", s6.group(0), re.M)
        if c:
            b = re.search(r"\b(HIGH|MEDIUM|LOW)\b", c[-1])
            if b: return b.group(1), "s6"
    return None, None
# fmt: on
# --- end verbatim copy ---

LABEL_FILES = ("analysis.md", "score.json", "stream.jsonl")


def read_text(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, errors="replace") as fh:
        return fh.read()


def author_model_of(stream_text: str):
    """First line that parses as a JSON object carrying a `model` key, else None."""
    for line in stream_text.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and "model" in obj:
            return obj["model"]
    return None


def label(answer_correct) -> int:
    """D-02: correct only when the judge's answer_correct is exactly 1.0; 0.5 is wrong."""
    return 1 if answer_correct == 1.0 else 0


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def collect(runs_root: str = RUNS_ROOT):
    """Return (rows, excluded, unread). excluded maps every reason to a list of run ids."""
    rows = []
    excluded = {r: [] for r in REASONS}
    unread = []
    for sf in sorted(glob.glob(os.path.join(runs_root, "*", "*", "score.json"))):
        d = os.path.dirname(sf)
        problem = os.path.basename(d)
        arm = os.path.basename(os.path.dirname(d))
        run_id = f"{arm}/{problem}"
        with open(sf) as fh:
            sc = json.load(fh)
        if sc.get("answer_correct") is None:
            excluded[R_NO_VERDICT].append(run_id)
            continue
        st = read_text(os.path.join(d, "stream.jsonl"))
        if KILL.search(st) or "Background tasks still running" in st:
            excluded[R_CUT_OFF].append(run_id)
            continue
        if re.search(r"connection_failed|ENOTFOUND", st):
            excluded[R_NETWORK].append(run_id)
            continue
        a = read_text(os.path.join(d, "analysis.md"))
        b, src = band(a)
        if not b:
            excluded[R_NO_BAND].append(run_id)
            continue
        model = author_model_of(st)
        if model is not None and model != AUTHOR_MODEL:
            excluded[R_MODEL].append(run_id)
            continue
        if model is None:
            unread.append(run_id)
        ac = sc["answer_correct"]
        rows.append(
            {
                "run_id": run_id,
                "arm": arm,
                "problem": problem,
                "set": "hard" if "hard" in arm else "easy",
                "review": ("int-on" in arm or "rec3" in arm),
                "band": b,
                "band_source": src,
                "answer_correct": ac,
                "correct": label(ac),
                "author_model": model,
                "capped": "capped from" in a,
            }
        )
    rows.sort(key=lambda r: r["run_id"])
    for k in excluded:
        excluded[k].sort()
    unread.sort()
    return rows, excluded, unread


# --- metrics: pure functions over rows ---


def auroc(rows, score_fn):
    """P(score(correct) > score(wrong)) + 0.5 P(tie); None when either class is empty."""
    pos = [score_fn(r) for r in rows if r["correct"] == 1]
    neg = [score_fn(r) for r in rows if r["correct"] == 0]
    if not pos or not neg:
        return None
    total = 0.0
    for p in pos:
        for n in neg:
            total += 1.0 if p > n else (0.5 if p == n else 0.0)
    return total / (len(pos) * len(neg))


def band_rates(rows):
    rates = {}
    for b in BANDS:
        x = [r for r in rows if r["band"] == b]
        rates[b] = (sum(r["correct"] for r in x) / len(x)) if x else None
    return rates


def brier(rows, rates):
    if not rows:
        return None
    return sum((rates[r["band"]] - r["correct"]) ** 2 for r in rows) / len(rows)


def flip_count(rows):
    """(problems whose correct runs show more than one band, distinct problems)."""
    problems = sorted({r["problem"] for r in rows})
    flips = 0
    for p in problems:
        bands = {r["band"] for r in rows if r["problem"] == p and r["correct"] == 1}
        if len(bands) > 1:
            flips += 1
    return flips, len(problems)


def _r6(x):
    return None if x is None else round(x, 6)


def values(rows, excluded, unread=()):
    ordinal = lambda r: ORDINAL[r["band"]]  # noqa: E731
    rates = band_rates(rows)
    flips, total = flip_count(rows)
    g97 = [r for r in rows if r["problem"] in G97_PROBLEMS]
    return {
        "n_runs": len(rows),
        "n_correct": sum(r["correct"] for r in rows),
        "n_wrong": sum(1 - r["correct"] for r in rows),
        "n_problems": total,
        "excluded": {k: len(v) for k, v in excluded.items()},
        "author_model_unread": len(unread),
        "band_counts": {b: sum(1 for r in rows if r["band"] == b) for b in BANDS},
        "band_correct_rate": {b: _r6(rates[b]) for b in BANDS},
        "auroc_old_all": _r6(auroc(rows, ordinal)),
        "brier_old_all": _r6(brier(rows, rates)),
        "flip_problems": flips,
        "flip_total": total,
        "g97": {
            "problems": list(G97_PROBLEMS),
            "n_runs": len(g97),
            "n_wrong": sum(1 - r["correct"] for r in g97),
            "auroc_old": _r6(auroc(g97, ordinal)),
        },
    }


# --- outputs ---


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True) + "\n"


def build_outputs(runs_root: str = RUNS_ROOT):
    rows, excluded, unread = collect(runs_root)
    rows_doc = {
        "source_rule": SOURCE_RULE,
        "runs_root": ".claude/bench-backup/runs",
        "author_model": AUTHOR_MODEL,
        "judge_model": JUDGE_MODEL,
        "excluded": excluded,
        "author_model_unread": unread,
        "rows": rows,
    }
    runs = []
    for r in rows:
        files = {}
        for name in LABEL_FILES:
            rel = f"{r['run_id']}/{name}"
            full = os.path.join(runs_root, rel)
            if os.path.exists(full):
                files[name] = {"path": rel, "sha256": sha256_file(full)}
        runs.append({"run_id": r["run_id"], "files": files})
    manifest = {"runs_root": ".claude/bench-backup/runs", "runs": runs}
    return rows_doc, manifest, rows, excluded, unread


def drift(pairs):
    """The paths, of (path, object) pairs, whose file is absent or differs from dumps(object)."""
    return [path for path, obj in pairs if not os.path.exists(path) or read_text(path) != dumps(obj)]


# --- self-test ---


def _synthetic_runs(root: str) -> None:
    """A runs tree with one run for each exclusion reason, a kept run, a kept run whose
    author model is unreadable, and a kept rr-* re-run."""
    good = json.dumps({"model": AUTHOR_MODEL}) + "\n"
    runs = {
        "arm/no-verdict": ({"answer_correct": None}, good, "**Band (from §6):** HIGH\n"),
        "arm/killed": ({"answer_correct": 1.0}, '{"status":"killed"}\n', "**Band (from §6):** HIGH\n"),
        "arm/bg": ({"answer_correct": 1.0}, "Background tasks still running\n", "**Band (from §6):** HIGH\n"),
        "arm/net": ({"answer_correct": 1.0}, "ENOTFOUND\n", "**Band (from §6):** HIGH\n"),
        "arm/no-band": ({"answer_correct": 1.0}, good, "no band here\n"),
        "arm/other-model": ({"answer_correct": 1.0}, '{"model": "other"}\n', "**Band (from §6):** LOW\n"),
        "arm/kept": ({"answer_correct": 0.5}, good, "## 6. Conclusion\n**Confidence:** MEDIUM\n"),
        "arm/unread": ({"answer_correct": 1.0}, "not json\n", "**Band (from §6):** HIGH\n"),
        "rr-arm/kept": ({"answer_correct": 1.0}, good, "**Band (from §6):** LOW\n"),
    }
    for run_id, (score, stream, analysis) in runs.items():
        d = os.path.join(root, run_id)
        os.makedirs(d)
        for name, text in (("score.json", json.dumps(score)), ("stream.jsonl", stream), ("analysis.md", analysis)):
            with open(os.path.join(d, name), "w") as fh:
                fh.write(text)


def _row(problem, band_, correct):
    return {"problem": problem, "band": band_, "correct": correct}


def self_test() -> int:
    fails = []

    def expect(name, cond):
        if not cond:
            fails.append(name)

    sep = [_row("p", "HIGH", 1), _row("p", "LOW", 0)]
    expect("auroc-perfect", auroc(sep, lambda r: ORDINAL[r["band"]]) == 1.0)
    tie = [_row("p", "MEDIUM", 1), _row("p", "MEDIUM", 0)]
    expect("auroc-ties-half", auroc(tie, lambda r: ORDINAL[r["band"]]) == 0.5)
    expect("auroc-one-class-none", auroc([_row("p", "HIGH", 1)], lambda r: 1) is None)
    flipped = [_row("a", "HIGH", 1), _row("a", "LOW", 1), _row("b", "HIGH", 1), _row("b", "HIGH", 0)]
    expect("flip-count", flip_count(flipped) == (1, 2))
    rates = band_rates(flipped)
    expect("band-rate", rates["HIGH"] == 2 / 3 and rates["LOW"] == 1.0 and rates["MEDIUM"] is None)

    # D-02: a half-correct run is wrong. Build a row exactly as collect() does.
    expect("half-is-wrong", label(0.5) == 0)
    expect("zero-is-wrong", label(0.0) == 0)
    expect("full-is-right", label(1.0) == 1)

    # calib.py reading rule on a synthetic analysis
    expect("band-answer", band("**Band (from §6):** HIGH\n") == ("HIGH", "answer"))
    expect("band-s6", band("## 6. Conclusion\n**Confidence:** MEDIUM\n") == ("MEDIUM", "s6"))
    expect("band-none", band("nothing here") == (None, None))
    expect("model-skip-bad-line", author_model_of('{"x"\n{"model": "m1"}\n') == "m1")
    expect("model-none", author_model_of("garbage\n") is None)

    # population arithmetic on a synthetic set
    v = values(flipped, {r: [] for r in REASONS})
    expect("values-counts", v["n_runs"] == 4 and v["n_wrong"] == 1 and v["flip_problems"] == 1)

    import tempfile

    # collect(): every exclusion reason, the unread-model bucket and an rr-* re-run.
    with tempfile.TemporaryDirectory() as td:
        _synthetic_runs(td)
        rows, excluded, unread = collect(td)
        expect("collect-kept", [r["run_id"] for r in rows] == ["arm/kept", "arm/unread", "rr-arm/kept"])
        expect("collect-no-verdict", excluded[R_NO_VERDICT] == ["arm/no-verdict"])
        expect("collect-cut-off", excluded[R_CUT_OFF] == ["arm/bg", "arm/killed"])
        expect("collect-network", excluded[R_NETWORK] == ["arm/net"])
        expect("collect-no-band", excluded[R_NO_BAND] == ["arm/no-band"])
        expect("collect-model", excluded[R_MODEL] == ["arm/other-model"])
        expect("collect-unread", unread == ["arm/unread"])
        expect("collect-half-wrong", rows[0]["correct"] == 0 and rows[0]["band"] == "MEDIUM")

    # --check: drift() on temp copies equal to the build, then mutated and removed.
    with tempfile.TemporaryDirectory() as td:
        objs = {"rows": {"rows": [1]}, "manifest": {"runs": [2]}}
        pairs = []
        for name, obj in objs.items():
            path = os.path.join(td, name + ".json")
            with open(path, "w") as fh:
                fh.write(dumps(obj))
            pairs.append((path, obj))
        expect("check-equal", drift(pairs) == [])
        with open(pairs[0][0], "a") as fh:
            fh.write(" ")
        expect("check-byte-differs", drift(pairs) == [pairs[0][0]])
        os.remove(pairs[1][0])
        expect("check-file-absent", drift(pairs) == [pairs[0][0], pairs[1][0]])

    for f in fails:
        print(f"FAIL {f}", file=sys.stderr)
    print(f"build-confidence-baseline self-test: {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--values", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not os.path.isdir(RUNS_ROOT):
        print(f"error: {RUNS_ROOT} is absent (local-only, gitignored)", file=sys.stderr)
        return 2

    rows_doc, manifest, rows, excluded, unread = build_outputs()
    vals = values(rows, excluded, unread)

    if args.values:
        print(json.dumps(vals, indent=1, sort_keys=True))
        return 0
    if args.write:
        os.makedirs(OUT_DIR, exist_ok=True)
        for path, obj in ((ROWS_FILE, rows_doc), (MANIFEST_FILE, manifest)):
            with open(path, "w") as fh:
                fh.write(dumps(obj))
            print(f"wrote {os.path.relpath(path, REPO_ROOT)}")
        return 0
    if args.check:
        bad = drift(((ROWS_FILE, rows_doc), (MANIFEST_FILE, manifest)))
        for p in bad:
            print(f"DRIFT {os.path.relpath(p, REPO_ROOT)}", file=sys.stderr)
        return 1 if bad else 0

    print("exclusions by reason:")
    for k in REASONS:
        print(f"  {k}: {len(excluded[k])}")
    print(json.dumps(vals, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
