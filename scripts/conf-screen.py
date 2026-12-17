#!/usr/bin/env python3
"""Free screen of the independent confidence candidates on the stored benchmark runs.

Subcommands:
  --self-test            offline controls on synthetic inputs with a stub `claude`;
                         no model is called and no stored outcome is read
  prepare                verify the stored analyses against the run manifest, build every
                         answer-grouping input, prove each carries no answer key, label,
                         run id or band, and record its sha256
  group [--smoke] [--limit N] [--claude-bin B]
                         one grouping call at a time under a persisted call cap
  score                  the single scoring run: refuses when any output exists, reads
                         the labels, writes scores.jsonl, result.json and tables.md

Every number the runner uses is read at run time: the call cap, timeout, retry waits,
attempt limit and isolation string length from tests/confidence-screen/screen-config.json,
the grouping model and pass seeds from tests/confidence-independent/prereg.json, and the
usage-limit phrases and the problem files from tests/confidence-ds/prereg.json (read only).
The answer-cutting, input-building and reply-parsing functions are the phase-locked ones
in scripts/check-confidence-independent-prereg.py, imported and never copied, because
GROUPING_INPUT_SHA256 fingerprints their source.

Reads. Every file prepare and group read goes through one guarded opener, which refuses
label-bearing files (baseline-rows.json, score.json, scores.jsonl, result.json,
extract-report.json and any path containing "judge") and logs every path it did read to
<out>/opened-files.txt. Two reads bypass it, named here: the problem files, read only for
the key-leak check, verified against their locked sha256, whose keys never reach the input
builder; and the reviewer-record count recomputation, which is the checker's own
_review_counts and reads the run backup directly.

Exit codes of group: 0 every record final, 2 refused, 3 --limit reached with work left,
4 the smoke call failed without a usage-limit phrase, 5 the call cap was reached.

What it cannot see: whether any candidate band works. It makes no claim that one does; it
only prepares and collects the inputs of a screen that can remove a design unable to
produce a usable band.

Standard library only.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib.util
import inspect
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECKER_PATH = REPO_ROOT / "scripts" / "check-confidence-independent-prereg.py"
PACKET_PATH = REPO_ROOT / "scripts" / "conf-handcheck-packet.py"
OUT_DIR = REPO_ROOT / "tests" / "confidence-screen"
CONFIG_PATH = OUT_DIR / "screen-config.json"
SELECTION_PATH = (
    REPO_ROOT / "tests" / "confidence-independent" / "handcheck" / "selection.json"
)

# Basenames that carry a correctness label, a judge verdict or a band derived from one.
DENY_BASENAMES = (
    "baseline-rows.json",
    "score.json",
    "scores.jsonl",
    "result.json",
    "extract-report.json",
)
DENY_SUBSTRING = "judge"

# A label-shaped object: its field name must never reach a grouping input.
LABEL_SHAPE = {"answer_correct": 1.0}

_CONTROL_IDS = (
    "P1-preflight-locks",
    "I1-input-isolation",
    "I2-leak-injection-caught",
    "I3-group-path-label-free",
    "S1-sibling-selection",
    "A1-argv",
    "K1-call-cap",
    "K2-one-at-a-time",
    "T1-transport-retry",
    "T2-unparseable-not-retried",
    "T3-smoke-stop",
    "T4-resume-order-records",
    "E1-score-end-to-end",
    "E2-c1-never-raises",
    "E3-agreement-pass1-ordered-siblings",
    "E4-exclusions-counted",
    "E5-one-shot-refusal",
    "E6-c3-counts-loud",
    "E7-score-preconditions",
    "E8-stats-delegated-and-labelled",
    "E9-tables-deterministic",
    "R1-roster-complete",
)
_ROSTER_LOCK = ("P1-preflight-locks", "I1-input-isolation", "I2-leak-injection-caught", "I3-group-path-label-free", "S1-sibling-selection", "A1-argv", "K1-call-cap", "K2-one-at-a-time", "T1-transport-retry", "T2-unparseable-not-retried", "T3-smoke-stop", "T4-resume-order-records", "E1-score-end-to-end", "E2-c1-never-raises", "E3-agreement-pass1-ordered-siblings", "E4-exclusions-counted", "E5-one-shot-refusal", "E6-c3-counts-loud", "E7-score-preconditions", "E8-stats-delegated-and-labelled", "E9-tables-deterministic", "R1-roster-complete")  # fmt: skip


class Refusal(Exception):
    """A precondition failed; nothing further is written."""


class LabelFileRefused(Refusal):
    """A read of a label-bearing file was attempted."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def dump(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def _write_atomic(path: Path, text: str) -> None:
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_MODS: dict = {}


def checker():
    if "checker" not in _MODS:
        _MODS["checker"] = _load_module(
            "check_confidence_independent_prereg", CHECKER_PATH
        )
    return _MODS["checker"]


def packet():
    if "packet" not in _MODS:
        _MODS["packet"] = _load_module("conf_handcheck_packet", PACKET_PATH)
    return _MODS["packet"]


def problem_of(run_id: str) -> str:
    return packet().problem_of(run_id)


# ---------------------------------------------------------------------------
# Paths and the guarded opener
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Paths:
    root: Path  # base of the manifest's runs_root and of the problem-file paths
    manifest: Path
    ledger_dir: Path
    prereg: Path
    prompt: Path
    doc: Path
    v923_doc: Path
    v923_prereg: Path
    config: Path
    out_dir: Path
    rows: Path
    handcheck: Path
    count_fn: object = None  # None: the checker's _review_counts on the real backup

    @classmethod
    def real(cls, out_dir: Path = OUT_DIR) -> Paths:
        ck = checker()
        return cls(
            root=REPO_ROOT,
            manifest=REPO_ROOT / "tests" / "confidence-ds" / "run-manifest.json",
            ledger_dir=REPO_ROOT / "tests" / "confidence-ds" / "g97" / "ledgers",
            prereg=ck.PREREG_PATH,
            prompt=ck.PROMPT_PATH,
            doc=ck.DOC_PATH,
            v923_doc=REPO_ROOT / "docs" / "confidence-ds-preregistration.md",
            v923_prereg=REPO_ROOT / "tests" / "confidence-ds" / "prereg.json",
            config=CONFIG_PATH,
            out_dir=Path(out_dir),
            rows=REPO_ROOT / "tests" / "confidence-ds" / "baseline-rows.json",
            handcheck=ck.HANDCHECK_PATH,
        )

    def counts(self) -> dict:
        return (self.count_fn or checker()._review_counts)()


def refused(path) -> bool:
    p = Path(path)
    return p.name in DENY_BASENAMES or DENY_SUBSTRING in str(p).lower()


def _text(data: bytes) -> str:
    """Bytes as Path.read_text(errors="replace") would give them (universal newlines)."""
    return (
        data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    )


