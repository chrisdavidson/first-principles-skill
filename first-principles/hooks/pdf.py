#!/usr/bin/env python3
"""Typeset a first-principles report as a PDF beside it, with pandoc and typst.

pdf.py REPORT.md   write REPORT.pdf and print its path, exit 1 with the reason if it cannot

The Stop hook in check.py calls render() on each finished report. The page design is report.typ.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# Dollar signs are money here, not maths, and a leading --- is a rule, not metadata.
MARKDOWN = "gfm-tex_math_dollars-tex_math_gfm-yaml_metadata_block"
MAX_LEAD = 200  # words; a longer opening is not set apart whole, only its first paragraph
LEVEL = r"\b(high|medium|moderate|low)\b"
NEGATED = r"\b(not|no|never|than|cannot|without)\b|n['’]t\b"


class Failed(Exception):
    """The PDF could not be made; the message says why, for the user."""


def run(*command, text=None, cwd=None):
    try:
        done = subprocess.run(command, input=text, cwd=cwd, capture_output=True, encoding="utf-8", timeout=30)
    except subprocess.TimeoutExpired:
        raise Failed(f"{command[0]} took too long")
    if done.returncode:
        raise Failed(f"{command[0]} failed: {(done.stderr.strip().splitlines() or ['no message'])[0][:200]}")
    return done.stdout


def words(node):
    """The plain text of a pandoc node."""
    if isinstance(node, list):
        return "".join(words(n) for n in node)
    if not isinstance(node, dict):
        return ""
    kind, content = node.get("t"), node.get("c")
    if kind == "Str":
        return content
    if kind in ("Space", "SoftBreak", "LineBreak"):
        return " "
    if kind in ("Code", "CodeBlock"):
        return content[1]
    return words(content) + (" " if kind in ("Para", "Plain", "Header") else "")


def tidy(node):
    """Drop rules and pictures, unwrap links that would lead nowhere from a PDF, and left-align plain columns."""
    if node == {"t": "AlignDefault"}:
        return {"t": "AlignLeft"}
    if isinstance(node, dict):
        return {k: tidy(v) for k, v in node.items()}
    if not isinstance(node, list):
        return node
    out = []
    for item in node:
        kind = item.get("t") if isinstance(item, dict) else None
        if kind == "HorizontalRule":
            continue
        if kind == "Image" or kind == "Link" and not re.match(r"(https?://|mailto:)", item["c"][2][0]):
            out += tidy(item["c"][1])
        else:
            out.append(tidy(item))
    return out


def split(blocks):
    """(title or None, the opening answer, the rest) with the remaining headings starting at level 1."""
    title = None
    tops = [b for b in blocks if b["t"] == "Header" and b["c"][0] == 1]
    if len(tops) == 1 and blocks[0] is tops[0]:
        title, blocks = words(tops[0]).strip(), blocks[1:]
    levels = [b["c"][0] for b in blocks if b["t"] == "Header"]
    for b in blocks:
        if b["t"] == "Header":
            b["c"][0] -= min(levels) - 1
    start = 1 if blocks and blocks[0]["t"] == "Header" else 0
    end = next((i for i, b in enumerate(blocks) if i >= start and b["t"] == "Header"), len(blocks))
    if len(words(blocks[:end]).split()) > MAX_LEAD:
        end = start + 1
    return title, blocks[:end], blocks[end:]


def confidence(blocks):
    """High, Medium or Low if the report states exactly one level, otherwise None."""
    section, depth = [], None
    for b in blocks:
        if b["t"] == "Header":
            if depth is not None and b["c"][0] <= depth:
                depth = None
            if depth is None and re.search("confiden", words(b), re.I):
                depth = b["c"][0]
        if depth is not None:
            section.append(words(b))
    if section:
        found = [" ".join(section)]
    else:
        near = rf"[^.\n]{{0,40}}{LEVEL}[^.\n]{{0,40}}confiden\w*|confiden[^.\n]{{0,60}}{LEVEL}"
        found = [m.group() for b in blocks for m in re.finditer(near, words(b), re.I)]
    text = " ".join(found)
    levels = {m.lower().replace("moderate", "medium") for m in re.findall(LEVEL, text, re.I)}
    if len(levels) != 1 or re.search(rf"({NEGATED})\W+(\w+\W+){{0,2}}{LEVEL}", text, re.I):
        return None
    return levels.pop().capitalize()


def figures(calc):
    """Rows for the table of figures: what it is, the working, the result, and whether it adds up."""
    from check import check_calc  # check.py imports this module too

    rows = []
    for line in calc.read_text(encoding="utf-8").splitlines() if calc.exists() else []:
        line = line.strip()
        script = re.match(r"#\s*script:\s*(.+?)\s*=\s*([^=]+)$", line)
        if script:
            rows.append([script[1], "From a script", script[2], "Not reworked"])
        elif line and not line.startswith("#"):
            sum_, _, what = line.partition("#")
            working, _, result = sum_.partition("=")
            shown = working.strip().replace("**", "^").replace("*", "×").replace("/", "÷")
            rows.append([what.strip(), shown, result.strip(), "Wrong" if check_calc(sum_) else "Adds up"])
    return rows


def written(report):
    """When the report was made, in local time: from the UTC stamp in its name, or the file's own time."""
    stamp = re.search(r"\d{8}T\d{6}Z", report.name)
    try:
        when = datetime.strptime(stamp[0], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        when = datetime.fromtimestamp(report.stat().st_mtime, timezone.utc)
    when = when.astimezone()
    return f"{when.day} {when:%B %Y}"


def render(report, kind="First-principles report"):
    """Write the PDF beside the report and return its path. Raises Failed."""
    missing = [tool for tool in ("pandoc", "typst") if not shutil.which(tool)]
    if missing:
        raise Failed(f"{' and '.join(missing)} not installed")
    tree = json.loads(run("pandoc", "-f", MARKDOWN, "-t", "json", text=report.read_text(encoding="utf-8")))
    blocks = tidy(tree["blocks"])
    if not blocks:
        raise Failed("the report is empty")
    level = confidence(blocks)
    title, lead, body = split(blocks)
    target = report.with_suffix(".pdf")
    with tempfile.TemporaryDirectory(prefix="fp-pdf-") as folder:
        folder = Path(folder)
        for name, part in (("lead", lead), ("body", body)):
            source = run("pandoc", "-f", "json", "-t", "typst", text=json.dumps({**tree, "blocks": part}))
            (folder / f"{name}.typ").write_text(source, encoding="utf-8")
        (folder / "data.json").write_text(json.dumps({
            "title": title or kind, "kind": kind, "date": written(report), "confidence": level,
            "figures": figures(report.with_suffix(".calc"))}), encoding="utf-8")
        shutil.copy(Path(__file__).with_name("report.typ"), folder)
        run("typst", "compile", "report.typ", "out.pdf", cwd=folder)
        partial = target.with_suffix(".pdf.tmp")  # so a reader never opens half a file
        shutil.copyfile(folder / "out.pdf", partial)
        os.replace(partial, target)
    return target


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        print(render(Path(sys.argv[1])))
    except (Failed, OSError) as error:
        print(f"No PDF: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
