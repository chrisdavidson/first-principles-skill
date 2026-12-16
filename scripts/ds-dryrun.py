#!/usr/bin/env python3
"""ds-dryrun -- the confidence-from-evidence dry run on the stored runs.

It implements section 16 of docs/confidence-ds-preregistration.md (amendment A-12)
and changes none of its rules. Every number and string those rules use is read at
runtime from the `dryrun` section of tests/confidence-ds/prereg.json.

  extract     turn every stored run of tests/confidence-ds/baseline-rows.json into an
              evidence ledger (docs/confidence-ds-ledger.md), or a named drop
  rate        rate the judged steps of the G-97 runs with the rater model, one call
              at a time, under the locked invocation cap; resumable

Each stored file is verified against tests/confidence-ds/run-manifest.json before it is
read, and nothing under .claude/bench-backup/ is ever written. The prompt is the
`prompt` field of the run's problem in the benchmark's own problem files, each verified
against its locked sha256; no other field of those files is read.

`--self-test` is offline: it builds its fixtures in a temporary directory, checks the
structure of three named real runs against a hand-transcribed table where the local
backup exists, and makes no model call.
"""

from __future__ import annotations

import argparse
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
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PREREG_PATH = REPO_ROOT / "tests" / "confidence-ds" / "prereg.json"
ROWS_PATH = REPO_ROOT / "tests" / "confidence-ds" / "baseline-rows.json"
MANIFEST_PATH = REPO_ROOT / "tests" / "confidence-ds" / "run-manifest.json"
DOC_PATH = REPO_ROOT / "docs" / "confidence-ds-preregistration.md"
CHECKER_PATH = REPO_ROOT / "scripts" / "check-confidence-prereg.py"
PROMPT_PATH = REPO_ROOT / "tests" / "confidence-ds" / "rater-prompt.txt"
DEFAULT_OUT = REPO_ROOT / "tests" / "confidence-ds" / "g97"

_SECTION_HEAD = re.compile(r"^#{1,2} ")
_LIST_MARKER = re.compile(r"^(?:[-*+]|\d+\.)\s+")
_NUMERIC = re.compile(r"\$?\d(?:[\d,]|[.:](?=\d))*%?")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_QUOTES = (re.compile(r'"([^"]*)"'), re.compile("“([^”]*)”"))
_CHAIN_HEAD = re.compile(r"^### Conclusion (C\d+)(?!\d)")
_BLOCK_END = re.compile(r"^#{1,3} ")
_DEAD_END = re.compile(r"^### Dead End:")
_ASSUMES = re.compile(r"\[Assumes:([^\]]*)\]")
_A_ID = re.compile(r"A-\d+(?!\d)")
_GT_ID_FORM = re.compile(r"^GT-\d+$")
_A_ID_FORM = re.compile(r"^A-\d+$")
_SUMMARY = re.compile(r"^```json[ \t]*\n(.*?)^```", re.MULTILINE | re.DOTALL)


class ExtractorFailure(Exception):
    """A run whose files cannot be read as the manifest locks them."""


