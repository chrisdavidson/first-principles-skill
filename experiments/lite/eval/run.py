"""run.py WORKDIR [--jobs N] [--only REGEX]   Run every cell not already done. WORKDIR must be outside the repo."""
import argparse, json, os, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from problems import KEYED, OPEN, OPEN2, PLAIN
from hard import CASES

HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]
MODEL = "claude-sonnet-5-5"
TOOLS = "Read,Glob,Grep,Write,Edit,WebFetch,WebSearch,Agent,Bash(*)"
FULL, LITE = "/first-principles:first-principles-analysis ", "/first-principles-lite:check "
stop = threading.Event(); model = MODEL

def one(work, arm, pid, rep, prompt, files=None):
    name = f"{pid}.r{rep}.{arm}"; out = work / "out"; meta = out / f"{name}.json"
    if meta.exists() or stop.is_set(): return
    cell = work / "cells" / name.replace(".", "-")
    if cell.exists(): shutil.rmtree(cell)
    cell.mkdir(parents=True)
    for f, text in (files or {}).items():
        (cell / f).parent.mkdir(exist_ok=True); (cell / f).write_text(text)
    cmd = ["claude", "-p", "--model", model, "--setting-sources", "project", "--strict-mcp-config",
           "--permission-mode", "acceptEdits", "--output-format", "stream-json", "--verbose", f"--allowedTools={TOOLS}"]
    if arm != "plain": cmd += ["--plugin-dir", str(work / "plugins" / arm)]
    cmd.append({"full": FULL + prompt, "lite": LITE + prompt, "plain": PLAIN.format(p=prompt)}[arm])
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=cell, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=3600,
                           env={**os.environ, "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0"})  # default stops background agents at 10 min
        stream, code, err = p.stdout, p.returncode, p.stderr[-1500:]
    except subprocess.TimeoutExpired as e:
        stream, code, err = (e.stdout or b"").decode(errors="replace"), "timeout", ""
    (out / f"{name}.jsonl").write_text(stream)
    results = [json.loads(l) for l in stream.splitlines() if l.startswith('{"') and '"type":"result"' in l]
    r = results[-1] if results else {}
    final = r.get("result") or ""
    cut = '"subtype":"task_notification"' in stream and '"status":"stopped"' in stream
    if cut or not r or r.get("is_error") or code == "timeout" or re.search(r"hit your .*limit|usage limit|API Error", final[:300]):
        (out / f"{name}.failed.txt").write_text(f"{code}\n{err}\n{final[:2000]}")
        print("FAILED", name, code, final[:150].replace("\n", " "), flush=True)
        if "limit" in final[:300]: stop.set()
        return
    d = cell / ".first-principles"
    found = sorted(d.glob("report-*.md")) or sorted(d.glob("analysis-*.md"))
    doc = found[-1].read_text() if found else final
    (out / f"{name}.md").write_text(doc)
    info = dict(arm=arm, id=pid, rep=rep, exit=code, seconds=round(time.time() - t), cost=r.get("total_cost_usd"),
                turns=r.get("num_turns"), delivered=bool(found), file=found[-1].name if found else None, words=len(doc.split()),
                hook_blocks=len(re.findall(r'"text":"Stop hook feedback|report is not finished', stream)),
                peeked=bool(re.search(r"experiments/lite|problems\.py|hard\.py|correctness-set", stream)))
    meta.write_text(json.dumps(info)); print("done", name, info["seconds"], "s $%.2f" % (info["cost"] or 0), info["words"], "words", flush=True)

def main():
    a = argparse.ArgumentParser(); a.add_argument("work", type=Path); a.add_argument("--jobs", type=int, default=6); a.add_argument("--only", default=""); a.add_argument("--hard", type=int, default=0, help="repeats of the hard cases, instead of the first set")
    a.add_argument("--model", default=MODEL)
    global model
    a = a.parse_args(); model = a.model; work = a.work.resolve()
    assert REPO not in [work, *work.parents]
    (work / "out").mkdir(parents=True, exist_ok=True)
    for arm, src in (("full", REPO / "first-principles"), ("lite", HERE.parent / "plugin")):
        if not (work / "plugins" / arm).exists(): shutil.copytree(src, work / "plugins" / arm, ignore=shutil.ignore_patterns("test_*", "__pycache__"))
    cells = [(arm, p[0], rep, p[1]) for rep in (1, 2) for p in OPEN + OPEN2 for arm in ("full", "lite", "plain")]
    cells += [(arm, k[0], 1, k[1]) for k in KEYED for arm in ("full", "lite", "plain")]
    if a.hard:
        made = {i: f() for i, f in CASES.items()}
        cells = [(arm, i, rep, m[0], m[3]) for rep in range(1, a.hard + 1) for i, m in made.items() for arm in ("full", "lite", "plain")]
    cells = [c for c in cells if re.search(a.only, f"{c[1]}.r{c[2]}.{c[0]}")]
    with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(lambda c: one(work, *c), cells))
    print("finished", len(list((work / "out").glob("*.json"))), "of", len(cells))

if __name__ == "__main__": main()
