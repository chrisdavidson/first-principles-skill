"""haikuplan.py WORK STORED   Follow-up A: the same plan prompt, written by Haiku."""
from route import *
run.model = H
def go(x):
    i, n = x; b = ask(f"plan-{i}.r{n}", H, BRIEF + shown(i))["text"]
    run.one(W, "plain", i, n, M[i][0] + "\n\nA colleague suggests this plan. Check it against the files as you go:\n" + b, M[i][3])
with ThreadPoolExecutor(8) as ex: list(ex.map(lambda x: safe(lambda: go(x)), [(i, n) for i in HARD for n in range(1, 9)]))
