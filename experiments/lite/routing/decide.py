"""decide.py WORK STORED   Lite 0.5.0 decide against Opus alone. Rules in PLAN5.md."""
import itertools, shutil, sys, threading
from pathlib import Path
from final import *
S = Path(sys.argv[2])
NEW = [("N1", "I'm 34, a nurse earning $78,000. A two-year nurse practitioner course costs $62,000 in tuition and I'd drop to half pay while studying. The school's brochure says graduates earn $126,000 on average, so it pays for itself in just over a year. I have $25,000 saved and a $310,000 mortgage with my partner, who earns $55,000. Should I do it?"),
 ("N2", "Our food bank serves 900 families a week from one warehouse. A donor offers $400,000, but only for a second building across town, where 30% of our families live. Running it would cost $210,000 a year; our whole budget is $700,000 and we ended last year $20,000 ahead. The board says you never turn down $400,000. What should we do?"),
 ("N3", "I run a 25-person software firm. Our biggest customer is 45% of revenue and wants an exclusive feature that would take 4 of our 12 engineers six months. They hint they'll leave otherwise. My sales lead says keeping them is worth any price; my product lead says no other customer has asked for it. What should I do?"),
 ("N4", "Our school of 600 pupils wants to ban phones all day from September. A nearby school did it and says behaviour incidents fell 40% in the first term, the same term it got a new head and two extra pastoral staff. In our survey 70% of parents back a ban, but only 22% replied. Lockable pouches cost $18 a pupil plus $6 a year. Should we do it, and how?")]
Q = {**{k: v[1] for k, v in D.items()}, **dict(NEW)}
if __name__ == "__main__":
    for f in (S / "out").glob("[OQ]*.plain.*"): shutil.copy(f, W / "out")
    run.model = "claude-opus-5-6"
    def cell(a, i, n, p, f=None):
        run.one(W, a, i, n, p, f)
    run.LITE = "/first-principles-lite:decide "
    with ThreadPoolExecutor(12) as ex: list(ex.map(lambda c: cell(*c), [("lite", i, n, Q[i]) for n in (1, 2) for i in Q] + [("plain", i, n, p) for n in (1, 2) for i, p in NEW]))
    run.LITE = "/first-principles-lite:check "; made = {i: CASES[i]() for i in HARD}
    with ThreadPoolExecutor(8) as ex: list(ex.map(lambda c: cell(*c), [("lite", i, n, made[i][0], made[i][3]) for n in (1, 2) for i in HARD]))
    doc = lambda i, n, a: (W / "out" / f"{i}.r{n}.{a}.md").read_text()
    J = [lambda i=i, n=n, t=t, m=m, x=x, y=y: ask(f"pair-{t}-{i}.r{n}.{x}", m, PAIR.format(Q[i], doc(i, n, x), doc(i, n, y))) for i, n, (t, m), (x, y) in itertools.product(Q, (1, 2), (("opus", "claude-opus-5-6"), ("sonnet", "claude-sonnet-5-5")), (("lite", "plain"), ("plain", "lite")))]
    with ThreadPoolExecutor(12) as ex: list(ex.map(safe, J))
    print("finished", len(list((W / "out").glob("*.json"))), "of 56 runs,", len(list((W / "marks").glob("*.json"))), "of", len(J), "votes")
