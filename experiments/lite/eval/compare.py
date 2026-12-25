"""compare.py WORKDIR   Two-sided permutation test within cases, each arm against plain."""
import random, sys, io, contextlib
with contextlib.redirect_stdout(io.StringIO()): import score_hard as h
r = random.Random(0)
for arm, base in (("full", "plain"), ("lite", "plain"), ("lite", "full")):  # the last pair was not planned
    cs = [([x[0] for x in h.T[arm, i]], [x[0] for x in h.T[base, i]]) for i in h.keys if h.T[arm, i]]
    stat = lambda cs: sum(sum(a) / len(a) - sum(b) / len(b) for a, b in cs)
    obs, hits, N = stat(cs), 0, 20000
    for _ in range(N):
        sh = []
        for a, b in cs: p = a + b; r.shuffle(p); sh.append((p[:len(a)], p[len(a):]))
        hits += abs(stat(sh)) >= abs(obs) - 1e-9
    print(arm, "vs", base + ": mean difference per case %+.3f, p = %.3f" % (obs / len(cs), hits / N))
