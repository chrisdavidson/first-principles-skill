"""Run: python3 -m pytest test_pdf.py. The rendering tests need pandoc and typst, and must run in CI."""
import json, os, shutil
import pytest
import check, pdf

TOOLS = all(shutil.which(t) for t in ("pandoc", "typst"))
needs_tools = pytest.mark.skipif(not TOOLS and not os.environ.get("CI"), reason="pandoc or typst not installed")

def parse(markdown): return pdf.tidy(json.loads(pdf.run("pandoc", "-f", pdf.MARKDOWN, "-t", "json", text=markdown))["blocks"])

def typst_source(markdown):
    tree = {"pandoc-api-version": json.loads(pdf.run("pandoc", "-t", "json", text=""))["pandoc-api-version"], "meta": {}, "blocks": parse(markdown)}
    return pdf.run("pandoc", "-f", "json", "-t", "typst", text=json.dumps(tree))

HARD = """# Is $5 or $0.0002 a unit "right"? #1 *now* @x

## Answer

No: pay $60 or $0.0002 each. See [the notes](notes.md), [below](#nowhere) and [a site](https://example.com).

---

## Detail

![chart](missing.png)

| Item | Cost |
|---|--:|
| `a_b` <$5 | ~~$9~~ $4 |

> quoted #let x = 1

```sh
echo "$HOME"
```

- [ ] todo[^1]

[^1]: foot

## Confidence

**High**, computed twice.
"""

@needs_tools
def test_renders_a_hard_report(tmp_path):
    report = tmp_path / "analysis-20260102T030405Z.md"; report.write_text(HARD)
    report.with_suffix(".calc").write_text("1,200 * 0.25 = 300  # saving\n# script: rows = 42\n")
    out = pdf.render(report)
    assert out == report.with_suffix(".pdf") and out.read_bytes().startswith(b"%PDF")
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".calc", ".md", ".pdf"]   # nothing left behind

@needs_tools
def test_money_is_not_maths():
    # this text from a real 9.x report came out as garbled maths
    source = typst_source("The tax is $60 or two-tenths of one mill on the dollar ($.0002) a year.")
    assert source.strip().replace("\n", " ") == r"The tax is \$60 or two-tenths of one mill on the dollar (\$.0002) a year."

@needs_tools
def test_dead_links_pictures_and_rules_go():
    source = typst_source("[a](notes.md) [b](#x) [c](https://example.com) ![d](d.png)\n\n---\n")
    assert source.count("#link") == 1 and "image" not in source and "divider" not in source

@needs_tools
@pytest.mark.parametrize("markdown,title,lead,rest", [
    ("# T\n\n## Answer\n\nYes.\n\n## Why\n\nBecause.", "T", "Answer Yes.", "Why Because."),
    ("# Answer\n\nYes.\n\n# Why\n\nBecause.", None, "Answer Yes.", "Why Because."),       # no title among several
    ("Yes.\n\n### Why\n\nBecause.", None, "Yes.", "Why Because."),
    ("Yes.\n\n" + "word " * 300, None, "Yes.", "word " * 300),                             # a long opening is cut
])
def test_split(markdown, title, lead, rest):
    got, first, body = pdf.split(parse(markdown))
    assert (got, pdf.words(first).strip(), pdf.words(body).strip()) == (title, lead, rest.strip())

@needs_tools
@pytest.mark.parametrize("markdown,level", [
    ("Confidence: **medium**, because.", "Medium"), ("I have high confidence in this.", "High"),
    ("## Confidence\n\nModerate. Inputs are untested.", "Medium"),
    ("## Confidence\n\nHigh on the sums.\n\nLow on the inputs.", None),                    # two levels: no label
    ("Confidence is not high.", None), ("## Confidence\n\nThis isn't very high.", None),
    ("Costs are high.", None), ("## Confidence\n\nLow.\n\n## Risks\n\nHigh costs.", "Low"),
])
def test_confidence(markdown, level): assert pdf.confidence(parse(markdown)) == level

def test_figures(tmp_path):
    calc = tmp_path / "a.calc"; assert pdf.figures(calc) == []
    calc.write_text("2 * 3 = 6  # six\n1 + 1 = 3  # bad\n# script: rows kept = 42\n# a note\n")
    assert pdf.figures(calc) == [["six", "2 × 3", "6", "Adds up"], ["bad", "1 + 1", "3", "Wrong"],
                                 ["rows kept", "From a script", "42", "Not reworked"]]

def test_missing_tool_is_named(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf.shutil, "which", lambda tool: None if tool == "typst" else tool)
    with pytest.raises(pdf.Failed, match="typst not installed"): pdf.render(tmp_path / "x.md")

def test_hook_survives_a_failed_pdf_and_says_so_once(tmp_path, monkeypatch):
    monkeypatch.setattr(check.tempfile, "gettempdir", lambda: str(tmp_path))
    def broken(*_): raise RuntimeError("boom")
    monkeypatch.setattr(check.pdf, "render", broken)
    report = tmp_path / "analysis-1.md"; report.write_text("x")
    assert check.make_pdf(report, "check", "k") == "No PDF was made: boom"
    assert check.make_pdf(report, "check", "k") is None

def test_pdf_is_remade_only_when_the_report_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(check.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(check.pdf, "render", lambda report, kind: "made")
    report = tmp_path / "analysis-1.md"; report.write_text("x"); done = report.with_suffix(".pdf"); done.write_text("x")
    os.utime(report, (100, 100)); os.utime(done, (200, 200))
    assert check.make_pdf(report, "check", "k") is None
    os.utime(report, (300, 300))
    assert check.make_pdf(report, "check", "k") == "PDF: made"