class Refusal(Exception):
    """A precondition of a subcommand failed; nothing is written."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_checker():
    return _load_module("check_confidence_prereg", CHECKER_PATH)


def load_rules(prereg_path: Path = PREREG_PATH) -> dict:
    """The `dryrun` section, plus the rater model and the G-97 problems."""
    pre = json.loads(Path(prereg_path).read_text(encoding="utf-8"))
    rules = json.loads(json.dumps(pre["dryrun"]))
    rules["models"] = dict(pre["models"])
    rules["g97_problems"] = list(pre["baseline"]["g97"]["problems"])
    rules["unparseable_verdict"] = pre["rater"]["unparseable_verdict"]
    if rules["gt"]["backed_rounding"] != "ceil":
        raise Refusal(
            "dryrun.gt.backed_rounding is not a rounding this tool implements"
        )
    return rules


# ---------------------------------------------------------------------------
# Reading the stored files.
# ---------------------------------------------------------------------------


def verified_read(runs_root: Path, entry: dict) -> bytes:
    """The bytes of one manifest entry, after its sha256 is checked."""
    fp = Path(runs_root) / entry["path"]
    if not fp.is_file():
        raise ExtractorFailure(f"missing file {entry['path']}")
    data = fp.read_bytes()
    if sha256_bytes(data) != entry["sha256"]:
        raise ExtractorFailure(f"sha256 mismatch {entry['path']}")
    return data


def load_prompts(rules: dict, root: Path = REPO_ROOT) -> dict[str, str]:
    """problem id -> prompt, read from the `prompt` field only, from problem files
    verified against their locked sha256. A mismatch refuses the extract."""
    field = rules["prompt_field"]
    prompts: dict[str, str] = {}
    for name, spec in sorted(rules["problem_files"].items()):
        fp = Path(root) / spec["path"]
        if not fp.is_file():
            raise Refusal(f"problem file {name} missing: {spec['path']}")
        data = fp.read_bytes()
        if sha256_bytes(data) != spec["sha256"]:
            raise Refusal(f"problem file {name} does not hash to its locked sha256")
        for entry in json.loads(data):
            prompts[entry["id"]] = entry[field]
    return prompts


def stream_events(stream_text: str) -> tuple[list[dict], int]:
    events, bad = [], 0
    for line in stream_text.splitlines():
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(ev, dict):
            events.append(ev)
        else:
            bad += 1
    return events, bad


def _content_blocks(ev: dict) -> list:
    msg = ev.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    return content if isinstance(content, list) else []


def _result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            b.get("text", "")
            for b in content
            if isinstance(b, dict) and isinstance(b.get("text"), str)
        )
    return ""


def read_text(events: list[dict], rules: dict) -> str:
    """Newline-joined text of every successful result of a read tool (section 16 g)."""
    tools: dict[str, tuple[str, dict]] = {}
    for ev in events:
        if ev.get("type") != "assistant":
            continue
        for b in _content_blocks(ev):
            if isinstance(b, dict) and b.get("type") == "tool_use":
                tools[b.get("id")] = (b.get("name"), b.get("input") or {})
    read_tools = set(rules["gt"]["read_tools"])
    excluded = rules["gt"]["read_excluded_path_fragments"]
    parts: list[str] = []
    for ev in events:
        if ev.get("type") != "user":
            continue
        for b in _content_blocks(ev):
            if not isinstance(b, dict) or b.get("type") != "tool_result":
                continue
            if b.get("is_error") is True:
                continue
            found = tools.get(b.get("tool_use_id"))
            if found is None or found[0] not in read_tools:
                continue
            name, inp = found
            if name == "Read" and any(
                frag in str(inp.get("file_path", "")) for frag in excluded
            ):
                continue
            parts.append(_result_text(b.get("content")))
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# The analysis.
# ---------------------------------------------------------------------------


def section(lines: list[str], n: int) -> list[str]:
    """Section n, heading line included, by the section 7 rule; [] when absent."""
    head = re.compile(rf"^#{{1,2}} {n}\. ")
    start = next((i for i, ln in enumerate(lines) if head.match(ln)), None)
    if start is None:
        return []
    end = next(
        (j for j in range(start + 1, len(lines)) if _SECTION_HEAD.match(lines[j])),
        len(lines),
    )
    return lines[start:end]


def find_summary(text: str) -> dict | None:
    """The last line-anchored ```json block, as an object with schema_version."""
    blocks = _SUMMARY.findall(text)
    if not blocks:
        return None
    try:
        data = json.loads(blocks[-1])
    except ValueError:
        return None
    if not isinstance(data, dict) or "schema_version" not in data:
        return None
    return data


def _strip_q(ident) -> str:
    return str(ident).removesuffix("?")


def gt_line(sec3: list[str], gt_num: str) -> tuple[str, str] | None:
    """(the line, the text after its id token) of ground truth GT-<gt_num>."""
    bold = re.compile(rf"^\*\*GT-{gt_num}\??\*\*")
    plain = re.compile(rf"^GT-{gt_num}\??(?!\d)")
    for pattern in (bold, plain):
        for ln in sec3:
            st = _LIST_MARKER.sub("", ln.strip(), count=1)
            m = pattern.match(st)
            if m:
                return ln, st[m.end() :]
    return None


def claim_text(rest: str, rules: dict) -> str:
    rest = rest.lstrip().removeprefix(":")
    return rest.split(rules["gt"]["claim_delimiter"], 1)[0]


def _drop_thousands(text: str) -> str:
    return _THOUSANDS.sub("", text)


def figures(claim: str, rules: dict) -> list[str]:
    out: list[str] = []
    for m in _NUMERIC.finditer(claim):
        tok = _drop_thousands(m.group(0)).removeprefix("$").rstrip("%.,")
        enough = sum(ch.isdigit() for ch in tok) >= rules["gt"]["figure_min_digits"]
        if enough and tok not in out:
            out.append(tok)
    return out


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def quotes(line: str, rules: dict) -> list[str]:
    out: list[str] = []
    for pattern in _QUOTES:
        for m in pattern.finditer(line):
            q = m.group(1)
            if len(q) >= rules["gt"]["quote_min_chars"]:
                q = _collapse(q)
                if q not in out:
                    out.append(q)
    return out


def _appears(ev: str, target: str, is_figure: bool) -> bool:
    if is_figure:
        return re.search(rf"(?<!\d){re.escape(ev)}(?!\d)", target) is not None
    return ev in target


def backed(evidence: list[str], is_figure: bool, target: str, rules: dict) -> bool:
    """At least backed_fraction of the evidence strings, rounded up, appear in target.
    target is already normalised: thousands commas removed for figures, whitespace
    collapsed and lowercased for quotes."""
    if not evidence:
        return False
    need = math.ceil(len(evidence) * rules["gt"]["backed_fraction"])
    return sum(_appears(e, target, is_figure) for e in evidence) >= need


def gt_kind(line_info, read_t: str, prompt_t: str, rules: dict) -> str:
    """Section 16 g. Reads only the line text, the read text and the prompt."""
    if line_info is None:
        return "recalled"
    line, rest = line_info
    figs = figures(claim_text(rest, rules), rules)
    if figs:
        evidence, is_fig = figs, True
        targets = (_drop_thousands(read_t), _drop_thousands(prompt_t))
    else:
        evidence, is_fig = quotes(line, rules), False
        targets = (_collapse(read_t), _collapse(prompt_t))
    if backed(evidence, is_fig, targets[0], rules):
        return "read_at_source"
    if backed(evidence, is_fig, targets[1], rules):
        return "user_stated"
    return "recalled"


def chains_from(sec4: list[str], summary: dict, counts: dict) -> dict:
    """Section 16 h: chain id -> {cites, steps}."""
    blocks: dict[str, list[str]] = {}
    i = 0
    while i < len(sec4):
        m = _CHAIN_HEAD.match(sec4[i])
        if not m:
            i += 1
            continue
        j = i + 1
        while j < len(sec4) and not _BLOCK_END.match(sec4[j]):
            j += 1
        cid = m.group(1)
        if cid in blocks:
            counts["duplicate_blocks"] += 1
        else:
            blocks[cid] = sec4[i + 1 : j]
        i = j
    chains: dict[str, dict] = {}
    for ch in summary.get("chains") or []:
        cid = _strip_q(ch.get("id"))
        cites = [_strip_q(r) for r in (ch.get("rests_on") or [])]
        steps: list[dict] = []
        block = blocks.get(cid)
        if block is None:
            counts["chains_without_block"] += 1
            block = []
        for ln in block:
            st = ln.strip()
            if not st.startswith("→"):
                continue
            steps.append(
                {"id": f"{cid}.{len(steps) + 1}", "kind": "judged", "rating": None}
            )
            for tag in _ASSUMES.findall(st):
                for aid in _A_ID.findall(tag):
                    if aid not in cites:
                        cites.append(aid)
        deduped: list[str] = []
        for c in cites:
            if c not in deduped:
                deduped.append(c)
        if cid not in chains:
            chains[cid] = {"cites": deduped, "steps": steps}
            counts["steps_per_chain"][cid] = len(steps)
    counts["ignored_blocks"] += sum(1 for cid in blocks if cid not in chains)
    return chains


def open_rivals(sec5: list[str], rules: dict) -> int:
    phrases = [p.lower() for p in rules["rivals"]["phrases"]]
    n, i = 0, 0
    while i < len(sec5):
        if not _DEAD_END.match(sec5[i]):
            i += 1
            continue
        j = i + 1
        while j < len(sec5) and not _BLOCK_END.match(sec5[j]):
            j += 1
        body = "\n".join(sec5[i + 1 : j]).lower()
        if any(p in body for p in phrases):
            n += 1
        i = j
    return n


def _new_counts() -> dict:
    return {
        "gt_kinds": {"read_at_source": 0, "user_stated": 0, "recalled": 0},
        "flag_crosstab": {},
        "gt_line_missing": 0,
        "open_rivals": 0,
        "unknown_assumption": [],
        "ignored_blocks": 0,
        "duplicate_blocks": 0,
        "chains_without_block": 0,
        "steps_per_chain": {},
        "bad_stream_lines": 0,
    }


def extract_run(
    analysis_text: str, stream_text: str, run_id: str, prompt_t: str, rules: dict
):
    """One stored run -> (ledger | None, drop reason | None, counts)."""
    counts = _new_counts()
    events, counts["bad_stream_lines"] = stream_events(stream_text)
    summary = find_summary(analysis_text)
    if summary is None:
        return None, "no_summary", counts
    lines = analysis_text.splitlines()
    sec3, sec4, sec5 = section(lines, 3), section(lines, 4), section(lines, 5)
    read_t = read_text(events, rules)
    inputs: dict[str, dict] = {}
    for g in summary.get("ground_truths") or []:
        gid = _strip_q(g.get("id"))
        num = gid.removeprefix("GT-")
        info = gt_line(sec3, num) if num.isdigit() else None
        if info is None:
            counts["gt_line_missing"] += 1
        kind = gt_kind(info, read_t, prompt_t, rules)
        inputs[gid] = {"kind": kind}
        counts["gt_kinds"][kind] += 1
        flag = g.get("read_at_source")
        key = f"flag_{'true' if flag is True else 'false' if flag is False else 'none'}|{kind}"
        counts["flag_crosstab"][key] = counts["flag_crosstab"].get(key, 0) + 1
    for a in summary.get("assumptions") or []:
        aid = _strip_q(a.get("id"))
        typ = a.get("type")
        inputs[aid] = {
            "kind": "assumption",
            "type": typ if isinstance(typ, str) else None,
        }
    chains = chains_from(sec4, summary, counts)
    concl = (
        summary.get("conclusion") if isinstance(summary.get("conclusion"), dict) else {}
    )
    rests = [_strip_q(r) for r in (concl.get("rests_on") or []) if isinstance(r, str)]
    cited = [c for ch in chains.values() for c in ch["cites"]] + rests
    for c in cited:
        if c in inputs or c in chains:
            continue
        if _GT_ID_FORM.match(c) or _A_ID_FORM.match(c):
            inputs[c] = {"kind": "unknown_assumption"}
            counts["unknown_assumption"].append(c)
    counts["open_rivals"] = open_rivals(sec5, rules)
    ledger = {
        "run_id": run_id,
        "inputs": inputs,
        "chains": chains,
        "conclusion": {"rests_on": rests, "open_rivals": counts["open_rivals"]},
        "provenance": counts,
    }
    return ledger, None, counts


def ledger_name(run_id: str) -> str:
    return run_id.replace("/", "__") + ".json"


def dump(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True) + "\n"


# ---------------------------------------------------------------------------
# extract
# ---------------------------------------------------------------------------


def run_extract(
    rows: list[dict],
    manifest: dict,
    runs_root: Path,
    prompts: dict[str, str],
    rules: dict,
    out: Path | None = None,
    excluded=None,
) -> tuple[dict, dict]:
    """Every row -> a ledger or a named drop. Reads only run_id and problem from a
    row. Returns (report, ledgers by run_id); writes them when out is given."""
    entries = {e["run_id"]: e for e in manifest["runs"]}
    ledgers: dict[str, dict] = {}
    no_summary: list[str] = []
    failures: list[dict] = []
    per_run: dict[str, dict] = {}
    for row in sorted(rows, key=lambda r: r["run_id"]):
        run_id, problem = row["run_id"], row["problem"]
        try:
            entry = entries.get(run_id)
            if entry is None:
                raise ExtractorFailure("run absent from the manifest")
            if problem not in prompts:
                raise ExtractorFailure(f"problem {problem} is in no problem file")
            files = entry["files"]
            analysis = verified_read(runs_root, files["analysis.md"]).decode("utf-8")
            stream = verified_read(runs_root, files["stream.jsonl"]).decode("utf-8")
            ledger, drop, counts = extract_run(
                analysis, stream, run_id, prompts[problem], rules
            )
        except Exception as exc:  # noqa: BLE001 -- one bad run must not end the batch
            failures.append(
                {"run_id": run_id, "reason": f"{type(exc).__name__}: {exc}"}
            )
            continue
        per_run[run_id] = counts
        if drop == "no_summary":
            no_summary.append(run_id)
        else:
            ledgers[run_id] = ledger
    kind_totals = {"read_at_source": 0, "user_stated": 0, "recalled": 0}
    crosstab: dict[str, int] = {}
    rival_dist: dict[str, int] = {}
    totals = dict.fromkeys(
        ("unknown_assumption", "ignored_blocks", "duplicate_blocks", "gt_line_missing",
         "bad_stream_lines", "chains_without_block"), 0)  # fmt: skip
    for run_id, c in per_run.items():
        for k, v in c["gt_kinds"].items():
            kind_totals[k] += v
        for k, v in c["flag_crosstab"].items():
            crosstab[k] = crosstab.get(k, 0) + v
        if run_id in ledgers:
            key = str(c["open_rivals"])
            rival_dist[key] = rival_dist.get(key, 0) + 1
        totals["unknown_assumption"] += len(c["unknown_assumption"])
        for k in ("ignored_blocks", "duplicate_blocks", "gt_line_missing",
                  "bad_stream_lines", "chains_without_block"):  # fmt: skip
            totals[k] += c[k]
    g97 = set(rules["g97_problems"])
    report = {
        "population": len(rows),
        "ledgers": len(ledgers),
        "drops": {"no_summary": no_summary, "extractor_failure": failures},
        "excluded_not_readmitted": excluded if excluded is not None else {},
        "kind_totals": kind_totals,
        "flag_crosstab_totals": dict(sorted(crosstab.items())),
        "rival_distribution": dict(
            sorted(rival_dist.items(), key=lambda kv: int(kv[0]))
        ),
        "unknown_assumption_total": totals["unknown_assumption"],
        "ignored_blocks_total": totals["ignored_blocks"],
        "duplicate_blocks_total": totals["duplicate_blocks"],
        "chains_without_block_total": totals["chains_without_block"],
        "gt_line_missing_total": totals["gt_line_missing"],
        "bad_stream_lines_total": totals["bad_stream_lines"],
        "per_run": per_run,
        "g97_runs": sorted(r["run_id"] for r in rows if r["problem"] in g97),
    }
    if out is not None:
        ldir = Path(out) / "ledgers"
        ldir.mkdir(parents=True, exist_ok=True)
        for stale in ldir.glob("*.json"):
            stale.unlink()
        for run_id, ledger in ledgers.items():
            (ldir / ledger_name(run_id)).write_text(dump(ledger), encoding="utf-8")
        (Path(out) / "extract-report.json").write_text(dump(report), encoding="utf-8")
    return report, ledgers


def check_locks(checker, keys=("PREREG_JSON_SHA256", "BASELINE_ROWS_SHA256",
                               "RUN_MANIFEST_SHA256")) -> None:  # fmt: skip
    """Refuse unless the files hash to the section 13 locked block."""
    lv = checker.locked_values(DOC_PATH.read_text(encoding="utf-8"))
    paths = {
        "PREREG_JSON_SHA256": PREREG_PATH,
        "BASELINE_ROWS_SHA256": ROWS_PATH,
        "RUN_MANIFEST_SHA256": MANIFEST_PATH,
    }
    for key in keys:
        if lv.get(key) != checker.sha256_file(paths[key]):
            raise Refusal(f"{paths[key].name} does not hash to {key} in section 13")


def cmd_extract(out: Path) -> int:
    checker = load_checker()
    check_locks(checker)
    rules = load_rules()
    prompts = load_prompts(rules)
    rows_data = json.loads(ROWS_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    rows = [{"run_id": r["run_id"], "problem": r["problem"]} for r in rows_data["rows"]]
    report, _ = run_extract(
        rows, manifest, REPO_ROOT / manifest["runs_root"], prompts, rules, out,
        rows_data["excluded"],
    )  # fmt: skip
    d = report["drops"]
    print(
        f"ds-dryrun extract: population {report['population']}, ledgers {report['ledgers']}, "
        f"no_summary {len(d['no_summary'])}, extractor_failure {len(d['extractor_failure'])}"
    )
    print(f"ds-dryrun extract: kinds {report['kind_totals']}")
    print(f"ds-dryrun extract: open-rival distribution {report['rival_distribution']}")
    print(
        f"ds-dryrun extract: unknown_assumption {report['unknown_assumption_total']}, "
        f"ignored blocks {report['ignored_blocks_total']}, gt lines missing "
        f"{report['gt_line_missing_total']}, bad stream lines {report['bad_stream_lines_total']}"
    )
    print(f"ds-dryrun extract: G-97 runs {len(report['g97_runs'])}")
    return 0


# ---------------------------------------------------------------------------
# rate (section 16 k and l)
# ---------------------------------------------------------------------------

_RATER_LINE = re.compile(r"^C(\d+)\.(\d+): (SUPPORTS|DOES-NOT-SUPPORT|UNDECIDABLE)$")
_CHECKER = None


def _checker():
    global _CHECKER
    if _CHECKER is None:
        _CHECKER = load_checker()
    return _CHECKER


def checker_rater_input():
    """The checker's own rater_input; this tool never copies it."""
    return _checker().rater_input


def rater_argv(binary: str, rules: dict) -> list[str]:
    return [
        binary, "-p", "--model", rules["models"]["rater"], "--safe-mode",
        "--no-session-persistence", "--output-format", "text", "--tools", "",
    ]  # fmt: skip


def build_prompt(analysis_text: str) -> str:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    return template.replace(
        "{ANALYSIS_SECTIONS}", checker_rater_input()(analysis_text)
    )


def rater_preflight(
    doc_path: Path = DOC_PATH,
    prompt_path: Path = PROMPT_PATH,
    prereg_path: Path = PREREG_PATH,
) -> None:
    """Refuse unless the prompt, the rater_input rule and prereg.json are the locked ones."""
    checker = _checker()
    lv = checker.locked_values(Path(doc_path).read_text(encoding="utf-8"))
    if lv.get("RATER_PROMPT_SHA256") != checker.sha256_file(prompt_path):
        raise Refusal("rater-prompt.txt does not hash to RATER_PROMPT_SHA256")
    if lv.get("RATER_INPUT_SHA256") != checker.rater_input_fingerprint():
        raise Refusal("rater_input does not match RATER_INPUT_SHA256")
    if lv.get("PREREG_JSON_SHA256") != checker.sha256_file(prereg_path):
        raise Refusal("prereg.json does not hash to PREREG_JSON_SHA256")


def _long_strings(obj, min_len: int = 12) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        if len(obj) >= min_len:
            out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out += _long_strings(v, min_len)
    elif isinstance(obj, list):
        for v in obj:
            out += _long_strings(v, min_len)
    return out


def isolation_check(analysis_text: str, prompt: str, score_obj, key_obj) -> list[str]:
    """Names the sources (never the strings) of any string of 12 characters or more
    from the run's score file or its problem's key that reaches the prompt without
    being in the analysis itself."""
    probs = []
    for label, obj in (("score", score_obj), ("key", key_obj)):
        if any(s in prompt and s not in analysis_text for s in _long_strings(obj)):
            probs.append(label)
    return probs


def parse_rater(stdout: str, step_ids: list[str], rules: dict) -> dict:
    ratings: dict[str, str] = {}
    valid: list[tuple[str, str]] = []
    for line in (stdout or "").splitlines():
        m = _RATER_LINE.match(line.strip())
        if m:
            valid.append((f"C{m.group(1)}.{m.group(2)}", m.group(3)))
    out = {
        "ratings": {},
        "unparseable": False,
        "missing": 0,
        "extra": 0,
        "duplicate": 0,
    }
    if not valid:
        out["unparseable"] = True
        out["ratings"] = dict.fromkeys(step_ids, rules["unparseable_verdict"])
        return out
    steps = set(step_ids)
    for sid, verdict in valid:
        if sid not in steps:
            out["extra"] += 1
        elif sid in ratings:
            if rules["rater"]["duplicate_line"] != "first":
                raise Refusal(
                    "dryrun.rater.duplicate_line is not a rule this tool implements"
                )
            out["duplicate"] += 1
        else:
            ratings[sid] = verdict
    for sid in step_ids:
        if sid not in ratings:
            ratings[sid] = rules["rater"]["missing_step"]
            out["missing"] += 1
    out["ratings"] = {sid: ratings[sid] for sid in step_ids}
    return out


def _has_valid_line(stdout: str) -> bool:
    return any(_RATER_LINE.match(ln.strip()) for ln in (stdout or "").splitlines())


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def attempt(
    argv: list[str], prompt: str, timeout: float, rules: dict, runner=None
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
        out = exc.stdout
        rec["stdout"] = (
            out.decode("utf-8", "replace") if isinstance(out, bytes) else (out or "")
        )
    except OSError as exc:
        rec["stderr"] = f"{type(exc).__name__}: {exc}"
    rec["ended"] = _now()
    low = rec["stdout"].lower()
    rec["limit_hit"] = not _has_valid_line(rec["stdout"]) and any(
        p.lower() in low for p in rules["rater"]["limit_phrases"]
    )
    rec["failed"] = (
        rec["timed_out"]
        or rec["exit"] != 0
        or not rec["stdout"].strip()
        or rec["limit_hit"]
    )
    return rec


class Counter:
    """The persisted Haiku invocation counter; written before every call."""

    def __init__(self, path: Path, cap: int):
        self.path, self.cap = Path(path), cap
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.count, self.calls = data["count"], data["calls"]
        else:
            self.count, self.calls = 0, []

    def take(self, run_id: str, attempt_no: int) -> bool:
        """Spend one invocation; False, and nothing spent, at the cap."""
        if self.count >= self.cap:
            return False
        self.count += 1
        self.calls.append({"run_id": run_id, "attempt": attempt_no, "at": _now()})
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(dump({"count": self.count, "cap": self.cap, "calls": self.calls}))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.path)
        return True


def rate_run(run_id: str, prompt: str, counter: Counter, rules: dict, binary: str,
             runner=None, sleep=time.sleep, timeout=None) -> dict:  # fmt: skip
    rr = rules["rater"]
    timeout = rr["timeout_s"] if timeout is None else timeout
    argv = rater_argv(binary, rules)
    waits = list(rr["retry_waits_s"])
    meta = {"run_id": run_id, "model": rules["models"]["rater"],
            "prompt_sha256": sha256_bytes(prompt.encode("utf-8")),
            "attempts": [], "waits": [], "final": None, "final_reason": None}  # fmt: skip
    n = 0
    while True:
        n += 1
        if not counter.take(run_id, n):
            meta["final"], meta["final_reason"] = rr["cap_reached"], "cap_reached"
            return meta
        rec = attempt(argv, prompt, timeout, rules, runner)
        meta["attempts"].append(rec)
        if not rec["failed"]:
            meta["final"], meta["final_reason"] = "ok", None
            return meta
        if n > len(waits):
            meta["final"], meta["final_reason"] = "rater_failure", "retries_exhausted"
            return meta
        meta["waits"].append(waits[n - 1])
        sleep(waits[n - 1])


def write_rater_record(rdir: Path, run_id: str, prompt: str, meta: dict) -> None:
    stem = run_id.replace("/", "__")
    last = meta["attempts"][-1]["stdout"] if meta["attempts"] else ""
    (rdir / f"{stem}.prompt-sha256").write_text(
        sha256_bytes(prompt.encode("utf-8")) + "\n", encoding="utf-8"
    )
    (rdir / f"{stem}.stdout").write_text(last, encoding="utf-8")
    (rdir / f"{stem}.meta.json").write_text(dump(meta), encoding="utf-8")


def read_meta(rdir: Path, run_id: str) -> dict | None:
    fp = rdir / f"{run_id.replace('/', '__')}.meta.json"
    if not fp.is_file():
        return None
    return json.loads(fp.read_text(encoding="utf-8"))


def rate_runs(specs, rdir: Path, counter: Counter, rules: dict, binary: str,
              runner=None, sleep=time.sleep, limit=None, timeout=None, say=print) -> int:  # fmt: skip
    """specs: (run_id, prompt, isolation problems) in run_id order. Skips a run whose
    record is final; stops after `limit` newly finalised runs (exit 3 when runs remain)."""
    finals = ("ok", rules["rater"]["cap_reached"], "rater_failure")
    done = 0
    for run_id, prompt, iso in specs:
        old = read_meta(rdir, run_id)
        if old is not None and old.get("final") in finals:
            say(f"ds-dryrun rate: {run_id} already final ({old['final']}), skipped")
            continue
        if limit is not None and done >= limit:
            return 3
        if iso:
            meta = {"run_id": run_id, "model": rules["models"]["rater"],
                    "prompt_sha256": sha256_bytes(prompt.encode("utf-8")), "attempts": [],
                    "waits": [], "final": "rater_failure", "final_reason": "isolation",
                    "isolation": iso}  # fmt: skip
        else:
            meta = rate_run(
                run_id, prompt, counter, rules, binary, runner, sleep, timeout
            )
        write_rater_record(rdir, run_id, prompt, meta)
        done += 1
        say(f"ds-dryrun rate: {run_id} attempts {len(meta['attempts'])} final {meta['final']}"
            f" invocations {counter.count}")  # fmt: skip
    return 0


def load_keys(rules: dict, root: Path = REPO_ROOT) -> dict:
    """problem id -> its answer key, read only for the rater isolation check and never
    passed to the extractor or the prompt. The files are the sha-locked problem files."""
    keys: dict = {}
    for name, spec in sorted(rules["problem_files"].items()):
        data = (Path(root) / spec["path"]).read_bytes()
        if sha256_bytes(data) != spec["sha256"]:
            raise Refusal(f"problem file {name} does not hash to its locked sha256")
        for entry in json.loads(data):
            keys[entry["id"]] = entry.get("key")
    return keys


def cmd_rate(out: Path, limit, binary: str) -> int:
    rater_preflight()
    rules = load_rules()
    report_path = Path(out) / "extract-report.json"
    if not report_path.is_file():
        raise Refusal("extract-report.json is absent; run extract first")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    dropped = set(report["drops"]["no_summary"]) | {
        f["run_id"] for f in report["drops"]["extractor_failure"]
    }
    runs = [r for r in report["g97_runs"] if r not in dropped]
    for r in report["g97_runs"]:
        if r in dropped:
            print(f"ds-dryrun rate: {r} dropped at extraction, not rated")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = {e["run_id"]: e for e in manifest["runs"]}
    runs_root = REPO_ROOT / manifest["runs_root"]
    problems = {
        r["run_id"]: r["problem"]
        for r in json.loads(ROWS_PATH.read_text(encoding="utf-8"))["rows"]
    }
    keys = load_keys(rules)
    specs = []
    for run_id in runs:
        files = entries[run_id]["files"]
        analysis = verified_read(runs_root, files["analysis.md"]).decode("utf-8")
        prompt = build_prompt(analysis)
        score_obj = json.loads(verified_read(runs_root, files["score.json"]))
        iso = isolation_check(analysis, prompt, score_obj, keys.get(problems[run_id]))
        specs.append((run_id, prompt, iso))
    rdir = Path(out) / "rater"
    rdir.mkdir(parents=True, exist_ok=True)
    counter = Counter(rdir / "invocations.json", rules["rater"]["max_invocations"])
    return rate_runs(specs, rdir, counter, rules, binary, limit=limit)


# ---------------------------------------------------------------------------
# Rater self-test helpers: a stub `claude` that never reaches a model.
# ---------------------------------------------------------------------------

_STUB = """#!{python}
import json, os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
sys.stdin.read()
state = os.path.join(here, "state.json")
n = json.load(open(state))["calls"] if os.path.exists(state) else 0
inv = os.path.join(here, "invocations.json")
seen = json.load(open(inv))["count"] if os.path.exists(inv) else None
json.dump({{"calls": n + 1, "seen": seen, "argv": sys.argv[1:]}}, open(state, "w"))
modes = json.load(open(os.path.join(here, "mode.json")))
m = modes[min(n, len(modes) - 1)]
time.sleep(m.get("sleep", 0))
sys.stdout.write(m.get("stdout", ""))
sys.exit(m.get("exit", 0))
"""


class _Stub:
    def __init__(self, tmp: Path, modes: list[dict]):
        self.dir = Path(tempfile.mkdtemp(dir=tmp))
        self.bin = self.dir / "claude"
        self.bin.write_text(_STUB.format(python=sys.executable))
        self.bin.chmod(0o755)
        (self.dir / "mode.json").write_text(json.dumps(modes))
        self.counter_path = self.dir / "invocations.json"

    def state(self) -> dict:
        fp = self.dir / "state.json"
        return json.loads(fp.read_text()) if fp.is_file() else {"calls": 0}


_OK = "C1.1: SUPPORTS\nC1.2: DOES-NOT-SUPPORT\n"


def _y01(rules: dict) -> list[str]:
    want = ["claude", "-p", "--model", rules["models"]["rater"], "--safe-mode",
            "--no-session-persistence", "--output-format", "text", "--tools", ""]  # fmt: skip
    got = rater_argv("claude", rules)
    probs = [] if got == want else [f"argv {got}"]
    pre = json.loads(PREREG_PATH.read_text(encoding="utf-8"))
    if got[3] != pre["models"]["rater"]:
        probs.append("the model is not prereg models.rater")
    return probs


def _y02(tmp: Path) -> list[str]:
    probs = []
    checker = _checker()
    if checker_rater_input() is not checker.rater_input:
        probs.append("build_prompt does not use the checker's rater_input")
    text = _fx_analysis()
    want = PROMPT_PATH.read_text(encoding="utf-8").replace(
        "{ANALYSIS_SECTIONS}", checker.rater_input(text)
    )
    if build_prompt(text) != want:
        probs.append(
            "build_prompt differs from the template with rater_input substituted"
        )
    try:
        rater_preflight()
    except Refusal as exc:
        probs.append(f"preflight refused the real files: {exc}")
    doc = DOC_PATH.read_text(encoding="utf-8")
    for key in ("RATER_INPUT_SHA256", "RATER_PROMPT_SHA256", "PREREG_JSON_SHA256"):
        bad = tmp / f"doc-{key}.md"
        bad.write_text(
            re.sub(rf"^{key} = .*$", f"{key} = {'0' * 64}", doc, flags=re.MULTILINE)
        )
        try:
            rater_preflight(doc_path=bad)
            probs.append(f"preflight accepted a wrong {key}")
        except Refusal:
            pass
    return probs


def _y03() -> list[str]:
    probs = []
    text = _fx_analysis()
    score = {"rationale": "ZEBRA-SCORE-RATIONALE-ONLY-IN-SCORE", "answer_correct": 1.0}
    key = {"expected_answer": "QUOKKA-KEY-ANSWER-ONLY-IN-KEY"}
    prompt = build_prompt(text)
    for s in ("ZEBRA-SCORE-RATIONALE-ONLY-IN-SCORE", "QUOKKA-KEY-ANSWER-ONLY-IN-KEY"):
        if s in prompt:
            probs.append("a score or key string reached the prompt")
    if isolation_check(text, prompt, score, key):
        probs.append("isolation_check flagged a clean prompt")
    if isolation_check(text, prompt + key["expected_answer"], score, key) != ["key"]:
        probs.append("isolation_check missed a key string in the prompt")
    if len(inspect.signature(build_prompt).parameters) != 1:
        probs.append("build_prompt takes more than the analysis text")
    return probs


def _y04(rules: dict) -> list[str]:
    probs = []
    steps = ["C1.1", "C1.2", "C2.1"]
    cases = (
        ("all valid", "C1.1: SUPPORTS\n C1.2: DOES-NOT-SUPPORT \nC2.1: UNDECIDABLE\n",
         {"C1.1": "SUPPORTS", "C1.2": "DOES-NOT-SUPPORT", "C2.1": "UNDECIDABLE"},
         (False, 0, 0, 0)),
        ("garbage", "I think it is fine.\nC1.1 SUPPORTS\n",
         dict.fromkeys(steps, "UNDECIDABLE"), (True, 0, 0, 0)),
        ("missing step", "C1.1: SUPPORTS\nC1.2: SUPPORTS\n",
         {"C1.1": "SUPPORTS", "C1.2": "SUPPORTS", "C2.1": "UNDECIDABLE"}, (False, 1, 0, 0)),
        ("extra step", "C1.1: SUPPORTS\nC1.2: SUPPORTS\nC2.1: SUPPORTS\nC9.9: SUPPORTS\n",
         dict.fromkeys(steps, "SUPPORTS"), (False, 0, 1, 0)),
        ("duplicate", "C1.1: DOES-NOT-SUPPORT\nC1.1: SUPPORTS\nC1.2: SUPPORTS\nC2.1: SUPPORTS\n",
         {"C1.1": "DOES-NOT-SUPPORT", "C1.2": "SUPPORTS", "C2.1": "SUPPORTS"}, (False, 0, 0, 1)),
        ("trailing text", "C1.1: SUPPORTS because\nC1.2: SUPPORTS\nC2.1: SUPPORTS\n",
         {"C1.1": "UNDECIDABLE", "C1.2": "SUPPORTS", "C2.1": "SUPPORTS"}, (False, 1, 0, 0)),
    )  # fmt: skip
    for label, out, ratings, (unp, miss, extra, dup) in cases:
        got = parse_rater(out, steps, rules)
        want = {"ratings": ratings, "unparseable": unp, "missing": miss, "extra": extra,
                "duplicate": dup}  # fmt: skip
        if got != want:
            probs.append(f"{label}: {got}")
    return probs


def _rate_once(
    tmp: Path, rules: dict, modes: list[dict], cap=None, count=0, timeout=None
):
    stub = _Stub(tmp, modes)
    counter = Counter(
        stub.counter_path, cap if cap is not None else rules["rater"]["max_invocations"]
    )
    if count:
        counter.count = count
    waits: list = []
    meta = rate_run("fx/run", "prompt", counter, rules, str(stub.bin), sleep=waits.append,
                    timeout=timeout)  # fmt: skip
    return meta, waits, stub, counter


def _y05(tmp: Path, rules: dict) -> list[str]:
    probs = []
    w = rules["rater"]["retry_waits_s"]
    meta, waits, stub, _ = _rate_once(
        tmp, rules, [{"exit": 1}, {"exit": 1}, {"stdout": _OK}]
    )
    if len(meta["attempts"]) != 3 or waits != w[:2] or meta["final"] != "ok":
        probs.append(
            f"two failures then ok: {len(meta['attempts'])} attempts, waits {waits}, {meta['final']}"
        )
    meta, waits, stub, _ = _rate_once(tmp, rules, [{"exit": 1}])
    if (
        len(meta["attempts"]) != 1 + len(w)
        or waits != w
        or meta["final"] != "rater_failure"
    ):
        probs.append(
            f"always failing: {len(meta['attempts'])} attempts, waits {waits}, {meta['final']}"
        )
    if meta["final_reason"] != "retries_exhausted" or stub.state()["calls"] != 1 + len(
        w
    ):
        probs.append("always failing: reason or call count wrong")
    return probs


def _y06(tmp: Path, rules: dict) -> list[str]:
    probs = []
    meta, _, _, _ = _rate_once(
        tmp, rules, [{"stdout": "Claude usage limit reached."}, {"stdout": _OK}]
    )
    if len(meta["attempts"]) != 2 or not meta["attempts"][0]["limit_hit"]:
        probs.append("a usage-limit message on exit 0 was not a failed attempt")
    meta, _, _, _ = _rate_once(
        tmp, rules, [{"stdout": _OK + "the server was overloaded\n"}]
    )
    if len(meta["attempts"]) != 1 or meta["final"] != "ok":
        probs.append("valid lines with a limit phrase were retried")
    meta, _, _, _ = _rate_once(tmp, rules, [{"stdout": ""}, {"stdout": _OK}])
    if len(meta["attempts"]) != 2 or not meta["attempts"][0]["failed"]:
        probs.append("empty stdout on exit 0 was not a failed attempt")
    meta, _, _, _ = _rate_once(tmp, rules, [{"stdout": "no verdicts here\n"}])
    if len(meta["attempts"]) != 1 or meta["final"] != "ok":
        probs.append("unparseable output with no limit phrase was retried")
    return probs


def _y07(tmp: Path, rules: dict) -> list[str]:
    probs = []
    cap = rules["rater"]["max_invocations"]
    stub = _Stub(tmp, [{"exit": 1}])
    counter = Counter(stub.counter_path, cap)
    counter.count = cap - 1
    waits: list = []
    m1 = rate_run("fx/one", "p", counter, rules, str(stub.bin), sleep=waits.append)
    seen = stub.state().get("seen")
    m2 = rate_run("fx/two", "p", counter, rules, str(stub.bin), sleep=waits.append)
    if len(m1["attempts"]) != 1 or m1["final_reason"] != "cap_reached":
        probs.append(f"first run: {len(m1['attempts'])} attempts, {m1['final_reason']}")
    if (
        m2["attempts"]
        or m2["final"] != rules["rater"]["cap_reached"]
        or m2["final_reason"] != "cap_reached"
    ):
        probs.append(f"second run: {len(m2['attempts'])} attempts, {m2['final']}")
    if stub.state()["calls"] != 1:
        probs.append(f"{stub.state()['calls']} subprocess calls, expected 1")
    if seen != cap:
        probs.append(
            f"the stub saw a persisted count of {seen}, expected {cap} before the call"
        )
    if (
        counter.count != cap
        or json.loads(stub.counter_path.read_text())["count"] != cap
    ):
        probs.append("the counter passed the cap")
    return probs


def _y08(tmp: Path, rules: dict) -> list[str]:
    probs = []
    stub = _Stub(tmp, [{"stdout": _OK}])
    rdir = stub.dir / "rater"
    rdir.mkdir()
    counter = Counter(stub.counter_path, rules["rater"]["max_invocations"])
    done = {"run_id": "fx/done", "final": "ok", "attempts": []}
    (rdir / "fx__done.meta.json").write_text(json.dumps(done))
    (rdir / "fx__half.meta.json").write_text(
        json.dumps({"run_id": "fx/half", "final": None})
    )
    specs = [("fx/done", "p", []), ("fx/half", "p", []), ("fx/new", "p", [])]
    lines: list[str] = []
    code = rate_runs(specs, rdir, counter, rules, str(stub.bin), sleep=lambda s: None,
                     limit=1, say=lines.append)  # fmt: skip
    if code != 3 or stub.state()["calls"] != 1:
        probs.append(f"limit 1: exit {code}, {stub.state()['calls']} calls")
    if read_meta(rdir, "fx/half").get("final") != "ok":
        probs.append("a non-final record was not re-attempted")
    code = rate_runs(specs, rdir, counter, rules, str(stub.bin), sleep=lambda s: None,
                     say=lines.append)  # fmt: skip
    if code != 0 or stub.state()["calls"] != 2:
        probs.append(f"resume: exit {code}, {stub.state()['calls']} calls, expected 2")
    if not any("fx/done already final" in ln for ln in lines):
        probs.append("a final record was not skipped")
    for rid in ("fx/half", "fx/new"):
        stem = rid.replace("/", "__")
        for ext in (".prompt-sha256", ".stdout", ".meta.json"):
            if not (rdir / f"{stem}{ext}").is_file():
                probs.append(f"{stem}{ext} not written")
    return probs


def _y09(tmp: Path, rules: dict) -> list[str]:
    meta, _, _, _ = _rate_once(
        tmp, rules, [{"sleep": 3, "stdout": _OK}, {"stdout": _OK}], timeout=1
    )
    a = meta["attempts"][0]
    if not (a["timed_out"] and a["failed"]) or meta["final"] != "ok":
        return [
            f"a call past the timeout: {a['timed_out']}, {a['failed']}, final {meta['final']}"
        ]
    return []


# ---------------------------------------------------------------------------
# Self-test fixtures (offline).
# ---------------------------------------------------------------------------

_CONTROL_IDS = (
    "X01-read-at-source",
    "X02-ignored-results",
    "X03-websearch-never-read",
    "X04-agent-flag-ignored",
    "X05-user-stated-recalled-normalised",
    "X06-chains-and-steps",
    "X07-unknown-ids",
    "X08-open-rivals",
    "X09-no-summary",
    "X10-manifest-verified",
    "X11-ledger-shape",
    "X12-real-runs-structure",
    "X13-problem-key-never-read",
    "Y01-rater-argv",
    "Y02-prompt-built-from-checker",
    "Y03-rater-isolation",
    "Y04-rater-parse",
    "Y05-retries",
    "Y06-limit-detection",
    "Y07-invocation-cap",
    "Y08-resume",
    "Y09-timeout",
    "R1-roster-complete",
)
# Written separately from _CONTROL_IDS: R1 compares the controls that ran with this
# lock, so removing a control from both the call sequence and _CONTROL_IDS still fails.
_ROSTER_LOCK = (
    "X01-read-at-source", "X02-ignored-results", "X03-websearch-never-read",
    "X04-agent-flag-ignored", "X05-user-stated-recalled-normalised",
    "X06-chains-and-steps", "X07-unknown-ids", "X08-open-rivals", "X09-no-summary",
    "X10-manifest-verified", "X11-ledger-shape", "X12-real-runs-structure",
    "X13-problem-key-never-read", "Y01-rater-argv", "Y02-prompt-built-from-checker",
    "Y03-rater-isolation", "Y04-rater-parse", "Y05-retries", "Y06-limit-detection",
    "Y07-invocation-cap", "Y08-resume", "Y09-timeout", "R1-roster-complete",
)  # fmt: skip

# (ground-truth number, its section 3 line after the id, the summary's flag)
_FX_GTS = (
    (1, "Figures 4,250 and 3.75 hold — read from the WebFetch page", True),
    (2, "Value 812 and 9.5 hold — read by a subagent", True),
    (3, "Three figures 111, 222 and 333 — only one is read", True),
    (4, "Three figures 444, 555 and 666 — two are read", True),
    (5, "Figures 7777 and 8888 — only in an error result", True),
    (6, "Figures 1357 and 2468 — only in the run's own output file", True),
    (7, "Figures 9753 and 8642 — only in a plugin reference file", True),
    (8, "Figures 3141 and 2718 — only in a WebSearch result", True),
    (9, "Figures 1111 and 2222 — the flag says read, nothing backs it", True),
    (10, "Figures 5150 and 6160 — the flag says not read, a WebFetch backs it", False),
    (11, "Figures 7070 and 8080 — stated in the problem prompt", False),
    (
        12,
        'No figure here — the passage "The Quick  Brown Fox jumps over" was read',
        False,
    ),
    (13, "No figure and no quote — nothing to match", False),
    (14, "It costs $1,200. — read as 1200", False),
    (15, "It costs $3,400 — only 34000 is read", False),
    (16, "The race starts at 5:30 — a clock time", False),
    (17, "Only 7 items — a one-digit token is not a figure", False),
    (18, "Figures 4321 and 8765 — only in the delegation prompt", False),
    (19, "Figures 6543 and 7654 — only in the problem's key", False),
)
_FX_EXPECT = {
    "GT-1": "read_at_source", "GT-2": "read_at_source", "GT-3": "recalled",
    "GT-4": "read_at_source", "GT-5": "recalled", "GT-6": "recalled",
    "GT-7": "recalled", "GT-8": "recalled", "GT-9": "recalled",
    "GT-10": "read_at_source", "GT-11": "user_stated", "GT-12": "read_at_source",
    "GT-13": "recalled", "GT-14": "read_at_source", "GT-15": "recalled",
    "GT-16": "read_at_source", "GT-17": "recalled", "GT-18": "recalled",
    "GT-19": "recalled", "GT-20": "recalled",
}  # fmt: skip
_FX_PROMPT = "Work out the answer. The brief gives 7070 units and 8080 hours."
_FX_KEY = {"expected_answer": "6543 and 7654", "must_catch": ["6543", "7654"]}


def _fx_analysis(rich: bool = True, rival_lines: list[str] | None = None) -> str:
    sec3 = ["## 3. Ground Truths", ""]
    for n, text, _flag in _FX_GTS:
        mark = "?" if n == 5 or n == 10 else ""
        sec3.append(f"- **GT-{n}{mark}** {text}")
    summary = {
        "schema_version": 1,
        "assumptions": [
            {"id": "A-1", "type": "physical law", "verdict": "Accept"},
            {"id": "A-2", "type": "convention", "verdict": "Accept"},
            {"id": "A-3", "type": "untested belief", "verdict": "Challenge"},
        ],
        "ground_truths": [
            {"id": f"GT-{n}{'?' if n in (5, 10) else ''}", "read_at_source": flag}
            for n, _t, flag in _FX_GTS
        ]
        + [{"id": "GT-20", "read_at_source": True}],
        "chains": [
            {"id": "C1", "confidence": "HIGH", "rests_on": ["GT-1", "GT-5?", "GT-99"]},
            {"id": "C2", "confidence": "MEDIUM", "rests_on": ["C1", "A-1", "X-free"]},
            {"id": "C3", "confidence": "LOW", "rests_on": ["GT-2"]},
            {"id": "C4", "confidence": "LOW", "rests_on": []},
        ],
        "conclusion": {"rests_on": ["C1", "C2?"], "confidence": "MEDIUM"},
    }
    rivals = rival_lines if rival_lines is not None else [
        "### Dead End: one", "", "**Why abandoned:** it Stays Open as a reading.",
        "### Dead End: two survives in the heading only", "", "Closed for good.",
    ]  # fmt: skip
    parts = [
        "## Answer", "The answer.", "## 1. Problem Essence", "Essence.",
        "## 2. Assumptions Table", "| A-1 | x | physical law |", *sec3,
        "## 4. Derivation Chains", "",
        "### Conclusion C1: first", "GT-1 + GT-5?",
        "→ step one", "  → step two [Assumes: A-2]", "**Confidence:** HIGH",
        "### Conclusion C2: second", "C1 + A-1",
        "→ step one [Assumes: A-2, A-3]", "not a step → here",
        "→ [2nd] actor lens", "→ [3rd] time lens [Assumes: A-9]",
        "### Conclusion C9: not in the summary", "→ ignored step",
        "### Conclusion C1: a second block for C1", "→ extra",
        "## 5. Abandoned Reasoning", "", *rivals,
        "## 6. Conclusion", "Rests on C1 and C2.",
        "## Structured summary (process output)", "",
        "```json", json.dumps(summary, indent=1), "```", "",
    ]  # fmt: skip
    if not rich:
        parts = parts[: parts.index("## Structured summary (process output)")]
    return "\n".join(parts) + "\n"


def _fx_stream() -> str:
    def use(tid, name, inp, parent=None):
        return {"type": "assistant", "parent_tool_use_id": parent,
                "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}}  # fmt: skip

    def res(tid, content, parent=None, error=None):
        block = {"type": "tool_result", "tool_use_id": tid, "content": content}
        if error is not None:
            block["is_error"] = error
        return {"type": "user", "parent_tool_use_id": parent, "message": {"content": [block]}}  # fmt: skip

    events = [
        res("t0", "Async agent launched"),
        use("a0", "Agent", {"prompt": "Analyse this: 4321 and 8765 per the brief"}),
        use("w1", "WebFetch", {"url": "https://example.org"}, "a0"),
        res(
            "w1",
            [
                {
                    "type": "text",
                    "text": "page says 4250 and 3.75; also 5150 and 6160; "
                    "the quick brown   fox JUMPS over; it costs 1200 dollars; starts at 5:30 sharp",
                }
            ],
            "a0",
        ),
        use("r1", "Read", {"file_path": "/tmp/data/source.csv"}, "a0"),
        res("r1", "rows: 812, 9.5, 111, 444, 555, 34000", "a0"),
        use("e1", "WebFetch", {"url": "https://example.org/bad"}, "a0"),
        res("e1", "7777 8888", "a0", error=True),
        use(
            "o1",
            "Read",
            {"file_path": "/home/u/.first-principles/run/analysis.md"},
            "a0",
        ),
        res("o1", "1357 2468", "a0"),
        use("p1", "Read", {"file_path": "/plugin/references/five-whys.md"}, "a0"),
        res("p1", "9753 8642", "a0"),
        use("s1", "WebSearch", {"query": "q"}, "a0"),
        res("s1", "3141 2718", "a0"),
        res("zz", "1111 2222"),
    ]
    lines = [json.dumps(e) for e in events]
    lines.insert(3, "{not json")
    return "\n".join(lines) + "\n"


def _fx_rules(rules: dict, tmp: Path, key=None, prompt=_FX_PROMPT) -> dict:
    """The real rules with the problem files pointed at a temporary fixture file."""
    path = tmp / "problems-fixture.json"
    path.write_text(json.dumps([{"id": "fx-problem", "category": "fixture",
                                 "prompt": prompt, "key": key or _FX_KEY}]))  # fmt: skip
    out = json.loads(json.dumps(rules))
    out["problem_files"] = {
        "fixture": {"path": str(path), "sha256": sha256_bytes(path.read_bytes())}
    }
    return out


def _kinds(ledger: dict) -> dict:
    return {k: v["kind"] for k, v in ledger["inputs"].items() if k.startswith("GT-")}


def _expect_kinds(ledger, ids) -> list[str]:
    got = _kinds(ledger)
    return [
        f"{i}: kind {got.get(i)!r}, expected {_FX_EXPECT[i]!r}"
        for i in ids
        if got.get(i) != _FX_EXPECT[i]
    ]


def _rich(rules: dict, tmp: Path):
    fr = _fx_rules(rules, tmp)
    prompts = load_prompts(fr, Path("/"))
    return extract_run(
        _fx_analysis(), _fx_stream(), "fx/rich", prompts["fx-problem"], fr
    )


def _x06(ledger: dict, counts: dict) -> list[str]:
    probs = []
    ch = ledger["chains"]
    want_steps = {
        "C1": ["C1.1", "C1.2"],
        "C2": ["C2.1", "C2.2", "C2.3"],
        "C3": [],
        "C4": [],
    }
    for cid, ids in want_steps.items():
        got = [s["id"] for s in ch.get(cid, {}).get("steps", [])]
        if got != ids:
            probs.append(f"{cid} steps {got}, expected {ids}")
    want_cites = {
        "C1": ["GT-1", "GT-5", "GT-99", "A-2"],
        "C2": ["C1", "A-1", "X-free", "A-2", "A-3", "A-9"],
        "C3": ["GT-2"],
        "C4": [],
    }
    for cid, cites in want_cites.items():
        if ch.get(cid, {}).get("cites") != cites:
            probs.append(
                f"{cid} cites {ch.get(cid, {}).get('cites')}, expected {cites}"
            )
    if sorted(ch) != ["C1", "C2", "C3", "C4"]:
        probs.append(f"chain set {sorted(ch)}")
    if ledger["conclusion"]["rests_on"] != ["C1", "C2"]:
        probs.append(f"rests_on {ledger['conclusion']['rests_on']}")
    for key, want in (
        ("ignored_blocks", 1),
        ("duplicate_blocks", 1),
        ("chains_without_block", 2),
    ):
        if counts[key] != want:
            probs.append(f"{key} {counts[key]}, expected {want}")
    if counts["bad_stream_lines"] != 1:
        probs.append(f"bad_stream_lines {counts['bad_stream_lines']}, expected 1")
    return probs


def _locked_rival_phrases() -> list[str]:
    """The rival phrases as section 16's binding table writes them, read through the
    checker's own table parser -- not from prereg.json, so an emptied list in the
    rules or the code cannot regenerate its own fixture."""
    checker = load_checker()
    cells = checker.binding_cells(DOC_PATH.read_text(encoding="utf-8"))
    vals = [
        (int(c["path"].rsplit(".", 1)[1]), c["value"])
        for c in cells
        if c["kind"] == "value" and c["path"].startswith("dryrun.rivals.phrases.")
    ]
    return [v for _, v in sorted(vals)]


def _x08(rules: dict, tmp: Path) -> list[str]:
    probs = []
    locked = _locked_rival_phrases()
    if not locked:
        return ["the section 16 rival-phrase table is empty"]
    if rules["rivals"]["phrases"] != locked or not rules["rivals"]["phrases"]:
        probs.append("rules' rival phrases differ from the locked table or are empty")
    lines = []
    for i, phrase in enumerate(locked):
        written = phrase.upper() if i % 2 else phrase.title()
        lines += [
            f"### Dead End: rival {i}",
            "",
            f"**What it ruled out:** nothing; it {written} here.",
        ]
    lines += [
        "### Dead End: closed",
        "",
        "**What it ruled out:** this reading, for good.",
    ]
    fr = _fx_rules(rules, tmp)
    led, _, _ = extract_run(_fx_analysis(rival_lines=lines), "", "fx/rivals", "", fr)
    if led["conclusion"]["open_rivals"] != len(locked):
        probs.append(
            f"open_rivals {led['conclusion']['open_rivals']}, expected {len(locked)}"
        )
    led0, _, _ = extract_run(
        _fx_analysis(rival_lines=lines[-3:]), "", "fx/closed", "", fr
    )
    if led0["conclusion"]["open_rivals"] != 0:
        probs.append(
            f"no locked phrase gives {led0['conclusion']['open_rivals']} rivals"
        )
    led1, _, _ = extract_run(_fx_analysis(), "", "fx/heading", "", fr)
    if led1["conclusion"]["open_rivals"] != 1:
        probs.append(
            f"phrase in a heading counted: {led1['conclusion']['open_rivals']}, expected 1"
        )
    return probs


def _x09(rules: dict) -> list[str]:
    probs = []
    base = _fx_analysis()
    cases = {
        "no json block": _fx_analysis(rich=False),
        "json does not parse": base.replace(
            '"schema_version": 1,', '"schema_version": 1,,'
        ),
        "no schema_version": base.replace('"schema_version": 1,', ""),
    }
    for label, text in cases.items():
        led, drop, _ = extract_run(text, "", f"fx/{label}", "", rules)
        if led is not None or drop != "no_summary":
            probs.append(f"{label}: drop {drop!r}, expected no_summary")
    led, drop, counts = extract_run(base, "", "fx/gt20", "", rules)
    if (
        drop is not None
        or counts["gt_line_missing"] != 1
        or led["inputs"]["GT-20"]["kind"] != "recalled"
    ):
        probs.append(
            "a ground truth with no section 3 line is not recalled and counted"
        )
    return probs


def _x10(rules: dict, tmp: Path) -> list[str]:
    root = tmp / "runs"
    good = _fx_analysis().encode()
    stream = _fx_stream().encode()
    runs = []
    for rid in ("fx/good", "fx/mismatch", "fx/missing"):
        d = root / rid
        d.mkdir(parents=True)
        (d / "analysis.md").write_bytes(good)
        (d / "stream.jsonl").write_bytes(stream)
        runs.append({"run_id": rid, "files": {
            "analysis.md": {"path": f"{rid}/analysis.md", "sha256": sha256_bytes(good)},
            "stream.jsonl": {"path": f"{rid}/stream.jsonl", "sha256": sha256_bytes(stream)}}})  # fmt: skip
    (root / "fx/mismatch/analysis.md").write_bytes(good + b" ")
    (root / "fx/missing/stream.jsonl").unlink()
    fr = _fx_rules(rules, tmp)
    prompts = load_prompts(fr, Path("/"))
    rows = [{"run_id": r["run_id"], "problem": "fx-problem"} for r in runs]
    report, ledgers = run_extract(rows, {"runs": runs}, root, prompts, fr)
    probs = []
    fails = {f["run_id"]: f["reason"] for f in report["drops"]["extractor_failure"]}
    if sorted(fails) != ["fx/mismatch", "fx/missing"]:
        probs.append(
            f"extractor_failure {sorted(fails)}, expected mismatch and missing"
        )
    if "sha256 mismatch" not in fails.get("fx/mismatch", ""):
        probs.append("the mismatch is not named as a sha256 mismatch")
    if "missing file" not in fails.get("fx/missing", ""):
        probs.append("the missing file is not named")
    if list(ledgers) != ["fx/good"] or report["ledgers"] != 1:
        probs.append(f"ledgers {list(ledgers)}, expected fx/good only")
    return probs


def _x11(rules: dict, tmp: Path) -> list[str]:
    probs = []
    led, _, _ = _rich(rules, tmp)
    for key in ("run_id", "inputs", "chains", "conclusion"):
        if key not in led:
            probs.append(f"ledger lacks {key}")
    for ch in led["chains"].values():
        for s in ch["steps"]:
            if (
                not re.match(r"^C\d+\.\d+$", s["id"])
                or s["kind"] != "judged"
                or s["rating"] is not None
            ):
                probs.append(f"step {s}")
    if set(led["conclusion"]) != {"rests_on", "open_rivals"}:
        probs.append(f"conclusion keys {sorted(led['conclusion'])}")
    if dump(json.loads(dump(led))) != dump(led):
        probs.append("the ledger does not round-trip byte-identically")
    kinds = {v["kind"] for v in led["inputs"].values()}
    if not kinds <= {
        "read_at_source",
        "user_stated",
        "recalled",
        "assumption",
        "unknown_assumption",
    }:
        probs.append(f"input kinds {kinds}")
    if ledger_name("hard-rec3/h-coffee-cart") != "hard-rec3__h-coffee-cart.json":
        probs.append("ledger file name")
    return probs


def _x13(rules: dict, tmp: Path) -> list[str]:
    probs = []
    fr = _fx_rules(rules, tmp)
    prompts = load_prompts(fr, Path("/"))
    if prompts != {"fx-problem": _FX_PROMPT}:
        probs.append("load_prompts returned something other than the prompt field")
    led, _, _ = extract_run(
        _fx_analysis(), _fx_stream(), "fx/key", prompts["fx-problem"], fr
    )
    probs += _expect_kinds(led, ["GT-11", "GT-18", "GT-19"])
    bad = json.loads(json.dumps(fr))
    bad["problem_files"]["fixture"]["sha256"] = "0" * 64
    try:
        load_prompts(bad, Path("/"))
        probs.append("a problem file with the wrong sha256 was accepted")
    except Refusal:
        pass
    return probs


# Hand-transcribed from the three named analyses (sed and grep over their sections 3,
# 4 and 5 and their summary block), independently of this script's parser.
_REAL_RUN_TABLE = {
    "baseline/atmos-mass": {
        "outcome": "ledger",
        "gts": ["GT-1", "GT-2", "GT-3", "GT-4", "GT-5"],
        "steps": {"C1": 4, "C2": 6},
        "cites": {"C1": ["GT-1", "GT-2", "GT-3", "GT-4"],
                  "C2": ["C1", "GT-5", "A-6", "A-5"]},
        "rests_on": ["C1", "C2"],
        "open_rivals": 0,
    },
    "hard-baseline-r2/h-backup-window": {
        "outcome": "ledger",
        "gts": ["GT-1", "GT-2", "GT-3", "GT-4", "GT-5", "GT-6"],
        "steps": {"C1": 2, "C2": 4, "C3": 4, "C4": 5, "C5": 5, "C6": 4, "C7": 2},
        "cites": {"C1": ["GT-1", "GT-2", "GT-5"], "C2": ["C1", "GT-3", "GT-4"],
                  "C3": ["C2", "GT-6", "A-8"], "C4": ["C3", "C1"], "C5": ["C4", "C2"],
                  "C6": ["C3", "C2", "A-9"], "C7": ["GT-1", "GT-2"]},
        "rests_on": ["C1", "C2", "C3", "C4", "C5", "C7"],
        "open_rivals": 0,
    },
    "hard-rec3/h-container-accident": {"outcome": "no_summary"},
}  # fmt: skip


def _x12(rules: dict) -> tuple[list[str], str | None]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    runs_root = REPO_ROOT / manifest["runs_root"]
    if not runs_root.is_dir():
        return [], "X12 skipped: local run backup absent"
    if not _REAL_RUN_TABLE:
        return ["the real-run table is empty"], None
    entries = {e["run_id"]: e for e in manifest["runs"]}
    prompts = load_prompts(rules)
    rows = {r["run_id"]: r for r in json.loads(ROWS_PATH.read_text())["rows"]}
    probs = []
    for run_id, want in _REAL_RUN_TABLE.items():
        files = entries[run_id]["files"]
        analysis = verified_read(runs_root, files["analysis.md"]).decode("utf-8")
        stream = verified_read(runs_root, files["stream.jsonl"]).decode("utf-8")
        led, drop, _counts = extract_run(
            analysis, stream, run_id, prompts[rows[run_id]["problem"]], rules
        )
        if want["outcome"] != (drop or "ledger"):
            probs.append(
                f"{run_id}: outcome {drop or 'ledger'}, expected {want['outcome']}"
            )
            continue
        if led is None:
            continue
        gts = sorted(
            (k for k in led["inputs"] if k.startswith("GT-")), key=lambda s: int(s[3:])
        )
        if gts != want["gts"]:
            probs.append(f"{run_id}: ground truths {gts}, expected {want['gts']}")
        got_chains = {c: len(v["steps"]) for c, v in led["chains"].items()}
        if got_chains != want["steps"]:
            probs.append(
                f"{run_id}: steps per chain {got_chains}, expected {want['steps']}"
            )
        got_cites = {c: sorted(v["cites"]) for c, v in led["chains"].items()}
        if got_cites != {c: sorted(v) for c, v in want["cites"].items()}:
            probs.append(f"{run_id}: cites {got_cites}, expected {want['cites']}")
        if led["conclusion"]["rests_on"] != want["rests_on"]:
            probs.append(f"{run_id}: rests_on {led['conclusion']['rests_on']}")
        if led["conclusion"]["open_rivals"] != want["open_rivals"]:
            probs.append(
                f"{run_id}: open_rivals {led['conclusion']['open_rivals']}, expected {want['open_rivals']}"
            )
    return probs, None


def self_test() -> int:
    failures: list[str] = []
    executed: list[str] = []

    def control(cid: str, problems: list[str], note: str | None = None) -> None:
        executed.append(cid)
        if note:
            print(f"ds-dryrun --self-test: {note}")
        print(f"ds-dryrun --self-test: {cid} {'FAIL' if problems else 'PASS'}")
        if problems:
            failures.append(cid)
            for q in problems:
                print(f"    {q}")

    rules = load_rules()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        led, drop, counts = _rich(rules, tmp)
        if led is None:
            print(f"ds-dryrun --self-test: the rich fixture was dropped ({drop})")
            return 1
        control(
            "X01-read-at-source", _expect_kinds(led, ["GT-1", "GT-2", "GT-3", "GT-4"])
        )
        control("X02-ignored-results", _expect_kinds(led, ["GT-5", "GT-6", "GT-7"]))
        control("X03-websearch-never-read", _expect_kinds(led, ["GT-8"]))
        x04 = _expect_kinds(led, ["GT-9", "GT-10"])
        if "GT-10?" in led["inputs"] or "GT-5?" in led["inputs"]:
            x04.append("a ground-truth id kept its ? mark")
        control("X04-agent-flag-ignored", x04)
        x05 = _expect_kinds(led, [f"GT-{n}" for n in range(11, 19)])
        for claim, want in (("$1,200.", ["1200"]), ("at 5:30", ["5:30"]), ("only 7", []),
                            ("4,250 and 0.5%", ["4250", "0.5"]), ("1,5 and 12", ["1,5", "12"])):  # fmt: skip
            if figures(claim, rules) != want:
                x05.append(
                    f"figures({claim!r}) = {figures(claim, rules)}, expected {want}"
                )
        if backed(["1200"], True, "it is 12000", rules) or not backed(
            ["1200"], True, "it is 1200.", rules
        ):
            x05.append("figure matching does not respect digit boundaries")
        control("X05-user-stated-recalled-normalised", x05)
        control("X06-chains-and-steps", _x06(led, counts))
        x07 = []
        if counts["unknown_assumption"] != ["GT-99", "A-9"]:
            x07.append(
                f"unknown_assumption {counts['unknown_assumption']}, expected GT-99, A-9"
            )
        for i in ("GT-99", "A-9"):
            if led["inputs"].get(i, {}).get("kind") != "unknown_assumption":
                x07.append(f"{i} is not an unknown_assumption input")
        if "X-free" in led["inputs"]:
            x07.append("a cited non-GT, non-A id was added as an input")
        control("X07-unknown-ids", x07)
        control("X08-open-rivals", _x08(rules, tmp))
        control("X09-no-summary", _x09(rules))
        control("X10-manifest-verified", _x10(rules, tmp))
        control("X11-ledger-shape", _x11(rules, tmp))
        x12, note = _x12(rules)
        control("X12-real-runs-structure", x12, note)
        control("X13-problem-key-never-read", _x13(rules, tmp))
        control("Y01-rater-argv", _y01(rules))
        control("Y02-prompt-built-from-checker", _y02(tmp))
        control("Y03-rater-isolation", _y03())
        control("Y04-rater-parse", _y04(rules))
        control("Y05-retries", _y05(tmp, rules))
        control("Y06-limit-detection", _y06(tmp, rules))
        control("Y07-invocation-cap", _y07(tmp, rules))
        control("Y08-resume", _y08(tmp, rules))
        control("Y09-timeout", _y09(tmp, rules))

    r1 = []
    if executed != [c for c in _ROSTER_LOCK if c != "R1-roster-complete"]:
        r1.append(
            f"ROSTER: executed {executed}, the roster lock is {list(_ROSTER_LOCK)}"
        )
    if tuple(_CONTROL_IDS) != _ROSTER_LOCK:
        r1.append("ROSTER-IDS: _CONTROL_IDS differs from the roster lock")
    control("R1-roster-complete", r1)
    if failures:
        print(f"ds-dryrun --self-test: FAIL ({len(failures)} of {len(_CONTROL_IDS)})")
        return 1
    print(f"ds-dryrun --self-test: PASS ({len(_CONTROL_IDS)} controls)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true", help="run the offline controls")
    sub = ap.add_subparsers(dest="cmd")
    ex = sub.add_parser("extract", help="write a ledger for every stored run")
    ex.add_argument("--out", default=str(DEFAULT_OUT))
    ra = sub.add_parser("rate", help="rate the G-97 runs' judged steps, resumable")
    ra.add_argument("--out", default=str(DEFAULT_OUT))
    ra.add_argument("--limit", type=int, default=None)
    ra.add_argument("--claude-bin", default="claude")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        if args.cmd == "extract":
            return cmd_extract(Path(args.out))
        if args.cmd == "rate":
            return cmd_rate(Path(args.out), args.limit, args.claude_bin)
    except Refusal as exc:
        print(f"ds-dryrun: refused: {exc}", file=sys.stderr)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