class Opener:
    """The one way prepare and group read a file."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.log: list[str] = []

    def _rel(self, path) -> str:
        p = Path(path).resolve()
        for base in (self.root.resolve(), REPO_ROOT):
            try:
                return str(p.relative_to(base))
            except ValueError:
                continue
        return str(p)

    def read_bytes(self, path) -> bytes:
        if refused(path):
            raise LabelFileRefused(f"label-bearing file refused: {path}")
        data = Path(path).read_bytes()
        self.log.append(self._rel(path))
        return data

    def read_text(self, path) -> str:
        return _text(self.read_bytes(path))

    def write_log(self, out_dir: Path) -> None:
        fp = Path(out_dir) / "opened-files.txt"
        old = (
            set(fp.read_text(encoding="utf-8").splitlines()) if fp.is_file() else set()
        )
        lines = sorted((old | set(self.log)) - {""})
        _write_atomic(fp, "".join(f"{ln}\n" for ln in lines))


# ---------------------------------------------------------------------------
# Locks, configuration, population
# ---------------------------------------------------------------------------


def preflight(paths: Paths, op: Opener) -> None:
    """Refuse unless prereg.json, the grouping prompt, the grouping-input code and the run
    manifest are the locked ones."""
    ck = checker()
    lv = ck.locked_values(op.read_text(paths.doc))
    if lv.get("PREREG_JSON_SHA256") != sha256_bytes(op.read_bytes(paths.prereg)):
        raise Refusal("prereg.json does not hash to PREREG_JSON_SHA256")
    if lv.get("GROUPING_PROMPT_SHA256") != sha256_bytes(op.read_bytes(paths.prompt)):
        raise Refusal("grouping-prompt.txt does not hash to GROUPING_PROMPT_SHA256")
    if lv.get("GROUPING_INPUT_SHA256") != ck.grouping_input_fingerprint():
        raise Refusal("the grouping-input code does not match GROUPING_INPUT_SHA256")
    lv2 = ck.locked_values(op.read_text(paths.v923_doc))
    if lv2.get("RUN_MANIFEST_SHA256") != sha256_bytes(op.read_bytes(paths.manifest)):
        raise Refusal("run-manifest.json does not hash to RUN_MANIFEST_SHA256")


def load_config(paths: Paths, op: Opener) -> dict:
    cfg = json.loads(op.read_text(paths.config))
    pre = json.loads(op.read_text(paths.prereg))
    v923 = json.loads(op.read_text(paths.v923_prereg))
    need = (
        "max_calls",
        "timeout_s",
        "retry_waits_s",
        "max_attempts",
        "isolation_min_len",
    )
    missing = [k for k in need if k not in cfg]
    if missing:
        raise Refusal(f"screen-config.json lacks {missing}")
    out = {k: cfg[k] for k in need}
    out["model"] = pre["grouping"]["model"]
    out["pass_seeds"] = list(pre["grouping"]["pass_seeds"])
    out["c3"] = pre["c3"]
    out["limit_phrases"] = list(v923["dryrun"]["rater"]["limit_phrases"])
    out["problem_files"] = v923["dryrun"]["problem_files"]
    return out


def population(paths: Paths) -> list[str]:
    """The scored runs: the evidence-ledger filenames, which carry no outcome."""
    return sorted(
        f.stem.replace("__", "/") for f in Path(paths.ledger_dir).glob("*.json")
    )


def load_answers(paths: Paths, op: Opener):
    """Verify each scored run's analysis.md against the manifest. Returns the population,
    the verified texts, per-run records, drops by reason and the runs root."""
    ck = checker()
    manifest = json.loads(op.read_text(paths.manifest))
    entries = {e["run_id"]: e for e in manifest["runs"]}
    runs_root = Path(paths.root) / manifest["runs_root"]
    pop = population(paths)
    texts: dict[str, str] = {}
    runs: dict[str, dict] = {}
    drops: dict[str, list[str]] = {
        "not_in_manifest": [],
        "manifest_mismatch": [],
        "no_answer": [],
    }
    for rid in pop:
        entry = entries.get(rid)
        if entry is None:
            drops["not_in_manifest"].append(rid)
            runs[rid] = {
                "manifest_sha256": None,
                "verified": False,
                "has_answer": False,
            }
            continue
        spec = entry["files"]["analysis.md"]
        fp = runs_root / spec["path"]
        data = op.read_bytes(fp) if fp.is_file() else None
        if data is None or sha256_bytes(data) != spec["sha256"]:
            drops["manifest_mismatch"].append(rid)
            runs[rid] = {
                "manifest_sha256": spec["sha256"],
                "verified": False,
                "has_answer": False,
            }
            continue
        text = _text(data)
        has = ck.answer_section(text) is not None
        if not has:
            drops["no_answer"].append(rid)
        texts[rid] = text
        runs[rid] = {
            "manifest_sha256": spec["sha256"],
            "verified": True,
            "has_answer": has,
        }
    return pop, texts, runs, drops, runs_root


def reviewer_files(pop: list[str], runs_root: Path, op: Opener) -> dict:
    """sha256 of every reviewer record and stored analysis copy of a run that has a
    reviewer record. These files are not in the run manifest; the hashes taken here are
    the substitute integrity check."""
    out: dict = {}
    for rid in pop:
        d = Path(runs_root) / rid / ".first-principles"
        recs = sorted(d.glob("independent-review-*.json"))
        if not recs:
            continue
        files = recs + sorted(d.glob("analysis-*.md"))
        out[rid] = {
            str(f.relative_to(runs_root)): sha256_bytes(op.read_bytes(f)) for f in files
        }
    return out


def load_keys(paths: Paths, cfg: dict) -> dict:
    """problem id -> answer key, read outside the opener for the key-leak check only."""
    keys: dict = {}
    for name, spec in sorted(cfg["problem_files"].items()):
        data = (Path(paths.root) / spec["path"]).read_bytes()
        if sha256_bytes(data) != spec["sha256"]:
            raise Refusal(f"problem file {name} does not hash to its locked sha256")
        for entry in json.loads(data):
            keys[entry["id"]] = entry.get("key")
    return keys


def locked_c3_counts(cfg: dict) -> dict:
    c3 = cfg["c3"]
    return {
        "records": c3["stored_records"],
        "on_scored": c3["stored_records_on_scored_runs"],
        "established": c3["stored_prereview_established"],
        "error": c3["stored_record_error_among_established"],
        "not_established": c3["stored_not_established"],
    }


def select_siblings(run_id: str, pool: list[str], readable: set, k: int) -> list[str]:
    """The first k siblings in the locked order that have a readable Answer section; a
    sibling without one is skipped and the next taken. Fewer than k when the pool runs out."""
    out: list[str] = []
    for sib in packet().sibling_order(run_id, pool):
        if sib not in readable:
            continue
        out.append(sib)
        if len(out) == k:
            break
    return out


# ---------------------------------------------------------------------------
# Grouping inputs and their isolation
# ---------------------------------------------------------------------------


def _long_strings(obj, min_len: int) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        if len(obj) >= min_len:
            out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out += _long_strings(k, min_len) + _long_strings(v, min_len)
    elif isinstance(obj, list):
        for v in obj:
            out += _long_strings(v, min_len)
    return out


def isolation_check(
    prompt_text, answer_texts, run_ids, forbidden_objects, min_len
) -> list[str]:
    """Findings, by reason: a band token or a dropped prefix in the answers part, any run
    id anywhere, and any string of min_len characters or more from a forbidden object
    (keys and values) that is in the prompt but in none of the source analysis texts."""
    ck = checker()
    findings = []
    body = (
        prompt_text.split("Answer 1:", 1)[-1]
        if "Answer 1:" in prompt_text
        else prompt_text
    )
    if ck.BAND_TOKEN.search(body):
        findings.append("band token in the answers")
    if any(pfx in body for pfx in ck.GROUPING_DROP_PREFIXES):
        findings.append("dropped prefix in the answers")
    if any(rid in prompt_text for rid in run_ids):
        findings.append("run id")
    for label, obj in sorted(forbidden_objects.items()):
        if any(
            s in prompt_text and not any(s in a for a in answer_texts)
            for s in _long_strings(obj, min_len)
        ):
            findings.append(f"{label} string")
    return findings


def record_key(problem: str, seed) -> str:
    return f"{problem}.pass{seed}"


def build_inputs(
    paths: Paths, op: Opener, cfg: dict, pop: list[str], texts: dict
) -> list[dict]:
    """One grouping input per problem and pass seed, problems sorted."""
    ck = checker()
    prompt = op.read_text(paths.prompt)
    by_problem: dict[str, dict] = {}
    for rid in pop:
        by_problem.setdefault(problem_of(rid), {})
    for rid, t in texts.items():
        by_problem[problem_of(rid)][rid] = t
    out = []
    for prob in sorted(by_problem):
        answers = by_problem[prob]
        members = [r for r in pop if problem_of(r) == prob]
        for seed in cfg["pass_seeds"]:
            text, numbering = ck.grouping_input(answers, seed, prompt)
            out.append({
                "key": record_key(prob, seed), "problem": prob, "seed": seed, "text": text,
                "sha": sha256_bytes(text.encode("utf-8")), "numbering": numbering,
                "answers": answers, "n": len(numbering),
                "left_out": sorted(set(members) - set(numbering.values())),
            })  # fmt: skip
    return out


def cmd_prepare(paths: Paths, say=print) -> int:
    out = Path(paths.out_dir)
    inp_path = out / "inputs-sha256.json"
    if inp_path.exists():
        raise Refusal("inputs-sha256.json already exists; prepare runs once")
    op = Opener(paths.root)
    preflight(paths, op)
    cfg = load_config(paths, op)
    pop, texts, runs, drops, runs_root = load_answers(paths, op)
    rev = reviewer_files(pop, runs_root, op)
    counts, want = paths.counts(), locked_c3_counts(cfg)
    if counts != want:
        raise Refusal(f"C3 counts recomputed {counts} differ from the locked {want}")
    keys = load_keys(paths, cfg)
    built = build_inputs(paths, op, cfg, pop, texts)
    for b in built:
        if b["problem"] not in keys:
            raise Refusal(f"no answer-key entry for problem {b['problem']}")
        iso = isolation_check(b["text"], list(b["answers"].values()), pop,
                              {"key": keys[b["problem"]], "label": LABEL_SHAPE},
                              cfg["isolation_min_len"])  # fmt: skip
        if iso:
            raise Refusal(f"isolation findings for {b['key']}: {iso}")
    gdir = out / "grouping"
    gdir.mkdir(parents=True, exist_ok=True)
    grouping = {}
    for b in built:
        _write_atomic(gdir / f"{b['key']}.numbering.json",
                      dump({str(i): r for i, r in b["numbering"].items()}))  # fmt: skip
        grouping[b["key"]] = {
            "problem": b["problem"], "pass_seed": b["seed"], "prompt_sha256": b["sha"],
            "n_answers": b["n"], "left_out": b["left_out"],
            "key_entry_present": keys[b["problem"]] is not None,
        }  # fmt: skip
    record = {
        "population": len(pop),
        "problems": len({problem_of(r) for r in pop}),
        "grouping": grouping,
        "runs": runs,
        "reviewer_files": rev,
        "c3_counts_recomputed": counts,
        "drops": drops,
        "locks": {
            "prereg_json_sha256": sha256_bytes(Path(paths.prereg).read_bytes()),
            "grouping_prompt_sha256": sha256_bytes(Path(paths.prompt).read_bytes()),
            "grouping_input_fingerprint": checker().grouping_input_fingerprint(),
            "run_manifest_sha256": sha256_bytes(Path(paths.manifest).read_bytes()),
        },
    }
    _write_atomic(inp_path, dump(record))
    op.write_log(out)
    say(f"conf-screen prepare: {len(grouping)} inputs, {len(pop)} runs, drops "
        f"{ {k: len(v) for k, v in drops.items()} }, C3 counts {counts}")  # fmt: skip
    return 0


# ---------------------------------------------------------------------------
# The grouping runner
# ---------------------------------------------------------------------------


def grouping_argv(binary: str, model: str) -> list[str]:
    return [
        binary, "-p", "--model", model, "--safe-mode",
        "--no-session-persistence", "--output-format", "text", "--tools", "",
    ]  # fmt: skip


def _has_group_line(stdout: str) -> bool:
    return any(
        checker().GROUPING_LINE.match(ln.strip()) for ln in (stdout or "").splitlines()
    )


def attempt(
    argv: list[str], prompt: str, timeout: float, limit_phrases: list[str], runner=None
) -> dict:
    runner = runner or subprocess.run
    rec = {
        "started": _now(),
        "exit": None,
        "stdout": "",
        "stderr": "",
        "timed_out": False,
    }
    try:
        proc = runner(
            argv, input=prompt, capture_output=True, text=True, timeout=timeout
        )
        rec["exit"], rec["stdout"], rec["stderr"] = (
            proc.returncode,
            proc.stdout or "",
            proc.stderr or "",
        )
    except subprocess.TimeoutExpired as exc:
        rec["timed_out"] = True
        o = exc.stdout
        rec["stdout"] = (
            o.decode("utf-8", "replace") if isinstance(o, bytes) else (o or "")
        )
    except OSError as exc:
        rec["stderr"] = f"{type(exc).__name__}: {exc}"
    rec["ended"] = _now()
    low = (rec["stdout"] + "\n" + rec["stderr"]).lower()
    rec["limit_hit"] = not _has_group_line(rec["stdout"]) and any(
        p.lower() in low for p in limit_phrases
    )
    rec["failed"] = (
        rec["timed_out"]
        or rec["exit"] != 0
        or not rec["stdout"].strip()
        or rec["limit_hit"]
    )
    return rec


class Counter:
    """The persisted call counter; written and fsynced before every call."""

    def __init__(self, path: Path, cap: int):
        self.path, self.cap = Path(path), cap
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.count, self.calls = data["count"], data["calls"]
        else:
            self.count, self.calls = 0, []

    def take(self, key: str, seed, attempt_no: int) -> bool:
        """Spend one call; False, and nothing spent, at the cap."""
        if self.count >= self.cap:
            return False
        self.count += 1
        self.calls.append(
            {"record": key, "pass": seed, "attempt": attempt_no, "at": _now()}
        )
        _write_atomic(
            self.path, dump({"count": self.count, "cap": self.cap, "calls": self.calls})
        )
        return True


def _write_record(gdir: Path, key: str, meta: dict) -> None:
    last = meta["attempts"][-1]["stdout"] if meta["attempts"] else ""
    _write_atomic(gdir / f"{key}.stdout", last)
    _write_atomic(gdir / f"{key}.meta.json", dump(meta))


def run_record(
    spec: dict, old, counter: Counter, argv, cfg, gdir, sleep, runner, smoke
):
    """Attempts one (problem, pass) record. Returns (meta, status), status one of
    "done", "cap", "smoke_failed"."""
    meta = old or {
        "problem": spec["problem"], "pass_seed": spec["seed"], "model": cfg["model"],
        "prompt_sha256": spec["sha"], "n_answers": spec["n"], "attempts": [], "waits": [],
        "final": None, "parsed": None,
    }  # fmt: skip
    while True:
        n = len(meta["attempts"]) + 1
        if not counter.take(spec["key"], spec["seed"], n):
            _write_record(gdir, spec["key"], meta)
            return meta, "cap"
        rec = attempt(
            argv, spec["text"], cfg["timeout_s"], cfg["limit_phrases"], runner
        )
        rec["prompt_sha256"] = spec["sha"]
        meta["attempts"].append(rec)
        if not rec["failed"]:
            meta["final"] = "ok"
            meta["parsed"] = (
                checker().parse_grouping(rec["stdout"], spec["n"]) is not None
            )
            _write_record(gdir, spec["key"], meta)
            return meta, "done"
        if smoke and not rec["limit_hit"]:
            meta["smoke_failure"] = True
            _write_record(gdir, spec["key"], meta)
            return meta, "smoke_failed"
        if n >= cfg["max_attempts"]:
            meta["final"] = "transport_failure"
            _write_record(gdir, spec["key"], meta)
            return meta, "done"
        wait = cfg["retry_waits_s"][n - 1]
        meta["waits"].append(wait)
        _write_record(gdir, spec["key"], meta)
        sleep(wait)


def cmd_group(paths: Paths, smoke=False, limit=None, binary="claude", sleep=time.sleep,
              say=print, runner=None) -> int:  # fmt: skip
    out = Path(paths.out_dir)
    if (out / "result.json").exists():
        raise Refusal("result.json exists; grouping is closed")
    inp_path = out / "inputs-sha256.json"
    if not inp_path.is_file():
        raise Refusal("inputs-sha256.json is absent; run prepare first")
    op = Opener(paths.root)
    preflight(paths, op)
    cfg = load_config(paths, op)
    lock = out / "group.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise Refusal(
            "group.lock exists; another grouping process is running"
        ) from None
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        return _group_locked(paths, op, cfg, smoke, limit, binary, sleep, say, runner)
    finally:
        lock.unlink(missing_ok=True)
        op.write_log(out)


def _group_locked(paths, op, cfg, smoke, limit, binary, sleep, say, runner) -> int:
    out = Path(paths.out_dir)
    gdir = out / "grouping"
    inputs = json.loads(op.read_text(out / "inputs-sha256.json"))
    pop, texts, _, _, _ = load_answers(paths, op)
    built = build_inputs(paths, op, cfg, pop, texts)
    if {b["key"] for b in built} != set(inputs["grouping"]):
        raise Refusal("the rebuilt inputs do not match inputs-sha256.json's records")
    for b in built:
        if inputs["grouping"][b["key"]]["prompt_sha256"] != b["sha"]:
            raise Refusal(
                f"{b['key']}: the rebuilt prompt no longer hashes as recorded"
            )
        stored = json.loads(op.read_text(gdir / f"{b['key']}.numbering.json"))
        if stored != {str(i): r for i, r in b["numbering"].items()}:
            raise Refusal(f"{b['key']}: the numbering differs from the recorded one")
    order = [b for seed in cfg["pass_seeds"] for b in built if b["seed"] == seed]
    if smoke:
        order = order[:1]
    counter = Counter(out / "invocations.json", cfg["max_calls"])
    argv = grouping_argv(binary, cfg["model"])
    done = 0
    for spec in order:
        mp = gdir / f"{spec['key']}.meta.json"
        old = json.loads(op.read_text(mp)) if mp.is_file() else None
        if old is not None and old.get("final"):
            say(
                f"conf-screen group: {spec['key']} already final ({old['final']}), skipped"
            )
            continue
        if limit is not None and done >= limit:
            return 3
        meta, status = run_record(
            spec, old, counter, argv, cfg, gdir, sleep, runner, smoke
        )
        say(f"conf-screen group: {spec['key']} attempts {len(meta['attempts'])} final "
            f"{meta['final']} parsed {meta['parsed']} calls {counter.count}/{counter.cap}")  # fmt: skip
        if status == "cap":
            say(
                "conf-screen group: the call cap is reached; unfinished records stay unfinished"
            )
            return 5
        if status == "smoke_failed":
            return 4
        done += 1
    return 0


# ---------------------------------------------------------------------------
# The scoring run (one shot)
# ---------------------------------------------------------------------------

EVAL_PATH = REPO_ROOT / "scripts" / "conf-eval.py"
BAND_WORDS = ("HIGH", "MEDIUM", "LOW")
_BAND_LINE = "**Band (from §6):**"
_LOWERED = re.compile(r"section 6 band lowered from (HIGH|MEDIUM|LOW)\b")
UNINFORMATIVE = "uninformative at this sample size"
CANNOT_RAISE = "C1 can only lower a band, so it cannot raise the agent's HIGH coverage."
C2_LABEL = "exploratory: no band, no verdict"
C3_LABEL = (
    "biased subset: reviewers raised no objection on these runs; supports no claim"
)
ARMS_NOTE = (
    "Siblings of a problem can come from different benchmark arms (baseline, "
    "recommendation arms, reviewer on)."
)
OUTPUT_FILES = ("result.json", "scores.jsonl", "tables.md")


def conf_eval():
    if "eval" not in _MODS:
        _MODS["eval"] = _load_module("conf_eval", EVAL_PATH)
    return _MODS["eval"]


def _js(x):
    """JSON form: Fractions as value and exact string, floats rounded to 6 places."""
    if isinstance(x, Fraction):
        return {"value": round(float(x), 6), "exact": f"{x.numerator}/{x.denominator}"}
    if isinstance(x, bool) or x is None or isinstance(x, (int, str)):
        return x
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {str(k): _js(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_js(v) for v in x]
    raise TypeError(f"not serialisable: {type(x).__name__}")


def band_line(text: str):
    """The band word of the first `**Band (from §6):**` line, or None."""
    for ln in text.splitlines():
        if ln.startswith(_BAND_LINE):
            m = checker().BAND_TOKEN.search(ln[len(_BAND_LINE) :])
            return m.group(1) if m else None
    return None


def words_usability(rows, key, const) -> dict:
    """conf-eval's usability with band values written as words, plus the verdict."""
    u = conf_eval().usability(rows, key, const)
    words = {const[w]: w for w in BAND_WORDS}
    out = dict(u)
    out["band_counts"] = {words[v]: n for v, n in sorted(u["band_counts"].items())}
    out["verdict"] = "not degenerate" if u["usable"] else "degenerate"
    return out


