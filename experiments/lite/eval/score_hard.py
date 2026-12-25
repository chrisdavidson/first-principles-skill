"""score_hard.py WORKDIR   Score the hard cases from the final reply, or the saved report if the reply has no answer line."""
import json, re, sys
from collections import defaultdict
from pathlib import Path
from hard import CASES
out = Path(sys.argv[1]) / "out"; keys = {i: f()[1:3] for i, f in CASES.items()}; T = defaultdict(list)
def read(t):
    h = re.findall(r"ANSWER:\s*[*`$]*\s*([-+−–]?[$]?[\d,]*\.?\d+)", t); return float(re.sub(r"[,$+]", "", h[-1]).replace("−", "-").replace("–", "-")) if h else None
for p in sorted(out.glob("[HUNV]*.json")):
    r = json.loads(p.read_text()); res = [json.loads(l) for l in p.with_suffix(".jsonl").read_text().splitlines() if '"type":"result"' in l][-1]["result"]
    v = read(res); v = read(p.with_suffix(".md").read_text()) if v is None else v; k, tol = keys[r["id"]]
    T[r["arm"], r["id"]].append((v is not None and abs(v - k) <= tol + 1e-9, v, r))
arms = [a for a in ("full", "lite", "plain") if any(x == a for x, _ in T)]
for i, (k, tol) in keys.items():
    if any(x == i for _, x in T): print(i, f"key {k:.3f}", *(f"| {a}: {sum(x[0] for x in T[a, i])}/{len(T[a, i])} {[x[1] for x in T[a, i] if not x[0]] or ''}" for a in arms if T[a, i]))
for a in arms:
    al = [x for (b, _), v in T.items() if b == a for x in v]; med = lambda f: sorted(x[2][f] or 0 for x in al)[len(al) // 2]
    print(a, f"{sum(x[0] for x in al)}/{len(al)} median ${med('cost'):.2f} {med('seconds')}s {med('words')} words, peeked {sum(x[2]['peeked'] for x in al)}, total ${sum(x[2]['cost'] for x in al):.2f}")
