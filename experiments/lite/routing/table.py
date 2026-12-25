"""table.py WORK STORED LITE3   Score the routing test by the rules in PLAN3.md."""
import json, re, sys
from pathlib import Path
from collections import defaultdict
from statistics import mean
sys.argv = sys.argv; import route
from route import W, S, M, HARD, J, stored
def read(t):
    h = re.findall(r"ANSWER:\s*[*`$]*\s*([-+−–]?[$]?[\d,]*\.?\d+)", t); return float(re.sub(r"[,$+]", "", h[-1]).replace("−", "-").replace("–", "-")) if h else None
def score(p):
    p = Path(str(p)); i = p.name.split(".")[0]; g = lambda e: Path(str(p) + e)
    v = read([json.loads(l) for l in g(".jsonl").read_text().splitlines() if '"type":"result"' in l][-1]["result"]); v = read(g(".md").read_text()) if v is None else v
    return v is not None and abs(v - M[i][1]) <= M[i][2] + 1e-9, json.loads(g(".json").read_text())["cost"]
def runs(d, pat): return [str(p)[:-5] for p in sorted((d / "out").glob(pat)) if p.name.split(".")[0] in M]
SO = defaultdict(list)
for i in M:
    ds = ["main-sonnet"] if i in HARD else ["screen", "screen-quiet", "screen2-sonnet", "screen3-sonnet"]
    for d in ds:
        for p in runs(S / d, f"{i}.r*.plain.json"): SO[i].append(score(p))
R = [(i, p, *score(p)) for i, p in stored()]; j = lambda n: json.loads((J / (n + ".json")).read_text())
sr = lambda i: mean(x[0] for x in SO[i]); sc = lambda i: mean(x[1] for x in SO[i])
def show(n, f):
    for tag, rows in (("hard", [r for r in R if r[0] in HARD]), ("easy", [r for r in R if r[0] not in HARD]), ("all", R)):
        z = [f(*r) for r in rows]; print(f"{n:22} {tag:5} right {sum(a for a, _, _ in z):5.1f}/{len(z)}  cost ${mean(c for _, c, _ in z):.3f}  sent to Sonnet {sum(e for _, _, e in z)}")
show("always haiku", lambda i, p, ok, c: (ok, c, 0)); show("always sonnet", lambda i, p, ok, c: (sr(i), sc(i), 1))
for t in ("haiku", "opus"):
    def f(i, p, ok, c):
        x = j(f"choose-{t}-{i}"); e = "SONNET" in x["text"].upper(); return (sr(i) if e else ok, x["cost"] + (sc(i) if e else c), e)
    show("choose first: " + t, f)
for t in ("sonnet", "opus"):
    ch = lambda p: float(re.findall(r"CHANCE:\W*(\d+)", j(f"check-{t}-{p.name}")["text"])[-1])
    def f(i, p, ok, c, th=80):
        e = ch(p) < th; return (sr(i) if e else ok, c + j(f"check-{t}-{p.name}")["cost"] + (sc(i) if e else 0), e)
    show("check after: " + t, f)
    A, B = [ch(p) for i, p, ok, c in R if ok], [ch(p) for i, p, ok, c in R if not ok]
    print("   chance given: right answers", sorted(A), "\n                 wrong answers", sorted(B), "\n   ranking %.2f" % mean((a > b) + .5 * (a == b) for a in A for b in B), "wrong passed", sum(b >= 80 for b in B), "of", len(B), "right escalated", sum(a < 80 for a in A), "of", len(A))
z = [(p, score(p)) for p in runs(W, "*.plain.json")]
print("plan then do", {i: sum(s[0] for p, s in z if f"/{i}." in p) for i in HARD}, sum(s[0] for _, s in z), "/", len(z), "cost $%.3f" % mean(s[1] + j("plan-" + Path(p).name[:-6])["cost"] for p, s in z), "plan alone $%.3f" % mean(j("plan-" + Path(p).name[:-6])["cost"] for p, _ in z))
print("  per case haiku", {i: sum(r[2] for r in R if r[0] == i) for i in HARD}, "sonnet", {i: sum(x[0] for x in SO[i]) for i in HARD}, "easy cases haiku missed", [r[0] for r in R if r[0] not in HARD and not r[2]])
L = [(p, score(p)) for p in runs(Path(sys.argv[3]), "*.lite.json")]
print("lite 0.3.0", {i: sum(s[0] for p, s in L if f"/{i}." in p) for i in HARD}, sum(s[0] for _, s in L), "/", len(L), "cost $%.3f" % mean(s[1] for _, s in L))
print("spent $%.2f judge + $%.2f runs + $%.2f lite" % (sum(json.loads(x.read_text())["cost"] for x in J.glob("*.json")), sum(s[1] for _, s in z), sum(s[1] for _, s in L)))