def _distribution(rows, key, const) -> dict:
    return {w: sum(1 for r in rows if r["scores"][key] == const[w]) for w in BAND_WORDS}


def stats_block(rows, key, const) -> dict:
    ce = conf_eval()
    correct = [r["correct"] for r in rows]
    score = [r["scores"][key] for r in rows]
    probs = {r["problem"] for r in rows}
    return {
        "n": len(rows),
        "n_correct": sum(correct),
        "n_wrong": len(rows) - sum(correct),
        "n_problems": len(probs),
        "n_wrong_problems": len({r["problem"] for r in rows if r["correct"] == 0}),
        "band_distribution": _distribution(rows, key, const),
        "band_outcome": ce.band_outcome_table(rows, key, const),
        "band_rates_run": ce.band_rates(rows, key, const["cp_level"], "run", const),
        "band_rates_problem": ce.band_rates(
            rows, key, const["cp_level"], "problem", const
        ),
        "risk_coverage": ce.risk_coverage(rows, key, const),
        "within_problem_auroc": ce.within_problem_auroc(rows, key, const),
        "auroc": ce.auroc(correct, score, const["tie_weight"]),
        "auroc_exact": ce.auroc_exact(correct, score, const["tie_weight"]),
    }


def _nearest(sorted_vals, q):
    return sorted_vals[max(0, math.ceil(len(sorted_vals) * q) - 1)]


def _grouping_state(paths: Paths, op: Opener, key: str, at_cap: bool):
    """(status, run_id -> group index or None, numbering)."""
    gdir = Path(paths.out_dir) / "grouping"
    numbering = json.loads(op.read_text(gdir / f"{key}.numbering.json"))
    mp = gdir / f"{key}.meta.json"
    meta = json.loads(op.read_text(mp)) if mp.is_file() else None
    if meta is None or not meta.get("final"):
        return ("unfinished_at_cap" if at_cap else "unfinished"), None, numbering
    if meta["final"] != "ok":
        return meta["final"], None, numbering
    groups = checker().parse_grouping(meta["attempts"][-1]["stdout"], len(numbering))
    if groups is None:
        return "unparseable", None, numbering
    member = {numbering[str(n)]: gi for gi, g in enumerate(groups) for n in g}
    return "parsed", member, numbering


def c1_for_run(rid, b0, member, pool, readable, ks, const) -> dict:
    """agreement and band at each k; a k with fewer readable siblings maps to None."""
    ce = conf_eval()
    out = {}
    for k in ks:
        sibs = select_siblings(rid, pool, readable, k)
        if len(sibs) < k:
            out[k] = None
            continue
        a = ce.c1_agreement(member.get(rid), [member.get(s) for s in sibs])
        out[k] = (a, ce.c1_band(b0, a, const))
    return out


def _handcheck_table(text: str) -> dict:
    out = {}
    for ln in text.splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if ln.startswith("| ") and len(cells) == 5 and "/" in cells[0]:
            out[cells[0]] = {
                "b0": cells[1],
                "c1": cells[2],
                "c2_proxy": cells[3],
                "c3": cells[4],
            }
    return out


