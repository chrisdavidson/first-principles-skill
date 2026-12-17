#!/usr/bin/env python3
"""Label-free hand-check packet builder for the independent-signals pre-registration.

The hand-check of docs/confidence-independent-preregistration.md computes each candidate
band by hand on five stored analyses. It must never see an outcome, so every input it
uses comes from this builder, which takes its population from the evidence-ledger
filenames (tests/confidence-ds/g97/ledgers/, which carry no correctness field) and reads
every file through one opener, guarded_read, that refuses label-bearing files and logs
every path it did read.

Subcommands:
  --self-test                 offline controls, exit 1 on any failure
  build --packet-dir DIR      write the packet to DIR (not committed) and the committed
                              selection record and opened-files log

Selection rule: among the scored runs, take the run with the lowest sha256 of its
run_id (hex string comparison), skip a run whose problem is already chosen, stop at
five distinct problems. Siblings of a run: the other scored runs of the same problem,
ordered by sha256 of "<sibling_run_id>|<problem>" ascending, the first four; a sibling
whose analysis has no "## Answer" section is skipped, recorded, and the next is taken.

Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER_DIR = ROOT / "tests" / "confidence-ds" / "g97" / "ledgers"
RUNS_DIR = ROOT / ".claude" / "bench-backup" / "runs"
OUT_DIR = ROOT / "tests" / "confidence-independent" / "handcheck"
POPULATION = 258
PICK = 5
SIBLINGS = 4

# Basenames that carry a correctness label, a judge verdict or a band derived from one.
DENY_BASENAMES = (
    "score.json",
    "baseline-rows.json",
    "scores.jsonl",
    "result.json",
    "extract-report.json",
    "run-manifest.json",
)
DENY_SUBSTRING = "judge"

SELECTION_RULE = (
    "Among the 258 scored runs (the ledger filenames of tests/confidence-ds/g97/ledgers/), "
    "take the lowest sha256 of the UTF-8 run_id, compared as hex strings, skipping a run "
    "whose problem is already chosen, until five distinct problems are chosen."
)

DROP_PREFIXES = ("**Confidence:**", "**Pre-check:**", "**Band (from §6):**")
BAND_TOKEN = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")
BAND_MASK = "[band removed]"
SECTION_HEAD = re.compile(r"^#{1,2} ")

ASSUMPTION_TYPES = (
    "physical law",
    "current constraint",
    "convention",
    "untested belief",
)
PROXY_GRADE = {
    "read_at_source": "HIGH",
    "user_stated": "HIGH",
    "physical law": "HIGH",
    "current constraint": "HIGH",
    "recalled": "MEDIUM",
    "convention": "MEDIUM",
    "untested belief": "LOW",
    "unknown id": "LOW",
}


class LabelFileRefused(Exception):
    """A read of a label-bearing file was attempted."""


_OPENED: list[str] = []


def _rel(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def refused(path) -> bool:
    p = Path(path)
    return p.name in DENY_BASENAMES or DENY_SUBSTRING in str(p).lower()


def guarded_read(path) -> str:
    """Every file read of this builder goes through here."""
    if refused(path):
        raise LabelFileRefused(str(path))
    text = Path(path).read_text(encoding="utf-8")
    _OPENED.append(_rel(Path(path)))
    return text


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def problem_of(run_id: str) -> str:
    return run_id.split("/", 1)[1]


def population() -> list[str]:
    ids = sorted(p.stem.replace("__", "/") for p in LEDGER_DIR.glob("*.json"))
    if len(ids) != POPULATION:
        raise SystemExit(f"population is {len(ids)}, expected {POPULATION}")
    return ids


def select_five(ids: list[str]) -> list[str]:
    chosen: list[str] = []
    seen: set[str] = set()
    for rid in sorted(ids, key=sha):
        prob = problem_of(rid)
        if prob in seen:
            continue
        chosen.append(rid)
        seen.add(prob)
        if len(chosen) == PICK:
            break
    return chosen


def sibling_order(run_id: str, pool: list[str]) -> list[str]:
    prob = problem_of(run_id)
    others = [r for r in pool if r != run_id and problem_of(r) == prob]
    return sorted(others, key=lambda r: sha(f"{r}|{prob}"))


def siblings(run_id: str, pool: list[str], k: int = SIBLINGS) -> list[str]:
    return sibling_order(run_id, pool)[:k]


def mask_answer(text: str):
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "## Answer"), None)
    if start is None:
        return None
    end = next(
        (j for j in range(start + 1, len(lines)) if SECTION_HEAD.match(lines[j])),
        len(lines),
    )
    kept = [ln for ln in lines[start:end] if not ln.startswith(DROP_PREFIXES)]
    return BAND_TOKEN.sub(BAND_MASK, "\n".join(kept))


def norm_type(raw) -> str:
    if not isinstance(raw, str):
        return "untested belief"
    t = raw.lower().strip().split("(", 1)[0].strip()
    return t if t in ASSUMPTION_TYPES else "untested belief"


def reachable_inputs(ledger: dict) -> list[dict]:
    """Leaf inputs reachable from conclusion.rests_on through chain cites, each distinct
    id once, ids with one trailing "?" removed; an id in neither inputs nor chains is an
    unknown id."""
    strip = lambda s: s.removesuffix("?")
    inputs: dict[str, dict] = {}
    for key in sorted(ledger["inputs"]):
        inputs.setdefault(strip(key), ledger["inputs"][key])
    chains: dict[str, list[str]] = {}
    for key in sorted(ledger["chains"]):
        chains.setdefault(
            strip(key), [strip(c) for c in ledger["chains"][key].get("cites", [])]
        )
    seen_chains: list[str] = []
    leaves: list[str] = []
    stack = [strip(r) for r in reversed(ledger["conclusion"]["rests_on"])]
    while stack:
        cid = stack.pop()
        if cid not in chains:
            if cid not in leaves:
                leaves.append(cid)
            continue
        if cid in seen_chains:
            continue
        seen_chains.append(cid)
        stack.extend(reversed(chains[cid]))
    out = []
    for lid in leaves:
        if lid in inputs:
            kind = inputs[lid].get("kind")
            if kind in ("assumption", "unknown_assumption"):
                t = norm_type(inputs[lid].get("type"))
                out.append(
                    {"id": lid, "kind": kind, "type": t, "grade": PROXY_GRADE[t]}
                )
            else:
                out.append(
                    {
                        "id": lid,
                        "kind": kind,
                        "type": None,
                        "grade": PROXY_GRADE.get(kind, "LOW"),
                    }
                )
        else:
            out.append({"id": lid, "kind": "unknown id", "type": None, "grade": "LOW"})
    return out


def run_dir(run_id: str) -> Path:
    return RUNS_DIR / run_id


def build(packet_dir: Path) -> int:
    _OPENED.clear()
    pool = population()
    five = select_five(pool)
    packet_dir.mkdir(parents=True, exist_ok=True)
    answers_cache: dict[str, object] = {}

    def answer(rid: str):
        if rid not in answers_cache:
            p = run_dir(rid) / "analysis.md"
            answers_cache[rid] = mask_answer(guarded_read(p)) if p.exists() else None
        return answers_cache[rid]

    record = {"rule": SELECTION_RULE, "runs": []}
    for rid in five:
        prob = problem_of(rid)
        sibs, skipped = [], []
        for s in sibling_order(rid, pool):
            if len(sibs) == SIBLINGS:
                break
            (sibs if answer(s) is not None else skipped).append(s)
        ledger = json.loads(
            guarded_read(LEDGER_DIR / (rid.replace("/", "__") + ".json"))
        )
        ledger.pop("provenance", None)
        leaves = reachable_inputs(ledger)
        own = answer(rid)
        members = [rid] + sibs
        order = sorted(members, key=lambda m: sha(f"handcheck|{m}"))
        slug = rid.replace("/", "__")
        lines = [f"# Masked answers for one problem ({len(order)} answers)\n"]
        for n, m in enumerate(order, 1):
            lines.append(f"\n===== Answer {n} =====\n")
            lines.append(answer(m) or "(no ## Answer section)")
        (packet_dir / f"{slug}.answers.md").write_text("\n".join(lines) + "\n")
        (packet_dir / f"{slug}.key.json").write_text(
            json.dumps({str(n): m for n, m in enumerate(order, 1)}, indent=1) + "\n"
        )
        review_path, review_info, match = None, None, None
        fp = run_dir(rid) / ".first-principles"
        if fp.is_dir():
            recs = sorted(fp.glob("independent-review-*.json"))
            if recs:
                review_path = _rel(recs[-1])
                rec = json.loads(guarded_read(recs[-1]))
                agg = rec.get("aggregate", {})
                review_info = {
                    "path": review_path,
                    "aggregate_band": agg.get("band"),
                    "aggregate_error": agg.get("error"),
                    "enforced": rec.get("enforced"),
                    "model": rec.get("model"),
                    "author_models": rec.get("author_models"),
                }
                want = rec.get("analysis_sha256")
                cands = [run_dir(rid) / "analysis.md"] + sorted(
                    fp.glob("analysis-*.md")
                )
                for c in cands:
                    if (
                        hashlib.sha256(guarded_read(c).encode("utf-8")).hexdigest()
                        == want
                    ):
                        match = _rel(c)
                        break
                review_info["prereview_hash_match"] = match
        (packet_dir / f"{slug}.ledger.json").write_text(
            json.dumps(
                {"ledger": ledger, "reachable_inputs": leaves, "review": review_info},
                indent=1,
            )
            + "\n"
        )
        record["runs"].append(
            {
                "run_id": rid,
                "problem": prob,
                "analysis": _rel(run_dir(rid) / "analysis.md"),
                "has_answer_section": own is not None,
                "siblings": sibs,
                "skipped_siblings": skipped,
                "review_record": review_path,
                "prereview_hash_match": match,
            }
        )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "selection.json").write_text(json.dumps(record, indent=1) + "\n")
    (OUT_DIR / "opened-files.txt").write_text("\n".join(sorted(set(_OPENED))) + "\n")
    print(f"conf-handcheck-packet: {len(five)} runs selected; packet in {packet_dir}")
    return 0


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

_ROSTER_LOCK = (
    "S1-selection-rule",
    "S2-siblings-order",
    "S3-refuses-label-files",
    "S4-mask-answer",
    "S5-reachable-inputs",
)


def _s1() -> bool:
    ids = [f"arm{a}/p{p}" for a in range(6) for p in range(4)] + ["armX/p9"]
    got = select_five(ids)
    # independent path: walk all ids by hash, first occurrence per problem
    ref, probs = [], []
    for h, rid in sorted((sha(r), r) for r in ids):
        if rid.split("/")[1] not in probs:
            probs.append(rid.split("/")[1])
            ref.append(rid)
    return got == ref[:5] and len({problem_of(r) for r in got}) == 5


def _s2() -> bool:
    pool = [f"a{i}/p" for i in range(7)] + ["a0/q", "a1/q"]
    got = siblings("a3/p", pool)
    ref = [
        r
        for _, r in sorted(
            (sha(f"{r}|p"), r) for r in pool if r.endswith("/p") and r != "a3/p"
        )
    ][:4]
    return got == ref and "a3/p" not in got and len(got) == 4


def _s3() -> bool:
    global DENY_BASENAMES
    names = list(DENY_BASENAMES) + ["x/judge-out.txt"]
    for n in names:
        try:
            guarded_read(Path("/nonexistent/dir") / n)
            return False
        except LabelFileRefused:
            pass
        except OSError:
            return False
    # every required name must be on the list
    required = {
        "score.json",
        "baseline-rows.json",
        "scores.jsonl",
        "result.json",
        "extract-report.json",
        "run-manifest.json",
    }
    if not required <= set(DENY_BASENAMES):
        return False
    saved = DENY_BASENAMES
    DENY_BASENAMES = ()
    try:
        try:
            guarded_read(Path("/nonexistent/dir/score.json"))
            stub_refused = True
        except LabelFileRefused:
            stub_refused = True
        except OSError:
            stub_refused = False
    finally:
        DENY_BASENAMES = saved
    return (
        not stub_refused
    )  # the stubbed list must let the read through (the stub is caught)


def _s4() -> bool:
    fixture = "\n".join(
        [
            "# Title",
            "## Answer",
            "**Band (from §6):** HIGH because",
            "The answer is 42 kg. Key finding: LOW risk, MEDIUM cost, HIGHER is fine.",
            "**Confidence:** MEDIUM",
            "**Pre-check:** chains C1 HIGH",
            "## 1. Problem",
            "Must not appear: HIGH secret",
        ]
    )
    m = mask_answer(fixture)
    ok = (
        m is not None
        and "Band (from" not in m
        and "**Confidence:**" not in m
        and "Pre-check" not in m
        and "Must not appear" not in m
        and "LOW risk" not in m
        and "[band removed] risk, [band removed] cost, HIGHER" in m
        and "42 kg" in m
    )
    return ok and mask_answer("## 1. Problem\nno answer") is None


def _s5() -> bool:
    ledger = {
        "inputs": {
            "GT-1?": {"kind": "read_at_source"},
            "GT-2": {"kind": "recalled"},
            "A-1": {"kind": "assumption", "type": "Physical law (gravity)"},
            "A-2": {"kind": "assumption", "type": None},
            "A-9": {"kind": "assumption", "type": "untested belief"},
        },
        "chains": {
            "C1": {"cites": ["GT-1", "GT-2"]},
            "C2": {"cites": ["C1", "GT-2", "A-1", "GT-7"]},
            "C3": {"cites": ["A-9"]},  # unreachable
        },
        "conclusion": {"rests_on": ["C2", "C1?"], "open_rivals": 0},
    }
    got = {
        r["id"]: (r["kind"], r["type"], r["grade"]) for r in reachable_inputs(ledger)
    }
    ref = {
        "GT-1": ("read_at_source", None, "HIGH"),
        "GT-2": ("recalled", None, "MEDIUM"),
        "A-1": ("assumption", "physical law", "HIGH"),
        "GT-7": ("unknown id", None, "LOW"),
    }
    return got == ref and len(reachable_inputs(ledger)) == 4


def self_test() -> int:
    controls = {
        "S1-selection-rule": _s1,
        "S2-siblings-order": _s2,
        "S3-refuses-label-files": _s3,
        "S4-mask-answer": _s4,
        "S5-reachable-inputs": _s5,
    }
    fails = 0
    for name, fn in controls.items():
        try:
            ok = bool(fn())
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"  {name}: exception {exc!r}")
        print(f"{'PASS' if ok else 'FAIL'} {name}")
        fails += not ok
    roster_ok = tuple(controls) == _ROSTER_LOCK
    print(f"{'PASS' if roster_ok else 'FAIL'} R1-roster-complete")
    fails += not roster_ok
    _OPENED.clear()
    print(f"conf-handcheck-packet self-test: {'GREEN' if not fails else 'RED'}")
    return 1 if fails else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    if argv[:1] == ["build"] and len(argv) == 3 and argv[1] == "--packet-dir":
        return build(Path(argv[2]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
