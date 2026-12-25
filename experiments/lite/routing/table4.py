"""table4.py WORK CHAPTERS   Score the PLAN4 test."""
import json, re, sys
from pathlib import Path
from statistics import mean, median
from collections import Counter, defaultdict
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from hard import CASES
W, C = Path(sys.argv[1]), Path(sys.argv[2]); A = ("lite", "plain"); J = lambda f: json.loads(Path(f).read_text())
def read(t):
    h = re.findall(r"ANSWER:\s*[*`$]*\s*([-+−–]?[$]?[\d,]*\.?\d+)", t); return float(re.sub(r"[,$+]", "", h[-1]).replace("−", "-").replace("–", "-")) if h else None
for i in ("U01", "U03", "U08", "V3"):
    k, tol = CASES[i]()[1:3]; o = {}
    for a in A:
        v = []
        for f in sorted((W / "out").glob(f"{i}.r*.{a}.jsonl")):
            x = read([json.loads(l) for l in f.read_text().splitlines() if '"type":"result"' in l][-1]["result"]); v.append(x if x is not None else read(f.with_suffix(".md").read_text()))
        o[a] = f"{sum(x is not None and abs(x - k) <= tol + 1e-9 for x in v)}/{len(v)}", [x for x in v if x is None or abs(x - k) > tol + 1e-9]
    print(i, round(k, 2), o)
for t in ("", "2"):
    for a in A:
        g = {c: [[p["made"] for p in J(f)["grades"]] for f in sorted((C / f"grades{t}").glob(f"{c}.*.{a}.json"))] for c in sorted({p.name.split(".")[0] for p in (C / "out").glob("*.json")})}
        print("chapters mark", t or 1, a, {c: f"{sum(x[0] for x in v)}/{len(v)}" for c, v in g.items()}, "main", sum(x[0] for v in g.values() for x in v), "all points", sum(sum(x) for v in g.values() for x in v), "/", sum(len(x) for v in g.values() for x in v))
for a in A:
    z = {f.name[7:-5]: json.loads(re.search(r"\[.*\]", J(f)["text"], re.S)[0]) for f in sorted((W / "marks").glob(f"points-*.{a}.json"))}; print("decision points", a, sum(map(sum, z.values())), "/", sum(map(len, z.values())), z)
T = Counter(); per = defaultdict(list); first = Counter()
for f in sorted((W / "marks").glob("pair-*.json")):
    _, j, rest = f.stem.split("-", 2); cell, x = rest.rsplit(".", 1); b = re.findall(r"BETTER:\W*([AB])", J(f)["text"])[-1]; w = x if b == "A" else {"lite": "plain", "plain": "lite"}[x]
    T[j, w] += 1; first[b] += 1; per[cell].append(w)
print("preferences", dict(T), "position", dict(first)); print("  lite votes of 4", {c: v.count("lite") for c, v in per.items()})
for n, d, pat in (("puzzles", W, "[UV]*"), ("decisions", W, "[OQ]*"), ("chapters", C, "*"), ):
    for a in A:
        m = [J(f) for f in (d / "out").glob(f"{pat}.{a}.json")]; print(n, a, len(m), "mean $%.3f" % mean(x["cost"] for x in m), "median %d s, %d words" % (median(x["seconds"] for x in m), median(x["words"] for x in m)), "no file", sum(not x["delivered"] for x in m))
al = {a: [J(f)["cost"] for d in (W, C) for f in (d / "out").glob(f"*.{a}.json")] for a in A}
print("overall mean", {a: round(mean(v), 3) for a, v in al.items()}, "runs $%.2f" % sum(map(sum, al.values())), "marking $%.2f" % (sum(J(f)["cost"] for f in (W / "marks").glob("*.json")) + sum(J(f)["cost"] or 0 for f in C.glob("grades*/*.json"))))
