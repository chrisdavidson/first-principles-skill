"""Run: python3 -m pytest test_check.py"""
import io, json, os, sys, time, uuid
from datetime import datetime, timezone
import pytest
import check

GOOD = "# Q\n\nDo it. Confidence is high, because it was computed.\n"
CALC = "1,200 * 0.25 = 300  # saving\n# script: rows kept = 42\n"

def write(d, report=GOOD, calc=CALC):
    p = d / "analysis-1.md"; p.write_text(report)
    if calc is not None: p.with_suffix(".calc").write_text(calc)
    return p

def test_good(tmp_path): assert check.problems(write(tmp_path)) == []

def test_confidence_under_a_heading(tmp_path):
    assert check.problems(write(tmp_path, "Do it.\n\n## Confidence\n\n**High** on the arithmetic.\n")) == []
    assert check.problems(write(tmp_path, "Do it.\n\n## Confidence\n\nWe looked. Costs are low.\n")) != []

@pytest.mark.parametrize("report,calc,expect", [
    (GOOD, CALC.replace("300", "310"), "is wrong"),
    (GOOD, "__import__('os') = 1", "not plain arithmetic"),
    (GOOD, None, "is missing"),
    (GOOD, "\n", "is empty"),
    ("Do it.", CALC, "how confident"),
    (GOOD + "word " * 1200, CALC, "limit is 1200"),
])
def test_bad(tmp_path, report, calc, expect): assert expect in " ".join(check.problems(write(tmp_path, report, calc)))

@pytest.mark.parametrize("line,ok", [
    ("2/3 = 0.67", True), ("2/3 = 0.6", False), ("sqrt(2) = 1.414", True), ("9**9**9 = 1", False),
    ("1500 × 2 = 3,000", True), ("0.5 * 100 = 50%", True), ("1/3 ≈ 0.33", False), ("-5 + 2 = -3", True)])
def test_calc(line, ok): assert (check.check_calc(line) is None) == ok

@pytest.fixture(autouse=True)
def no_real_pdf(monkeypatch):  # test_pdf.py covers the real one
    monkeypatch.setattr(check.pdf, "render", lambda report, kind: report.with_suffix(".pdf"))

def run_hook(tmp_path, monkeypatch, capsys, session, marker=True):
    entry = {"type": "user", "timestamp": datetime.fromtimestamp(tmp_path.stat().st_ctime - 60, timezone.utc).isoformat(),
             "message": {"content": "<command-name>/first-principles:check</command-name>" if marker else "hi"}}
    t = tmp_path / "t.jsonl"
    if not t.exists(): t.write_text(json.dumps(entry) + "\n")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(t), "cwd": str(tmp_path), "session_id": session})))
    check.hook()
    return capsys.readouterr().out

def test_hook(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check.tempfile, "gettempdir", lambda: str(tmp_path))
    s = str(uuid.uuid4())
    assert "no report" in run_hook(tmp_path, monkeypatch, capsys, s)
    d = tmp_path / ".first-principles"; d.mkdir(); write(d, calc="1 + 1 = 3")
    assert "is wrong" in run_hook(tmp_path, monkeypatch, capsys, s)
    assert "block" not in run_hook(tmp_path, monkeypatch, capsys, s)  # never more than twice
    write(d)
    out = run_hook(tmp_path, monkeypatch, capsys, str(uuid.uuid4()))
    assert "block" not in out and "PDF: " in out

def test_hook_ignores_other_sessions(tmp_path, monkeypatch, capsys):
    assert run_hook(tmp_path, monkeypatch, capsys, "x", marker=False) == ""

def test_hook_finds_report_when_shell_moved(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    d = tmp_path / ".first-principles"; d.mkdir(); write(d)
    s = str(uuid.uuid4()); run_hook(tmp_path, monkeypatch, capsys, s)
    event = {"transcript_path": str(tmp_path / "t.jsonl"), "cwd": str(d), "session_id": s}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    check.hook()
    assert "block" not in capsys.readouterr().out

def test_decide_saves_the_reply_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    t = tmp_path / "t.jsonl"
    def stop(text):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(t), "cwd": str(tmp_path), "session_id": "s", "last_assistant_message": text})))
        check.hook(); return capsys.readouterr().out, len(list(tmp_path.glob(".first-principles/analysis-*.md")))
    line = lambda skill, minute: json.dumps({"type": "user", "timestamp": f"2026-01-01T00:0{minute}:00Z", "message": {"content": f"<command-name>/first-principles:{skill}</command-name>"}}) + "\n"
    t.write_text(line("check", 1) + line("decide", 2))
    assert stop("Which town?") == ("", 0)                    # a question back is not the answer
    out, n = stop("word " * 200)
    assert "Saved to" in out and "PDF: " in out and "block" not in out and n == 1
    assert stop("other " * 200) == ("", 1)                   # a follow-up does not save again
    t.write_text(t.read_text() + line("check", 3))
    assert "block" in stop("word " * 200)[0]                 # the latest command decides

def test_versions_match():
    root = check.Path(__file__).resolve().parents[2]
    plugin = json.loads((root / "first-principles/.claude-plugin/plugin.json").read_text())
    [listed] = json.loads((root / ".claude-plugin/marketplace.json").read_text())["plugins"]
    assert (listed["name"], listed["version"]) == (plugin["name"], plugin["version"])

def test_planner_name_matches():
    root = check.Path(__file__).resolve().parents[1]
    name = json.loads((root / ".claude-plugin/plugin.json").read_text())["name"]
    assert f'"{name}:planner"' in (root / "skills/check/SKILL.md").read_text()
    assert check.re.fullmatch(check.SKILL, f"{name}:check") and check.re.fullmatch(check.SKILL, f"{name}:decide")
