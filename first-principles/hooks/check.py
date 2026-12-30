#!/usr/bin/env python3
"""Check a first-principles report: delivery, length, stated confidence, arithmetic.

check.py REPORT.md   print problems, exit 1 if there are any
check.py --hook      Stop hook. After the check skill: refuse the stop, at most MAX_BLOCKS
                     times, while the report is missing or fails. After the decide
                     skill: save the reply as the report, once, and never refuse.
                     Then make a PDF of the report (see pdf.py).

The hook does nothing unless this session ran one of those skills, and lets the stop
through on any internal error.
"""

import ast
import hashlib
import json
import math
import operator
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pdf

MAX_BLOCKS = 2
MAX_WORDS = 1200
SKILL = r"first-principles:(check|decide)"
MIN_ANSWER = 150  # words; a shorter decide reply is a question to the user, not the answer

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos}
CALLS = {"sqrt": math.sqrt, "exp": math.exp, "log": math.log, "ln": math.log,
         "min": min, "max": max, "ceil": math.ceil, "floor": math.floor}


def evaluate(text):
    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            return math.pow(walk(n.left), walk(n.right))  # floats only: cannot build a huge integer
        if isinstance(n, ast.BinOp) and type(n.op) in BINARY:
            return BINARY[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in UNARY:
            return UNARY[type(n.op)](walk(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in CALLS and not n.keywords:
            return CALLS[n.func.id](*[walk(a) for a in n.args])
        raise ValueError("not plain arithmetic")
    return float(walk(ast.parse(text, mode="eval").body))


def clean(text):
    text = text.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    return re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text).strip().strip("`").strip()


def check_calc(line):
    left, sep, right = clean(line).partition("=")
    if not sep:
        return "has no '='"
    shown = re.match(r"\s*~?\$?\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", right)
    if not shown:
        return "has no number after '='"
    try:
        value = evaluate(left.strip())
    except (ValueError, SyntaxError, TypeError, ZeroDivisionError, OverflowError, RecursionError):
        return "is not plain arithmetic with numbers only"
    number = shown.group(1)
    mantissa, _, exponent = number.lower().partition("e")
    decimals = len(mantissa.partition(".")[2])
    rounding = 0.5 * 10.0 ** (int(exponent or 0) - decimals)
    if abs(value - float(number)) > max(rounding * 1.01, abs(value) * 0.001):
        return f"is wrong: the left side is {value:.6g}"
    return None


def problems(report):
    text = report.read_text(encoding="utf-8")
    out = []
    words = len(text.split())
    if words > MAX_WORDS:
        out.append(f"the report is {words} words; the limit is {MAX_WORDS}. Cut what does not affect the decision")
    level = r"\b(high|medium|low|moderate)\b"
    heading = rf"^#+[^\n]*confiden[^\n]*\n\W*{level}"  # the level can open the text under a confidence heading
    if not re.search(rf"{level}[^.\n]{{0,40}}confiden|confiden[^.\n]{{0,60}}{level}|{heading}", text, re.I | re.M):
        out.append("the report does not say how confident it is (high, medium or low)")
    calc = report.with_suffix(".calc")
    if not calc.exists():
        return out + [f"the arithmetic file {calc.name} is missing"]
    lines = [line.strip() for line in calc.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        out.append(f"{calc.name} is empty")
    for line in lines:
        fault = None if line.startswith("#") else check_calc(line.partition("#")[0])
        if fault:
            out.append(f"in {calc.name}, this line {fault}: {line[:90]}")
    return out


def last_invocation(transcript):
    """(start time, skill) of the latest check or decide run in this session, or None."""
    found = None
    for line in Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines():
        if "first-principles:" not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        content = (entry.get("message") or {}).get("content")
        if entry.get("type") == "user":
            texts = [content] if isinstance(content, str) else [
                b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text"]
            hits = [re.search(rf"<command-name>/?{SKILL}</command-name>", t) for t in texts]
        else:
            hits = [re.search(SKILL, json.dumps(b.get("input", {}))) for b in content or [] if isinstance(b, dict)
                    and b.get("type") == "tool_use" and b.get("name") == "Skill"] if isinstance(content, list) else []
        hits = [h for h in hits if h]
        if hits and entry.get("timestamp"):
            found = entry["timestamp"], hits[-1].group(1)
    return found


def make_pdf(report, skill, key):
    """Make the PDF unless it is up to date, and return what to tell the user. A failure is told once per run."""
    done, failed = report.with_suffix(".pdf"), Path(tempfile.gettempdir()) / f"fp-lite-{key}-pdf"
    if done.exists() and done.stat().st_mtime >= report.stat().st_mtime or failed.exists():
        return None
    try:
        return f"PDF: {pdf.render(report, f'First-principles {skill}')}"
    except Exception as error:  # the Markdown report stands without it
        failed.write_text(str(error))
        return f"No PDF was made: {error}"


def tell(*parts):
    message = "\n".join(p for p in parts if p)
    if message:
        print(json.dumps({"systemMessage": message}))


def save_answer(event, started):
    answer = event.get("last_assistant_message") or ""
    key = hashlib.sha256(f"{event['session_id']}{started}".encode()).hexdigest()[:24]
    done = Path(tempfile.gettempdir()) / f"fp-lite-{key}"
    if len(answer.split()) < MIN_ANSWER or done.exists():
        return
    folder = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event["cwd"]) / ".first-principles"
    folder.mkdir(exist_ok=True)
    report = folder / f"analysis-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.md"
    report.write_text(answer.rstrip() + "\n", encoding="utf-8")
    done.write_text("saved")
    tell(f"Saved to {report}", make_pdf(report, "decision", key))


def hook():
    event = json.load(sys.stdin)
    started, skill = last_invocation(event["transcript_path"]) or (None, None)
    if not started:
        return
    if skill == "decide":
        return save_answer(event, started)
    since = datetime.fromisoformat(started.replace("Z", "+00:00")).timestamp()
    here = Path(event["cwd"])  # moves when the shell does, so look in the project folder and above too
    roots = [Path(os.environ.get("CLAUDE_PROJECT_DIR") or here), here, *list(here.parents)[:3]]
    folder = roots[0] / ".first-principles"
    reports = [p for r in roots for p in (r / ".first-principles").glob("analysis-*.md") if p.stat().st_mtime >= since - 1]
    if reports:
        newest = max(reports, key=lambda p: p.stat().st_mtime)
        found = [f"{newest}: {p}" for p in problems(newest)]
    else:
        found = [f"no report was written to {folder}/analysis-<UTC timestamp>.md"]
    key = hashlib.sha256(f"{event['session_id']}{started}".encode()).hexdigest()[:24]
    if not found:
        return tell(make_pdf(newest, "check", key))
    counter = Path(tempfile.gettempdir()) / f"fp-lite-{key}"
    blocks = int(counter.read_text()) if counter.exists() else 0
    if blocks >= MAX_BLOCKS:
        return tell(make_pdf(newest, "check", key)) if reports else None
    counter.write_text(str(blocks + 1))
    print(json.dumps({"decision": "block", "reason":
        "The first-principles report is not finished:\n- " + "\n- ".join(found) +
        "\nFix this, then give your final reply again in full, as the skill describes. The user has not seen this message, so do not mention it. If you had to stop to ask the user something, just ask it again."}))


def main():
    if sys.argv[1:] == ["--hook"]:
        try:
            hook()
        except Exception as error:  # a broken guard must never trap the session
            print(f"first-principles hook skipped: {error}", file=sys.stderr)
        return 0
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    found = problems(Path(sys.argv[1]))
    print("\n".join("- " + p for p in found) if found else "OK")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
