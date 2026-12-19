#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""FIG-GATE: offline self-test for the typst report-figures library.

Extracts the one fenced ```typst block from the SHIPPED source
(`shared/spine/references/report-figures.md`, never a copy) using the exact
awk one-liner the agent body itself runs, renders both figures
(`evidence-trace` and `assumption-verdict-matrix`) against the two tracked
fixtures under `tests/report-figures-v9.17/` plus every structured-summary
block in `shared/examples/*.md`, and asserts the typst `#metadata` counts
each figure stamps against counts independently re-derived straight from the
fixture JSON -- never from the drawn SVG geometry. FIG-01 through FIG-05 name
the requirements this mechanises; this module's own finding codes are
FIG-EXTRACT, FIG-FIXTURE, FIG-COMPILE, FIG-METADATA, FIG-GTS, FIG-CHAINS,
FIG-EDGES, FIG-CONCL-EDGES, FIG-CELLS, FIG-OVERFLOW, FIG-SVG, FIG-FONT,
FIG-ANCHOR, FIG-LAYOUT, FIG-ESPAGE and FIG-XREF.

Since backlog 999.195 it also compiles the PDF page template
(`shared/spine/references/report-layout.md`, extracted with the same awk
program) through the agent's own pandoc and typst pipeline, over a worked
example and the reading guide, and asserts each one yields a real PDF. Commit
45f6244a shipped a template typst 0.15 cannot compile and every reader-report
PDF failed for three days with the battery GREEN, because nothing here read
that file. Controls L02 and L03 must fail: the frozen 45f6244a template, and
the shipped template with a content-valued `document(author:)` injected.

Phase 107 gates the agent's cross-reference step (delivery step 8). Controls
X01 and X02 extract the step-6, step-8 and step-9 shell blocks from
`shared/spine/SKILL-body.md` (and its generated twin), run them verbatim, and
require the output to equal the committed twins under `tests/xref-v9/`, every
`href="#x"` in a `pandoc -f gfm -t html` rendering to meet exactly one
`id="x"`, fenced blocks to be unchanged, a rerun to change nothing, and every
Markdown internal link to reach the PDF as a resolving typst label. X03 to X07
must each fail for FIG-XREF alone: a dangling `](#gt-9)`, the fence rule
removed, the rerun guard removed, the PDF label rewrite removed, and the
defined-ids-only rule removed. Editing any of the four shared examples used as
twin sources requires regenerating the twins (see tests/xref-v9/README.md).

Two-layer BLOCKED design (see Pitfall 1 in the phase research): this script's
own `--self-test`/`--render` exit with code 1 (RED, since Phase 89 plan 01;
previously 2) and print BLOCKED the moment typst (or, for `--self-test`,
pandoc) is absent from PATH, before
any other work -- a directly self-testable contract (control B01). The battery's own [PREREQ] verdict is a SEPARATE
bash-level decision (`command -v typst`) made by the caller, not derived from
this exit code; `--describe` is typst-independent so it still answers when
typst is absent.

Usage:
    python3 scripts/check-report-figures.py --self-test
    python3 scripts/check-report-figures.py --describe
    python3 scripts/check-report-figures.py --render DIR
"""

from __future__ import annotations

import argparse
import copy
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LIBRARY = REPO_ROOT / "shared" / "spine" / "references" / "report-figures.md"
TWIN = REPO_ROOT / "first-principles" / "references" / "report-figures.md"
FIXTURE_DIR = REPO_ROOT / "tests" / "report-figures-v9.17"
FIXTURES: tuple[str, ...] = ("analysis-20261001T204943Z.json", "worst-case-labels.json")
EXAMPLES_GLOB = str(REPO_ROOT / "shared" / "examples" / "*.md")
MAX_WIDTH_PT = 470
LAYOUT = REPO_ROOT / "shared" / "spine" / "references" / "report-layout.md"
LAYOUT_TWIN = REPO_ROOT / "first-principles" / "references" / "report-layout.md"
LAYOUT_DIR = REPO_ROOT / "tests" / "report-layout-v9.20"
# The template commit 45f6244a shipped, frozen byte-for-byte: L02 must fail on it.
LAYOUT_BROKEN = LAYOUT_DIR / "report-layout-45f6244a.md"
# Markdown the page template is rendered over: a worked example (tables, code
# blocks, `---` rules) and the reading guide the agent renders beside each report.
LAYOUT_INPUTS: tuple[Path, ...] = (
    REPO_ROOT / "shared" / "examples" / "product-business-2.md",
    REPO_ROOT / "shared" / "spine" / "references" / "how-to-read.md",
)
FONTS: tuple[str, ...] = ("Noto Sans", "Liberation Sans")
# A report whose Executive Summary is at its prescribed worst case -- seven
# lead-ins, five findings, five steps, over the 400-word cap, under a title
# that wraps: L04 requires the next section to start exactly one page after it.
ES_FIXTURE = REPO_ROOT / "tests" / "exec-summary-v9" / "executive-summary-max.md"
ES_MIN_WORDS = 400

# Closed set of finding codes. FIG-EXTRACT/FIG-FIXTURE/FIG-COMPILE/FIG-FONT
# are the four U04 exempts from the "must be observed by some control" rule
# -- each one fires only on a defect in the shipped source, a fixture, a
# typst invocation, or the local font install, none of which this self-test
# mutates on a healthy run (observing them would mean the shipped tree is
# already broken).
FINDING_CODES: tuple[str, ...] = (
    "FIG-EXTRACT",
    "FIG-FIXTURE",
    "FIG-COMPILE",
    "FIG-METADATA",
    "FIG-GTS",
    "FIG-CHAINS",
    "FIG-EDGES",
    "FIG-CONCL-EDGES",
    "FIG-CELLS",
    "FIG-OVERFLOW",
    "FIG-SVG",
    "FIG-FONT",
    "FIG-ANCHOR",
    "FIG-LAYOUT",
    "FIG-ESPAGE",
    "FIG-XREF",
)

_EXEMPT_FROM_OBSERVATION = frozenset(
    {"FIG-EXTRACT", "FIG-FIXTURE", "FIG-COMPILE", "FIG-FONT"}
)

_REQUIRED_METADATA_KEYS: dict[str, tuple[str, ...]] = {
    "trace": ("gts", "chains", "edges", "conclusion_edges", "overflow", "width"),
    "verdicts": ("cells", "total", "untyped", "grid", "overflow", "width"),
}

_AWK_PROGRAM = "/^```typst$/ { f = 1; next } f && /^```$/ { exit } f"
_WIDTH_RE = re.compile(r"^([0-9.]+)pt$")


@dataclass(frozen=True)
class Finding:
    code: str
    subject: str
    detail: str


# ---------------------------------------------------------------------------
# check-summary-block.py loader (importlib precedent: check-summary-block.py
# _load_qh) -- reused for find_blocks/load_schema/validate_report, never
# re-implemented.
# ---------------------------------------------------------------------------

_SB = None


def sb():
    global _SB
    if _SB is None:
        spec = importlib.util.spec_from_file_location(
            "_sb_for_report_figures", REPO_ROOT / "scripts" / "check-summary-block.py"
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_sb_for_report_figures"] = mod
        spec.loader.exec_module(mod)
        _SB = mod
    return _SB


_SCHEMA = None


def _schema() -> dict:
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = sb().load_schema(sb().DEFAULT_SCHEMA)
    return _SCHEMA


def _types() -> tuple[str, ...]:
    return tuple(_schema()["fields"]["assumptions"]["items"]["fields"]["type"]["enum"])


def _verdicts() -> tuple[str, ...]:
    return tuple(
        _schema()["fields"]["assumptions"]["items"]["fields"]["verdict"]["enum"]
    )


def _relpath(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _safe_name(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", label)


def require_typst() -> str | None:
    return shutil.which("typst")


def require_pandoc() -> str | None:
    return shutil.which("pandoc")


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------


def _awk_extract(path: Path) -> str:
    result = subprocess.run(
        ["awk", _AWK_PROGRAM, str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def extract_library(path: Path) -> tuple[str, list[Finding]]:
    """Extract the fenced ```typst block via the identical awk one-liner the
    agent body itself runs. FIG-EXTRACT if the source does not hold exactly
    one `^```typst$` line, or if the twin's extracted bytes differ from the
    source's."""
    findings: list[Finding] = []
    text = path.read_text()
    fence_count = sum(1 for line in text.split("\n") if line == "```typst")
    extracted = _awk_extract(path)
    if fence_count != 1:
        findings.append(
            Finding(
                "FIG-EXTRACT",
                _relpath(path),
                f"expected exactly one ```typst fence line, found {fence_count}",
            )
        )
    if path == LIBRARY and TWIN.exists():
        twin_extracted = _awk_extract(TWIN)
        if twin_extracted != extracted:
            findings.append(
                Finding(
                    "FIG-EXTRACT",
                    _relpath(TWIN),
                    "twin's extracted typst block differs from the shipped source's",
                )
            )
    return extracted, findings


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def load_fixtures() -> tuple[list[tuple[str, dict]], list[Finding]]:
    """Returns (label, summary) pairs: the two tracked JSON fixtures, then
    every shared/examples/*.md structured-summary block (sorted by
    filename). A fixture that fails to parse or fails schema validation is
    FIG-FIXTURE, not silently skipped."""
    findings: list[Finding] = []
    pairs: list[tuple[str, dict]] = []
    schema = _schema()

    for name in FIXTURES:
        path = FIXTURE_DIR / name
        label = _relpath(path)
        try:
            val = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(Finding("FIG-FIXTURE", label, f"cannot read/parse: {exc}"))
            continue
        violations = sb().validate_report(val, schema, exemplar=False)
        if violations:
            findings.append(
                Finding(
                    "FIG-FIXTURE",
                    label,
                    f"schema violations: {[v.code for v in violations]}",
                )
            )
            continue
        pairs.append((label, val))

    for path_str in sorted(glob.glob(EXAMPLES_GLOB)):
        path = Path(path_str)
        label = _relpath(path)
        text = path.read_text()
        blocks = sb().find_blocks(text)
        if len(blocks) != 1:
            findings.append(
                Finding(
                    "FIG-FIXTURE",
                    label,
                    f"expected exactly one structured-summary block, found {len(blocks)}",
                )
            )
            continue
        try:
            val = json.loads(blocks[0].body)
        except json.JSONDecodeError as exc:
            findings.append(Finding("FIG-FIXTURE", label, f"malformed JSON: {exc}"))
            continue
        violations = sb().validate_report(val, schema, exemplar=True)
        if violations:
            findings.append(
                Finding(
                    "FIG-FIXTURE",
                    label,
                    f"schema violations: {[v.code for v in violations]}",
                )
            )
            continue
        pairs.append((label, val))

    return pairs, findings


def _real_fixture() -> tuple[str, dict]:
    path = FIXTURE_DIR / FIXTURES[0]
    return _relpath(path), json.loads(path.read_text())


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------


def font_findings(typst_bin: str) -> list[Finding]:
    result = subprocess.run(
        [typst_bin, "fonts"], capture_output=True, text=True, check=False
    )
    lines = {line.strip() for line in result.stdout.split("\n")}
    if not any(font in lines for font in FONTS):
        return [
            Finding(
                "FIG-FONT",
                "typst fonts",
                f"none of {FONTS} found in `typst fonts` output",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# Render and metadata readback
# ---------------------------------------------------------------------------


def render(
    lib_text: str,
    summary: dict,
    figure: str,
    workdir: Path,
    *,
    fmt: str = "svg",
    extra_args: list[str] | None = None,
) -> tuple[Path | None, list[Finding]]:
    lib_path = workdir / "figures.typ"
    lib_path.write_text(lib_text)
    out_path = workdir / f"out.{fmt}"
    argv = (
        ["typst", "compile", "--format", fmt]
        + (extra_args or [])
        + [
            "--input",
            f"figure={figure}",
            "--input",
            f"summary={json.dumps(summary)}",
            str(lib_path),
            str(out_path),
        ]
    )
    result = subprocess.run(argv, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        first_line = next(iter(result.stderr.strip().split("\n")), "")
        return None, [Finding("FIG-COMPILE", figure, first_line)]
    return out_path, []


def _parse_metadata_output(
    stdout: str, figure: str
) -> tuple[dict | None, list[Finding]]:
    """Pure parsing/validation of a `typst eval 'query(...)'` readback,
    split out of read_metadata so control U02 can exercise it directly with
    fabricated stdout, with no typst subprocess involved."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return None, [
            Finding("FIG-METADATA", figure, f"non-JSON metadata output: {exc}")
        ]
    if not isinstance(data, dict):
        return None, [
            Finding(
                "FIG-METADATA",
                figure,
                f"metadata is not an object: {type(data).__name__}",
            )
        ]
    findings: list[Finding] = []
    for key in _REQUIRED_METADATA_KEYS[figure]:
        if key not in data:
            findings.append(
                Finding("FIG-METADATA", figure, f"missing required key: {key}")
            )
            continue
        if key == "grid":
            if not (
                isinstance(data[key], list)
                and all(
                    isinstance(x, int) and not isinstance(x, bool) for x in data[key]
                )
            ):
                findings.append(
                    Finding("FIG-METADATA", figure, "grid is not a list of ints")
                )
        elif not isinstance(data[key], int) or isinstance(data[key], bool):
            findings.append(
                Finding("FIG-METADATA", figure, f"{key} is not an int: {data[key]!r}")
            )
    if findings:
        return None, findings
    return data, []


def read_metadata(
    lib_path: Path, summary: dict, figure: str
) -> tuple[dict | None, list[Finding]]:
    label = "<fig-trace>" if figure == "trace" else "<fig-verdicts>"
    argv = [
        "typst",
        "eval",
        f"query({label}).first().value",
        "--in",
        str(lib_path),
        "--input",
        f"summary={json.dumps(summary)}",
        "--input",
        f"figure={figure}",
    ]
    result = subprocess.run(argv, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        first_line = next(iter(result.stderr.strip().split("\n")), "")
        return None, [
            Finding("FIG-METADATA", figure, f"typst eval failed: {first_line}")
        ]
    return _parse_metadata_output(result.stdout.strip(), figure)


# ---------------------------------------------------------------------------
# Independent expectations and comparisons
# ---------------------------------------------------------------------------


def expected_trace(summary: dict) -> dict:
    gts = summary.get("ground_truths") or []
    chains = summary.get("chains") or []
    # The library draws an edge only for a citation that resolves to a declared
    # ground truth or chain (a trailing ? marks an unverified GT, not another id);
    # count the same set, so a dangling citation is not expected as a drawn edge
    # (81-REVIEW WR-01).
    known = {g.get("id") for g in gts} | {c.get("id") for c in chains}

    def _resolves(ref: str) -> bool:
        return (ref.removesuffix("?")) in known

    edges = sum(1 for c in chains for r in (c.get("rests_on") or []) if _resolves(r))
    concl = summary.get("conclusion") or {}
    conclusion_edges = sum(1 for r in (concl.get("rests_on") or []) if _resolves(r))
    return {
        "gts": len(gts),
        "chains": len(chains),
        "edges": edges,
        "conclusion_edges": conclusion_edges,
    }


def expected_verdicts(summary: dict) -> dict:
    types = _types()
    verdicts = _verdicts()
    assumptions = summary.get("assumptions") or []
    grid = [
        sum(1 for a in assumptions if a.get("type") == t and a.get("verdict") == v)
        for t in types
        for v in verdicts
    ]
    untyped = sum(1 for a in assumptions if a.get("type") is None)
    return {"cells": 12, "total": len(assumptions), "untyped": untyped, "grid": grid}


def compare_trace(actual: dict, expected: dict) -> list[Finding]:
    findings: list[Finding] = []
    for key, code in (
        ("gts", "FIG-GTS"),
        ("chains", "FIG-CHAINS"),
        ("edges", "FIG-EDGES"),
        ("conclusion_edges", "FIG-CONCL-EDGES"),
    ):
        if actual.get(key) != expected.get(key):
            findings.append(
                Finding(
                    code, key, f"expected {expected.get(key)}, got {actual.get(key)}"
                )
            )
    if actual.get("overflow", 0) > 0:
        findings.append(
            Finding("FIG-OVERFLOW", "trace", f"overflow={actual.get('overflow')}")
        )
    return findings


def compare_verdicts(actual: dict, expected: dict) -> list[Finding]:
    findings: list[Finding] = []
    mismatched = [
        key
        for key in ("total", "untyped", "grid")
        if actual.get(key) != expected.get(key)
    ]
    if actual.get("cells") != 12:
        mismatched.append("cells")
    if mismatched:
        findings.append(
            Finding("FIG-CELLS", "verdicts", f"mismatched dimensions: {mismatched}")
        )
    if actual.get("overflow", 0) > 0:
        findings.append(
            Finding("FIG-OVERFLOW", "verdicts", f"overflow={actual.get('overflow')}")
        )
    return findings


# typst's `#set page(margin: 6pt)` in the library adds this on each side.
PAGE_MARGIN_PT = 6


def check_svg(text: str, declared_width: int | None = None) -> list[Finding]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [Finding("FIG-SVG", "svg", f"malformed XML: {exc}")]
    if not root.tag.endswith("svg"):
        return [Finding("FIG-SVG", "svg", f"root element is not <svg>: {root.tag}")]
    if "viewBox" not in root.attrib:
        return [Finding("FIG-SVG", "svg", "missing viewBox attribute")]
    width = root.attrib.get("width", "")
    m = _WIDTH_RE.match(width)
    if not m:
        return [
            Finding("FIG-SVG", "svg", f"width attribute not in Npt form: {width!r}")
        ]
    if float(m.group(1)) > MAX_WIDTH_PT:
        return [
            Finding("FIG-SVG", "svg", f"width {width} exceeds {MAX_WIDTH_PT}pt ceiling")
        ]
    # The canvas must be the figure's own declared width plus the page margin: anything
    # wider means some element (a legend, a label) spilled past the figure (81-REVIEW CR-01).
    if declared_width is not None:
        want = declared_width + 2 * PAGE_MARGIN_PT
        if abs(float(m.group(1)) - want) > 1.0:
            return [
                Finding(
                    "FIG-SVG",
                    "svg",
                    f"width {width} is not the declared {declared_width}pt plus {2 * PAGE_MARGIN_PT}pt margin ({want}pt)",
                )
            ]
    return []


def _with_subject(findings: list[Finding], label: str, figure: str) -> list[Finding]:
    return [
        Finding(f.code, f"{label}:{figure}:{f.subject}", f.detail) for f in findings
    ]


def check_all(
    lib_text: str, fixtures: list[tuple[str, dict]], workdir: Path
) -> list[Finding]:
    findings: list[Finding] = []
    for label, summary in fixtures:
        for figure in ("trace", "verdicts"):
            fig_dir = workdir / _safe_name(label) / figure
            fig_dir.mkdir(parents=True, exist_ok=True)
            lib_path = fig_dir / "figures.typ"
            out_path, compile_findings = render(
                lib_text, summary, figure, fig_dir, fmt="svg"
            )
            findings.extend(_with_subject(compile_findings, label, figure))
            metadata, meta_findings = read_metadata(lib_path, summary, figure)
            findings.extend(_with_subject(meta_findings, label, figure))
            if metadata is not None:
                if figure == "trace":
                    findings.extend(
                        _with_subject(
                            compare_trace(metadata, expected_trace(summary)),
                            label,
                            figure,
                        )
                    )
                else:
                    findings.extend(
                        _with_subject(
                            compare_verdicts(metadata, expected_verdicts(summary)),
                            label,
                            figure,
                        )
                    )
            if out_path is not None:
                declared = metadata.get("width") if metadata is not None else None
                findings.extend(
                    _with_subject(
                        check_svg(out_path.read_text(), declared), label, figure
                    )
                )
    return findings


# ---------------------------------------------------------------------------
# Mutation anchors (D-05 must-fail controls a/b/c)
# ---------------------------------------------------------------------------


def apply_mutation(
    lib_text: str,
    anchor: str,
    build_replacement: Callable[[str], str],
) -> tuple[str | None, list[Finding]]:
    """Find the single line starting with `anchor` and replace it via
    build_replacement(stripped_line). FIG-ANCHOR if zero or more than one
    line matches -- a mutation that changes nothing must never pass."""
    lines = lib_text.split("\n")
    matches = [i for i, line in enumerate(lines) if line.strip().startswith(anchor)]
    if len(matches) != 1:
        return None, [
            Finding(
                "FIG-ANCHOR",
                anchor,
                f"expected exactly one matching line, found {len(matches)}",
            )
        ]
    i = matches[0]
    stripped = lines[i].strip()
    indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
    lines[i] = indent + build_replacement(stripped)
    return "\n".join(lines), []


_MUTATIONS: tuple[tuple[str, str, Callable[[str], str], frozenset[str]], ...] = (
    (
        "M01",
        "let drawn-edges = edges",
        lambda _line: "let drawn-edges = edges.slice(1)",
        frozenset({"FIG-EDGES"}),
    ),
    (
        "M02",
        "let n = cell-count(t, v)",
        lambda _line: (
            "let n = cell-count(t, v) + "
            "(if t == types.at(0) and v == verdicts.at(0) { 1 } else { 0 })"
        ),
        frozenset({"FIG-CELLS"}),
    ),
    (
        "M03",
        "let node-w = ",
        lambda _line: "let node-w = 20pt",
        frozenset({"FIG-OVERFLOW"}),
    ),
    # 81-REVIEW CR-01: a matrix legend line wider than the matrix must be caught.
    (
        "M04",
        "let legend-lines = (",
        lambda line: line.replace(
            '("Shading darkens with count."',
            '("Shading darkens with count, from no assumptions in a cell to the most assumptions in any single cell."',
            1,
        ),
        frozenset({"FIG-OVERFLOW"}),
    ),
)


def _make_mutation_control(
    anchor: str,
    build_replacement: Callable[[str], str],
    expected_codes: frozenset[str],
) -> Callable[[], str | None]:
    def _control() -> str | None:
        lib_text, extract_findings = extract_library(LIBRARY)
        if extract_findings:
            return f"extraction findings before mutation: {extract_findings}"
        mutated, anchor_findings = apply_mutation(lib_text, anchor, build_replacement)
        if anchor_findings:
            return anchor_findings[0].detail
        label, summary = _real_fixture()
        with tempfile.TemporaryDirectory() as td:
            findings = check_all(mutated, [(label, summary)], Path(td))
        codes = {f.code for f in findings}
        if codes != expected_codes:
            return f"expected codes {sorted(expected_codes)}, got {sorted(codes)} ({findings})"
        return None

    return _control


# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------


def _p01_shipped_library_all_fixtures_clean() -> str | None:
    lib_text, extract_findings = extract_library(LIBRARY)
    if extract_findings:
        return f"extraction findings: {extract_findings}"
    fixtures, fixture_findings = load_fixtures()
    if fixture_findings:
        return f"fixture-loading findings: {fixture_findings}"
    typst_bin = require_typst()
    if typst_bin is None:
        return "typst not found on PATH (should have been caught by main() already)"
    f_findings = font_findings(typst_bin)
    if f_findings:
        return f"font findings: {f_findings}"
    with tempfile.TemporaryDirectory() as td:
        findings = check_all(lib_text, fixtures, Path(td))
    if findings:
        return f"expected zero findings across {len(fixtures)} fixtures, got {len(findings)}: {findings[:5]}"
    return None


def _f01_drop_chain_edge() -> str | None:
    _label, summary = _real_fixture()
    original_expected = expected_trace(summary)
    modified = copy.deepcopy(summary)
    for chain in modified.get("chains", []):
        if chain.get("rests_on"):
            chain["rests_on"] = chain["rests_on"][:-1]
            break
    else:
        return "no chain with a non-empty rests_on found in the real fixture"
    lib_text, extract_findings = extract_library(LIBRARY)
    if extract_findings:
        return f"extraction findings: {extract_findings}"
    with tempfile.TemporaryDirectory() as td:
        workdir = Path(td)
        _out, compile_findings = render(lib_text, modified, "trace", workdir, fmt="svg")
        if compile_findings:
            return f"compile failed: {compile_findings}"
        metadata, meta_findings = read_metadata(
            workdir / "figures.typ", modified, "trace"
        )
    if meta_findings:
        return f"metadata findings: {meta_findings}"
    codes = {f.code for f in compare_trace(metadata, original_expected)}
    if codes != {"FIG-EDGES"}:
        return f"expected {{'FIG-EDGES'}}, got {codes}"
    return None


def _f02_drop_conclusion_edge() -> str | None:
    label, summary = _real_fixture()
    original_expected = expected_trace(summary)
    if not (summary.get("conclusion") or {}).get("rests_on"):
        return f"{label}: conclusion.rests_on is empty or null -- nothing to drop (81-REVIEW WR-02)"
    modified = copy.deepcopy(summary)
    modified["conclusion"]["rests_on"] = modified["conclusion"]["rests_on"][:-1]
    lib_text, extract_findings = extract_library(LIBRARY)
    if extract_findings:
        return f"extraction findings: {extract_findings}"
    with tempfile.TemporaryDirectory() as td:
        workdir = Path(td)
        _out, compile_findings = render(lib_text, modified, "trace", workdir, fmt="svg")
        if compile_findings:
            return f"compile failed: {compile_findings}"
        metadata, meta_findings = read_metadata(
            workdir / "figures.typ", modified, "trace"
        )
    if meta_findings:
        return f"metadata findings: {meta_findings}"
    codes = {f.code for f in compare_trace(metadata, original_expected)}
    if codes != {"FIG-CONCL-EDGES"}:
        return f"expected {{'FIG-CONCL-EDGES'}}, got {codes}"
    return None


def _b01_typst_absent_is_blocked() -> str | None:
    with tempfile.TemporaryDirectory() as empty_path_dir:
        env = {"PATH": empty_path_dir, "HOME": os.environ.get("HOME", "")}
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--self-test"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    if result.returncode != 1:
        return f"expected exit 1, got {result.returncode} (stdout={result.stdout!r})"
    if "BLOCKED" not in result.stdout:
        return f"expected BLOCKED in stdout, got {result.stdout!r}"
    if "PASS" in result.stdout:
        return f"PASS must not appear in stdout, got {result.stdout!r}"
    return None


def _u01_svg_checks() -> str | None:
    bad_cases = {
        "malformed": "<svg><unclosed>",
        "non-svg-root": '<drawing viewBox="0 0 10 10" width="10pt"/>',
        "no-viewbox": '<svg width="10pt"/>',
        "overwide": '<svg viewBox="0 0 500 10" width="500pt"/>',
    }
    for name, xml_text in bad_cases.items():
        codes = {f.code for f in check_svg(xml_text)}
        if codes != {"FIG-SVG"}:
            return f"{name}: expected {{'FIG-SVG'}}, got {codes}"
    good = (
        '<svg viewBox="0 0 400 10" width="400pt" xmlns="http://www.w3.org/2000/svg"/>'
    )
    good_findings = check_svg(good)
    if good_findings:
        return f"well-formed 400pt SVG: expected no findings, got {good_findings}"
    # declared width: 272pt canvas for a 260pt figure is right; 334.76pt (the CR-01
    # canvas, widened by an unboxed legend) is not.
    if check_svg('<svg viewBox="0 0 272 10" width="272pt"/>', 260):
        return "272pt canvas for a declared 260pt figure: expected no findings"
    codes = {
        f.code
        for f in check_svg('<svg viewBox="0 0 334.76 10" width="334.76pt"/>', 260)
    }
    if codes != {"FIG-SVG"}:
        return f"334.76pt canvas for a declared 260pt figure: expected {{'FIG-SVG'}}, got {codes}"
    return None


def _u02_metadata_checks() -> str | None:
    bad_cases = {
        "non-json": "not json",
        "list": "[1,2,3]",
        "missing-key": json.dumps({"gts": 1, "chains": 1, "edges": 1}),
    }
    for name, stdout in bad_cases.items():
        data, findings = _parse_metadata_output(stdout, "trace")
        codes = {f.code for f in findings}
        if data is not None or codes != {"FIG-METADATA"}:
            return f"{name}: expected (None, {{'FIG-METADATA'}}), got ({data}, {codes})"
    good = json.dumps(
        {
            "gts": 1,
            "chains": 1,
            "edges": 1,
            "conclusion_edges": 0,
            "overflow": 0,
            "width": 458,
        }
    )
    data, findings = _parse_metadata_output(good, "trace")
    if findings or data is None:
        return f"well-formed trace metadata: expected a clean parse, got {findings}"
    return None


def _u03_expected_trace_null_absent() -> str | None:
    base = {"ground_truths": [], "chains": []}
    with_null = dict(base, conclusion={"rests_on": None})
    without_key = dict(base, conclusion={})
    e1 = expected_trace(with_null)["conclusion_edges"]
    e2 = expected_trace(without_key)["conclusion_edges"]
    if e1 != 0 or e2 != 0:
        return f"expected both 0, got null={e1} absent={e2}"
    dangling = {
        "ground_truths": [{"id": "GT-1", "read_at_source": True}],
        "chains": [
            {"id": "C1", "confidence": "HIGH", "rests_on": ["GT-1", "GT-9", "C7"]}
        ],
        "conclusion": {"rests_on": ["C1", "GT-1?", "C9"]},
    }
    e3 = expected_trace(dangling)
    if (e3["edges"], e3["conclusion_edges"]) != (1, 2):
        return f"dangling citations must not be expected as edges: got edges={e3['edges']} conclusion_edges={e3['conclusion_edges']}"
    return None


def _u04_code_registry_complete() -> str | None:
    observed: set[str] = set()
    for _cid, _anchor, _build, expected_codes in _MUTATIONS:
        observed |= set(expected_codes)
    observed |= {"FIG-EDGES", "FIG-CONCL-EDGES"}  # F01, F02
    observed |= {"FIG-SVG"}  # U01
    observed |= {"FIG-METADATA"}  # U02
    observed |= {
        "FIG-GTS",
        "FIG-CHAINS",
        "FIG-EDGES",
        "FIG-CONCL-EDGES",
        "FIG-CELLS",
        "FIG-OVERFLOW",
    }  # U05
    observed |= {"FIG-LAYOUT"}  # L02, L03
    observed |= {"FIG-ESPAGE"}  # L05
    observed |= {"FIG-XREF"}  # X03-X07

    lib_text, _extract_findings = extract_library(LIBRARY)
    _mutated, anchor_findings = apply_mutation(
        lib_text, "no-such-anchor-in-the-library", lambda line: line
    )
    observed |= {
        f.code for f in anchor_findings
    }  # exercises FIG-ANCHOR directly, no typst needed

    unknown = observed - set(FINDING_CODES)
    if unknown:
        return f"observed codes outside FINDING_CODES: {sorted(unknown)}"
    missing = (set(FINDING_CODES) - _EXEMPT_FROM_OBSERVATION) - observed
    if missing:
        return f"codes never observed by any control: {sorted(missing)}"
    return None


def _u05_single_dimension_mismatches() -> str | None:
    summary = {
        "ground_truths": [{"id": "GT-1", "read_at_source": True}],
        "chains": [{"id": "C1", "confidence": "HIGH", "rests_on": ["GT-1"]}],
        "conclusion": {"confidence": "HIGH", "rests_on": ["C1"]},
    }
    expected = expected_trace(summary)
    for key, code in (
        ("gts", "FIG-GTS"),
        ("chains", "FIG-CHAINS"),
        ("edges", "FIG-EDGES"),
        ("conclusion_edges", "FIG-CONCL-EDGES"),
    ):
        actual = dict(expected, overflow=0)
        actual[key] = actual[key] + 1
        codes = {f.code for f in compare_trace(actual, expected)}
        if codes != {code}:
            return f"trace {key}: expected {{{code!r}}}, got {codes}"
    overflow_actual = dict(expected, overflow=1)
    codes = {f.code for f in compare_trace(overflow_actual, expected)}
    if codes != {"FIG-OVERFLOW"}:
        return f"trace overflow: expected {{'FIG-OVERFLOW'}}, got {codes}"

    vsummary = {"assumptions": [{"type": "physical law", "verdict": "Accept"}]}
    vexpected = expected_verdicts(vsummary)
    for key in ("total", "untyped", "grid", "cells"):
        actual = dict(vexpected, overflow=0)
        if key == "grid":
            actual["grid"] = list(actual["grid"])
            actual["grid"][0] += 1
        elif key == "cells":
            actual["cells"] = 13
        else:
            actual[key] = actual[key] + 1
        codes = {f.code for f in compare_verdicts(actual, vexpected)}
        if codes != {"FIG-CELLS"}:
            return f"verdicts {key}: expected {{'FIG-CELLS'}}, got {codes}"
    overflow_actual = dict(vexpected, overflow=1)
    codes = {f.code for f in compare_verdicts(overflow_actual, vexpected)}
    if codes != {"FIG-OVERFLOW"}:
        return f"verdicts overflow: expected {{'FIG-OVERFLOW'}}, got {codes}"
    return None


# ---------------------------------------------------------------------------
# Page template (999.195): the PDF reader report's pandoc/typst layout
# ---------------------------------------------------------------------------

_DOCUMENT_SET_RE = re.compile(r"^#set document\(.*\)$", re.MULTILINE)


def render_layout(template_text: str, md_path: Path, workdir: Path) -> list[Finding]:
    """Render one Markdown file through the page template the way the agent
    does (commonmark_x in, typst PDF engine out) and report FIG-LAYOUT unless
    a real PDF comes back."""
    subject = _relpath(md_path)
    if not template_text.strip():
        return [Finding("FIG-EXTRACT", subject, "page template block is empty")]
    template = workdir / "layout.typ"
    template.write_text(template_text, encoding="utf-8")
    out = workdir / f"{md_path.stem}.pdf"
    title = ""
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    result = subprocess.run(
        [
            "pandoc",
            "-f",
            "commonmark_x",
            f"--template={template}",
            "--pdf-engine=typst",
            "-M",
            f"title={title}",
            "-M",
            "date=1 January 2026",
            "-o",
            str(out),
            str(md_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=workdir,
    )
    tail = " | ".join(result.stderr.strip().splitlines()[:3])
    if result.returncode != 0:
        return [Finding("FIG-LAYOUT", subject, f"pandoc exit {result.returncode}: {tail}")]
    if "Could not fetch resource" in result.stderr:
        return [Finding("FIG-LAYOUT", subject, f"missing resource: {tail}")]
    if not out.is_file() or not out.read_bytes().startswith(b"%PDF-"):
        return [Finding("FIG-LAYOUT", subject, "pandoc exited 0 but wrote no PDF")]
    return []


def check_layout(template_text: str, inputs: tuple[Path, ...] = LAYOUT_INPUTS) -> list[Finding]:
    findings: list[Finding] = []
    for md_path in inputs:
        with tempfile.TemporaryDirectory() as td:
            findings += render_layout(template_text, md_path, Path(td))
    return findings


def _l01_shipped_layout_renders() -> str | None:
    source = _awk_extract(LAYOUT)
    if source != _awk_extract(LAYOUT_TWIN):
        return "generated twin's template block differs from the source's"
    findings = check_layout(source)
    if findings:
        return "; ".join(f"{f.code} {f.subject}: {f.detail}" for f in findings)
    return None


def _l02_frozen_45f6244a_template_fails() -> str | None:
    findings = check_layout(_awk_extract(LAYOUT_BROKEN))
    codes = {f.code for f in findings}
    if codes != {"FIG-LAYOUT"} or len(findings) != len(LAYOUT_INPUTS):
        return f"expected FIG-LAYOUT on all {len(LAYOUT_INPUTS)} inputs, got {findings}"
    return None


def _l03_content_author_fails() -> str | None:
    source = _awk_extract(LAYOUT)
    if len(_DOCUMENT_SET_RE.findall(source)) != 1:
        return "anchor: expected exactly one `#set document(...)` line in the template"
    mutated = _DOCUMENT_SET_RE.sub(
        "#set document(title: [$title$], author: [First-Principles Analysis])", source
    )
    findings = check_layout(mutated, LAYOUT_INPUTS[:1])
    codes = {f.code for f in findings}
    if codes != {"FIG-LAYOUT"}:
        return f"expected {{'FIG-LAYOUT'}}, got {findings}"
    return None


_ES_PAGEBREAK = "{ pagebreak(weak: true) }"
_ES_PAGES_EXPR = (
    "let es = query(<executive-summary>).first(); "
    "let nx = query(heading.where(level: 2).after(es.location())).at(1); "
    "(es.location().page(), nx.location().page())"
)


def es_page_findings(template_text: str, md_path: Path = ES_FIXTURE) -> list[Finding]:
    """Typeset `md_path` through the page template and report FIG-ESPAGE
    unless the level-2 heading after the Executive Summary starts exactly one
    page after it: the summary stands alone on one page, neither sharing its
    page with section 1 nor running onto a second. Pages are read from typst's
    own heading locations, not from the PDF."""
    subject = _relpath(md_path)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        template = work / "layout.typ"
        template.write_text(template_text, encoding="utf-8")
        typ = work / "report.typ"
        result = subprocess.run(
            [
                "pandoc",
                "-f",
                "commonmark_x",
                f"--template={template}",
                "-t",
                "typst",
                "-M",
                "title=Fixture",
                "-M",
                "date=1 January 2026",
                "-o",
                str(typ),
                str(md_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return [Finding("FIG-LAYOUT", subject, f"pandoc exit {result.returncode}")]
        result = subprocess.run(
            ["typst", "eval", "--root", str(work), _ES_PAGES_EXPR, "--in", str(typ)],
            capture_output=True,
            text=True,
            check=False,
        )
    if result.returncode != 0:
        first = next(iter(result.stderr.strip().split("\n")), "")
        return [Finding("FIG-ESPAGE", subject, f"typst eval failed: {first}")]
    try:
        es_page, next_page = json.loads(result.stdout.strip())
    except (ValueError, TypeError):
        return [
            Finding(
                "FIG-ESPAGE", subject, f"unreadable pages: {result.stdout.strip()!r}"
            )
        ]
    if next_page != es_page + 1:
        return [
            Finding(
                "FIG-ESPAGE",
                subject,
                f"Executive Summary on page {es_page}, next section on page {next_page}",
            )
        ]
    return []


def _l04_executive_summary_one_page() -> str | None:
    text = ES_FIXTURE.read_text(encoding="utf-8")
    body = text.split("## Executive Summary\n", 1)[-1].split("\n## 1.", 1)[0]
    if len(body.split()) < ES_MIN_WORDS:
        return f"fixture summary is {len(body.split())} words, under the {ES_MIN_WORDS}-word cap"
    findings = es_page_findings(_awk_extract(LAYOUT))
    if findings:
        return "; ".join(f"{f.code} {f.subject}: {f.detail}" for f in findings)
    return None


def _l05_no_pagebreak_fails() -> str | None:
    source = _awk_extract(LAYOUT)
    if source.count(_ES_PAGEBREAK) != 1:
        return f"anchor: expected exactly one {_ES_PAGEBREAK!r} in the template"
    findings = es_page_findings(source.replace(_ES_PAGEBREAK, "{ }"))
    codes = {f.code for f in findings}
    if codes != {"FIG-ESPAGE"}:
        return f"expected {{'FIG-ESPAGE'}}, got {findings}"
    return None


# ---------------------------------------------------------------------------
# Cross-reference step (phase 107): the agent's step 8, run verbatim
# ---------------------------------------------------------------------------

_STEP6 = "6. **Write the Markdown reader report"
_STEP8 = "8. **Link the cross-references"
_STEP9 = "9. **Render the PDF reader report"
_SH_OPEN = "   ```sh"
_SH_CLOSE = "   ```"
_SPAN_RE = re.compile(r'<span id="([^"]+)"></span>')
_PDF_LABEL_SED = r'; s/<span id="\([^"]*\)"><\/span>/[]{#\1}/g'


class XrefExtractError(Exception):
    """FIG-EXTRACT: a step block could not be read from the shipped body."""


def extract_step_block(body_text: str, heading_prefix: str) -> str:
    """The first three-space-indented ```sh fence after the one numbered
    heading that starts with `heading_prefix`, dedented by three spaces."""
    lines = body_text.split("\n")
    heads = [i for i, line in enumerate(lines) if line.startswith(heading_prefix)]
    if len(heads) != 1:
        raise XrefExtractError(
            f"FIG-EXTRACT: expected one heading {heading_prefix!r}, found {len(heads)}"
        )
    i = heads[0] + 1
    while i < len(lines) and lines[i] != _SH_OPEN:
        i += 1
    if i >= len(lines):
        raise XrefExtractError(f"FIG-EXTRACT: no sh fence after {heading_prefix!r}")
    block: list[str] = []
    i += 1
    while i < len(lines) and lines[i] != _SH_CLOSE:
        block.append(lines[i].removeprefix("   "))
        i += 1
    if i >= len(lines):
        raise XrefExtractError(f"FIG-EXTRACT: unclosed sh fence after {heading_prefix!r}")
    return "\n".join(block) + "\n"


def xref_program(step8_block: str) -> str:
    """The awk program between the `XR='` line and the line holding only `'`."""
    lines = step8_block.split("\n")
    starts = [i for i, line in enumerate(lines) if line.endswith("XR='")]
    if len(starts) != 1:
        raise XrefExtractError(f"FIG-EXTRACT: expected one XR=' line, found {len(starts)}")
    for j in range(starts[0] + 1, len(lines)):
        if lines[j] == "'":
            return "\n".join(lines[starts[0] + 1 : j])
    raise XrefExtractError("FIG-EXTRACT: the XR program has no closing quote line")


def report_sed(step9_block: str) -> str:
    """The single-quoted program of the first `sed '...' "$R"` in step 9."""
    m = re.search(r"sed '([^']*)' \"\$R\"", step9_block)
    if m is None:
        raise XrefExtractError("FIG-EXTRACT: no sed program over $R in step 9")
    return m.group(1)


def run_step(
    block: str, subs: dict[str, str], env_root: Path, cwd: Path
) -> subprocess.CompletedProcess:
    """Run one extracted step block with its placeholders filled in literally."""
    for key, value in subs.items():
        block = block.replace(key, value)
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(env_root))
    return subprocess.run(
        ["bash", "-c", block],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def _plugin_root(td: Path) -> Path:
    """A stand-in plugin root whose report-layout.md is the shared source."""
    root = td / "plugin-root"
    (root / "references").mkdir(parents=True)
    (root / "references" / "report-layout.md").write_bytes(LAYOUT.read_bytes())
    return root


def _fenced_blocks(text: str) -> list[list[str]]:
    blocks: list[list[str]] = []
    cur: list[str] | None = None
    for line in text.split("\n"):
        if line.startswith("```"):
            if cur is None:
                cur = [line]
            else:
                cur.append(line)
                blocks.append(cur)
                cur = None
        elif cur is not None:
            cur.append(line)
    if cur is not None:
        blocks.append(cur)
    return blocks


def xref_expected_ids(text: str) -> set[str]:
    """Ids a working file defines, outside fences, by independent Python
    transcription of the three definition predicates (independent of the step-8 program)."""
    ids: set[str] = set()
    fenced = False
    for line in text.split("\n"):
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = re.match(r"- \*\*GT-(\d+)\??\*\*", line)
        if m:
            ids.add(f"gt-{m.group(1)}")
        m = re.match(r"- SC(\d+) ", line)
        if m:
            ids.add(f"sc{m.group(1)}")
        m = re.match(r"### Conclusion C(\d+):", line)
        if m:
            ids.add(f"c{m.group(1)}")
    return ids


def xref_findings(before: str, after: str, again: str, subject: str = "xref") -> list[Finding]:
    """Check one linked working file or report against its unlinked source.

    Anchors equal the defined ids once each; fenced blocks are unchanged; a
    second pass changes nothing; every `](#x)` targets a defined id; and in a
    `pandoc -f gfm -t html` rendering every `href="#x"` has exactly one
    `id="x"`. The last is the Markdown-previewer test as pandoc's GFM reader
    sees it; GitHub's client-side `user-content-` id prefix is not modelled."""
    out: list[Finding] = []

    def bad(detail: str) -> None:
        out.append(Finding("FIG-XREF", subject, detail))

    expected = xref_expected_ids(before)
    anchors = _SPAN_RE.findall(after)
    if set(anchors) != expected or len(anchors) != len(set(anchors)):
        bad(f"anchors {sorted(anchors)} differ from defined ids {sorted(expected)}")
    if _fenced_blocks(before) != _fenced_blocks(after):
        bad("fenced block changed by the pass")
    if again != after:
        bad("rerun differs from the first run")
    for target in sorted(set(re.findall(r"\]\(#([^)]*)\)", after))):
        if target not in expected:
            bad(f"undefined id linked: #{target}")
    html = subprocess.run(
        ["pandoc", "-f", "gfm", "-t", "html"],
        input=after,
        capture_output=True,
        text=True,
        check=False,
    )
    if html.returncode != 0:
        bad(f"pandoc gfm render failed: {html.stderr.strip()[:120]}")
        return out
    ids = [m for m in re.findall(r'\bid="([^"]*)"', html.stdout)]
    for href in sorted(set(re.findall(r'href="#([^"]*)"', html.stdout))):
        n = ids.count(href)
        if n != 1:
            bad(f"dangling href #{href}: {n} matching id attributes in the GFM rendering")
    return out


def _internal_link_count(md_text: str) -> int:
    result = subprocess.run(
        ["pandoc", "-f", "commonmark_x", "-t", "json"],
        input=md_text,
        capture_output=True,
        text=True,
        check=True,
    )

    def walk(node) -> int:
        n = 0
        if isinstance(node, dict):
            if node.get("t") == "Link" and node["c"][2][0].startswith("#"):
                n += 1
            for v in node.values():
                n += walk(v)
        elif isinstance(node, list):
            for v in node:
                n += walk(v)
        return n

    return walk(json.loads(result.stdout))


_XREF_LINKS_EXPR = (
    "let ls = query(link).filter(l => type(l.dest) == label); "
    "(ls.len(), ls.all(l => query(l.dest).len() == 1))"
)


def xref_pdf_findings(
    report_md_text: str, sed_program: str, layout_text: str, workdir: Path
) -> list[Finding]:
    """Push a linked report through step 9's sed and the page template into
    typst source: every internal Markdown link must be a typst link to a label
    that exists exactly once, and the source must compile."""
    subject = "linked report"
    sed = subprocess.run(
        ["sed", sed_program],
        input=report_md_text,
        capture_output=True,
        text=True,
        check=True,
    )
    n_md = _internal_link_count(report_md_text)
    template = workdir / "layout.typ"
    template.write_text(layout_text, encoding="utf-8")
    typ = workdir / "report.typ"
    conv = subprocess.run(
        [
            "pandoc", "-f", "commonmark_x", f"--template={template}", "-t", "typst",
            "-M", "title=Fixture", "-M", "date=1 January 2026", "-o", str(typ),
        ],
        input=sed.stdout,
        capture_output=True,
        text=True,
        check=False,
    )
    if conv.returncode != 0:
        return [Finding("FIG-XREF", subject, f"pandoc exit {conv.returncode} to typst")]
    ev = subprocess.run(
        ["typst", "eval", "--root", str(workdir), _XREF_LINKS_EXPR, "--in", str(typ)],
        capture_output=True,
        text=True,
        check=False,
    )
    if ev.returncode != 0:
        first = next(iter(ev.stderr.strip().split("\n")), "")
        return [Finding("FIG-XREF", subject, f"no PDF label resolves: typst eval failed: {first}")]
    try:
        n_typ, resolved = json.loads(ev.stdout.strip())
    except (ValueError, TypeError):
        return [Finding("FIG-XREF", subject, f"unreadable typst eval output {ev.stdout.strip()!r}")]
    out: list[Finding] = []
    if n_md == 0 or n_typ != n_md:
        out.append(
            Finding("FIG-XREF", subject, f"typst has {n_typ} internal links, Markdown has {n_md}")
        )
    if not resolved:
        out.append(Finding("FIG-XREF", subject, "no PDF label for at least one internal link"))
    comp = subprocess.run(
        ["typst", "compile", "--root", str(workdir), str(typ), str(workdir / "report.pdf")],
        capture_output=True,
        text=True,
        check=False,
    )
    if comp.returncode != 0:
        first = next(iter(comp.stderr.strip().split("\n")), "")
        out.append(Finding("FIG-XREF", subject, f"no PDF label: typst compile failed: {first}"))
    return out


BODY = REPO_ROOT / "shared" / "spine" / "SKILL-body.md"
BODY_TWIN = REPO_ROOT / "first-principles" / "agents" / "first-principles.md"
XREF_DIR = REPO_ROOT / "tests" / "xref-v9"
_EX = REPO_ROOT / "shared" / "examples"
XREF_FIXTURES: tuple[tuple[Path, Path], ...] = (
    (XREF_DIR / "xref-edge.md", XREF_DIR / "xref-edge.linked.md"),
) + tuple(
    (_EX / f"{slug}.md", XREF_DIR / f"{slug}.linked.md")
    for slug in ("software-systems", "personal-general", "estimate-fermi", "product-business-2")
)

# Each is the start of exactly one line of the shipped step-8 awk program (or,
# for X06, of the step-9 report command); apply_mutation raises FIG-ANCHOR when
# a body edit makes one match zero or several lines.
_XREF_MUTATION_ANCHORS: dict[str, str] = {
    "X04": "/^ ? ? ?```/ { f = !f; if (NR != FNR) print; next }",
    "X05": "line = $0; skip = (",
    "X06": 'R="<report>"; P="${R%.md}.pdf"',
    "X07": "if (b !~ /[A-Za-z0-9#-]/",
}
_EDGE_SRC, _EDGE_TWIN = XREF_FIXTURES[0]
_SS_SRC, _SS_TWIN = XREF_FIXTURES[1]
_ANALYSIS_NAME = "analysis-20990101T000000Z.md"


def _step8() -> str:
    return extract_step_block(BODY.read_text(encoding="utf-8"), _STEP8)


def _run_awk(prog: str, text: str, td: Path) -> str:
    f = td / "w.md"
    f.write_bytes(text.encode("utf-8"))
    r = subprocess.run(["awk", prog, str(f), str(f)], capture_output=True, check=True)
    return r.stdout.decode("utf-8")


def _x01_shipped_xref_step_on_fixtures() -> str | None:
    block = _step8()
    twin_block = extract_step_block(BODY_TWIN.read_text(encoding="utf-8"), _STEP8)
    if block != twin_block:
        return "generated agent's step 8 block differs from the shared source's"
    problems: list[str] = []
    for src, twin in XREF_FIXTURES:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            f = tdp / _ANALYSIS_NAME
            f.write_bytes(src.read_bytes())
            subs = {"<path>": str(f), "<report>": ""}
            root = _plugin_root(tdp)
            r1 = run_step(block, subs, root, tdp)
            if r1.returncode != 0:
                problems.append(f"{_relpath(src)}: step exit {r1.returncode}: {r1.stderr[:120]}")
                continue
            first = f.read_bytes()
            run_step(block, subs, root, tdp)
            second = f.read_bytes()
        if first != twin.read_bytes():
            problems.append(f"{_relpath(twin)}: differs from fresh step-8 output")
        for fnd in xref_findings(
            src.read_text(encoding="utf-8"),
            first.decode("utf-8"),
            second.decode("utf-8"),
            _relpath(twin),
        ):
            problems.append(f"{fnd.subject}: {fnd.detail}")
    return "; ".join(problems) or None


def _shipped_pipeline(src: Path, td: Path) -> tuple[str, str] | str:
    """Run steps 6, 8 and 9 on a copy of `src`; return (linked report text,
    pdf path) or an error string."""
    body = BODY.read_text(encoding="utf-8")
    work = td / ".first-principles"
    work.mkdir()
    f = work / _ANALYSIS_NAME
    f.write_bytes(src.read_bytes())
    root = _plugin_root(td)
    r6 = run_step(extract_step_block(body, _STEP6), {"<path>": str(f), "<title>": "Fixture"}, root, td)
    report = r6.stdout.strip()
    if r6.returncode != 0 or not report:
        return f"step 6 failed: {r6.stderr[:120]}"
    r8 = run_step(_step8(), {"<path>": str(f), "<report>": report}, root, td)
    if r8.returncode != 0:
        return f"step 8 failed: {r8.stderr[:120]}"
    r9 = run_step(extract_step_block(body, _STEP9), {"<report>": report}, root, td)
    pdf = r9.stdout.strip()
    if r9.returncode != 0 or not pdf or not Path(pdf).is_file():
        return f"step 9 printed no pdf: {r9.stderr[:120]}"
    if not Path(pdf).read_bytes().startswith(b"%PDF-"):
        return "step 9 output is not a PDF"
    return Path(report).read_text(encoding="utf-8"), pdf


def _x02_shipped_pipeline_pdf_links() -> str | None:
    sed = report_sed(extract_step_block(BODY.read_text(encoding="utf-8"), _STEP9))
    layout = _awk_extract(LAYOUT)
    problems: list[str] = []
    for src in (_EDGE_SRC, _SS_SRC):
        with tempfile.TemporaryDirectory() as td:
            got = _shipped_pipeline(src, Path(td))
            if isinstance(got, str):
                problems.append(f"{_relpath(src)}: {got}")
                continue
            work = Path(td) / "pdfcheck"
            work.mkdir()
            for fnd in xref_pdf_findings(got[0], sed, layout, work):
                problems.append(f"{_relpath(src)}: {fnd.detail}")
    return "; ".join(problems) or None


def _must_fail(findings: list[Finding], needle: str) -> str | None:
    codes = {f.code for f in findings}
    if codes != {"FIG-XREF"}:
        return f"expected {{'FIG-XREF'}}, got {sorted(codes)}: {[f.detail for f in findings][:3]}"
    if not any(needle in f.detail for f in findings):
        return f"no finding mentions {needle!r}: {[f.detail for f in findings][:3]}"
    return None


def _mutated_program(cid: str, build: Callable[[str], str]) -> tuple[str | None, str | None]:
    prog = xref_program(_step8())
    mutated, anchor_findings = apply_mutation(prog, _XREF_MUTATION_ANCHORS[cid], build)
    if anchor_findings:
        return None, "; ".join(f"{f.code} {f.detail}" for f in anchor_findings)
    if mutated == prog:
        return None, "mutation changed nothing"
    return mutated, None


def _x03_broken_target_fails() -> str | None:
    twin = _EDGE_TWIN.read_text(encoding="utf-8")
    bad = twin.rstrip("\n") + "\n\nSee [GT-9](#gt-9) for the list.\n"
    err = _must_fail(xref_findings(_EDGE_SRC.read_text(encoding="utf-8"), bad, bad), "dangling href")
    if err:
        return err
    with tempfile.TemporaryDirectory() as td:
        sed = report_sed(extract_step_block(BODY.read_text(encoding="utf-8"), _STEP9))
        pdf = xref_pdf_findings(bad, sed, _awk_extract(LAYOUT), Path(td))
    if not pdf:
        return "a dangling #gt-9 link reached the PDF without a finding"
    return None


def _x04_fence_rule_removed_fails() -> str | None:
    prog, err = _mutated_program("X04", lambda _l: "")
    if err:
        return err
    with tempfile.TemporaryDirectory() as td:
        src = _SS_SRC.read_text(encoding="utf-8")
        out = _run_awk(prog, src, Path(td))
    return _must_fail(xref_findings(src, out, out), "fenced block changed")


def _x05_rerun_guard_removed_fails() -> str | None:
    prog, err = _mutated_program("X05", lambda _l: 'line = $0; skip = 0; head = ""; id = defid(line)')
    if err:
        return err
    with tempfile.TemporaryDirectory() as td:
        src = _SS_SRC.read_text(encoding="utf-8")
        first = _run_awk(prog, src, Path(td))
        second = _run_awk(prog, first, Path(td))
    return _must_fail(xref_findings(src, first, second), "rerun differs")


def _x06_pdf_label_rewrite_removed_fails() -> str | None:
    step9 = extract_step_block(BODY.read_text(encoding="utf-8"), _STEP9)
    mutated, anchor_findings = apply_mutation(
        step9, _XREF_MUTATION_ANCHORS["X06"], lambda line: line.replace(_PDF_LABEL_SED, "")
    )
    if anchor_findings:
        return "; ".join(f"{f.code} {f.detail}" for f in anchor_findings)
    if mutated == step9:
        return "mutation changed nothing"
    sed = report_sed(mutated)
    linked = _EDGE_TWIN.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        return _must_fail(xref_pdf_findings(linked, sed, _awk_extract(LAYOUT), Path(td)), "no PDF label")


def _x07_defined_ids_only_removed_fails() -> str | None:
    prog, err = _mutated_program(
        "X07", lambda line: line.replace(" && (slug(tok) in def)", "")
    )
    if err:
        return err
    with tempfile.TemporaryDirectory() as td:
        src = _EDGE_SRC.read_text(encoding="utf-8")
        out = _run_awk(prog, src, Path(td))
    return _must_fail(xref_findings(src, out, out), "undefined id linked")


_CONTROLS: tuple[tuple[str, Callable[[], str | None]], ...] = (
    (("P01", _p01_shipped_library_all_fixtures_clean),)
    + tuple(
        (cid, _make_mutation_control(anchor, build, expected))
        for cid, anchor, build, expected in _MUTATIONS
    )
    + (
        ("F01", _f01_drop_chain_edge),
        ("F02", _f02_drop_conclusion_edge),
        ("B01", _b01_typst_absent_is_blocked),
        ("U01", _u01_svg_checks),
        ("U02", _u02_metadata_checks),
        ("U03", _u03_expected_trace_null_absent),
        ("U04", _u04_code_registry_complete),
        ("U05", _u05_single_dimension_mismatches),
        ("L01", _l01_shipped_layout_renders),
        ("L02", _l02_frozen_45f6244a_template_fails),
        ("L03", _l03_content_author_fails),
        ("L04", _l04_executive_summary_one_page),
        ("L05", _l05_no_pagebreak_fails),
        ("X01", _x01_shipped_xref_step_on_fixtures),
        ("X02", _x02_shipped_pipeline_pdf_links),
        ("X03", _x03_broken_target_fails),
        ("X04", _x04_fence_rule_removed_fails),
        ("X05", _x05_rerun_guard_removed_fails),
        ("X06", _x06_pdf_label_rewrite_removed_fails),
        ("X07", _x07_defined_ids_only_removed_fails),
    )
)


def self_test() -> int:
    failures: list[str] = []
    for cid, fn in _CONTROLS:
        try:
            msg = fn()
        except Exception as exc:  # noqa: BLE001
            msg = f"{type(exc).__name__}: {exc}"
        if msg:
            print(f"[FAIL] {cid}: {msg}")
            failures.append(cid)
        else:
            print(f"[PASS] {cid}")
    if failures:
        print(f"FIG-GATE: FAIL ({len(failures)}/{len(_CONTROLS)} failed: {failures})")
        return 1
    print(f"FIG-GATE: PASS ({len(_CONTROLS)}/{len(_CONTROLS)} controls)")
    return 0


# ---------------------------------------------------------------------------
# --describe (typst-independent -- gen-gate-docs and the battery's PREREQ
# branch both run this with no typst on PATH)
# ---------------------------------------------------------------------------


def describe() -> dict:
    """Pure self-description. Every value is derived from this module's own
    data, never hand-typed."""
    return {
        "control_ids": [cid for cid, _fn in _CONTROLS],
        "control_count": len(_CONTROLS),
        "registered_surfaces": [
            _relpath(LIBRARY),
            _relpath(TWIN),
            _relpath(LAYOUT),
            _relpath(LAYOUT_TWIN),
            _relpath(BODY),
            _relpath(BODY_TWIN),
        ],
        "checked_files": [_relpath(FIXTURE_DIR / name) for name in FIXTURES]
        + [_relpath(LAYOUT_BROKEN)]
        + [_relpath(path) for path in LAYOUT_INPUTS]
        + [_relpath(ES_FIXTURE)]
        + list(
            dict.fromkeys(
                _relpath(p) for pair in XREF_FIXTURES for p in pair
            )
        ),
        "locked_constants": {
            "MAX_WIDTH_PT": MAX_WIDTH_PT,
            "FONTS": list(FONTS),
            "mutation_anchors": [
                anchor for _cid, anchor, _build, _expected in _MUTATIONS
            ],
            "xref_mutation_anchors": list(_XREF_MUTATION_ANCHORS.values()),
        },
        "derived_counts": {
            "finding_codes": len(FINDING_CODES),
            "mutations": len(_MUTATIONS),
            "example_fixtures": len(glob.glob(EXAMPLES_GLOB)),
            "xref_fixtures": len(XREF_FIXTURES),
        },
        "disclosed_bounds_anchors": sorted(
            [
                "counts-read-from-library-metadata-not-svg-geometry",
                "label-fit-proven-to-two-digit-ids",
                "typst-absent-is-blocked-not-pass",
                "battery-blocked-decided-by-command-v-not-exit-code",
                "visual-legibility-is-inspection-not-gate",
                "requires-noto-sans-or-liberation-sans",
                "page-template-proven-to-compile-not-to-look-right",
                "pandoc-absent-is-blocked-not-pass",
                "executive-summary-one-page-proven-on-one-worst-case-fixture",
                "xref-proven-on-five-fixtures-not-every-live-report",
                "markdown-anchors-read-with-pandoc-gfm-html-not-github-or-vscode",
                "xref-step-run-verbatim-from-shipped-body",
            ]
        ),
    }


# ---------------------------------------------------------------------------
# --render (Plan 03 inspects these as images)
# ---------------------------------------------------------------------------


def _do_render(out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    lib_text, extract_findings = extract_library(LIBRARY)
    if extract_findings:
        for f in extract_findings:
            print(f"{f.code}: {f.subject}: {f.detail}")
        return 1
    fixtures, fixture_findings = load_fixtures()
    if fixture_findings:
        for f in fixture_findings:
            print(f"{f.code}: {f.subject}: {f.detail}")
        return 1

    had_findings = False
    for label, summary in fixtures:
        safe = _safe_name(label)
        for figure in ("trace", "verdicts"):
            with tempfile.TemporaryDirectory() as td:
                workdir = Path(td)
                svg_path, svg_findings = render(
                    lib_text, summary, figure, workdir, fmt="svg"
                )
                if svg_findings:
                    had_findings = True
                    for f in svg_findings:
                        print(f"{f.code}: {label}:{figure}: {f.detail}")
                    continue
                dest_svg = out_dir / f"{safe}-{figure}.svg"
                dest_svg.write_bytes(svg_path.read_bytes())
                print(dest_svg)

                png_path, png_findings = render(
                    lib_text,
                    summary,
                    figure,
                    workdir,
                    fmt="png",
                    extra_args=["--ppi", "144"],
                )
                if png_findings:
                    had_findings = True
                    for f in png_findings:
                        print(f"{f.code}: {label}:{figure}: {f.detail}")
                    continue
                dest_png = out_dir / f"{safe}-{figure}.png"
                dest_png.write_bytes(png_path.read_bytes())
                print(dest_png)
    return 1 if had_findings else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--describe", action="store_true")
    ap.add_argument("--render", metavar="DIR", default=None)
    args = ap.parse_args(argv)

    if args.describe:
        print(json.dumps(describe(), indent=2, sort_keys=True))
        return 0

    if require_typst() is None:
        print(
            "FIG-GATE: BLOCKED — typst not found on PATH; figures were not rendered (this is not a pass)"
        )
        return 1

    if args.render is not None:
        return _do_render(Path(args.render))

    if args.self_test:
        if require_pandoc() is None:
            print(
                "FIG-GATE: BLOCKED — pandoc not found on PATH; the page template was not compiled (this is not a pass)"
            )
            return 1
        return self_test()

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
