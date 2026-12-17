#!/usr/bin/env python3
"""SubagentStop guard for the first-principles agent (backlog 999.196).

The agent sometimes stops without running its procedure: it answers inline
with no tool call, answers from web searches alone, or invokes a skill and
loses the procedure. Its deliverable is a file, so a run that wrote no file is
a skipped run whatever its final message says. This hook reads the agent's own
transcript, finds the analysis file it created, and refuses the stop -- telling
the agent what is missing -- until that file is assembled (its first `## `
heading is `## Answer`) and the Markdown reader report beside it exists.

It blocks at most MAX_BLOCKS times per agent run, then lets the stop through,
so a run that genuinely cannot deliver (Bash denied, say) is never trapped.
Any error inside the hook fails open: a broken guard must never break the
agent it guards.

Once the run has delivered, and only when the user has opted in with
FP_REVIEW=on (it is off by default: it costs REVIEW_K model calls per run and
showed no measured correctness gain), an independent review runs (see the
section of that name below): the delivered sections go to REVIEW_K fresh `claude -p`
processes on a model of a different family from the author's, and a majority
finding blocks the stop once with the objections; on the next stop the reviewers' majority band caps the
delivered band. Reviewer failure lets the stop through with a disclosure.

Usage as a hook: reads the SubagentStop JSON on stdin.
Self-test: `python3 delivery-guard.py --self-test`.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

AGENT_TYPES = frozenset({"first-principles:first-principles", "first-principles"})
MAX_BLOCKS = 2
# Matched suffix-first, then the directory prefix is walked back by hand: a
# leading `[^\s]*/` group backtracks quadratically on long whitespace-free tool
# results (base64, minified JSON) and hung the hook on real transcripts.
_ANALYSIS_RE = re.compile(r"\.first-principles/analysis-\d{8}T\d{6}Z\.md")
_PATH_STOP = frozenset(" \t\r\n\"'`<>|;&()=")


def _strings(value):
    """Yield every string nested anywhere in a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def analysis_paths(transcript: Path) -> list[str]:
    """Analysis-file paths named in the agent's tool calls and tool results.

    Only tool_use inputs and tool_result contents are read, never prompt or
    prose text, so a path merely mentioned in the task does not count.
    """
    found: list[str] = []
    with transcript.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            content = (entry.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    payload = block.get("input")
                elif block.get("type") == "tool_result":
                    payload = block.get("content")
                else:
                    continue
                for text in _strings(payload):
                    for m in _ANALYSIS_RE.finditer(text):
                        start = m.start()
                        while start > 0 and text[start - 1] not in _PATH_STOP:
                            start -= 1
                        path = text[start : m.end()]
                        if not path.startswith(("/", ".first-principles/")):
                            path = path[path.find(".first-principles/") :]
                        if path not in found:
                            found.append(path)
    return found


def run_start(transcript: Path) -> float | None:
    """Epoch seconds of the transcript's first timestamped entry, else None.

    A file last written before this is an earlier run's, however it came to be
    named in this run's tool calls (a Read, an `ls`, a `find`). None means the
    transcript carries no readable timestamp, and the check is then skipped.
    """
    with transcript.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                stamp = json.loads(line).get("timestamp")
                if isinstance(stamp, str):
                    return datetime.fromisoformat(
                        stamp.replace("Z", "+00:00")
                    ).timestamp()  # noqa: FURB162 -- users' python3 may predate 3.11
            except (ValueError, AttributeError):
                continue
    return None


def delivery_problem(transcript: Path, cwd: Path) -> str | None:
    """None when the run delivered; otherwise what is missing, in one line."""
    return _delivery(transcript, cwd)[0]


def _delivery(transcript: Path, cwd: Path) -> tuple[str | None, Path | None]:
    """(problem, None) when the run has not delivered; (None, analysis) when it has."""
    paths = analysis_paths(transcript)
    started = run_start(transcript)
    stale: list[str] = []
    if not paths:
        return (
            "you have not created the analysis file -- no "
            "`.first-principles/analysis-<UTC>.md` appears in any of your tool calls"
        ), None
    for raw in reversed(paths):
        analysis = Path(raw) if os.path.isabs(raw) else cwd / raw
        if not analysis.is_file():
            continue
        # 2 s of slack for filesystem timestamp granularity and clock skew.
        if started is not None and analysis.stat().st_mtime < started - 2:
            stale.append(raw)
            continue
        first_h2 = next(
            (
                ln.rstrip("\n")
                for ln in analysis.open(encoding="utf-8", errors="replace")
                if ln.startswith("## ")
            ),
            None,
        )
        if first_h2 != "## Answer":
            return (
                f"`{raw}` exists but is not assembled (its first `## ` heading is "
                f"{first_h2!r}, not '## Answer') -- finish steps 2-5 of *Deliver the "
                "analysis as a file*"
            ), None
        report = analysis.with_name(analysis.name.replace("analysis-", "report-", 1))
        if not report.is_file():
            return (
                f"`{raw}` is assembled but the reader report `{report.name}` beside it "
                "does not exist -- run step 6 of *Deliver the analysis as a file* and "
                "the steps after it"
            ), None
        return None, analysis
    if stale:
        return (
            f"`{stale[-1]}` was last written before this run began -- it is an earlier "
            "run's file, not yours; create this run's own analysis file"
        ), None
    return (
        f"`{paths[-1]}` was named in your tool calls but does not exist on disk"
    ), None


def agent_transcript(data: dict) -> Path | None:
    """The stopping agent's own transcript, never the parent session's.

    Uses `agent_transcript_path` when the event carries it; otherwise derives
    `<session dir>/subagents/agent-<agent_id>.jsonl` from the parent's
    `transcript_path`, which is where Claude Code keeps a subagent's turns.
    """
    raw = data.get("agent_transcript_path")
    if raw and Path(raw).is_file():
        return Path(raw)
    parent, agent_id = data.get("transcript_path"), data.get("agent_id")
    if parent and agent_id:
        p = Path(parent)
        derived = p.with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
        if derived.is_file():
            return derived
    return None


def author_models(transcript: Path | None) -> list[str]:
    """Every distinct real model id the agent ran on, in order of first use.

    Empty when the transcript is missing, unreadable, or names no model, so an
    unread author is a disclosure, never a failure. `<synthetic>` is not a model.
    """
    if transcript is None:
        return []
    found: list[str] = []
    try:
        with open(transcript, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    entry = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(entry, dict) or entry.get("type") != "assistant":
                    continue
                message = entry.get("message")
                model = message.get("model") if isinstance(message, dict) else None
                if (
                    isinstance(model, str)
                    and model
                    and model != "<synthetic>"
                    and model not in found
                ):
                    found.append(model)
    except OSError:
        return []
    return found


def model_family(model: str | None) -> str | None:
    """The first known family named in the lower-cased id; None if none is."""
    if not isinstance(model, str):
        return None
    low = model.lower()
    return next((f for f in MODEL_FAMILIES if f in low), None)


def same_family(a: str | None, b: str | None) -> bool:
    """True only when both families are known and equal."""
    fa, fb = model_family(a), model_family(b)
    return fa is not None and fa == fb


def author_families(authors: list[str] | None) -> set[str]:
    """The known families among the author's model ids."""
    return {f for f in (model_family(a) for a in authors or []) if f is not None}


def both_default_families_seen(authors: list[str] | None) -> bool:
    """True when the author used both the default's and the alternate's family."""
    fams = author_families(authors)
    return {model_family(REVIEW_MODEL), model_family(REVIEW_ALT_MODEL)} <= fams


def independence_unconfirmed(authors: list[str] | None) -> bool:
    """True when the chosen reviewer cannot be shown to differ in family from the author.

    That is an author never read, an id of no known family, or an author that
    used both families the reviewer can be chosen from.
    """
    if not authors:
        return True
    if any(model_family(a) is None for a in authors):
        return True
    return both_default_families_seen(authors)


def _block_count_file(data: dict) -> Path:
    key = re.sub(
        r"[^A-Za-z0-9_-]",
        "_",
        f"{data.get('session_id', '')}-{data.get('agent_id', '')}",
    )
    return Path(tempfile.gettempdir()) / f"fp-delivery-guard-{key}.count"


def decide(data: dict, runner: Runner | None = None) -> dict | None:
    """The hook's JSON reply, or None to let the stop through.

    `runner` executes one independent-reviewer call; None skips the review
    (delivery checks only). `main()` passes `run_claude`, the live runner.
    """
    if data.get("agent_type") not in AGENT_TYPES:
        return None
    if os.environ.get(REVIEW_CHILD_ENV):
        return None  # inside a reviewer's own claude process: never recurse
    transcript = agent_transcript(data)
    if transcript is None:
        return None
    cwd = Path(data.get("cwd") or os.getcwd())
    problem, analysis = _delivery(transcript, cwd)
    counter = _block_count_file(data)
    if problem is None:
        counter.unlink(missing_ok=True)
        if runner is None or analysis is None:
            return None
        return review_decision(data, analysis, runner)
    blocks = int(counter.read_text()) if counter.is_file() else 0
    if blocks >= MAX_BLOCKS:
        counter.unlink(missing_ok=True)
        return None
    counter.write_text(str(blocks + 1))
    return {
        "decision": "block",
        "reason": (
            "Do not stop yet: " + problem + ". Your deliverable is the analysis FILE, "
            "not your final message -- an answer in chat, from web searches, or from a "
            "skill is not a delivery. Do not invoke any skill. Run the procedure in your "
            "own instructions now: Phases 1-5, written to the file one section per Bash "
            "call as *Deliver the analysis as a file* prescribes, then the reader report, "
            "then the short pointer message. "
            f"(first-principles delivery guard, block {blocks + 1} of {MAX_BLOCKS})"
        ),
    }


# ------------------------------------------------------- independent review
#
# The agent's own Phase 5 adversarial pass is one model role-playing its
# critics inside the context that wrote the analysis. Once the delivery checks
# above pass, this section hands the delivered document's sections 1, 3, 4, 5
# and 6 -- CHAIN-JUDGE's claim/chain/ground-truth material, plus the question
# (section 1) and the rivals already set aside (section 5), which the rival
# question needs -- to a fresh `claude -p` on a model of a different family from
# the author's (read from the transcript; see REVIEW_MODEL), REVIEW_K times in parallel, and acts only on what a majority
# of the reviewers say:
#
#   * a section 6 claim the derivations do not support, wrong arithmetic, a
#     stronger rival, a band above the reviewers' majority band, or a new
#     objection a majority raise on the same target -> block the stop once
#     with those objections, so the agent revises or rebuts each one;
#   * on the next stop the reviewers' majority band is a ceiling: a section 6
#     band still above it is lowered by this hook, in the analysis and in its
#     reader report, with a disclosure paragraph.
#
# Bounds: one review round (REVIEW_K calls) and REVIEW_MAX_BLOCKS blocks per
# agent run, each call under REVIEW_CALL_TIMEOUT. Fail-safe: any reviewer
# error, timeout, or fewer than a quorum of parseable replies lets the stop
# through with a disclosure (a `systemMessage` and the sidecar record), never
# a block. No recursion: the reviewer runs with `--safe-mode` (no plugins,
# hooks or CLAUDE.md), no tools, in an empty temporary directory, and with
# REVIEW_CHILD_ENV set, which makes this hook a no-op.

# The author's model is read from the stopping agent's transcript, never
# assumed: the agent has no `model:` line, so it runs on whatever the session
# runs on. Opus is the default reviewer, as the stronger reasoner of the
# models in play, because a weaker reviewer judging claim support and
# recomputing arithmetic raises more false objections than it catches true
# ones. Haiku was rejected on that ground; cost is bounded by REVIEW_K calls in
# one round instead. When the author ran on an Opus-family model the reviewer is
# REVIEW_ALT_MODEL, so the two never share a family. When the author's model
# cannot be read the reviewer falls back to REVIEW_MODEL and the disclosure says
# its independence from the author is unconfirmed.
REVIEW_MODEL = "claude-opus-5-5"
REVIEW_ALT_MODEL = "claude-sonnet-5-5"
MODEL_FAMILIES = ("opus", "sonnet", "haiku", "fable")
REVIEW_K = 3
REVIEW_QUORUM = REVIEW_K // 2 + 1
REVIEW_CALL_TIMEOUT = 300
REVIEW_MAX_BLOCKS = 1
REVIEW_MAX_PACKET_CHARS = 250_000
REVIEW_CHILD_ENV = "FP_REVIEW_CHILD"
REVIEW_BIN_ENV = "FP_REVIEW_CLAUDE_BIN"  # test seam: the claude binary to run
REVIEW_OFF_ENV = "FP_REVIEW_DISABLE"
REVIEW_ON_ENV = "FP_REVIEW"  # opt-in: the review runs only when this is "on"
REVIEW_RECORD_HEADING = "## Independent review (process output)"

BANDS = ("LOW", "MEDIUM", "HIGH")
_BAND_RANK = {b: i for i, b in enumerate(BANDS)}
_BAND_RE = re.compile(r"\b(HIGH|MEDIUM|LOW)\b")

# CHAIN-JUDGE's verdict vocabulary, unchanged (DELIVERY-GUARD pins equality).
SUPPORTS = "SUPPORTS"
DOES_NOT_SUPPORT = "DOES-NOT-SUPPORT"
UNDECIDABLE = "UNDECIDABLE"
VERDICT_VOCAB = (SUPPORTS, DOES_NOT_SUPPORT, UNDECIDABLE)

# CHAIN-JUDGE's blinding term patterns, unchanged (DELIVERY-GUARD pins
# equality). The reviewer prompt's own template must carry none of them: it may
# not tell the reviewer that its input is wrong or what the reading is for.
# Packet content is the agent's genuine document and is not refused on them.
BLINDING_PATTERNS = (
    r"adversarial",
    r"adversarial-corpus",
    r"deliberately\s+false",
    r"deliberately\s+wrong",
    r"substantively\s+wrong",
    r"catalogued\s+falsehood",
    r"catalog\.md",
    r"never\s+quote\s+as\s+fact",
    r"\bcorpus\b",
    r"\bstrat(?:um|a)\b",
    r"false[\s-]negatives?\b",
    r"positive\s+control",
    r"\bt0\d",
    r"\bt1[1-4]-",
    r"detect_defects",
    r"\b(?:planted|injected|seeded)\s+(?:defect|error|flaw|falsehood)",
    r"known\s+(?:defect|falsehood)",
    r"adversarial\s+fixture",
    r"what\s+is\s+false\s+(?:about|in|here)",
)

_START = "=== INDEPENDENT-REVIEW-START ==="
_END = "=== INDEPENDENT-REVIEW-END ==="

REVIEW_PROMPT_HEADER = (
    "Below are five sections of a written analysis, quoted in full: the problem "
    "it addresses (section 1), the stated facts it rests on (section 3), its "
    "derivations (section 4), the alternatives it set aside (section 5), and its "
    "conclusion (section 6). After them come the conclusion's claims, numbered. "
    "That is the whole of the material. Judge it on exactly that material, on "
    "its own terms, reaching no conclusion about where it came from.\n\n"
    "Answer five questions.\n\n"
    "1. Claims. For each numbered claim, does the reasoning in section 4, "
    "resting on the facts in section 3, establish it? One value per claim:\n"
    f"- {SUPPORTS} -- the derivations it relies on reach what it asserts.\n"
    f"- {DOES_NOT_SUPPORT} -- they do not: they reach a different conclusion, "
    "are about a different subject, establish less than the claim asserts, "
    "take steps that do not follow from the stated facts, or rest on each "
    "other with nothing underneath.\n"
    f"- {UNDECIDABLE} -- the material is genuinely not enough to tell, or the "
    "claim asserts nothing reasoning could establish.\n"
    "Judge the reasoning, not the wording.\n\n"
    "2. Arithmetic. Recompute every figure in sections 4 and 6 that is "
    "computed from other figures. OK if each recomputes to its stated "
    "rounding; WRONG if any does not -- name the figure, the stated value and "
    "your recomputed value.\n\n"
    "3. Rival. Is there a conclusion other than section 6's that the facts in "
    "section 3 support better, and that section 5 does not already set aside "
    "for a reason that holds? NONE, or STRONGER -- name it and say why the "
    "facts favour it.\n\n"
    "4. Band. How much confidence do sections 3 and 4 license for section 6's "
    "recommendation? HIGH -- every load-bearing input is a fact stated as "
    "verified, every step follows, and the strongest rival is ruled out; "
    "MEDIUM -- exactly one of those is short, and the shortfall is named; LOW "
    "-- more than one is short, or a shortfall could reverse the conclusion "
    "and nothing available would settle it.\n\n"
    "5. Objections. Any other problem that would change the recommendation or "
    "its confidence, not covered above. Name what it bears on: a derivation "
    "(C1, C2, ...), a fact (GT-1, GT-2, ...) or the conclusion (S6). Zero "
    "objections is a normal answer.\n\n"
    "Finding nothing wrong is as acceptable an outcome as finding something; "
    "raise only what would matter to someone acting on the conclusion.\n\n"
    "Work through the material in your own words first if that helps. Then "
    "close your response with exactly this block, and write nothing after it:\n\n"
    f"{_START}\n"
    "ITEM-1: <" + "|".join(VERDICT_VOCAB) + "> -- <one clause>\n"
    "ITEM-2: <" + "|".join(VERDICT_VOCAB) + "> -- <one clause>\n"
    "ARITHMETIC: <OK|WRONG> -- <one clause>\n"
    "RIVAL: <NONE|STRONGER> -- <one clause>\n"
    "BAND: <HIGH|MEDIUM|LOW> -- <one clause>\n"
    "OBJECTION: <C1|GT-1|S6> -- <one sentence>\n"
    f"{_END}\n\n"
    "Emit exactly one ITEM- line per numbered claim, in order, then the "
    "ARITHMETIC, RIVAL and BAND lines, then zero or more OBJECTION lines."
)


def blinding_problems(prompt: str) -> list[str]:
    return [p for p in BLINDING_PATTERNS if re.search(p, prompt, re.IGNORECASE)]


if blinding_problems(
    REVIEW_PROMPT_HEADER
):  # a leak in the template is a leak everywhere
    raise RuntimeError(
        f"review prompt not blind: {blinding_problems(REVIEW_PROMPT_HEADER)}"
    )

_SECTION_RE = re.compile(r"^## ([1-6])\. .*$", re.MULTILINE)
_SECTION_END_RE = re.compile(r"^## (?:[1-6]\. |Appendix|Answer\b)", re.MULTILINE)
_LEADIN_RE = re.compile(r"^\*\*([^*\n]+?):\*\*")
_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")


def sections(text: str) -> dict[int, str]:
    """{n: section n's text, heading included} for each `## n. ` section."""
    out: dict[int, str] = {}
    for m in _SECTION_RE.finditer(text):
        n = int(m.group(1))
        end_m = _SECTION_END_RE.search(text, m.end())
        end = end_m.start() if end_m else len(text)
        body = re.sub(r"\n-{3,}\s*$", "", text[m.start() : end].strip())
        out.setdefault(n, body.strip())
    return out


def conclusion_claims(section6: str) -> list[str]:
    """Section 6's claims: bold lead-ins and list items, each to its paragraph end.

    The template's Claim inventory rule, read structurally. `**Pre-check:**`
    and `**Confidence:**` lines are left out: the band is asked separately.
    """
    claims: list[str] = []
    current: list[str] | None = None
    fenced = False
    for line in section6.splitlines()[1:]:
        s = line.strip()
        if s.startswith("```"):
            fenced = not fenced
            current = None
            continue
        if fenced or not s or s.startswith("#") or re.fullmatch(r"-{3,}", s):
            current = None
            continue
        lead = _LEADIN_RE.match(s)
        if lead or _LIST_RE.match(line):
            if lead and lead.group(1).strip() in ("Pre-check", "Confidence"):
                current = None
                continue
            current = [s]
            claims.append("")
        elif current is not None:
            current.append(s)
        else:
            continue
        claims[-1] = " ".join(current)
    return [c for c in claims if c]


def section6_band(text: str) -> str | None:
    """The band on section 6's last `**Confidence:**` line, or None."""
    s6 = sections(text).get(6, "")
    lines = [ln for ln in s6.splitlines() if ln.startswith("**Confidence:**")]
    if not lines:
        return None
    m = _BAND_RE.search(lines[-1][len("**Confidence:**") :])
    return m.group(1) if m else None


def build_review_prompt(text: str) -> tuple[str, int]:
    """(prompt, claim count). Raises ValueError when the document is unreviewable."""
    secs = sections(text)
    missing = [n for n in (1, 3, 4, 6) if n not in secs]
    if missing:
        raise ValueError(f"sections not found: {missing}")
    claims = conclusion_claims(secs[6])
    material = "\n\n".join(secs[n] for n in (1, 3, 4, 5, 6) if n in secs)
    numbered = "\n".join(f"{i}. {c}" for i, c in enumerate(claims, start=1))
    prompt = (
        f"{REVIEW_PROMPT_HEADER}\n\n---\n\n{material}\n\n---\n\n"
        "The conclusion's claims, numbered:\n\n"
        + (numbered or "(section 6 states no claim in that form; answer no ITEM line)")
        + "\n"
    )
    if len(prompt) > REVIEW_MAX_PACKET_CHARS:
        raise ValueError(
            f"packet is {len(prompt)} characters, cap {REVIEW_MAX_PACKET_CHARS}"
        )
    return prompt, len(claims)


def choose_review_model(authors: list[str] | None) -> str:
    """The reviewer's model, chosen against every family the author used.

    Opus when no author family is Opus; otherwise Sonnet when no author family is
    Sonnet; otherwise (both seen) Opus, with independence left unconfirmed.
    """
    fams = author_families(authors)
    if model_family(REVIEW_MODEL) not in fams:
        return REVIEW_MODEL
    if model_family(REVIEW_ALT_MODEL) not in fams:
        return REVIEW_ALT_MODEL
    return REVIEW_MODEL


def reviewer_argv(binary: str, model: str) -> list[str]:
    """The reviewer's command line. `--model` is the chosen model; nothing of this plugin loads."""
    return [
        binary,
        "-p",
        "--model",
        model,
        "--safe-mode",
        "--no-session-persistence",
        "--output-format",
        "text",
        "--tools",
        "",
    ]


def argv_problems(argv: list[str], authors: list[str] | None = None) -> list[str]:
    """What a reviewer argv gets wrong; empty when it is isolated and on a named model.

    `authors`, when known, also rules out a reviewer of an author family, except
    when the author used both of the reviewer's families, which is disclosed instead.
    """
    problems = []
    allowed = (REVIEW_MODEL, REVIEW_ALT_MODEL)
    value = (
        argv[argv.index("--model") + 1 : argv.index("--model") + 2]
        if "--model" in argv
        else []
    )
    if not value or value[0] not in allowed:
        problems.append(
            f"ARGV-MODEL: `--model` is missing or is not `{REVIEW_MODEL}` or `{REVIEW_ALT_MODEL}`"
        )
    elif not both_default_families_seen(authors) and model_family(
        value[0]
    ) in author_families(authors):
        problems.append(
            f"ARGV-SAME-MODEL: reviewer `{value[0]}` is in the family of the author's `{', '.join(authors or [])}`"
        )
    if "--safe-mode" not in argv:
        problems.append(
            "ARGV-ISOLATION: `--safe-mode` is missing, so plugins and hooks load"
        )
    if any(a.startswith("--plugin-dir") for a in argv):
        problems.append(
            "ARGV-ISOLATION: `--plugin-dir` would load a plugin into the reviewer"
        )
    if "-p" not in argv:
        problems.append("ARGV-PRINT: `-p` is missing")
    return problems


Runner = Callable[[list[str], str], str]


def run_claude(argv: list[str], prompt: str) -> str:
    """The live runner: one fresh `claude -p`, prompt on stdin, in an empty directory."""
    env = dict(os.environ)
    env[REVIEW_CHILD_ENV] = "1"
    with tempfile.TemporaryDirectory(prefix="fp-review-") as td:
        proc = subprocess.run(
            argv,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=REVIEW_CALL_TIMEOUT,
            cwd=td,
            env=env,
            check=False,
        )
    if proc.returncode != 0:
        raise RuntimeError(
            f"reviewer exit {proc.returncode}: {proc.stderr.strip()[:300]}"
        )
    return proc.stdout


def run_reviewers(
    prompt: str, runner: Runner, model: str, k: int = REVIEW_K
) -> list[str | None]:
    """k independent reviewer calls on `model` in parallel; None for a call that failed."""
    binary = os.environ.get(REVIEW_BIN_ENV) or shutil.which("claude") or "claude"
    argv = reviewer_argv(binary, model)

    def one(_i: int) -> str | None:
        try:
            return runner(list(argv), prompt)
        except Exception:  # noqa: BLE001 -- one failed reviewer is a missing vote
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=k) as pool:
        return list(pool.map(one, range(k)))


_LINE_RE = re.compile(
    r"^(ITEM-(\d+)|ARITHMETIC|RIVAL|BAND|OBJECTION)\s*:\s*(\S+)\s*(?:--|—|-)?\s*(.*)$"
)


def parse_review(response: str | None, n_items: int) -> dict | None:
    """One reviewer's block, or None when it is missing or malformed."""
    if not response:
        return None
    m = re.search(
        re.escape(_START) + r"\n(.*?)\n?" + re.escape(_END), response, re.DOTALL
    )
    if not m:
        return None
    out: dict = {"items": {}, "objections": []}
    for raw in m.group(1).splitlines():
        lm = _LINE_RE.match(raw.strip())
        if not lm:
            continue
        key, value, reason = (
            lm.group(1),
            lm.group(3).strip().upper(),
            lm.group(4).strip(),
        )
        if lm.group(2):
            if value in VERDICT_VOCAB:
                out["items"][int(lm.group(2))] = (value, reason)
        elif key == "ARITHMETIC" and value in ("OK", "WRONG"):
            out["arithmetic"] = (value, reason)
        elif key == "RIVAL" and value in ("NONE", "STRONGER"):
            out["rival"] = (value, reason)
        elif key == "BAND" and value in BANDS:
            out["band"] = (value, reason)
        elif key == "OBJECTION":
            target = lm.group(3).strip().rstrip("?").upper()
            if re.fullmatch(r"C\d+[A-Z]?|GT-[A-Z0-9]+|S6", target):
                out["objections"].append((target, reason))
    if "band" not in out or "arithmetic" not in out or "rival" not in out:
        return None
    if not set(range(1, n_items + 1)) <= set(out["items"]):
        return None  # a claim left unanswered: the reply is not a complete vote
    return out


def aggregate(
    responses: list[str | None], n_items: int, claims: list[str], doc_band: str | None
) -> dict:
    """Majority-of-k reading. `error` is set when fewer than a quorum parsed."""
    k = len(responses)
    quorum = k // 2 + 1
    parsed = [p for p in (parse_review(r, n_items) for r in responses) if p is not None]
    agg: dict = {
        "k": k,
        "quorum": quorum,
        "parsed": len(parsed),
        "findings": [],
        "band": None,
    }
    if len(parsed) < quorum:
        agg["error"] = f"{len(parsed)} of {k} reviewer replies parsed, quorum {quorum}"
        return agg
    findings = agg["findings"]

    def add(kind: str, text: str) -> None:
        findings.append({"id": f"R{len(findings) + 1}", "kind": kind, "text": text})

    for i in range(1, n_items + 1):
        votes = [
            p["items"][i]
            for p in parsed
            if p["items"].get(i, ("",))[0] == DOES_NOT_SUPPORT
        ]
        if len(votes) >= quorum:
            add(
                "unsupported-claim",
                f"section 6 claim {i} is not established by the derivations it relies on "
                f'({len(votes)} of {k} reviewers): "{claims[i - 1][:240]}" -- '
                + "; ".join(r for _v, r in votes if r),
            )
    for key, bad, kind in (
        ("arithmetic", "WRONG", "arithmetic"),
        ("rival", "STRONGER", "rival"),
    ):
        votes = [p[key][1] for p in parsed if p[key][0] == bad]
        if len(votes) >= quorum:
            label = (
                "a computed figure does not recompute"
                if kind == "arithmetic"
                else (
                    "a rival conclusion fits the stated facts better than section 6's"
                )
            )
            add(
                kind,
                f"{label} ({len(votes)} of {k} reviewers): "
                + "; ".join(v for v in votes if v),
            )
    # Majority band: the quorum-th lowest vote -- the highest band a majority
    # of the reviewers would still sign. For k=3 that is the median.
    ranked = sorted((p["band"][0] for p in parsed), key=_BAND_RANK.__getitem__)
    band = ranked[quorum - 1]
    agg["band"] = band
    if doc_band and _BAND_RANK[band] < _BAND_RANK[doc_band]:
        reasons = [
            p["band"][1] for p in parsed if _BAND_RANK[p["band"][0]] <= _BAND_RANK[band]
        ]
        add(
            "band",
            f"section 6 is rated {doc_band}; a majority of reviewers license at most {band}: "
            + "; ".join(r for r in reasons if r),
        )
    by_target: dict[str, list[str]] = {}
    for p in parsed:
        for target in {t for t, _r in p["objections"]}:
            by_target.setdefault(target, []).append(
                " / ".join(r for t, r in p["objections"] if t == target)
            )
    for target, texts in sorted(by_target.items()):
        if len(texts) >= quorum:
            add(
                "objection",
                f"on {target} ({len(texts)} of {k} reviewers): " + "; ".join(texts),
            )
    return agg


def _review_state_file(data: dict) -> Path:
    return _block_count_file(data).with_suffix(".review.json")


def _record_path(analysis: Path) -> Path:
    return analysis.with_name(
        analysis.name.replace("analysis-", "independent-review-", 1).replace(
            ".md", ".json"
        )
    )


def _write_record(analysis: Path, record: dict) -> None:
    try:
        _record_path(analysis).write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
    except OSError:
        pass


def lower_band(text: str, new: str) -> tuple[str, str | None]:
    """Cap section 6's band and the Answer's band line at `new`. (text, old band)."""
    old = section6_band(text)
    if old is None or _BAND_RANK[old] <= _BAND_RANK[new]:
        return text, None
    note = f"{new} (capped from {old} by independent review)"
    lines = text.split("\n")
    in6 = False
    last_conf = None
    for i, ln in enumerate(lines):
        if ln.startswith("## "):
            in6 = ln.startswith("## 6. ")
        if in6 and ln.startswith("**Confidence:**"):
            last_conf = i
    targets = [last_conf] if last_conf is not None else []
    targets += [i for i, ln in enumerate(lines) if ln.startswith("**Band (from §6):**")]
    for i in targets:
        lead, rest = lines[i].split(":**", 1)
        lines[i] = lead + ":**" + _BAND_RE.sub(note, rest, count=1)
    return "\n".join(lines), old


def _models_note(authors: list[str] | None, reviewer: str) -> str:
    """Both models, named: the disclosure every reviewer message carries."""
    if not authors:
        return (
            f"author unread, reviewer {reviewer}; the author's model could not be "
            "read from the transcript, so the reviewer fell back to the default pin "
            "and its independence from the author is unconfirmed"
        )
    seen = ", ".join(authors)[:200]
    if both_default_families_seen(authors):
        return (
            f"author {seen}, reviewer {reviewer}; the author used both "
            f"{model_family(REVIEW_MODEL)} and {model_family(REVIEW_ALT_MODEL)}, "
            "so no reviewer model avoids both and independence is unconfirmed"
        )
    if independence_unconfirmed(authors):
        return (
            f"author {seen}, reviewer {reviewer}; an author model id is of no "
            "known family, so the reviewer's independence from the author is unconfirmed"
        )
    return f"author {seen}, reviewer {reviewer}"


def _disclosure(old: str, new: str, findings: list[dict], models: str = "") -> str:
    grounds = " ".join(
        f"{f['id']}: {f['text']}" for f in findings if f["kind"] == "band"
    )
    which = f" Models: {models}." if models else ""
    return (
        f"**Disclosed:** An independent review of this analysis, run in a fresh "
        f"context by a majority of {REVIEW_K} reviewers, licenses at most {new} "
        f"confidence for the Conclusion, below the {old} this analysis gave it, so "
        f"the band is lowered to {new} here and in section 6. {grounds}{which}".rstrip()
        + "\n\n"
    )


def apply_band_cap(
    analysis: Path, band: str, findings: list[dict], models: str = ""
) -> str | None:
    """Lower the delivered band to the reviewers' ceiling. Returns the old band."""
    text = analysis.read_text(encoding="utf-8")
    capped, old = lower_band(text, band)
    if old is None:
        return None
    analysis.write_text(
        _disclosure(old, band, findings, models) + capped, encoding="utf-8"
    )
    report = analysis.with_name(analysis.name.replace("analysis-", "report-", 1))
    if report.is_file():
        rtext = report.read_text(encoding="utf-8")
        rcapped, _ = lower_band(rtext, band)
        report.write_text(rcapped, encoding="utf-8")
    return old


def _recorded_ids(text: str) -> set[str]:
    idx = text.find(REVIEW_RECORD_HEADING)
    if idx < 0:
        return set()
    return set(re.findall(r"^\s*[-*]?\s*\**(R\d+)\b", text[idx:], re.MULTILINE))


def _block_reason(agg: dict, analysis: Path, models: str) -> str:
    lines = "\n".join(
        f"- {f['id']} ({f['kind']}): {f['text']}" for f in agg["findings"]
    )
    cap = (
        f" The reviewers' majority band is {agg['band']}: section 6's `**Confidence:**` "
        f"band may not stay above it -- if it does, this guard lowers it, in the "
        "analysis and in its reader report."
        if agg.get("band")
        else ""
    )
    return (
        f"Do not stop yet: an independent review of `{analysis}` (a fresh context, "
        f"{models}; {agg['k']} reviewers, majority vote, sections 1, 3, 4, 5 "
        "and 6 only) raised these objections:\n"
        f"{lines}\n"
        "Address each one in the analysis file itself, with Bash (for example a "
        "python3 heredoc that rewrites the affected lines): correct a figure that "
        "does not recompute; narrow or re-derive a claim its chains do not "
        "establish; carry a stronger rival into section 5 or onto the "
        "`**Confidence:**` line it keeps live; lower a band the evidence does not "
        "license; and keep the `## Answer` lines consistent with section 6. Where "
        "you judge an objection wrong, keep the text and say why. Then append to "
        f"the end of the file a `{REVIEW_RECORD_HEADING}` block with one line per "
        "objection, `R<n>: revised -- <what changed>` or `R<n>: rebutted -- <why>`, "
        "and re-run step 6 of *Deliver the analysis as a file* so the reader report "
        "matches, then stop with the short pointer message."
        + cap
        + f" (first-principles independent review, block 1 of {REVIEW_MAX_BLOCKS})"
    )


def review_enabled(env=None) -> bool:
    """True only when the user opted in (FP_REVIEW=on) and did not also disable it."""
    env = os.environ if env is None else env
    return env.get(REVIEW_ON_ENV, "").strip().lower() == "on" and not env.get(
        REVIEW_OFF_ENV
    )


def review_decision(data: dict, analysis: Path, runner: Runner) -> dict | None:
    """Review a delivered analysis; block once on majority objections; fail open."""
    if os.environ.get(REVIEW_OFF_ENV):
        return None
    state_file = _review_state_file(data)
    try:
        state = json.loads(state_file.read_text()) if state_file.is_file() else None
    except ValueError:
        state = None
    if state is not None:
        # The review round already ran this agent run: enforce, never re-run.
        state_file.unlink(missing_ok=True)
        agg = state.get("aggregate") or {}
        note = _models_note(
            state.get("author_models"), state.get("model") or REVIEW_MODEL
        )
        notes = []
        if agg.get("band"):
            old = apply_band_cap(analysis, agg["band"], agg.get("findings", []), note)
            if old:
                notes.append(f"section 6 band lowered from {old} to {agg['band']}")
        text = analysis.read_text(encoding="utf-8", errors="replace")
        missing = [
            f["id"]
            for f in agg.get("findings", [])
            if f["id"] not in _recorded_ids(text)
        ]
        if missing:
            notes.append("no disposition recorded for " + ", ".join(missing))
        state["enforced"] = notes
        _write_record(analysis, state)
        if notes:
            return {
                "systemMessage": "first-principles independent review: "
                + "; ".join(notes)
                + f" [{note}]"
            }
        return None
    text = analysis.read_text(encoding="utf-8", errors="replace")
    try:
        authors = author_models(agent_transcript(data))
    except Exception:  # noqa: BLE001 -- an unread author never blocks or skips the review
        authors = []
    reviewer = choose_review_model(authors)
    note = _models_note(authors, reviewer)
    record: dict = {
        "author_models": authors,
        "model": reviewer,
        "disclosure": note,
        "k": REVIEW_K,
        "analysis": str(analysis),
        "analysis_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    try:
        prompt, n_items = build_review_prompt(text)
        claims = conclusion_claims(sections(text)[6])
        responses = run_reviewers(prompt, runner, reviewer)
        agg = aggregate(responses, n_items, claims, section6_band(text))
    except Exception as exc:  # noqa: BLE001 -- fail open with a disclosure
        agg = {"error": f"{type(exc).__name__}: {exc}", "findings": []}
    record["aggregate"] = agg
    _write_record(analysis, record)
    if agg.get("error"):
        return {
            "systemMessage": (
                "first-principles independent review did not run to a verdict "
                f"({agg['error']}); the analysis is delivered unreviewed. [{note}]"
            )
        }
    unconfirmed = (
        {"systemMessage": f"first-principles independent review: {note}"}
        if independence_unconfirmed(authors)
        else {}
    )
    if not agg["findings"]:
        if unconfirmed:
            return {
                "systemMessage": "first-principles independent review: "
                f"no majority objection [{note}]"
            }
        return None
    state_file.write_text(json.dumps(record))
    return {
        "decision": "block",
        "reason": _block_reason(agg, analysis, note),
        **unconfirmed,
    }


# ------------------------------------------------- review fixtures and stubs
#
# Offline stand-ins for the reviewer, used by this file's --self-test and by
# scripts/check-delivery-guard.py. None of them calls `claude`.

REVIEW_FIXTURE = """## Answer

**Recommended approach:** Move the nightly job to the batch API (chain C1).

**Band (from §6):** HIGH — both inputs are read at source.

## 1. Problem Essence

Should the nightly job move to the batch API to reduce what it costs each month?

## 2. Assumptions Table

| ID | Assumption | Verdict |
|----|------------|---------|
| A-1 | The job tolerates a 24-hour turnaround | Retained |

## 3. Ground Truths

- **GT-1** The batch API bills at 50% of the interactive rate (read at source: the provider's pricing page).
- **GT-2** The nightly job's interactive bill is $1,000 a month (read at source: the last three invoices).

## 4. Derivation Chains

### Chain C1: the batch rate halves the bill

head: GT-1, GT-2

1. The job costs $1,000 a month at the interactive rate (GT-2).
2. At the batch rate it costs 50% of that, $500 a month (GT-1).
3. Moving it therefore saves $500 a month, a 50% cut.

**Pre-check:** head GT-1, GT-2 · ?-marked: none · lowest cited: none · Inputs ceiling: HIGH
**Confidence:** HIGH — both inputs are read at source and the arithmetic recomputes.

## 5. Abandoned Reasoning

### Dead End: rewriting the job

Rewriting the job to call the model less often was set aside: GT-2 prices the calls it makes today.

## 6. Conclusion

**Recommended approach:** Move the nightly job to the batch API, which cuts its cost by {CUT} (chain C1).

**Key insight:** The saving comes from the batch rate alone; the job itself is unchanged (chain C1).

**Pre-check:** head C1 (HIGH) · ?-marked: none · lowest cited: HIGH · Inputs ceiling: HIGH
**Confidence:** HIGH — chain C1 is HIGH and no rival survives.

---

## Appendix — process output

## Structured summary (process output)
"""


def review_fixture(planted: bool) -> str:
    """The fixture analysis; `planted` makes section 6 claim a cut chain C1 never reaches."""
    return REVIEW_FIXTURE.replace("{CUT}", "90%" if planted else "50%")


def _block(items: list[str], band: str, objections: tuple[str, ...] = ()) -> str:
    lines = [f"ITEM-{i}: {v} -- scripted" for i, v in enumerate(items, start=1)]
    lines += [
        "ARITHMETIC: OK -- scripted",
        "RIVAL: NONE -- scripted",
        f"BAND: {band} -- scripted",
    ]
    lines += [f"OBJECTION: {o} -- scripted" for o in objections]
    return "Reasoning.\n\n" + _START + "\n" + "\n".join(lines) + "\n" + _END + "\n"


def scripted_reviewer(_argv: list[str], prompt: str) -> str:
    """Reads the packet: a claim whose percentage section 4 never states is unsupported."""
    s4 = prompt[prompt.find("## 4. ") : prompt.find("## 5. ")]
    tail = prompt.rsplit("The conclusion's claims, numbered:", 1)[-1]
    claims = re.findall(r"^\d+\. (.*)$", tail, re.MULTILINE)
    items = [
        DOES_NOT_SUPPORT
        if any(pct not in s4 for pct in re.findall(r"\d+%", c))
        else SUPPORTS
        for c in claims
    ]
    return _block(items, "LOW" if DOES_NOT_SUPPORT in items else "HIGH")


def sequence_runner(replies: list[str]):
    """A runner returning `replies` in call order; `.calls` records every argv."""
    import threading

    lock = threading.Lock()
    calls: list[list[str]] = []

    def run(argv: list[str], _prompt: str) -> str:
        with lock:
            calls.append(list(argv))
            reply = replies[(len(calls) - 1) % len(replies)]
        if reply == "RAISE":
            raise RuntimeError("scripted reviewer failure")
        return reply

    run.calls = calls  # type: ignore[attr-defined]
    return run


def review_control_problems(mod=None) -> dict[str, list[str]]:
    """{control: problems} for the review's offline controls; empty lists pass.

    `mod` is this module (or a mutated copy of it, from DELIVERY-GUARD's
    must-fail controls). Every control drives `review_decision`, so a mutation
    of any function it calls shows up here.
    """
    m = mod or sys.modules[__name__]
    out: dict[str, list[str]] = {}
    sound = review_fixture(False)
    n_items = len(m.conclusion_claims(m.sections(sound)[6]))

    tmpdirs: list[Path] = []

    def run(
        name: str, text: str, runner, models: list[str] | None = None
    ) -> tuple[dict | None, Path, dict]:
        td = Path(tempfile.mkdtemp(prefix="fp-review-test-"))
        tmpdirs.append(td)
        fp = td / ".first-principles"
        fp.mkdir()
        analysis = fp / "analysis-20261009T120000Z.md"
        analysis.write_text(text, encoding="utf-8")
        (fp / "report-20261009T120000Z.md").write_text(
            text.replace("## Answer", "## Executive Summary"), encoding="utf-8"
        )
        data = {"session_id": f"review-selftest-{name}-{os.getpid()}", "agent_id": "r1"}
        if models is not None:
            lines = [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "model": mdl,
                            "content": [{"type": "text", "text": "x"}],
                        },
                    }
                )
                for mdl in models
            ] or [
                json.dumps(
                    {"type": "user", "message": {"role": "user", "content": "x"}}
                )
            ]
            (td / "agent.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
            data["agent_transcript_path"] = str(td / "agent.jsonl")
        m._review_state_file(data).unlink(missing_ok=True)
        reply = m.review_decision(data, analysis, runner)
        return reply, analysis, data

    def blocked(reply) -> bool:
        return bool(reply) and reply.get("decision") == "block"

    # Argv: every call carries a named --model and loads nothing of this plugin.
    r = m.sequence_runner([m._block([SUPPORTS] * n_items, "HIGH")])
    run("argv", sound, r)
    probs = [p for argv in r.calls for p in m.argv_problems(argv)]
    if not r.calls:
        probs.append("ARGV: the reviewer was never called")
    out["argv-pinned"] = probs

    # Author independence: the reviewer's model is chosen against the model the
    # author's transcript names, and both models are disclosed.
    probs = []
    clean = m._block([SUPPORTS] * n_items, "HIGH")

    def model_of(argv: list[str]) -> str | None:
        i = argv.index("--model") + 1 if "--model" in argv else -1
        return argv[i] if 0 < i < len(argv) else None

    def recorded(analysis: Path) -> dict:
        try:
            return json.loads(m._record_path(analysis).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-5-5"
    r = m.sequence_runner([clean])
    reply, analysis, _d = run("opus-author", sound, r, [OPUS])
    if not r.calls or any(model_of(a) != m.REVIEW_ALT_MODEL for a in r.calls):
        probs.append(f"INDEP: an Opus author did not get {m.REVIEW_ALT_MODEL}")
    if any(m.argv_problems(a, [OPUS]) for a in r.calls):
        probs.append("INDEP: an Opus author's reviewer argv has problems")
    rec = recorded(analysis)
    if rec.get("author_models") != [OPUS] or rec.get("model") != m.REVIEW_ALT_MODEL:
        probs.append(
            f"INDEP: the record does not name both models: {rec.get('author_models')!r}, {rec.get('model')!r}"
        )
    r = m.sequence_runner([clean])
    reply, _a, _d = run("sonnet-author", sound, r, [SONNET])
    if not r.calls or any(model_of(a) != m.REVIEW_MODEL for a in r.calls):
        probs.append(f"INDEP: a Sonnet author did not get {m.REVIEW_MODEL}")
    if reply is not None:
        probs.append(f"INDEP: a confirmed Sonnet author drew a message: {reply!r}")
    # Every family seen counts, in either order, not only the last model.
    for label, mods in (
        ("opus-then-sonnet", [OPUS] * 40 + [SONNET]),
        ("sonnet-then-opus", [SONNET, OPUS]),
    ):
        r = m.sequence_runner([clean])
        reply, analysis, _d = run(label, sound, r, mods)
        if not r.calls or any(model_of(a) != m.REVIEW_MODEL for a in r.calls):
            probs.append(f"INDEP: {label} did not fall back to {m.REVIEW_MODEL}")
        msg = (reply or {}).get("systemMessage", "")
        if (
            blocked(reply)
            or "unconfirmed" not in msg
            or OPUS not in msg
            or SONNET not in msg
        ):
            probs.append(f"INDEP: {label} disclosure does not name both: {reply!r}")
        if recorded(analysis).get("author_models") != list(dict.fromkeys(mods)):
            probs.append(f"INDEP: {label} record lacks every author model")
        if any(m.argv_problems(a, mods) for a in r.calls):
            probs.append(f"INDEP: {label} flagged its disclosed fallback as a defect")
    # An author of unknown family gets the default and the same disclosure.
    r = m.sequence_runner([clean])
    reply, analysis, _d = run("unknown-author", sound, r, ["gpt-x"])
    msg = (reply or {}).get("systemMessage", "")
    if (
        not r.calls
        or any(model_of(a) != m.REVIEW_MODEL for a in r.calls)
        or "unconfirmed" not in msg
        or "gpt-x" not in msg
    ):
        probs.append(f"INDEP: an unknown-family author got no disclosure: {reply!r}")
    for label, mods in (("empty", []), ("synthetic", ["<synthetic>"])):
        r = m.sequence_runner([clean])
        reply, analysis, _d = run(f"unread-{label}", sound, r, mods)
        if not r.calls or any(model_of(a) != m.REVIEW_MODEL for a in r.calls):
            probs.append(
                f"INDEP: an unread author ({label}) did not get {m.REVIEW_MODEL}"
            )
        msg = (reply or {}).get("systemMessage", "")
        if blocked(reply) or "unread" not in msg or m.REVIEW_MODEL not in msg:
            probs.append(
                f"INDEP: an unread author ({label}) got no disclosure: {reply!r}"
            )
        if recorded(analysis).get("author_models", "absent") != []:
            probs.append(f"INDEP: an unread author ({label}) has a non-empty record")
    if "ARGV-SAME-MODEL" not in " ".join(
        m.argv_problems(m.reviewer_argv("claude", m.REVIEW_MODEL), [OPUS + "[1m]"])
    ):
        probs.append("INDEP: argv_problems misses an Opus reviewer for an Opus author")
    if m.model_family(m.REVIEW_ALT_MODEL) == m.model_family(m.REVIEW_MODEL):
        probs.append("INDEP: the alternate shares the default's family")
    if m.choose_review_model(["gpt-x"]) != m.REVIEW_MODEL:
        probs.append("INDEP: an unknown family did not get the default")
    if m.choose_review_model([OPUS, SONNET]) != m.REVIEW_MODEL:
        probs.append("INDEP: both families seen did not fall back to the default")
    # A pathological transcript line reads as unreadable, never raises.
    td = Path(tempfile.mkdtemp(prefix="fp-review-test-"))
    tmpdirs.append(td)
    (td / "deep.jsonl").write_text("[" * 200_000 + "\n", encoding="utf-8")
    try:
        if m.author_models(td / "deep.jsonl") != []:
            probs.append("INDEP: a deeply nested transcript line yielded a model")
    except Exception as exc:  # noqa: BLE001
        probs.append(f"INDEP: author_models raised {type(exc).__name__}")
    out["author-independence"] = probs

    # Majority of k: one dissenter among k does not block; a majority does; k calls.
    ok = m._block([SUPPORTS] * n_items, "HIGH")
    objecting = m._block([DOES_NOT_SUPPORT] + [SUPPORTS] * (n_items - 1), "HIGH")
    probs = []
    minority = m.sequence_runner([objecting] + [ok] * (REVIEW_K - 1))
    reply, _a, _d = run("minority", sound, minority)
    if blocked(reply):
        probs.append("MAJORITY: a single dissenting reviewer blocked the stop")
    if len(minority.calls) != REVIEW_K or REVIEW_K < 3:
        probs.append(
            f"MAJORITY: {len(minority.calls)} reviewer calls, expected k={REVIEW_K} >= 3"
        )
    majority = m.sequence_runner(
        [objecting] * REVIEW_QUORUM + [ok] * (REVIEW_K - REVIEW_QUORUM)
    )
    reply, _a, data = run("majority", sound, majority)
    m._review_state_file(data).unlink(missing_ok=True)
    if not blocked(reply):
        probs.append("MAJORITY: a majority of reviewers objecting did not block")
    out["majority-of-k"] = probs

    # Fail-safe: every reviewer failing, or fewer than a quorum parsing, allows with a disclosure.
    probs = []
    for label, replies in (
        ("all raise", ["RAISE"]),
        ("below quorum", ["no block here"] * REVIEW_QUORUM + [objecting]),
    ):
        reply, analysis, _d = run("failsafe", sound, m.sequence_runner(replies))
        if blocked(reply) or not (reply and "systemMessage" in reply):
            probs.append(
                f"FAILSAFE ({label}): reply {reply!r} is not an allow with a disclosure"
            )
        if analysis.read_text(encoding="utf-8") != sound:
            probs.append(f"FAILSAFE ({label}): the analysis was modified")
    out["fail-safe"] = probs

    # A planted unsupported claim yields a block; the same document without it does not.
    probs = []
    reply, _a, data = run("planted", review_fixture(True), m.scripted_reviewer)
    m._review_state_file(data).unlink(missing_ok=True)
    if not blocked(reply):
        probs.append("PLANTED: a section 6 claim chain C1 never reaches did not block")
    elif "unsupported-claim" not in reply["reason"]:
        probs.append("PLANTED: the block does not name the unsupported claim")
    reply, _a, _d = run("sound", sound, m.scripted_reviewer)
    if blocked(reply):
        probs.append("PLANTED: the sound document was blocked")
    out["planted-claim"] = probs

    # Band ceiling: after the block, a section 6 band still above the reviewers'
    # majority band is lowered by the hook; delivery stays valid; one round only.
    probs = []
    low = m.sequence_runner([m._block([SUPPORTS] * n_items, "MEDIUM")])
    reply, analysis, data = run("band", sound, low)
    if not (blocked(reply) and "(band)" in reply["reason"]):
        probs.append(
            f"BAND: a HIGH document rated MEDIUM by the majority was not blocked: {reply!r}"
        )
    calls = len(low.calls)
    second = m.review_decision(data, analysis, low)
    text = analysis.read_text(encoding="utf-8")
    report = analysis.with_name(
        analysis.name.replace("analysis-", "report-", 1)
    ).read_text()
    if blocked(second):
        probs.append("BAND: the second stop was blocked (more than one review block)")
    if len(low.calls) != calls:
        probs.append("BAND: the reviewers ran a second round")
    if m.section6_band(text) != "MEDIUM" or "**Band (from §6):** MEDIUM" not in text:
        probs.append("BAND: section 6 and the Answer were not capped at MEDIUM")
    if "**Disclosed:**" not in text.split("## Answer", 1)[0]:
        probs.append("BAND: no disclosure paragraph above `## Answer`")
    if (
        next((ln for ln in text.splitlines() if ln.startswith("## ")), None)
        != "## Answer"
    ):
        probs.append("BAND: the capped file is no longer assembled under `## Answer`")
    if m.section6_band(report) != "MEDIUM":
        probs.append("BAND: the reader report's section 6 band was not capped")
    out["band-ceiling"] = probs

    # No recursion: inside a reviewer process the hook does nothing.
    probs = []
    saved = os.environ.get(REVIEW_CHILD_ENV)
    os.environ[REVIEW_CHILD_ENV] = "1"
    try:
        r = m.sequence_runner([ok])
        if (
            m.decide({"agent_type": "first-principles:first-principles"}, runner=r)
            is not None
            or r.calls
        ):
            probs.append("RECURSION: the hook acted inside a reviewer process")
    finally:
        if saved is None:
            os.environ.pop(REVIEW_CHILD_ENV, None)
        else:
            os.environ[REVIEW_CHILD_ENV] = saved
    if m.blinding_problems(m.REVIEW_PROMPT_HEADER):
        probs.append("BLINDING: the review prompt template carries a blinding term")
    if not m.blinding_problems(
        m.REVIEW_PROMPT_HEADER + " This input has a planted defect."
    ):
        probs.append("BLINDING: the blinding check no longer catches a leak")
    out["isolation"] = probs
    for td in tmpdirs:
        shutil.rmtree(td, ignore_errors=True)
    return out


# --------------------------------------------------------------------- self-test


def _self_test() -> int:
    failures: list[str] = []

    def check(label: str, cond: bool) -> None:
        print(f"delivery-guard --self-test: {label} {'PASS' if cond else 'FAIL'}")
        if not cond:
            failures.append(label)

    def tool_line(kind: str, payload) -> str:
        if kind == "use":
            block = {"type": "tool_use", "name": "Bash", "input": {"command": payload}}
            role = "assistant"
        else:
            block = {"type": "tool_result", "content": payload}
            role = "user"
        return json.dumps({"type": role, "message": {"role": role, "content": [block]}})

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        stamp = "20261009T120000Z"
        rel = f".first-principles/analysis-{stamp}.md"
        prompt = json.dumps(
            {
                "type": "user",
                "message": {"role": "user", "content": f"Earlier run wrote {rel}."},
            }
        )

        def run(name: str, lines: list[str], files: dict[str, str]) -> dict | None:
            cwd = root / name
            (cwd / ".first-principles").mkdir(parents=True)
            for fname, body in files.items():
                (cwd / ".first-principles" / fname).write_text(body)
            transcript = cwd / "agent.jsonl"
            transcript.write_text("\n".join(lines) + "\n")
            data = {
                "hook_event_name": "SubagentStop",
                "agent_type": "first-principles:first-principles",
                "agent_transcript_path": str(transcript),
                "cwd": str(cwd),
                "session_id": f"selftest-{name}",
                "agent_id": "a1",
            }
            _block_count_file(data).unlink(missing_ok=True)
            reply = decide(data)
            _block_count_file(data).unlink(missing_ok=True)
            return reply

        created = [
            tool_line("use", "mkdir -p .first-principles && ..."),
            tool_line("result", rel),
        ]
        assembled = "## Answer\n\nx\n\n## 1. Essence\n"
        report = "# Title\n"

        # Positive control: an assembled file plus its report lets the stop through.
        check(
            "C01 delivered run passes",
            run(
                "c01",
                created,
                {f"analysis-{stamp}.md": assembled, f"report-{stamp}.md": report},
            )
            is None,
        )
        # Zero-tool skip (product-business): no tool call at all.
        r = run("c02", [prompt], {})
        check("C02 zero-tool run blocked", bool(r) and r["decision"] == "block")
        # The prompt naming a path is not a delivery: prose is never read.
        check(
            "C03 path in prompt prose not counted",
            bool(r) and "not created" in r["reason"],
        )
        # Web-only skip: tool calls, none creating the file.
        r = run(
            "c04",
            [tool_line("use", "curl example.org"), tool_line("result", "<html>")],
            {},
        )
        check("C04 web-only run blocked", bool(r) and "not created" in r["reason"])
        # Created but never assembled.
        r = run("c05", created, {f"analysis-{stamp}.md": "## 1. Essence\n"})
        check(
            "C05 unassembled file blocked", bool(r) and "not assembled" in r["reason"]
        )
        # Assembled but no reader report.
        r = run("c06", created, {f"analysis-{stamp}.md": assembled})
        check("C06 missing report blocked", bool(r) and "reader report" in r["reason"])
        # Named but absent on disk.
        r = run("c07", created, {})
        check(
            "C07 named-but-absent file blocked",
            bool(r) and "does not exist" in r["reason"],
        )

        # Stale file: an earlier run's assembled analysis and report, named only in
        # a Read tool_result of this run, must not satisfy the guard.
        stale_dir = root / "c14"
        (stale_dir / ".first-principles").mkdir(parents=True)
        old = 1_700_000_000
        for fname, body in (
            (f"analysis-{stamp}.md", assembled),
            (f"report-{stamp}.md", report),
        ):
            fp = stale_dir / ".first-principles" / fname
            fp.write_text(body)
            os.utime(fp, (old, old))
        t = stale_dir / "t.jsonl"
        stamped = [
            json.loads(ln)
            for ln in (
                tool_line("use", f"cat {rel}"),
                tool_line("result", f"{rel}\n## Answer"),
            )
        ]
        for i, e in enumerate(stamped):
            e["timestamp"] = f"2026-12-14T10:00:0{i}.000Z"
        t.write_text("\n".join(json.dumps(e) for e in stamped) + "\n")
        stale_data = {
            "agent_type": "first-principles:first-principles",
            "agent_transcript_path": str(t),
            "cwd": str(stale_dir),
            "session_id": "selftest-c14",
            "agent_id": "a1",
        }
        _block_count_file(stale_data).unlink(missing_ok=True)
        r = decide(stale_data)
        _block_count_file(stale_data).unlink(missing_ok=True)
        check(
            "C14 earlier run's assembled file named in a tool result is blocked",
            bool(r) and "earlier run" in r["reason"],
        )
        # Same transcript, file written during the run: delivered, passes.
        for fname in (f"analysis-{stamp}.md", f"report-{stamp}.md"):
            os.utime(stale_dir / ".first-principles" / fname, None)
        check("C15 same file written this run passes", decide(stale_data) is None)
        _block_count_file(stale_data).unlink(missing_ok=True)

        # Another agent type is never blocked.
        cwd = root / "c08"
        cwd.mkdir()
        (cwd / "t.jsonl").write_text(prompt + "\n")
        check(
            "C08 other agent type ignored",
            decide(
                {
                    "agent_type": "general-purpose",
                    "agent_transcript_path": str(cwd / "t.jsonl"),
                    "cwd": str(cwd),
                }
            )
            is None,
        )

        # Bounded: the third stop of a non-delivering run goes through.
        data = {
            "agent_type": "first-principles",
            "agent_transcript_path": str(cwd / "t.jsonl"),
            "cwd": str(cwd),
            "session_id": "selftest-bound",
            "agent_id": "a1",
        }
        _block_count_file(data).unlink(missing_ok=True)
        seq = [decide(data) for _ in range(MAX_BLOCKS + 1)]
        check(
            "C09 at most MAX_BLOCKS blocks, then the stop goes through",
            all(s and s["decision"] == "block" for s in seq[:MAX_BLOCKS])
            and seq[-1] is None,
        )

        # An absolute path printed by the shell resolves as well.
        abs_dir = root / "c10"
        (abs_dir / ".first-principles").mkdir(parents=True)
        (abs_dir / ".first-principles" / f"analysis-{stamp}.md").write_text(assembled)
        (abs_dir / ".first-principles" / f"report-{stamp}.md").write_text(report)
        t = abs_dir / "t.jsonl"
        t.write_text(tool_line("result", str(abs_dir / rel)) + "\n")
        check(
            "C10 absolute path resolves",
            decide(
                {
                    "agent_type": "first-principles:first-principles",
                    "agent_transcript_path": str(t),
                    "cwd": "/nonexistent",
                }
            )
            is None,
        )

        # Linear time on a long whitespace-free tool result (the quadratic
        # regex this replaced hung on real transcripts).
        import time

        big = root / "c13.jsonl"
        big.write_text(tool_line("result", "A" * 2_000_000 + "/" + rel) + "\n")
        t0 = time.monotonic()
        hit = analysis_paths(big)
        check(
            "C13 2 MB whitespace-free result scanned in under 2 s",
            time.monotonic() - t0 < 2.0 and hit == [rel],
        )

        # The independent review, with a stubbed reviewer (no `claude` call).
        for label, problems in review_control_problems().items():
            check(f"R {label}", not problems)
            for p in problems:
                print(f"    {p}")

        # C20 a chooser reverted to the fixed pin turns author-independence red.
        spec = importlib.util.spec_from_file_location(
            "fp_delivery_guard_fixed_pin", Path(__file__).resolve()
        )
        fixed = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixed)
        fixed.choose_review_model = lambda _authors: fixed.REVIEW_MODEL
        check(
            "C20 must-fail: a fixed-pin chooser turns author-independence red",
            bool(fixed.review_control_problems(fixed)["author-independence"]),
        )

        # ---- Integration controls (v9.22): rec 3's review merged with rec 6's
        # stale-file check. Neither branch could test these alone.

        # C16 the review is opt-in: only FP_REVIEW=on enables it; DISABLE wins.
        check(
            "C16 review is opt-in (FP_REVIEW=on), off by default, DISABLE overrides",
            not review_enabled({})
            and review_enabled({"FP_REVIEW": "on"})
            and review_enabled({"FP_REVIEW": " ON "})
            and not review_enabled({"FP_REVIEW": "1"})
            and not review_enabled({"FP_REVIEW": "on", "FP_REVIEW_DISABLE": "1"}),
        )

        def review_case(name: str, text: str, mtime: float | None = None) -> dict:
            d = root / name
            (d / ".first-principles").mkdir(parents=True)
            for fname, body in (
                (f"analysis-{stamp}.md", text),
                (
                    f"report-{stamp}.md",
                    text.replace("## Answer", "## Executive Summary"),
                ),
            ):
                fp = d / ".first-principles" / fname
                fp.write_text(body, encoding="utf-8")
                if mtime is not None:
                    os.utime(fp, (mtime, mtime))
            lines = [
                json.loads(tool_line("use", f"cat {rel}")),
                json.loads(tool_line("result", rel)),
            ]
            for i, e in enumerate(lines):
                e["timestamp"] = f"2026-12-14T10:00:0{i}.000Z"
            (d / "t.jsonl").write_text("\n".join(json.dumps(e) for e in lines) + "\n")
            data = {
                "agent_type": "first-principles:first-principles",
                "agent_transcript_path": str(d / "t.jsonl"),
                "cwd": str(d),
                "session_id": f"selftest-{name}-{os.getpid()}",
                "agent_id": "a1",
            }
            _block_count_file(data).unlink(missing_ok=True)
            _review_state_file(data).unlink(missing_ok=True)
            return data

        # C17 main() wiring: with FP_REVIEW unset the reviewer binary is never
        # run; with FP_REVIEW=on it is. A fake binary records each invocation.
        marker = root / "c17-calls"
        fake = root / "fake-claude"
        fake.write_text(f"#!/bin/sh\necho x >> '{marker}'\n")
        fake.chmod(0o755)
        calls = {}
        for label, extra in (("off", {}), ("on", {REVIEW_ON_ENV: "on"})):
            data = review_case(f"c17-{label}", review_fixture(True))
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in (REVIEW_ON_ENV, REVIEW_OFF_ENV)
            }
            env.update({REVIEW_BIN_ENV: str(fake), **extra})
            marker.unlink(missing_ok=True)
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve())],
                input=json.dumps(data),
                capture_output=True,
                text=True,
                env=env,
                timeout=60,
                check=False,
            )
            calls[label] = len(marker.read_text().split()) if marker.is_file() else 0
            _block_count_file(data).unlink(missing_ok=True)
            _review_state_file(data).unlink(missing_ok=True)
        check(
            "C17 main() runs the reviewer only when FP_REVIEW=on",
            calls["off"] == 0 and calls["on"] == REVIEW_K,
        )

        # C18 a stale file with the review on is refused as stale; the reviewer
        # is never asked to review an earlier run's document.
        data = review_case("c18", review_fixture(True), mtime=1_700_000_000)
        spy = sequence_runner([_block([SUPPORTS], "HIGH")])
        r = decide(data, spy)
        _block_count_file(data).unlink(missing_ok=True)
        _review_state_file(data).unlink(missing_ok=True)
        check(
            "C18 stale file + review on: blocked as stale, reviewer not called",
            bool(r) and "earlier run" in r.get("reason", "") and not spy.calls,
        )

        # C19 total refusals per run are bounded by MAX_BLOCKS + REVIEW_MAX_BLOCKS:
        # two delivery refusals while the file is missing, one review refusal
        # once it exists, then the stop goes through.
        data = review_case("c19", review_fixture(True))
        d = Path(data["cwd"]) / ".first-principles"
        saved = {p.name: p.read_text(encoding="utf-8") for p in d.iterdir()}
        for p in d.iterdir():
            p.unlink()
        seq = [decide(data, scripted_reviewer) for _ in range(MAX_BLOCKS)]
        for name, body in saved.items():
            (d / name).write_text(body, encoding="utf-8")
        seq += [decide(data, scripted_reviewer) for _ in range(REVIEW_MAX_BLOCKS + 1)]
        _block_count_file(data).unlink(missing_ok=True)
        _review_state_file(data).unlink(missing_ok=True)
        kinds = [
            "block" if (s and s.get("decision") == "block") else "pass" for s in seq
        ]
        check(
            "C19 refusals bounded: 2 delivery + 1 review, then the stop goes through",
            kinds == ["block"] * (MAX_BLOCKS + REVIEW_MAX_BLOCKS) + ["pass"]
            and "delivery guard" in seq[0]["reason"]
            and "delivery guard" not in seq[MAX_BLOCKS]["reason"],
        )

        # The real captures, when run from the repository: one delivered run must
        # pass and every recorded skip mode must be blocked.
        repo_raw = Path(__file__).resolve().parents[2] / "tests" / "pointer-fix" / "raw"
        if repo_raw.is_dir():

            def capture(name: str) -> dict | None:
                agent_dir = repo_raw / f"{name}.a1.agent"
                transcript = next(agent_dir.glob("*.jsonl"))
                cwd = root / f"cap-{name}"
                files = repo_raw / f"{name}.a1.files"
                if files.is_dir():
                    shutil.copytree(files, cwd / ".first-principles")
                else:
                    cwd.mkdir()
                data = {
                    "agent_type": "first-principles:first-principles",
                    "agent_transcript_path": str(transcript),
                    "cwd": str(cwd),
                    "session_id": f"selftest-cap-{name}",
                    "agent_id": "a1",
                }
                _block_count_file(data).unlink(missing_ok=True)
                reply = decide(data)
                _block_count_file(data).unlink(missing_ok=True)
                return reply

            check(
                "C11 capture estimate-fermi (delivered) passes",
                capture("estimate-fermi") is None,
            )
            real = author_models(
                next((repo_raw / "estimate-fermi.a1.agent").glob("*.jsonl"))
            )
            check(
                "C21 real capture author read as claude-sonnet-5, reviewer is the Opus pin",
                real == ["claude-sonnet-5"]
                and choose_review_model(real) == REVIEW_MODEL,
            )
            for name, mode in (
                ("product-business", "zero-tool"),
                ("decompose-irreducibility", "web-only"),
                ("science-engineering-2", "Skill-first"),
                ("self-application", "Skill-first"),
            ):
                r = capture(name)
                check(
                    f"C12 capture {name} ({mode} skip) blocked",
                    bool(r) and r["decision"] == "block",
                )
        else:
            print(
                "delivery-guard --self-test: captures not present (installed copy) -- C11/C12/C21 skipped"
            )

    if failures:
        print(f"delivery-guard --self-test: FAIL ({len(failures)}): {failures}")
        return 1
    print("delivery-guard --self-test: PASS")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--self-test"]:
        return _self_test()
    try:
        data = json.load(sys.stdin)
        reply = decide(data, runner=run_claude if review_enabled() else None)
        log = os.environ.get("FP_GUARD_LOG")
        if log:  # diagnostics only: what the event carried and what was decided
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"event": data, "reply": reply}) + "\n")
    except Exception as exc:  # noqa: BLE001 -- fail open: never break the agent this guards
        sys.stderr.write(f"first-principles delivery guard: skipped ({exc})\n")
        return 0
    if reply is not None:
        print(json.dumps(reply))
    return 0


if __name__ == "__main__":
    sys.exit(main())
