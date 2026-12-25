"""final.py WORK   Lite 0.4.0 and Opus alone on the puzzles and decisions, then mark the decisions. Rules in PLAN4.md."""
import itertools, json, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
import run
from hard import CASES
from problems import OPEN, OPEN2
W = Path(sys.argv[1]).resolve(); HARD = ["U01", "U03", "U08", "V3"]; D = {o[0]: o for o in OPEN + OPEN2}
for d in ("out", "marks", "empty"): (W / d).mkdir(parents=True, exist_ok=True)
if not (W / "plugins/lite").exists(): shutil.copytree(run.HERE.parent / "plugin", W / "plugins/lite", ignore=shutil.ignore_patterns("test_*", "__pycache__"))
def ask(name, model, text):
    o = W / "marks" / (name + ".json")
    if not o.exists():
        p = subprocess.run(["claude", "-p", "--model", model, "--setting-sources", "project", "--strict-mcp-config", "--tools", "", "--output-format", "json"], cwd=W / "empty", input=text, capture_output=True, text=True, timeout=600)
        r = json.loads(p.stdout); r = r[-1] if isinstance(r, list) else r; assert not r.get("is_error"), r
        o.write_text(json.dumps(dict(text=r["result"], cost=r["total_cost_usd"])))
    return json.loads(o.read_text())["text"]
POINTS = "Below are a question, an answer, and numbered points. For each point say whether the answer makes it, in substance, in any words. Reply with only a JSON list of true or false, one per point.\n\nQUESTION\n{}\n\nANSWER\n{}\n\nPOINTS\n{}"
PAIR = "Below are a question and two answers. You have to act on one of them. Judge which would lead to the better decision: correct facts and arithmetic, the considerations that matter, clear next steps, honest confidence, easy to use. Ignore length and formatting in themselves. End with one line: BETTER: A or BETTER: B.\n\nQUESTION\n{}\n\nANSWER A\n{}\n\nANSWER B\n{}"
def safe(f):
    try: f()
    except Exception as e: print("FAILED", repr(e)[:300], flush=True)
if __name__ == "__main__":
    run.model = "claude-opus-5-6"; made = {i: CASES[i]() for i in HARD}
    cells = [(a, i, n, made[i][0], made[i][3]) for n in range(1, 5) for i in HARD for a in ("lite", "plain")] + [(a, i, n, D[i][1]) for n in (1, 2) for i in D for a in ("lite", "plain")]
    with ThreadPoolExecutor(10) as ex: list(ex.map(lambda c: run.one(W, *c), cells))
    doc = lambda i, n, a: re.sub(r"(?m)^.*(\.first-principles/|\.calc\b).*$", "", (W / "out" / f"{i}.r{n}.{a}.md").read_text())
    J = [lambda i=i, n=n, a=a: ask(f"points-{i}.r{n}.{a}", "claude-opus-5-6", POINTS.format(D[i][1], doc(i, n, a), "\n".join(f"{k}. {x}" for k, x in enumerate(D[i][2], 1)))) for i in D if D[i][2] for n in (1, 2) for a in ("lite", "plain")]
    for i, n, (t, m), (x, y) in itertools.product(D, (1, 2), (("opus", "claude-opus-5-6"), ("sonnet", "claude-sonnet-5-5")), (("lite", "plain"), ("plain", "lite"))):
        J.append(lambda i=i, n=n, t=t, m=m, x=x, y=y: ask(f"pair-{t}-{i}.r{n}.{x}", m, PAIR.format(D[i][1], doc(i, n, x), doc(i, n, y))))
    with ThreadPoolExecutor(12) as ex: list(ex.map(safe, J))
    print("finished", len(list((W / "out").glob("*.json"))), "of", len(cells), "runs,", len(list((W / "marks").glob("*.json"))), "marks of", len(J))
