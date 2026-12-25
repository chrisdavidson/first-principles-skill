"""table5.py WORK   Score the PLAN5 test."""
import json, re, sys
from pathlib import Path
from statistics import mean, median
from collections import Counter, defaultdict
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from hard import CASES
W = Path(sys.argv[1]); J = lambda f: json.loads(Path(f).read_text()); T, per, pos = Counter(), defaultdict(list), Counter()
for f in sorted((W / "marks").glob("pair-*.json")):
    _, j, rest = f.stem.split("-", 2); cell, x = rest.rsplit(".", 1); b = re.findall(r"BETTER:\W*([AB])", J(f)["text"])[-1]; w = x if b == "A" else {"lite": "plain", "plain": "lite"}[x]
    T[j, w] += 1; per[cell].append(w == "lite"); pos[b] += 1
n = sum(map(len, per.values())); k = sum(map(sum, per.values())); print(f"decide wins {k}/{n} = {k/n:.0%}", dict(T), dict(pos)); print({c: sum(v) for c, v in per.items()})
new = [x for c, v in per.items() if c[0] == "N" for x in v]; print("new questions", sum(new), "/", len(new))
for pat, name in (("[OQ]*", "earlier"), ("N*", "new"), ("[OQN]*", "all")):
    for a in ("lite", "plain"):
        m = [J(f) for f in (W / "out").glob(f"{pat}.{a}.json")]; print(name, {"lite": "decide", "plain": "opus"}[a], len(m), "mean $%.3f" % mean(x["cost"] for x in m), "median %d s %d words" % (median(x["seconds"] for x in m), median(x["words"] for x in m)), "saved", sum(x["delivered"] for x in m), "blocks", sum(x["hook_blocks"] for x in m))
for i in ("U01", "U03", "U08", "V3"):
    key, tol = CASES[i]()[1:3]; v = []
    for f in sorted((W / "out").glob(f"{i}.r*.lite.jsonl")):
        h = re.findall(r"ANSWER:\s*[*`$]*\s*([-+−]?[$]?[\d,]*\.?\d+)", [json.loads(l) for l in f.read_text().splitlines() if '"type":"result"' in l][-1]["result"] + "\n") or re.findall(r"ANSWER:\s*[*`$]*\s*([-+−]?[$]?[\d,]*\.?\d+)", f.with_suffix(".md").read_text()); v.append(float(h[-1].replace(",", "").replace("$", "").replace("+", "")) if h else None)
    print("check", i, round(key, 2), v, sum(x is not None and abs(x - key) <= tol for x in v), "/ 2", [J(f)["cost"] for f in sorted((W / "out").glob(f"{i}.*.lite.json"))])
print("spent runs $%.2f votes $%.2f" % (sum(J(f)["cost"] for p in ("*.lite.json", "N*.plain.json") for f in (W / "out").glob(p)), sum(J(f)["cost"] for f in (W / "marks").glob("*.json"))))