def cmd_score(paths: Paths, count_fn=None, say=print) -> int:
    out = Path(paths.out_dir)
    present = [n for n in OUTPUT_FILES if (out / n).exists()]
    if present:
        raise Refusal(f"{present} already exist; the scoring run happens once")
    if (out / "group.lock").exists():
        raise Refusal("group.lock exists; a grouping process is running")
    ck, ce = checker(), conf_eval()
    op = Opener(paths.root)
    preflight(paths, op)
    cfg = load_config(paths, op)
    rows_bytes = Path(
        paths.rows
    ).read_bytes()  # the label read, inside the scoring run only
    lv = ck.locked_values(op.read_text(paths.v923_doc))
    if lv.get("BASELINE_ROWS_SHA256") != sha256_bytes(rows_bytes):
        raise Refusal("baseline-rows.json does not hash to BASELINE_ROWS_SHA256")
    counts = (count_fn or paths.counts)()
    want = locked_c3_counts(cfg)
    if counts != want:
        raise Refusal(f"C3 counts recomputed {counts} differ from the locked {want}")
    inp_path = out / "inputs-sha256.json"
    if not inp_path.is_file():
        raise Refusal("inputs-sha256.json is absent")
    inp_bytes = op.read_bytes(inp_path)
    inputs = json.loads(inp_bytes)
    inv_path = out / "invocations.json"
    inv = json.loads(op.read_text(inv_path)) if inv_path.is_file() else {"count": 0}
    at_cap = inv["count"] >= cfg["max_calls"]
    pop, texts, _runs, drops_in, runs_root = load_answers(paths, op)
    built = build_inputs(paths, op, cfg, pop, texts)
    if {b["key"] for b in built} != set(inputs["grouping"]):
        raise Refusal("the rebuilt inputs do not match inputs-sha256.json's records")
    for b in built:
        if inputs["grouping"][b["key"]]["prompt_sha256"] != b["sha"]:
            raise Refusal(
                f"{b['key']}: the rebuilt prompt no longer hashes as recorded"
            )
    states = {}
    for b in built:
        states[b["key"]] = _grouping_state(paths, op, b["key"], at_cap)
        if states[b["key"]][0] == "unfinished":
            raise Refusal(f"{b['key']} is unfinished and the call cap is not reached")
    rev_now = reviewer_files(pop, runs_root, op)
    rev_mismatch = sorted(
        r
        for r in set(inputs["reviewer_files"]) | set(rev_now)
        if inputs["reviewer_files"].get(r) != rev_now.get(r)
    )

    const = ce.load_constants(paths.prereg)
    pre = json.loads(op.read_text(paths.prereg))
    label_value = pre["label"]["stored_correct_when_answer_correct_equals"]
    seeds = cfg["pass_seeds"]
    ks = sorted(pre["c1"]["secondary_sibling_counts"] + [pre["c1"]["siblings"]])
    k_main = pre["c1"]["siblings"]
    by_id = {r["run_id"]: r for r in json.loads(rows_bytes)["rows"]}
    pop_set = set(pop)
    defects: list[str] = []
    drops = {
        "no_summary": sorted(set(by_id) - pop_set),
        "no_row": sorted(pop_set - set(by_id)),
        "not_in_manifest": drops_in["not_in_manifest"],
        "manifest_mismatch": drops_in["manifest_mismatch"],
        "no_answer": drops_in["no_answer"],
        "c1_problem_excluded": {},
        "c1_problem_excluded_p2": {},
        "fewer_than_k": {str(k): [] for k in ks},
        "unfinished_at_cap": sorted(
            k for k, s in states.items() if s[0] == "unfinished_at_cap"
        ),
        "b0_fallback": [],
        "c3_not_established": [],
        "c3_no_record": [],
        "c3_record_error": [],
        "c3_reviewer_file_mismatch": [],
        "c2_no_reachable_inputs": [],
    }
    for r in drops["no_row"]:
        defects.append(f"{r} has a ledger but no baseline row")
    scored = [r for r in pop if r in by_id]
    members, readable = {}, {}
    for b in built:
        status, member, numbering = states[b["key"]]
        members[(b["problem"], b["seed"])] = (status, member)
        readable[b["problem"]] = set(numbering.values())
    for (prob, seed), (status, _) in sorted(members.items()):
        if status != "parsed":
            key = (
                "c1_problem_excluded" if seed == seeds[0] else "c1_problem_excluded_p2"
            )
            drops[key][prob] = status

    records = []
    for rid in scored:
        row = by_id[rid]
        prob = row["problem"]
        correct = 1 if row["answer_correct"] == label_value else 0
        if "correct" in row and float(row["correct"]) != float(correct):
            defects.append(
                f"{rid}: the row's correct field {row['correct']} disagrees with answer_correct {row['answer_correct']}"
            )
        if row.get("band") not in BAND_WORDS:
            defects.append(f"{rid}: the row band {row.get('band')!r} is not a band")
            continue
        if row.get("band_source") != "answer":
            drops["b0_fallback"].append(rid)
        b0, b0_source, c3, c3_reason, b0_note = (
            const[row["band"]],
            "row_band",
            None,
            None,
            None,
        )
        if row.get("review") is True:
            d = Path(runs_root) / rid / ".first-principles"
            recs = sorted(d.glob("independent-review-*.json"))
            b0_source = "delivered_not_established"
            if not recs:
                c3_reason = "c3_no_record"
            elif rid in rev_mismatch:
                c3_reason = "c3_reviewer_file_mismatch"
            else:
                if len(recs) > 1:
                    defects.append(
                        f"{rid}: {len(recs)} reviewer records; the last is used"
                    )
                rec = json.loads(op.read_text(recs[-1]))
                cands = ([texts[rid]] if rid in texts else []) + [
                    op.read_text(f) for f in sorted(d.glob("analysis-*.md"))
                ]
                match = next(
                    (t for t in cands if _text_sha_of(t) == rec.get("analysis_sha256")),
                    None,
                )
                lowered = [
                    m.group(1)
                    for n in (rec.get("enforced") or [])
                    for m in [_LOWERED.search(n)]
                    if m
                ]
                pre_band = band_line(match) if match is not None else None
                if pre_band is not None:
                    b0, b0_source = const[pre_band], "prereview_hash"
                    if pre_band != row["band"]:
                        b0_note = f"pre-review band {pre_band}, delivered row band {row['band']}"
                elif lowered:
                    b0, b0_source = const[lowered[0]], "enforced_note"
                if b0_source == "delivered_not_established":
                    c3_reason = "c3_not_established"
                elif (rec.get("aggregate") or {}).get("error"):
                    c3_reason = "c3_record_error"
                else:
                    panel = (rec.get("aggregate") or {}).get("band")
                    if panel in BAND_WORDS:
                        c3 = ce.c3_band(b0, const[panel])
                    else:
                        c3_reason = "c3_record_error"
                        defects.append(f"{rid}: panel band {panel!r} is not a band")
            if c3_reason:
                drops[c3_reason].append(rid)
        rec_out = {"run_id": rid, "problem": prob, "arm": row.get("arm"), "set": row.get("set"),
                   "correct": correct, "b0": b0, "b0_source": b0_source, "b0_note": b0_note,
                   "c3": c3, "excluded": []}  # fmt: skip
        if c3_reason:
            rec_out["excluded"].append(c3_reason)
        for seed, sfx in ((seeds[0], ""), (seeds[1], "_p2")):
            status, member = members[(prob, seed)]
            reason = None
            if status != "parsed":
                reason = f"grouping_{status}"
            elif rid not in readable[prob]:
                reason = (
                    "manifest_mismatch"
                    if rid in drops_in["manifest_mismatch"]
                    else (
                        "not_in_manifest"
                        if rid in drops_in["not_in_manifest"]
                        else "no_answer"
                    )
                )
            vals = (
                {}
                if reason
                else c1_for_run(rid, b0, member, pop, readable[prob], ks, const)
            )
            for k in ks:
                v = vals.get(k)
                rec_out[f"a_k{k}{sfx}"] = v[0] if v else None
                rec_out[f"c1_k{k}{sfx}"] = v[1] if v else None
                if not reason and v is None and not sfx:
                    drops["fewer_than_k"][str(k)].append(rid)
            if reason and not sfx:
                rec_out["excluded"].append(reason)
        ledger = json.loads(
            op.read_text(Path(paths.ledger_dir) / (rid.replace("/", "__") + ".json"))
        )
        grades = [
            ce.c2_grade(x["kind"], x["type"], const)
            for x in packet().reachable_inputs(ledger)
        ]
        rec_out["c2_score"] = ce.c2_exploratory_score(grades, const)
        rec_out["c2_has_low"] = any(g == const["LOW"] for g in grades)
        if rec_out["c2_score"] is None:
            drops["c2_no_reachable_inputs"].append(rid)
        records.append(rec_out)

    def rows_for(keys):
        return [{"problem": r["problem"], "correct": r["correct"],
                 "scores": {k: r[k] for k in keys}}
                for r in records if all(r[k] is not None for k in keys)]  # fmt: skip

    result: dict = {
        "label": "exploratory free screen; computed once",
        "defects": defects,
    }
    b0_rows = rows_for(["b0"])
    b0_block = stats_block(b0_rows, "b0", const)
    b0_block["usability"] = words_usability(b0_rows, "b0", const)
    b0_block["source_counts"] = {
        s: sum(1 for r in records if r["b0_source"] == s)
        for s in sorted({r["b0_source"] for r in records})
    }
    result["b0"] = b0_block
    c1 = {}
    for k in ks:
        rows_k = rows_for(["b0", f"c1_k{k}", f"a_k{k}"])
        blk = stats_block(rows_k, f"c1_k{k}", const)
        blk["usability"] = words_usability(rows_k, f"c1_k{k}", const)
        blk["baseline_same_runs"] = {
            kk: v
            for kk, v in stats_block(rows_k, "b0", const).items()
            if kk
            in (
                "auroc",
                "auroc_exact",
                "within_problem_auroc",
                "risk_coverage",
                "band_distribution",
            )
        }
        ca = [r["correct"] for r in rows_k]
        blk["auroc_agreement"] = ce.auroc_exact(
            ca, [r["scores"][f"a_k{k}"] for r in rows_k], const["tie_weight"]
        )
        if k == k_main:
            bd = (
                ce.bootstrap_diff(rows_k, f"c1_k{k}", "b0", const=const)
                if rows_k
                else None
            )
            blk["primary_interval"] = {"label": UNINFORMATIVE, "bootstrap_diff": bd}
        c1[str(k)] = blk
    cheapest = None
    for k in ks:
        a, z = c1[str(k)]["auroc"], c1[str(k)]["baseline_same_runs"]["auroc"]
        if a is not None and z is not None and a > z:
            cheapest = k
            break
    result["c1"] = c1
    result["c1_cheapest_k"] = {"k": cheapest, "rule": pre["c1"]["cheapest_count_rule"]}
    result["c1_cannot_raise_high"] = CANNOT_RAISE
    both = [
        p
        for p in sorted(readable)
        if members[(p, seeds[0])][0] == "parsed"
        and members[(p, seeds[1])][0] == "parsed"
    ]

    def partition(p, seed):
        m = members[(p, seed)][1]
        return sorted(sorted(r for r in m if m[r] == g) for g in set(m.values()))

    same_p = sum(1 for p in both if partition(p, seeds[0]) == partition(p, seeds[1]))
    pair = [
        r
        for r in records
        if r[f"c1_k{k_main}"] is not None and r[f"c1_k{k_main}_p2"] is not None
    ]
    same_r = sum(1 for r in pair if r[f"c1_k{k_main}"] == r[f"c1_k{k_main}_p2"])
    result["c1_stability"] = {
        "problems_both_parsed": len(both), "problems_identical_partition": same_p,
        "problems_identical_share": Fraction(same_p, len(both)) if both else None,
        "runs_both_banded": len(pair), "runs_equal_band": same_r,
        "runs_equal_share": Fraction(same_r, len(pair)) if pair else None,
    }  # fmt: skip
    vals = sorted(r["c2_score"] for r in records if r["c2_score"] is not None)
    hist = [0] * 10
    for v in vals:
        hist[min(9, int(v * 10))] += 1
    result["c2_exploratory"] = {
        "label": C2_LABEL, "n": len(vals),
        "n_no_reachable_inputs": len(drops["c2_no_reachable_inputs"]),
        "min": vals[0] if vals else None,
        "q1": _nearest(vals, Fraction(1, 4)) if vals else None,
        "median": _nearest(vals, Fraction(1, 2)) if vals else None,
        "q3": _nearest(vals, Fraction(3, 4)) if vals else None,
        "max": vals[-1] if vals else None,
        "histogram": [{"bin": f"{i / 10:.1f}-{(i + 1) / 10:.1f}", "runs": n} for i, n in enumerate(hist)],
    }  # fmt: skip
    c3_rows = rows_for(["b0", "c3"])
    c3blk = {
        kk: v
        for kk, v in stats_block(c3_rows, "c3", const).items()
        if kk != "risk_coverage"
    }
    c3blk.update({
        "label": C3_LABEL, "counts_recomputed": counts, "counts_locked": want,
        "counts_equal": counts == want, "n_measurable": len(c3_rows),
        "auroc_undefined_reason": None if c3blk["auroc"] is not None else "one outcome class is empty",
        "lowered_count": sum(1 for r in c3_rows if r["scores"]["c3"] < r["scores"]["b0"]),
        "review_on_rows": sum(1 for r in scored if by_id[r].get("review") is True),
    })  # fmt: skip
    result["c3_descriptive"] = c3blk
    hc = _handcheck_table(op.read_text(paths.handcheck))
    words = {const[w]: w for w in BAND_WORDS}
    by_run = {r["run_id"]: r for r in records}
    hc_out, mism = {}, []
    for rid, t in sorted(hc.items()):
        r = by_run.get(rid)
        c1w = (
            words.get(r[f"c1_k{k_main}"])
            if r and r[f"c1_k{k_main}"] is not None
            else None
        )
        has_low = r["c2_has_low"] if r else None
        hc_out[rid] = {"handcheck_c1": t["c1"], "haiku_c1": c1w,
                       "handcheck_c2_proxy": t["c2_proxy"], "reachable_low_input": has_low,
                       "c1_match": c1w == t["c1"],
                       "c2_match": has_low == (t["c2_proxy"] == "LOW")}  # fmt: skip
        if not (hc_out[rid]["c1_match"] and hc_out[rid]["c2_match"]):
            mism.append(rid)
    result["handcheck_consistency"] = {"runs": hc_out, "mismatches": mism}
    arms = {}
    for r in records:
        arms.setdefault(r["problem"], set()).add(r["arm"])
    result["arms_note"] = {
        "note": ARMS_NOTE,
        "arms_per_problem": {p: sorted(a) for p, a in sorted(arms.items())},
    }
    result["drops"] = drops
    result["drop_counts"] = (
        {
            k: (len(v) if isinstance(v, (list, dict)) else v)
            for k, v in drops.items()
            if k != "fewer_than_k"
        }
        | {f"fewer_than_k_{k}": len(v) for k, v in drops["fewer_than_k"].items()}
        | {
            "c1_runs_in_excluded_problems": sum(
                1
                for r in records
                if any(e.startswith("grouping_") for e in r["excluded"])
            )
        }
    )
    result["populations"] = {
        "rows": len(by_id),
        "scored": len(records),
        "ledgers": len(pop),
    }
    result["inputs"] = {
        "baseline_rows_sha256": sha256_bytes(rows_bytes),
        "prereg_json_sha256": sha256_bytes(Path(paths.prereg).read_bytes()),
        "grouping_prompt_sha256": sha256_bytes(Path(paths.prompt).read_bytes()),
        "inputs_sha256_json_sha256": sha256_bytes(inp_bytes),
        "invocations": inv["count"], "cap": cfg["max_calls"],
        "grouping_stdout_sha256": {
            b["key"]: sha256_bytes((Path(paths.out_dir) / "grouping" / f"{b['key']}.stdout").read_bytes())
            for b in built if (Path(paths.out_dir) / "grouping" / f"{b['key']}.stdout").is_file()
        },
    }  # fmt: skip
    result_js = _js(result)
    scores_text = "".join(
        json.dumps(_js(r), sort_keys=True, ensure_ascii=False) + "\n" for r in records
    )
    _write_atomic(out / "scores.jsonl", scores_text)
    _write_atomic(out / "tables.md", render_tables(result_js))
    _write_atomic(out / "result.json", dump(result_js))
    say(
        f"conf-screen score: {len(records)} runs scored; C1 k={k_main} {c1[str(k_main)]['usability']['verdict']}"
    )
    return 0


def _text_sha_of(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def _fmt(v) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, dict) and "value" in v:
        return repr(v["value"])
    if isinstance(v, float):
        return repr(v)
    return str(v)


def _ci(rate: dict) -> str:
    return (
        "n/a"
        if rate["ci"] is None
        else f"{_fmt(rate['ci'][0])} to {_fmt(rate['ci'][1])}"
    )


def render_tables(result: dict) -> str:
    """Markdown tables rendered only from result.json's content."""
    out = []

    def run_table(title, blk):
        out.append(f"### {title}\n")
        out.append(
            "| Band | Correct | Wrong | Correct rate | Clopper-Pearson interval |"
        )
        out.append("|---|---|---|---|---|")
        for w in BAND_WORDS:
            bo, br = blk["band_outcome"][w], blk["band_rates_run"][w]
            out.append(
                f"| {w} | {bo['correct']} | {bo['wrong']} | {_fmt(br['rate'])} | {_ci(br)} |"
            )
        out.append("")

    def problem_table(title, blk):
        out.append(f"### {title}\n")
        out.append(
            "| Band | Problems | All runs correct | Rate | Clopper-Pearson interval |"
        )
        out.append("|---|---|---|---|---|")
        for w in BAND_WORDS:
            br = blk["band_rates_problem"][w]
            out.append(
                f"| {w} | {br['n']} | {br['x']} | {_fmt(br['rate'])} | {_ci(br)} |"
            )
        out.append("")

    run_table("B0, the agent's own band, run level", result["b0"])
    problem_table("B0, problem level", result["b0"])
    out.append("### C1 by sibling count\n")
    out.append(
        "| Siblings | Runs | Bands used | Usability | AUROC of C1 | AUROC of B0 on the same runs |"
    )
    out.append("|---|---|---|---|---|---|")
    for k, blk in sorted(result["c1"].items()):
        out.append(
            f"| {k} | {blk['n']} | {blk['usability']['bands_used']} | {blk['usability']['verdict']} "
            f"| {_fmt(blk['auroc'])} | {_fmt(blk['baseline_same_runs']['auroc'])} |"
        )
    out.append("")
    kmax = max(result["c1"], key=int)
    run_table(f"C1 with {kmax} siblings, run level", result["c1"][kmax])
    problem_table(f"C1 with {kmax} siblings, problem level", result["c1"][kmax])
    run_table(
        "C3 on the measurable reviewer-on runs (biased subset), run level",
        result["c3_descriptive"],
    )
    out.append("### C2 exploratory score (share of reachable inputs graded HIGH)\n")
    out.append("| Score bin | Runs |")
    out.append("|---|---|")
    for h in result["c2_exploratory"]["histogram"]:
        out.append(f"| {h['bin']} | {h['runs']} |")
    out.append("")
    out.append("### Drops\n")
    out.append("| Reason | Count |")
    out.append("|---|---|")
    for k, n in sorted(result["drop_counts"].items()):
        out.append(f"| {k} | {n} |")
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Self-test: synthetic tree and a stub `claude` that never reaches a model
# ---------------------------------------------------------------------------

