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
  score                  the scoring run (not implemented yet)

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
import os
import re
import subprocess
import sys
import tempfile
import time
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
    "R1-roster-complete",
)
_ROSTER_LOCK = ("P1-preflight-locks", "I1-input-isolation", "I2-leak-injection-caught", "I3-group-path-label-free", "S1-sibling-selection", "A1-argv", "K1-call-cap", "K2-one-at-a-time", "T1-transport-retry", "T2-unparseable-not-retried", "T3-smoke-stop", "T4-resume-order-records", "R1-roster-complete")  # fmt: skip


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
if m.get("group"):
    parts = re.split(r"^Answer (\d+):\n", data, flags=re.M)
    groups = {{}}
    for i in range(1, len(parts) - 1, 2):
        tok = re.search(r"^Final: (\S+)", parts[i + 1], re.M)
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


# problem -> [(arm, final token or None for no Answer section)]
_SYN = {
    "p-alpha": [("arm1", "T1"), ("arm2", "T1"), ("arm3", "T2"), ("arm4", "T1"), ("arm5", "T1")],
    "p-beta": [("arm1", "T1"), ("arm2", "T2"), ("arm3", "T2"), ("arm4", "T3"), ("arm5", "T1")],
    "p-gamma": [("arm1", "T1"), ("arm2", "T1"), ("arm3", None), ("arm4", "T1"), ("arm5", "T2"),
                ("arm6", "T1")],
}  # fmt: skip
_SYN_MISMATCH = ("arm5/p-alpha",)
_SYN_KEYS = {
    "p-alpha": {"expected": "ZEBRA-KEY-ALPHA-ONLY-IN-KEY", "tolerance": 0.1},
    "p-beta": {"expected": "QUOKKA-KEY-BETA-ONLY-IN-KEY"},
    "p-gamma": {"expected": "NARWHAL-KEY-GAMMA-ONLY-IN-KEY"},
}
_SYN_LABEL = {"answer_correct": 1.0, "rationale": "SYNTHETIC-LABEL-RATIONALE-ONLY"}


def _syn_analysis(token, i: int) -> str:
    head = "# Analysis\n\n## 1. Problem\nThe question asks for one figure.\n\n"
    tail = (
        "\n## 6. Conclusion\n**Confidence:** LOW\nThe conclusion restates the figure.\n"
    )
    if token is None:
        return head + "## 4. Evidence\nNo answer section was written.\n" + tail
    return (head + "## Answer\n\n**Band (from §6):** HIGH\n"
            f"The figure is about {10 + i} units, with MEDIUM spread.\nFinal: {token}\n"
            "**Confidence:** HIGH\n" + tail)  # fmt: skip


def _syn_tree(base: Path, config_overrides=None, count_fn=None):
    """A synthetic stored-runs tree; returns (Paths, fixture)."""
    base.mkdir(parents=True, exist_ok=True)
    runs = base / "runs"
    texts, entries = {}, []
    i = 0
    for prob, arms in _SYN.items():
        for arm, token in arms:
            i += 1
            rid = f"{arm}/{prob}"
            d = runs / arm / prob
            d.mkdir(parents=True, exist_ok=True)
            text = _syn_analysis(token, i)
            (d / "analysis.md").write_text(text, encoding="utf-8")
            (d / "score.json").write_text(json.dumps(_SYN_LABEL))
            texts[rid] = text
            sha = sha256_bytes(text.encode("utf-8"))
            if rid in _SYN_MISMATCH:
                sha = sha256_bytes(b"something else")
            entries.append(
                {
                    "run_id": rid,
                    "files": {
                        "analysis.md": {
                            "path": f"{arm}/{prob}/analysis.md",
                            "sha256": sha,
                        }
                    },
                }
            )
    fp = runs / "arm1" / "p-beta" / ".first-principles"
    fp.mkdir(parents=True)
    (fp / "independent-review-1.json").write_text(
        json.dumps({"analysis_sha256": "0" * 64})
    )
    (fp / "analysis-1.md").write_text(texts["arm1/p-beta"])
    ledgers = base / "ledgers"
    ledgers.mkdir()
    for rid in texts:
        (ledgers / (rid.replace("/", "__") + ".json")).write_text(
            json.dumps({"inputs": {}, "chains": {}, "conclusion": {"rests_on": []}})
        )
    (base / "baseline-rows.json").write_text(json.dumps({"rows": [_SYN_LABEL]}))
    (base / "judge-notes.json").write_text("{}")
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
        f"```prereg\nRUN_MANIFEST_SHA256 = {sha256_bytes(manifest.read_bytes())}\n```\n"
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
                  config=cfgp, out_dir=out, count_fn=count_fn or (lambda: dict(locked)))  # fmt: skip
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
    if (
        list(inp["reviewer_files"]) != ["arm1/p-beta"]
        or len(inp["reviewer_files"]["arm1/p-beta"]) != 2
    ):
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
            print("conf-screen score: not implemented yet", file=sys.stderr)
            return 2
    except Refusal as exc:
        print(f"conf-screen: refused: {exc}", file=sys.stderr)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
