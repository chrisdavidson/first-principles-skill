"""route.py WORK STORED   Choose-first, check-after and plan-then-do, against stored runs. Rules in PLAN3.md."""
import json, re, subprocess, sys, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
import run
from hard import CASES
W, S = Path(sys.argv[1]).resolve(), Path(sys.argv[2]); HARD = ["U01", "U03", "U08", "V3"]
M = {i: f() for i, f in CASES.items()}; J = W / "judge"; J.mkdir(parents=True, exist_ok=True); (W / "out").mkdir(exist_ok=True); (W / "empty").mkdir(exist_ok=True)
O, SN, H = "claude-opus-5-6", "claude-sonnet-5-5", "claude-haiku-5-5"
def shown(i):
    s = "QUESTION\n" + M[i][0]
    for f, t in (M[i][3] or {}).items():
        l = t.splitlines(); s += f"\n\nFILE {f} ({len(l)} lines, first 40 shown)\n" + "\n".join(l[:40])
    return s
def ask(name, model, text):
    out = J / (name + ".json")
    if not out.exists():
        p = subprocess.run(["claude", "-p", "--model", model, "--setting-sources", "project", "--strict-mcp-config", "--tools", "", "--output-format", "json"], cwd=W / "empty", input=text, capture_output=True, text=True, timeout=600)
        r = json.loads(p.stdout); r = r[-1] if isinstance(r, list) else r; assert not r.get("is_error"), r
        out.write_text(json.dumps(dict(text=r["result"], cost=r["total_cost_usd"], ms=r.get("duration_ms"))))
    return json.loads(out.read_text())
CHOOSE = "Do not answer the question below. Decide who should. HAIKU is cheap and handles ordinary questions well. SONNET costs ten times more and is better when there is a trap: messy data, an odd rule, a misleading premise, a statistic that is easy to get wrong. Reply with exactly one word, HAIKU or SONNET.\n\n"
CHECK = "Below are a question, samples of its files, and a finished answer from a cheaper model. Judge whether the final figure is right. Look for what it missed: messy data, an odd rule, a misleading premise, a wrong method. You see only samples of the files. End with one line: CHANCE: <0 to 100>, the chance the final figure is right.\n\n"
BRIEF = "Do not answer the question below. Write a plan of at most 200 words for a cheaper model that will do the work with a shell and the full files: the method to use, the traps to check for in the data and the wording, and how to verify the result. You see only samples of the files.\n\n"
def stored():
    r = [(i, S / "main-haiku/out" / f"{i}.r{n}.plain") for i in HARD for n in range(1, 9)]; seen = set(HARD)
    for d in ("screen-haiku", "screen2-haiku", "screen3-haiku"):
        for p in sorted((S / d / "out").glob("*.r1.plain.json")):
            i = p.name.split(".")[0]
            if i in M and i not in seen: seen.add(i); r.append((i, p.with_suffix("")))
    return r
def jobs():
    R = stored(); final = lambda p: [json.loads(l) for l in Path(str(p) + ".jsonl").read_text().splitlines() if '"type":"result"' in l][-1]["result"]
    for i in dict.fromkeys(i for i, _ in R):
        for t, m in (("haiku", H), ("opus", O)): yield lambda i=i, t=t, m=m: ask(f"choose-{t}-{i}", m, CHOOSE + shown(i))
    for i, p in R:
        for t, m in (("sonnet", SN), ("opus", O)): yield lambda i=i, p=p, t=t, m=m: ask(f"check-{t}-{p.name}", m, CHECK + shown(i) + "\n\nFINISHED ANSWER\n" + final(p))
    def plan(i, n):
        b = ask(f"plan-{i}.r{n}", O, BRIEF + shown(i))["text"]
        run.one(W, "plain", i, n, M[i][0] + "\n\nA colleague suggests this plan. Check it against the files as you go:\n" + b, M[i][3])
    for i in HARD:
        for n in range(1, 9): yield lambda i=i, n=n: plan(i, n)
def safe(f):
    try: f()
    except Exception as e: print("FAILED", repr(e)[:300], flush=True)
if __name__ == "__main__":
    run.model = H
    with ThreadPoolExecutor(12) as ex: list(ex.map(safe, jobs()))
    print("finished", len(list(J.glob("*.json"))), "judge calls,", len(list((W / "out").glob("*.json"))), "runs")