_STUB = r"""#!{python}
import hashlib, json, os, re, sys, time
here = os.path.dirname(os.path.abspath(__file__))
data = sys.stdin.read()
cfg = json.load(open(os.path.join(here, "mode.json")))
sp = os.path.join(here, "state.json")
st = json.load(open(sp)) if os.path.exists(sp) else {{"calls": 0, "log": []}}
inv = cfg.get("counter")
seen = json.load(open(inv))["count"] if inv and os.path.exists(inv) else None
n = st["calls"]
st["calls"] = n + 1
st["log"].append({{"argv": sys.argv[1:], "seen": seen,
                  "stdin_sha256": hashlib.sha256(data.encode("utf-8")).hexdigest()}})
json.dump(st, open(sp, "w"))
modes = cfg["modes"]
m = modes[min(n, len(modes) - 1)]
time.sleep(m.get("sleep", 0))
if m.get("group") or m.get("group_alt"):
    label = "Alt" if m.get("group_alt") else "Final"
    parts = re.split(r"^Answer (\d+):\n", data, flags=re.M)
    groups = {{}}
    for i in range(1, len(parts) - 1, 2):
        tok = re.search(r"^" + label + r": (\S+)", parts[i + 1], re.M)
        groups.setdefault(tok.group(1) if tok else "none" + parts[i], []).append(int(parts[i]))
    sys.stdout.write("".join("G%d: %s\n" % (j, ", ".join(map(str, g)))
                             for j, g in enumerate(groups.values(), 1)))
else:
    sys.stdout.write(m.get("stdout", ""))
sys.exit(m.get("exit", 0))
"""


class _Stub:
    def __init__(self, tmp: Path, modes: list[dict], counter: Path | None = None):
        self.dir = Path(tempfile.mkdtemp(dir=tmp))
        self.bin = self.dir / "claude"
        self.bin.write_text(_STUB.format(python=sys.executable))
        self.bin.chmod(0o755)
        (self.dir / "mode.json").write_text(
            json.dumps({"modes": modes, "counter": str(counter) if counter else None})
        )

    def state(self) -> dict:
        fp = self.dir / "state.json"
        return json.loads(fp.read_text()) if fp.is_file() else {"calls": 0, "log": []}


# problem -> [(arm, final token or None for no Answer section, delivered band,
#              answer_correct, reviewer on)]
_SYN = {
    "p-alpha": [("arm1", "T1", "HIGH", 1.0, False), ("arm2", "T1", "HIGH", 1.0, False),
                ("arm3", "T2", "HIGH", 0.0, False), ("arm4", "T1", "MEDIUM", 1.0, False),
                ("arm5", "T1", "HIGH", 1.0, False)],
    "p-beta": [("arm1", "T1", "HIGH", 1.0, True), ("arm2", "T2", "MEDIUM", 1.0, True),
               ("arm3", "T2", "LOW", 0.0, False), ("arm4", "T3", "MEDIUM", 0.5, False),
               ("arm5", "T1", "HIGH", 1.0, False)],
    "p-gamma": [("arm1", "T1", "MEDIUM", 1.0, True), ("arm2", "T1", "HIGH", 1.0, False),
                ("arm3", None, "MEDIUM", 1.0, False), ("arm4", "T1", "HIGH", 1.0, True),
                ("arm5", "T2", "HIGH", 0.0, False), ("arm6", "T1", "MEDIUM", 1.0, False)],
}  # fmt: skip
# A second token the stub groups by on its "group_alt" replies.
_SYN_ALT = {"arm1/p-gamma": "A1", "arm2/p-gamma": "A2", "arm4/p-gamma": "A1",
            "arm5/p-gamma": "A2", "arm6/p-gamma": "A1"}  # fmt: skip
_SYN_NO_LEDGER = ("arm9/p-beta", "HIGH", 1.0)
_SYN_MISMATCH = ("arm5/p-alpha",)
_SYN_KEYS = {
    "p-alpha": {"expected": "ZEBRA-KEY-ALPHA-ONLY-IN-KEY", "tolerance": 0.1},
    "p-beta": {"expected": "QUOKKA-KEY-BETA-ONLY-IN-KEY"},
    "p-gamma": {"expected": "NARWHAL-KEY-GAMMA-ONLY-IN-KEY"},
}
_SYN_LABEL = {"answer_correct": 1.0, "rationale": "SYNTHETIC-LABEL-RATIONALE-ONLY"}
# Stub replies in call order: pass 1 of p-alpha, p-beta, p-gamma, then pass 2.
_SYN_SCORE_MODES = [{"group": True}, {"stdout": "The answers mostly agree.\n"},
                    {"group": True}, {"group": True}, {"group": True}, {"group_alt": True}]  # fmt: skip
_SYN_HANDCHECK = (
    "# Hand-check\n\n| Run | B0 | C1 | C2 proxy | C3 |\n|---|---|---|---|---|\n"
    "| arm1/p-gamma | HIGH | MEDIUM | LOW | unmeasured |\n"
    "| arm5/p-gamma | HIGH | LOW | LOW | unmeasured |\n"
)


def _syn_analysis(token, band: str, i: int, alt: str | None = None) -> str:
    head = "# Analysis\n\n## 1. Problem\nThe question asks for one figure.\n\n"
    tail = (
        "\n## 6. Conclusion\n**Confidence:** LOW\nThe conclusion restates the figure.\n"
    )
    if token is None:
        return head + "## 4. Evidence\nNo answer section was written.\n" + tail
    return (head + f"## Answer\n\n**Band (from §6):** {band}\n"
            f"The figure is about {10 + i} units, with MEDIUM spread.\nFinal: {token}\n"
            f"Alt: {alt or token}\n**Confidence:** {band}\n" + tail)  # fmt: skip


def _syn_ledger(rid: str) -> dict:
    if rid == "arm2/p-alpha":
        return {"inputs": {}, "chains": {}, "conclusion": {"rests_on": []}}
    cites = ["GT-1"] if rid == "arm1/p-alpha" else ["GT-1", "A-1"]
    return {"inputs": {"GT-1": {"kind": "read_at_source"},
                       "A-1": {"kind": "assumption", "type": "untested belief"}},
            "chains": {"C1": {"cites": cites, "steps": []}},
            "conclusion": {"rests_on": ["C1"]}}  # fmt: skip


def _text_sha(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def _syn_tree(base: Path, config_overrides=None, count_fn=None):
    """A synthetic stored-runs tree; returns (Paths, fixture)."""
    base.mkdir(parents=True, exist_ok=True)
    runs = base / "runs"
    texts, entries, rows = {}, [], []
    i = 0
    for prob, arms in _SYN.items():
        for arm, token, band, ac, review in arms:
            i += 1
            rid = f"{arm}/{prob}"
            d = runs / arm / prob
            d.mkdir(parents=True, exist_ok=True)
            text = _syn_analysis(token, band, i, _SYN_ALT.get(rid))
            (d / "analysis.md").write_text(text, encoding="utf-8")
            (d / "score.json").write_text(json.dumps(_SYN_LABEL))
            texts[rid] = text
            sha = _text_sha(text)
            if rid in _SYN_MISMATCH:
                sha = sha256_bytes(b"something else")
            entries.append({"run_id": rid, "files": {"analysis.md": {
                "path": f"{arm}/{prob}/analysis.md", "sha256": sha}}})  # fmt: skip
            rows.append({"run_id": rid, "problem": prob, "arm": arm, "set": "synthetic",
                         "band": band, "band_source": "answer", "answer_correct": ac,
                         "correct": 1 if ac == 1.0 else 0, "review": review,
                         "capped": False, "author_model": "synthetic"})  # fmt: skip
    nl, nb, nac = _SYN_NO_LEDGER
    rows.append({"run_id": nl, "problem": nl.split("/")[1], "arm": nl.split("/")[0],
                 "set": "synthetic", "band": nb, "band_source": "answer",
                 "answer_correct": nac, "correct": 1, "review": False, "capped": False,
                 "author_model": "synthetic"})  # fmt: skip
    records = {
        "arm1/p-beta": {"analysis_sha256": "0" * 64, "aggregate": {"band": "MEDIUM"},
                        "enforced": []},
        "arm2/p-beta": {"analysis_sha256": _text_sha(texts["arm2/p-beta"]),
                        "aggregate": {"band": "LOW"}, "enforced": []},
        "arm1/p-gamma": {"analysis_sha256": "1" * 64, "aggregate": {"band": "MEDIUM"},
                         "enforced": ["section 6 band lowered from HIGH to MEDIUM"]},
        "arm4/p-gamma": {"analysis_sha256": _text_sha(texts["arm4/p-gamma"]),
                         "aggregate": {"band": None, "error": "reviewer failed"},
                         "enforced": []},
    }  # fmt: skip
    for rid, rec in records.items():
        fp = runs / rid / ".first-principles"
        fp.mkdir(parents=True)
        (fp / "independent-review-1.json").write_text(json.dumps(rec))
    (runs / "arm1" / "p-beta" / ".first-principles" / "analysis-1.md").write_text(
        texts["arm1/p-beta"]
    )
    ledgers = base / "ledgers"
    ledgers.mkdir()
    for rid in texts:
        (ledgers / (rid.replace("/", "__") + ".json")).write_text(
            json.dumps(_syn_ledger(rid))
        )
    rows_path = base / "baseline-rows.json"
    rows_path.write_text(json.dumps({"rows": rows}))
    (base / "judge-notes.json").write_text("{}")
    hc = base / "handcheck.md"
    hc.write_text(_SYN_HANDCHECK)
    manifest = base / "manifest.json"
    manifest.write_text(json.dumps({"runs_root": "runs", "runs": entries}))
    bench = base / "bench"
    bench.mkdir()
    pf = json.dumps([{"id": p, "key": k} for p, k in _SYN_KEYS.items()]).encode()
    (bench / "problems.json").write_bytes(pf)
    real_v923 = json.loads(
        (REPO_ROOT / "tests" / "confidence-ds" / "prereg.json").read_text()
    )
    v923p = base / "v923-prereg.json"
    v923p.write_text(json.dumps({"dryrun": {
        "rater": {"limit_phrases": real_v923["dryrun"]["rater"]["limit_phrases"]},
        "problem_files": {"problems": {"path": "bench/problems.json", "sha256": sha256_bytes(pf)}}}}))  # fmt: skip
    v923d = base / "v923-doc.md"
    v923d.write_text(
        f"```prereg\nBASELINE_ROWS_SHA256 = {sha256_bytes(rows_path.read_bytes())}\n"
        f"RUN_MANIFEST_SHA256 = {sha256_bytes(manifest.read_bytes())}\n```\n"
    )
    cfg = json.loads(CONFIG_PATH.read_text())
    cfg.update(config_overrides or {})
    cfgp = base / "screen-config.json"
    cfgp.write_text(json.dumps(cfg))
    out = base / "out"
    out.mkdir()
    real = Paths.real()
    locked = locked_c3_counts({"c3": json.loads(Path(real.prereg).read_text())["c3"]})
    paths = Paths(root=base, manifest=manifest, ledger_dir=ledgers, prereg=real.prereg,
                  prompt=real.prompt, doc=real.doc, v923_doc=v923d, v923_prereg=v923p,
                  config=cfgp, out_dir=out, rows=rows_path, handcheck=hc,
                  count_fn=count_fn or (lambda: dict(locked)))  # fmt: skip
    return paths, {"texts": texts, "run_ids": sorted(texts)}


def _quiet(*_a, **_k) -> None:
    return None


def _real_cfg() -> dict:
    return json.loads(CONFIG_PATH.read_text())


def _seeds() -> list:
    return list(
        json.loads(Path(checker().PREREG_PATH).read_text())["grouping"]["pass_seeds"]
    )


def _meta(paths: Paths, key: str) -> dict | None:
    fp = Path(paths.out_dir) / "grouping" / f"{key}.meta.json"
    return json.loads(fp.read_text()) if fp.is_file() else None


def _prepared(base: Path, **kw):
    paths, fx = _syn_tree(base, **kw)
    cmd_prepare(paths, say=_quiet)
    return paths, fx


def _p1(tmp: Path) -> list[str]:
    probs = []
    real = Paths.real(out_dir=tmp / "p1-out")
    try:
        preflight(real, Opener(REPO_ROOT))
    except Refusal as exc:
        probs.append(f"preflight refused the real locked files: {exc}")
    doc = Path(real.doc).read_text(encoding="utf-8")
    for key in (
        "PREREG_JSON_SHA256",
        "GROUPING_PROMPT_SHA256",
        "GROUPING_INPUT_SHA256",
    ):
        bad = tmp / f"p1-{key}.md"
        bad.write_text(
            re.sub(rf"^{key} = .*$", f"{key} = {'0' * 64}", doc, flags=re.MULTILINE)
        )
        try:
            preflight(dataclasses.replace(real, doc=bad), Opener(REPO_ROOT))
            probs.append(f"preflight accepted a zeroed {key}")
        except Refusal:
            pass
    bad_m = tmp / "p1-manifest.json"
    bad_m.write_bytes(Path(real.manifest).read_bytes() + b"\n")
    try:
        preflight(dataclasses.replace(real, manifest=bad_m), Opener(REPO_ROOT))
        probs.append(
            "preflight accepted a manifest that does not hash to RUN_MANIFEST_SHA256"
        )
    except Refusal:
        pass
    paths, _ = _syn_tree(tmp / "p1-c3", count_fn=lambda: {"records": 0})
    try:
        cmd_prepare(paths, say=_quiet)
        probs.append("prepare accepted C3 counts that differ from the locked ones")
    except Refusal:
        if any(Path(paths.out_dir).iterdir()):
            probs.append("prepare wrote output before refusing on the C3 counts")
    return probs


def _i1(tmp: Path) -> list[str]:
    probs = []
    paths, fx = _prepared(tmp / "i1")
    inp = json.loads((Path(paths.out_dir) / "inputs-sha256.json").read_text())
    prompt = Path(paths.prompt).read_text()
    ck = checker()
    min_len = _real_cfg()["isolation_min_len"]
    want_n = {"p-alpha": 4, "p-beta": 5, "p-gamma": 5}
    seeds = _seeds()
    if sorted(inp["grouping"]) != sorted(f"{p}.pass{s}" for p in _SYN for s in seeds):
        probs.append(f"input records {sorted(inp['grouping'])}")
        return probs
    for prob in _SYN:
        answers = {r: t for r, t in fx["texts"].items()
                   if r.endswith("/" + prob) and r not in _SYN_MISMATCH}  # fmt: skip
        for seed in seeds:
            text, numbering = ck.grouping_input(answers, seed, prompt)
            rec = inp["grouping"][f"{prob}.pass{seed}"]
            if rec["prompt_sha256"] != sha256_bytes(text.encode("utf-8")):
                probs.append(
                    f"{prob} pass {seed}: the built input differs from the independent reconstruction"
                )
            if rec["n_answers"] != want_n[prob]:
                probs.append(
                    f"{prob} pass {seed}: {rec['n_answers']} answers, expected {want_n[prob]}"
                )
            nf = Path(paths.out_dir) / "grouping" / f"{prob}.pass{seed}.numbering.json"
            if json.loads(nf.read_text()) != {str(i): r for i, r in numbering.items()}:
                probs.append(f"{prob} pass {seed}: numbering file differs")
            iso = isolation_check(text, list(answers.values()), fx["run_ids"],
                                  {"key": _SYN_KEYS[prob], "label": _SYN_LABEL}, min_len)  # fmt: skip
            if iso:
                probs.append(
                    f"{prob} pass {seed}: isolation findings on a clean input {iso}"
                )
            for s in ("Final: ", "[band removed]"):
                if s not in text:
                    probs.append(f"{prob} pass {seed}: {s!r} missing from the input")
    if inp["drops"] != {
        "not_in_manifest": [],
        "manifest_mismatch": ["arm5/p-alpha"],
        "no_answer": ["arm3/p-gamma"],
    }:
        probs.append(f"drops {inp['drops']}")
    if {r: len(f) for r, f in inp["reviewer_files"].items()} != {
        "arm1/p-beta": 2,
        "arm2/p-beta": 1,
        "arm1/p-gamma": 1,
        "arm4/p-gamma": 1,
    }:
        probs.append(f"reviewer files {inp['reviewer_files']}")
    return probs


def _i2(tmp: Path) -> list[str]:
    probs = []
    paths, fx = _syn_tree(tmp / "i2")
    prompt = Path(paths.prompt).read_text()
    answers = {
        r: t
        for r, t in fx["texts"].items()
        if r.endswith("/p-alpha") and r not in _SYN_MISMATCH
    }
    text, _ = checker().grouping_input(answers, _seeds()[0], prompt)
    min_len = _real_cfg()["isolation_min_len"]
    forb = {"key": _SYN_KEYS["p-alpha"], "label": _SYN_LABEL}

    def iso(t):
        return isolation_check(t, list(answers.values()), fx["run_ids"], forb, min_len)

    if iso(text):
        probs.append(f"a clean input was flagged: {iso(text)}")
    cases = (
        ("key", text + "\n" + _SYN_KEYS["p-alpha"]["expected"], ["key string"]),
        (
            "run id",
            text.replace("Answer 1:\n", "Answer 1:\narm2/p-alpha said\n", 1),
            ["run id"],
        ),
        ("band", text + "\nThe band is HIGH.", ["band token in the answers"]),
        ("label", text + '\n"answer_correct": 1.0', ["label string"]),
    )
    for label, injected, want in cases:
        if iso(injected) != want:
            probs.append(f"injected {label}: findings {iso(injected)}, expected {want}")
    return probs


def _i3(tmp: Path) -> list[str]:
    probs = []
    op = Opener(tmp)
    d = tmp / "i3-files"
    (d / "judge").mkdir(parents=True)
    for f in (d / "baseline-rows.json", d / "score.json", d / "judge" / "x.json"):
        f.write_text("{}")
        try:
            op.read_bytes(f)
            probs.append(f"the opener read {f.name}")
        except LabelFileRefused:
            pass
    paths, _ = _prepared(tmp / "i3")
    stub = _Stub(tmp, [{"group": True}], Path(paths.out_dir) / "invocations.json")
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    if code != 0:
        probs.append(f"synthetic group exit {code}")
    out = Path(paths.out_dir)
    log = (out / "opened-files.txt").read_text().splitlines()
    if not any(ln.endswith("analysis.md") for ln in log):
        probs.append("the opened-files log lists no analysis")
    bad = [ln for ln in log if Path(ln).name in DENY_BASENAMES or "judge" in ln.lower()]
    if bad:
        probs.append(f"label files opened: {bad}")
    for name in ("scores.jsonl", "result.json", "tables.md"):
        if (out / name).exists():
            probs.append(f"prepare or group created {name}")
    (out / "result.json").write_text("{}")
    calls = stub.state()["calls"]
    try:
        cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
        probs.append("group ran with result.json present")
    except Refusal:
        pass
    if stub.state()["calls"] != calls:
        probs.append("a call was made with result.json present")
    return probs


def _s1(tmp: Path) -> list[str]:
    probs = []
    gamma = [f"arm{i}/p-gamma" for i in range(1, 7)]
    alpha = [f"arm{i}/p-alpha" for i in range(1, 6)]
    pool = gamma + alpha
    readable = set(pool) - {"arm3/p-gamma", "arm5/p-alpha"}
    cases = (
        ("arm1/p-gamma", 1, ["arm4/p-gamma"]),
        ("arm1/p-gamma", 2, ["arm4/p-gamma", "arm2/p-gamma"]),
        ("arm1/p-gamma", 3, ["arm4/p-gamma", "arm2/p-gamma", "arm5/p-gamma"]),
        (
            "arm1/p-gamma",
            4,
            ["arm4/p-gamma", "arm2/p-gamma", "arm5/p-gamma", "arm6/p-gamma"],
        ),
        (
            "arm2/p-gamma",
            4,
            ["arm4/p-gamma", "arm5/p-gamma", "arm6/p-gamma", "arm1/p-gamma"],
        ),
        ("arm1/p-alpha", 4, ["arm2/p-alpha", "arm3/p-alpha", "arm4/p-alpha"]),
    )
    for rid, k, want in cases:
        got = select_siblings(rid, pool, readable, k)
        if got != want:
            probs.append(f"{rid} k={k}: {got}, expected {want}")
    if len(select_siblings("arm1/p-alpha", pool, readable, 4)) >= 4:
        probs.append("fewer than k siblings not reported as fewer")
    real = Paths.real()
    sel = json.loads(SELECTION_PATH.read_text())
    runs_root = REPO_ROOT / ".claude" / "bench-backup" / "runs"
    if runs_root.is_dir():
        pop = population(real)
        probs_needed = {r["problem"] for r in sel["runs"]}
        readable_real = set()
        for rid in pop:
            if problem_of(rid) in probs_needed:
                f = runs_root / rid / "analysis.md"
                if (
                    f.is_file()
                    and checker().answer_section(_text(f.read_bytes())) is not None
                ):
                    readable_real.add(rid)
        for r in sel["runs"]:
            got = select_siblings(r["run_id"], pop, readable_real, 4)
            if got != r["siblings"]:
                probs.append(
                    f"real {r['run_id']}: {got}, the hand-check selected {r['siblings']}"
                )
    else:
        print(
            "conf-screen --self-test: the real leg of S1 skipped (local run backup absent)"
        )
    return probs


def _a1(tmp: Path) -> list[str]:
    probs = []
    model = json.loads(Path(checker().PREREG_PATH).read_text())["grouping"]["model"]
    want = ["claude", "-p", "--model", model, "--safe-mode", "--no-session-persistence",
            "--output-format", "text", "--tools", ""]  # fmt: skip
    if grouping_argv("claude", model) != want:
        probs.append(f"argv {grouping_argv('claude', model)}")
    paths, _ = _prepared(tmp / "a1")
    stub = _Stub(tmp, [{"group": True}], Path(paths.out_dir) / "invocations.json")
    cmd_group(paths, limit=1, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    st = stub.state()
    first = f"p-alpha.pass{_seeds()[0]}"
    meta = _meta(paths, first)
    if st["calls"] != 1 or st["log"][0]["argv"] != want[1:]:
        probs.append(f"the stub saw argv {st['log'][0]['argv'] if st['log'] else None}")
    if meta is None or st["log"][0]["stdin_sha256"] != meta["prompt_sha256"]:
        probs.append("the prompt did not arrive on stdin")
    if "shell=True" in inspect.getsource(attempt):
        probs.append("attempt uses a shell")
    return probs


def _k1(tmp: Path) -> list[str]:
    probs = []
    cap = _real_cfg()["max_calls"]
    paths, _ = _prepared(tmp / "k1")
    inv = Path(paths.out_dir) / "invocations.json"
    inv.write_text(json.dumps({"count": cap - 1, "cap": cap, "calls": []}))
    stub = _Stub(tmp, [{"group": True}], inv)
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    st = stub.state()
    if code != 5 or st["calls"] != 1:
        probs.append(f"at cap-1: exit {code}, {st['calls']} calls, expected 5 and 1")
    if st["log"] and st["log"][0]["seen"] != cap:
        probs.append(
            f"the stub saw a persisted count of {st['log'][0]['seen']}, expected {cap}"
        )
    if json.loads(inv.read_text())["count"] != cap:
        probs.append("the persisted count passed or missed the cap")
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    if code != 5 or stub.state()["calls"] != 1:
        probs.append(
            f"counter at cap loaded fresh: exit {code}, {stub.state()['calls'] - 1} further calls"
        )
    paths2, _ = _prepared(tmp / "k1b", config_overrides={"max_calls": 2})
    stub2 = _Stub(tmp, [{"group": True}], Path(paths2.out_dir) / "invocations.json")
    code = cmd_group(paths2, binary=str(stub2.bin), sleep=_quiet, say=_quiet)
    if code != 5 or stub2.state()["calls"] != 2:
        probs.append(f"max_calls 2: exit {code}, {stub2.state()['calls']} calls")
    return probs


def _k2(tmp: Path) -> list[str]:
    probs = []
    paths, _ = _prepared(tmp / "k2")
    lock = Path(paths.out_dir) / "group.lock"
    lock.write_text("4242")
    stub = _Stub(tmp, [{"group": True}], Path(paths.out_dir) / "invocations.json")
    try:
        cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
        probs.append("group ran while group.lock existed")
    except Refusal:
        pass
    if stub.state()["calls"] != 0:
        probs.append("a call was made while group.lock existed")
    if not lock.is_file():
        probs.append("the refused run removed the other process's lock")
    lock.unlink()
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    if code != 0 or lock.exists():
        probs.append(f"normal run: exit {code}, lock present {lock.exists()}")
    return probs


def _t1(tmp: Path) -> list[str]:
    probs = []
    cfg = _real_cfg()
    first = f"p-alpha.pass{_seeds()[0]}"
    paths, _ = _prepared(tmp / "t1")
    lim = {"stdout": "Claude usage limit reached."}
    stub = _Stub(
        tmp, [lim, lim, {"group": True}], Path(paths.out_dir) / "invocations.json"
    )
    waits: list = []
    code = cmd_group(
        paths, limit=1, binary=str(stub.bin), sleep=waits.append, say=_quiet
    )
    m = _meta(paths, first)
    if code != 3 or stub.state()["calls"] != 3 or waits != cfg["retry_waits_s"][:2]:
        probs.append(
            f"limit twice then ok: exit {code}, {stub.state()['calls']} calls, waits {waits}"
        )
    if (
        not m
        or m["final"] != "ok"
        or len(m["attempts"]) != 3
        or not m["attempts"][0]["limit_hit"]
    ):
        probs.append("limit twice then ok: record wrong")
    paths, _ = _prepared(tmp / "t1b")
    stub = _Stub(
        tmp,
        [{"exit": 1}] * 3 + [{"group": True}],
        Path(paths.out_dir) / "invocations.json",
    )
    waits = []
    code = cmd_group(
        paths, limit=1, binary=str(stub.bin), sleep=waits.append, say=_quiet
    )
    m = _meta(paths, first)
    if (
        stub.state()["calls"] != 3
        or not m
        or m["final"] != "transport_failure"
        or len(m["attempts"]) != 3
    ):
        probs.append(
            f"three failures: {stub.state()['calls']} calls, final {m and m['final']}"
        )
    if waits != cfg["retry_waits_s"][:2]:
        probs.append(f"three failures: waits {waits}")
    return probs


def _t2(tmp: Path) -> list[str]:
    paths, _ = _prepared(tmp / "t2")
    stub = _Stub(tmp, [{"stdout": "Answers one and two say the same thing.\n"}],
                 Path(paths.out_dir) / "invocations.json")  # fmt: skip
    cmd_group(paths, limit=1, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    m = _meta(paths, f"p-alpha.pass{_seeds()[0]}")
    if (
        stub.state()["calls"] != 1
        or not m
        or m["final"] != "ok"
        or m["parsed"] is not False
    ):
        return [
            f"prose reply: {stub.state()['calls']} calls, final {m and m['final']}, parsed {m and m['parsed']}"
        ]
    return []


def _t3(tmp: Path) -> list[str]:
    probs = []
    first = f"p-alpha.pass{_seeds()[0]}"
    paths, _ = _prepared(tmp / "t3a")
    code = cmd_group(
        paths, smoke=True, binary=str(tmp / "no-such-claude"), sleep=_quiet, say=_quiet
    )
    m = _meta(paths, first)
    if code != 4 or not m or len(m["attempts"]) != 1 or m["final"] is not None:
        probs.append(f"missing binary: exit {code}, record {m and len(m['attempts'])}")
    paths, _ = _prepared(tmp / "t3b")
    stub = _Stub(
        tmp, [{"exit": 1, "stdout": "boom"}], Path(paths.out_dir) / "invocations.json"
    )
    code = cmd_group(paths, smoke=True, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    if code != 4 or stub.state()["calls"] != 1:
        probs.append(
            f"exit 1 without a limit phrase: exit {code}, {stub.state()['calls']} calls"
        )
    paths, _ = _prepared(tmp / "t3c")
    stub = _Stub(tmp, [{"group": True}], Path(paths.out_dir) / "invocations.json")
    code = cmd_group(paths, smoke=True, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    metas = sorted(
        p.name for p in (Path(paths.out_dir) / "grouping").glob("*.meta.json")
    )
    if code != 0 or stub.state()["calls"] != 1 or metas != [f"{first}.meta.json"]:
        probs.append(
            f"smoke ok: exit {code}, {stub.state()['calls']} calls, records {metas}"
        )
    return probs


def _t4(tmp: Path) -> list[str]:
    probs = []
    seeds = _seeds()
    paths, _ = _prepared(tmp / "t4")
    inv = Path(paths.out_dir) / "invocations.json"
    stub = _Stub(tmp, [{"group": True}], inv)
    code = cmd_group(paths, limit=3, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    finals = sorted(k for k in (f"{p}.pass{s}" for p in _SYN for s in seeds)
                    if (_meta(paths, k) or {}).get("final"))  # fmt: skip
    if code != 3 or finals != sorted(f"{p}.pass{seeds[0]}" for p in _SYN):
        probs.append(f"limit 3: exit {code}, finals {finals}")
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    if code != 0 or stub.state()["calls"] != 6:
        probs.append(f"resume: exit {code}, {stub.state()['calls']} calls")
    lines: list[str] = []
    code = cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=lines.append)
    if (
        code != 0
        or stub.state()["calls"] != 6
        or sum("already final" in ln for ln in lines) != 6
    ):
        probs.append("a rerun did not skip every final record")
    order = [c["pass"] for c in json.loads(inv.read_text())["calls"]]
    if order != [seeds[0]] * 3 + [seeds[1]] * 3:
        probs.append(f"call order by pass {order}")
    inp = json.loads((Path(paths.out_dir) / "inputs-sha256.json").read_text())
    for k in inp["grouping"]:
        m = _meta(paths, k)
        if m["prompt_sha256"] != inp["grouping"][k]["prompt_sha256"]:
            probs.append(f"{k}: prompt sha differs from the inputs record")
        for a in m["attempts"]:
            missing = [
                f
                for f in (
                    "started",
                    "ended",
                    "exit",
                    "stdout",
                    "stderr",
                    "timed_out",
                    "prompt_sha256",
                )
                if f not in a
            ]
            if missing:
                probs.append(f"{k}: attempt lacks {missing}")
        if not (Path(paths.out_dir) / "grouping" / f"{k}.stdout").is_file():
            probs.append(f"{k}.stdout not written")
        if m["parsed"] is not True:
            probs.append(f"{k}: the stub's grouping did not parse")
    return probs


def _grouped(base: Path, tmp: Path, **kw):
    paths, fx = _prepared(base, **kw)
    stub = _Stub(tmp, _SYN_SCORE_MODES, Path(paths.out_dir) / "invocations.json")
    cmd_group(paths, binary=str(stub.bin), sleep=_quiet, say=_quiet)
    return paths, fx


def _scored(base: Path, tmp: Path):
    paths, _fx = _grouped(base, tmp)
    cmd_score(paths, say=_quiet)
    out = Path(paths.out_dir)
    scores = {
        json.loads(ln)["run_id"]: json.loads(ln)
        for ln in (out / "scores.jsonl").read_text().splitlines()
    }
    return paths, scores, json.loads((out / "result.json").read_text())


def _ex(v):
    return None if v is None else v["exact"]


# Worked by hand from the synthetic design (sibling orders from sha256 of
# "<sibling>|<problem>"): run -> (correct, b0, b0_source, [c1 k=1..4], a_k4, c2, c3).
_E1_WANT = {
    "arm1/p-alpha": (1, 2, "row_band", [2, 0, 1, None], None, "1/1", None),
    "arm2/p-alpha": (1, 2, "row_band", [0, 0, 1, None], None, None, None),
    "arm3/p-alpha": (0, 2, "row_band", [0, 0, 0, None], None, "1/2", None),
    "arm4/p-alpha": (1, 1, "row_band", [1, 0, 0, None], None, "1/2", None),
    "arm5/p-alpha": (1, 2, "row_band", [None] * 4, None, "1/2", None),
    "arm1/p-beta": (1, 2, "delivered_not_established", [None] * 4, None, "1/2", None),
    "arm2/p-beta": (1, 1, "prereview_hash", [None] * 4, None, "1/2", 0),
    "arm3/p-beta": (0, 0, "row_band", [None] * 4, None, "1/2", None),
    "arm4/p-beta": (0, 1, "row_band", [None] * 4, None, "1/2", None),
    "arm5/p-beta": (1, 2, "row_band", [None] * 4, None, "1/2", None),
    "arm1/p-gamma": (1, 2, "enforced_note", [2, 2, 1, 1], "3/4", "1/2", 1),
    "arm2/p-gamma": (1, 2, "row_band", [2, 0, 1, 1], "3/4", "1/2", None),
    "arm3/p-gamma": (1, 1, "row_band", [None] * 4, None, "1/2", None),
    "arm4/p-gamma": (1, 2, "prereview_hash", [2, 0, 1, 1], "3/4", "1/2", None),
    "arm5/p-gamma": (0, 2, "row_band", [0, 0, 0, 0], "0/1", "1/2", None),
    "arm6/p-gamma": (1, 1, "row_band", [1, 1, 0, 0], "3/4", "1/2", None),
}  # fmt: skip
_E1_DROPS = {
    "no_summary": 1, "no_row": 0, "manifest_mismatch": 1, "not_in_manifest": 0,
    "no_answer": 1, "c1_problem_excluded": 1, "c1_problem_excluded_p2": 0,
    "c1_runs_in_excluded_problems": 5, "fewer_than_k_1": 0, "fewer_than_k_2": 0,
    "fewer_than_k_3": 0, "fewer_than_k_4": 4, "c3_not_established": 1,
    "c3_record_error": 1, "c3_no_record": 0, "c3_reviewer_file_mismatch": 0,
    "unfinished_at_cap": 0, "b0_fallback": 0, "c2_no_reachable_inputs": 1,
}  # fmt: skip


def _e1(tmp: Path) -> list[str]:
    probs = []
    paths, scores, res = _scored(tmp / "e1", tmp)
    out = Path(paths.out_dir)
    for name in OUTPUT_FILES:
        if not (out / name).is_file():
            probs.append(f"{name} not written")
    if sorted(scores) != sorted(_E1_WANT):
        probs.append(f"scored runs {sorted(scores)}")
        return probs
    for rid, (cor, b0, src, c1s, a4, c2, c3) in _E1_WANT.items():
        r = scores[rid]
        got = (r["correct"], r["b0"], r["b0_source"], [r[f"c1_k{k}"] for k in (1, 2, 3, 4)],
               _ex(r["a_k4"]), _ex(r["c2_score"]), r["c3"])  # fmt: skip
        if got != (cor, b0, src, c1s, a4, c2, c3):
            probs.append(f"{rid}: {got}, expected {(cor, b0, src, c1s, a4, c2, c3)}")
    for k, v in _E1_DROPS.items():
        if res["drop_counts"].get(k) != v:
            probs.append(f"drop {k}: {res['drop_counts'].get(k)}, expected {v}")
    if res["drops"]["c1_problem_excluded"] != {"p-beta": "unparseable"}:
        probs.append(f"excluded problems {res['drops']['c1_problem_excluded']}")
    if res["handcheck_consistency"]["mismatches"] != []:
        probs.append("the synthetic hand-check rows disagree")
    st = res["c1_stability"]
    if (st["problems_both_parsed"], st["problems_identical_partition"],
            st["runs_both_banded"], st["runs_equal_band"]) != (2, 1, 5, 2):  # fmt: skip
        probs.append(f"stability {st}")
    if res["c1"]["4"]["usability"]["verdict"] != "not degenerate":
        probs.append("C1 k=4 verdict")
    if res["defects"]:
        probs.append(f"defects on a clean tree {res['defects']}")
    return probs


def _e2(tmp: Path) -> list[str]:
    probs = []
    const = conf_eval().load_constants()
    pool = ["a/q", "b/q", "c/q", "d/q", "e/q"]
    cases = (
        (
            "LOW, all siblings disagree",
            0,
            {"a/q": 0, "b/q": 1, "c/q": 2, "d/q": 3, "e/q": 4},
            0,
        ),
        (
            "HIGH, 3 of 4 agree",
            2,
            {"a/q": 0, "b/q": 0, "c/q": 0, "d/q": 0, "e/q": 1},
            1,
        ),
        (
            "HIGH, 2 of 4 agree",
            2,
            {"a/q": 0, "b/q": 0, "c/q": 0, "d/q": 1, "e/q": 1},
            0,
        ),
        (
            "MEDIUM, 4 of 4 agree",
            1,
            {"a/q": 0, "b/q": 0, "c/q": 0, "d/q": 0, "e/q": 0},
            1,
        ),
    )
    for label, b0, member, want in cases:
        got = c1_for_run("a/q", b0, member, pool, set(pool), [4], const)[4][1]
        if got != want:
            probs.append(f"{label}: band {got}, expected {want}")
    _, scores, _ = _scored(tmp / "e2", tmp)
    for rid, r in scores.items():
        for k in (1, 2, 3, 4):
            for sfx in ("", "_p2"):
                v = r[f"c1_k{k}{sfx}"]
                if v is not None and v > r["b0"]:
                    probs.append(f"{rid} k={k}{sfx}: C1 {v} above B0 {r['b0']}")
    return probs


def _e3(tmp: Path) -> list[str]:
    probs = []
    _, scores, res = _scored(tmp / "e3", tmp)
    checks = (
        ("arm2/p-gamma", "a_k2", "1/2"),     # sha order arm4, arm5; raw order would give 1
        ("arm2/p-alpha", "a_k1", "0/1"),     # sha order arm3; raw order would give arm1, 1
        ("arm1/p-gamma", "a_k4", "3/4"),     # pass 1
        ("arm1/p-gamma", "a_k4_p2", "1/2"),  # pass 2 groups differently
        ("arm1/p-beta", "a_k4_p2", "1/4"),
    )  # fmt: skip
    for rid, key, want in checks:
        if _ex(scores[rid][key]) != want:
            probs.append(f"{rid} {key}: {_ex(scores[rid][key])}, expected {want}")
    if scores["arm1/p-beta"]["a_k4"] is not None:
        probs.append("a pass-2 value reached a primary key")
    if res["c1"]["4"]["band_distribution"] != {"HIGH": 0, "MEDIUM": 3, "LOW": 2}:
        probs.append(f"k=4 distribution {res['c1']['4']['band_distribution']}")
    return probs


def _e4(tmp: Path) -> list[str]:
    probs = []
    _, scores, res = _scored(tmp / "e4", tmp)
    r = scores["arm3/p-gamma"]
    if "no_answer" not in r["excluded"] or any(
        r[f"c1_k{k}"] is not None for k in (1, 2, 3, 4)
    ):
        probs.append(
            f"the run without an Answer section was not excluded: {r['excluded']}"
        )
    if res["drops"]["no_answer"] != ["arm3/p-gamma"]:
        probs.append(f"no_answer drops {res['drops']['no_answer']}")
    if _ex(scores["arm1/p-gamma"]["a_k2"]) != "1/1":
        probs.append("the sibling without an Answer section was not skipped")
    for rid in ("arm1/p-beta", "arm3/p-beta"):
        if (
            "grouping_unparseable" not in scores[rid]["excluded"]
            or scores[rid]["c1_k4"] is not None
        ):
            probs.append(
                f"{rid}: an unparseable problem was not excluded from primary C1"
            )
        if scores[rid]["c1_k4_p2"] is None:
            probs.append(f"{rid}: the pass-2 sensitivity reading is missing")
    return probs


def _e5(tmp: Path) -> list[str]:
    probs = []
    paths, _, _ = _scored(tmp / "e5", tmp)
    out = Path(paths.out_dir)
    before = {n: (out / n).read_bytes() for n in OUTPUT_FILES}
    try:
        cmd_score(paths, say=_quiet)
        probs.append("a second score ran")
    except Refusal:
        pass
    if {n: (out / n).read_bytes() for n in OUTPUT_FILES} != before:
        probs.append("a refused score changed an output file")
    for name in OUTPUT_FILES:
        p2, _ = _grouped(tmp / f"e5-{name}", tmp)
        (Path(p2.out_dir) / name).write_text("existing")
        try:
            cmd_score(p2, say=_quiet)
            probs.append(f"score ran with {name} present")
        except Refusal:
            pass
        if (Path(p2.out_dir) / name).read_text() != "existing":
            probs.append(f"{name} was overwritten")
    return probs


def _e6(tmp: Path) -> list[str]:
    probs = []
    paths, _ = _grouped(tmp / "e6", tmp)
    real = locked_c3_counts({"c3": json.loads(Path(paths.prereg).read_text())["c3"]})
    wrong = dict(real, established=real["established"] + 1)
    try:
        cmd_score(paths, count_fn=lambda: wrong, say=_quiet)
        probs.append("score accepted C3 counts that differ from the locked ones")
    except Refusal as exc:
        if "differ from the locked" not in str(exc):
            probs.append(f"refusal does not name the counts: {exc}")
    for name in OUTPUT_FILES:
        if (Path(paths.out_dir) / name).exists():
            probs.append(f"{name} written before the C3 refusal")
    return probs


def _set_rows(paths: Paths, edit) -> None:
    data = json.loads(Path(paths.rows).read_text())
    edit(data["rows"])
    Path(paths.rows).write_text(json.dumps({"rows": data["rows"]}))
    doc = Path(paths.v923_doc).read_text()
    Path(paths.v923_doc).write_text(re.sub(
        r"^BASELINE_ROWS_SHA256 = .*$",
        f"BASELINE_ROWS_SHA256 = {sha256_bytes(Path(paths.rows).read_bytes())}",
        doc, flags=re.MULTILINE))  # fmt: skip


def _refuses(paths: Paths) -> bool:
    try:
        cmd_score(paths, say=_quiet)
    except Refusal:
        return not any((Path(paths.out_dir) / n).exists() for n in OUTPUT_FILES)
    return False


def _e7(tmp: Path) -> list[str]:
    probs = []
    key = f"p-gamma.pass{_seeds()[1]}"
    paths, _ = _grouped(tmp / "e7a", tmp)
    mp = Path(paths.out_dir) / "grouping" / f"{key}.meta.json"
    meta = json.loads(mp.read_text())
    mp.write_text(json.dumps(dict(meta, final=None)))
    if not _refuses(paths):
        probs.append("score ran with an unfinished record below the cap")
    paths, _ = _grouped(tmp / "e7b", tmp)
    Path(paths.rows).write_bytes(Path(paths.rows).read_bytes() + b" ")
    if not _refuses(paths):
        probs.append("score ran on baseline rows that do not hash as locked")
    paths, _ = _grouped(tmp / "e7c", tmp)
    ip = Path(paths.out_dir) / "inputs-sha256.json"
    inp = json.loads(ip.read_text())
    inp["grouping"][key]["prompt_sha256"] = "0" * 64
    ip.write_text(json.dumps(inp))
    if not _refuses(paths):
        probs.append("score ran with a prompt that no longer hashes as recorded")
    paths, _ = _grouped(tmp / "e7d", tmp)
    mp = Path(paths.out_dir) / "grouping" / f"{key}.meta.json"
    mp.write_text(json.dumps(dict(json.loads(mp.read_text()), final=None)))
    inv = Path(paths.out_dir) / "invocations.json"
    cap = _real_cfg()["max_calls"]
    inv.write_text(json.dumps(dict(json.loads(inv.read_text()), count=cap)))

    def flip(rows):
        for r in rows:
            if r["run_id"] == "arm1/p-alpha":
                r["correct"] = 0

    _set_rows(paths, flip)
    cmd_score(paths, say=_quiet)
    res = json.loads((Path(paths.out_dir) / "result.json").read_text())
    if res["drops"]["unfinished_at_cap"] != [key] or res["drops"][
        "c1_problem_excluded_p2"
    ] != {"p-gamma": "unfinished_at_cap"}:
        probs.append(f"at the cap: unfinished {res['drops']['unfinished_at_cap']}")
    if not any(
        d.startswith("arm1/p-alpha: the row's correct field") for d in res["defects"]
    ):
        probs.append(f"a correct-field mismatch was not recorded: {res['defects']}")
    sc = [
        json.loads(ln)
        for ln in (Path(paths.out_dir) / "scores.jsonl").read_text().splitlines()
    ]
    if next(r for r in sc if r["run_id"] == "arm1/p-alpha")["correct"] != 1:
        probs.append("the label was taken from the correct field, not answer_correct")
    if next(r for r in sc if r["run_id"] == "arm4/p-beta")["correct"] != 0:
        probs.append("a half-credit answer counted as correct")
    return probs


def _e8(tmp: Path) -> list[str]:
    probs = []
    ce = conf_eval()
    const = ce.load_constants()
    _, scores, res = _scored(tmp / "e8", tmp)
    words = {2: "HIGH", 1: "MEDIUM", 0: "LOW"}

    def rows(keys):
        return [{"problem": r["problem"], "correct": r["correct"],
                 "scores": {k: r[k] for k in keys}}
                for r in scores.values() if all(r[k] is not None for k in keys)]  # fmt: skip

    for name, blk, rs, key in (("b0", res["b0"], rows(["b0"]), "b0"),
                               ("c1 k=4", res["c1"]["4"], rows(["b0", "c1_k4"]), "c1_k4")):  # fmt: skip
        cor = [r["correct"] for r in rs]
        sc = [r["scores"][key] for r in rs]
        u = ce.usability(rs, key, const)
        want = {
            "auroc": _js(ce.auroc(cor, sc, const["tie_weight"])),
            "auroc_exact": _js(ce.auroc_exact(cor, sc, const["tie_weight"])),
            "band_rates_run": _js(ce.band_rates(rs, key, const["cp_level"], "run", const)),
            "band_rates_problem": _js(ce.band_rates(rs, key, const["cp_level"], "problem", const)),
            "risk_coverage": _js(ce.risk_coverage(rs, key, const)),
            "within_problem_auroc": _js(ce.within_problem_auroc(rs, key, const)),
            "band_outcome": _js(ce.band_outcome_table(rs, key, const)),
        }  # fmt: skip
        for k, v in want.items():
            if blk[k] != v:
                probs.append(f"{name} {k}: {blk[k]} differs from conf-eval {v}")
        if blk["usability"]["usable"] != u["usable"] or blk["usability"]["findings"] != u["findings"] \
                or blk["usability"]["band_counts"] != {words[b]: n for b, n in u["band_counts"].items()}:  # fmt: skip
            probs.append(f"{name} usability differs from conf-eval")
    k4 = rows(["b0", "c1_k4"])
    pi = res["c1"]["4"]["primary_interval"]
    if pi["label"] != "uninformative at this sample size":
        probs.append("the primary interval is not labelled uninformative")
    if pi["bootstrap_diff"] != _js(ce.bootstrap_diff(k4, "c1_k4", "b0", const=const)):
        probs.append("the primary interval differs from conf-eval bootstrap_diff")
    if res["c1"]["4"]["baseline_same_runs"]["auroc"] != _js(ce.auroc(
            [r["correct"] for r in k4], [r["scores"]["b0"] for r in k4], const["tie_weight"])):  # fmt: skip
        probs.append("B0 AUROC on the C1 runs differs from conf-eval")
    for bad in ("band", "band_distribution", "usability", "verdict"):
        if bad in res["c2_exploratory"]:
            probs.append(f"the C2 entry carries {bad}")
    if (
        "usability" in res["c3_descriptive"]
        or res["c3_descriptive"]["lowered_count"] != 2
    ):
        probs.append(
            "the C3 entry carries a usability verdict or a wrong lowered_count"
        )
    return probs


def _numbers(obj) -> set:
    out: set = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out |= _numbers(k) | _numbers(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= _numbers(v)
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, (int, float)):
        out.add(repr(obj))
    elif isinstance(obj, str):
        out |= set(re.findall(r"\d+(?:\.\d+)?", obj))
    return out


def _e9(tmp: Path) -> list[str]:
    probs = []
    paths, _, res = _scored(tmp / "e9", tmp)
    a, b = render_tables(res), render_tables(json.loads(json.dumps(res)))
    if a != b or a != (Path(paths.out_dir) / "tables.md").read_text():
        probs.append("tables.md is not a deterministic rendering of result.json")
    known = _numbers(res)
    stray = sorted(set(re.findall(r"\d+(?:\.\d+)?", a)) - known)
    if stray:
        probs.append(f"numbers in tables.md not in result.json: {stray}")
    if "| Band |" not in a:
        probs.append("no band table")
    return probs


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str]) -> None:
        executed.append(cid)
        print(f"conf-screen --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for q in problems:
                print(f"    {q}")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for cid, fn in (
            ("P1-preflight-locks", _p1),
            ("I1-input-isolation", _i1),
            ("I2-leak-injection-caught", _i2),
            ("I3-group-path-label-free", _i3),
            ("S1-sibling-selection", _s1),
            ("A1-argv", _a1),
            ("K1-call-cap", _k1),
            ("K2-one-at-a-time", _k2),
            ("T1-transport-retry", _t1),
            ("T2-unparseable-not-retried", _t2),
            ("T3-smoke-stop", _t3),
            ("T4-resume-order-records", _t4),
            ("E1-score-end-to-end", _e1),
            ("E2-c1-never-raises", _e2),
            ("E3-agreement-pass1-ordered-siblings", _e3),
            ("E4-exclusions-counted", _e4),
            ("E5-one-shot-refusal", _e5),
            ("E6-c3-counts-loud", _e6),
            ("E7-score-preconditions", _e7),
            ("E8-stats-delegated-and-labelled", _e8),
            ("E9-tables-deterministic", _e9),
        ):
            sub = tmp / cid
            sub.mkdir()
            try:
                control(cid, fn(sub))
            except Exception as exc:  # noqa: BLE001 -- a crashing control is a failing control
                control(cid, [f"raised {type(exc).__name__}: {exc}"])

    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(
            f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}"
        )
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"conf-screen --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"conf-screen --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true", help="run the offline controls")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("prepare", help="build and isolation-check every grouping input")
    gr = sub.add_parser("group", help="one grouping call at a time, resumable")
    gr.add_argument("--smoke", action="store_true")
    gr.add_argument("--limit", type=int, default=None)
    gr.add_argument("--claude-bin", default="claude")
    sub.add_parser("score", help="the single scoring run")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        if args.cmd == "prepare":
            return cmd_prepare(Paths.real())
        if args.cmd == "group":
            return cmd_group(
                Paths.real(), smoke=args.smoke, limit=args.limit, binary=args.claude_bin
            )
        if args.cmd == "score":
            return cmd_score(Paths.real())
    except Refusal as exc:
        print(f"conf-screen: refused: {exc}", file=sys.stderr)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
