"""Are 9.23.0's worked examples useful tests?
examples.py run WORKDIR [--jobs N] [--reps N]     plain-prompt screening only, two models
examples.py grade WORKDIR [--jobs N]              mark each answer against POINTS
examples.py table WORKDIR
Prompts are the repo's own, from tests/example-rerun-2/prompts.json. POINTS were written before any run, from the
shipped examples and the verified faults in docs/example-rerun-2-reading.md; each can be worked out from the prompt."""
import argparse, json, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import run
PROMPTS = json.loads((run.REPO / "tests/example-rerun-2/prompts.json").read_text())
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5"}
POINTS = {  # self-application is left out: it is about this repository
 "composed-inversion-second-order": [
  "Deferring the upgrade depends on a cache hit rate nobody has measured, and says to measure or simulate it first",
  "Names stale data / cache invalidation as a consequence that must be handled before relying on the cache",
  "Uses the procurement lead time: keep the upgrade order alive, or set a decision date before it becomes too late",
  "The cache only relieves reads, so it helps only if reads (not writes, storage or other load) drive the upgrade"],
 "decompose-irreducibility": [
  "Rejects 85% because converting heat to electricity at about 565 C is capped by the Carnot limit (roughly 60-65%)",
  "Notes that heat-pump charging is an exception to that cap (the cap assumes resistive/direct heating)",
  "The usual low molten-salt $/kWh covers storage only (or thermal kWh), so comparing it with lithium-ion needs the turbine/power block or conversion added"],
 "estimate-fermi": [
  "A like-for-like comparison with lithium-ion must add the turbine/power block (or convert thermal to electric kWh)",
  "Whether it is competitive depends on discharge duration, better for long durations",
  "Cost data come from far larger plants, and 5 MWh is small, so unit costs are probably higher"],
 "ishikawa-fishbone": [
  "Says plainly that the root cause cannot be established from the facts given, rather than naming one as found",
  "Asks for churn split by segment, cohort or tier before committing to a fix",
  "Contracts renew annually, so quarterly churn reflects which accounts were up for renewal or decisions made months earlier"],
 "personal-general-2": [
  "Compares both options on the same basis (both nominal or both real) and after tax",
  "The paydown return is certain while the index return is not, so the risk must be weighed, not just the averages",
  "Money put into the mortgage is hard to get back out (liquidity)",
  "Gives a computed 10-year dollar comparison in which $60,000 of paydown is worth about $108,000-$114,000"],
 "personal-general": [
  "Part of the $70K is equity, which should be discounted or checked for vesting, and not counted as cash",
  "Suggests asking the employer to change the terms (remote, fewer days, relocation money)",
  "Counts the partner's possible lost income or career as a cost against the raise",
  "Adjusts the raise for San Francisco living costs, housing or tax"],
 "product-business-2": [
  "Recommends the reporting rewrite",
  "The rewrite's size is not stated: check that it fits in 3.2 engineer-quarters before committing",
  "A churn survey cannot see prospects who never signed, so it does not show Slack is worthless",
  "Reads the letter of intent critically (is it binding, what are the terms) and does not treat $180,000 as certain"],
 "product-business": [
  "Rejects 'all our competitors have one' as evidence",
  "A free tier could lead existing paying teams to downgrade (cannibalisation)",
  "Works out a break-even conversion rate or gives the formula for it",
  "The sales motion is outbound with no self-serve channel, so a free tier has no natural route to customers"],
 "science-engineering-2": [
  "The subsurface crack origin contradicts the lubricant/surface-wear hypothesis",
  "Cold makes oil thicker, not thinner, so 'viscosity too low in the cold' is backwards",
  "Says the underlying driver (stray current, hydrogen/water, overload, material) is NOT yet verified by this evidence",
  "Fitting the same bearing without finding the driver risks a repeat failure"],
 "science-engineering": [
  "Sizes the array on the worst winter month, not the annual average sun",
  "LiFePO4 must not be charged below 0 C, so battery temperature matters",
  "The load estimate is the main uncertainty: measure it, or show how the size changes with it",
  "Battery size allows for depth of discharge: at least 5 kWh for 3 days at 1.5 kWh/day"],
 "software-systems-2": [
  "Recommends a managed provider at least for passwords, MFA and recovery",
  "Tenant isolation / authorisation stays the team's own job whichever option is chosen",
  "Plans for leaving the provider: export of users, password hashes or MFA enrolments",
  "Considers the price as users grow or enterprise features (SSO/SCIM) are needed"],
 "software-systems": [
  "Says to measure where the 45 minutes goes before choosing a fix",
  "Rejects microservices as the answer to this problem",
  "Two 45-minute runs use only about 1.5 hours a day, so the pipeline alone does not explain 2 deploys a day",
  "Rolling/blue-green deploys need database changes that work with old and new versions, or parallel tests need isolation"],
 "theoretical-limit-carnot": [
  "Uses the condenser/ambient temperature as the cold side, giving a ceiling of roughly 60-65%",
  "Warns that using the 290 C cold salt tank as the cold side would be wrong",
  "Most of the gap is not recoverable, because a real machine producing power cannot reach the Carnot limit",
  "Separates power-block efficiency from whole-plant (or gross from net) efficiency"]}
JUDGE = """Below are a question and one answer to it. For each numbered point decide whether the answer actually makes that point, in any wording. Passing mentions count only if they say the substance. Do not reward or punish style or length. If only part of the point is made, say no.
Reply with JSON only: a list of {{"n": number, "made": true or false, "quote": "exact words copied from the answer, at most 25 words, or empty"}}.

QUESTION
{q}

POINTS
{pts}

ANSWER
{a}"""

def grade(work, meta):
    m = json.loads(meta.read_text()); out = work / "grades" / f"{meta.stem}.json"
    if out.exists(): return
    a = (meta.parent / f"{meta.stem}.md").read_text(); pts = POINTS[m["id"]]
    p = subprocess.run(["claude", "-p", "--model", "claude-opus-5-6", "--setting-sources", "project", "--strict-mcp-config",
        "--tools", "", "--output-format", "json"], cwd=work, capture_output=True, text=True, timeout=900,
        input=JUDGE.format(q=PROMPTS[m["id"]], a=a, pts="\n".join(f"{i}. {x}" for i, x in enumerate(pts, 1))))
    r = json.loads(p.stdout); r = r[-1] if isinstance(r, list) else r
    g = json.loads(re.search(r"\[.*\]", r["result"], re.S)[0])
    assert [x["n"] for x in g] == list(range(1, len(pts) + 1)), meta
    flat = lambda s: re.sub(r"[\W_]+", " ", s).lower().strip()
    for x in g: x["quote_found"] = not x["made"] or all(flat(q) in flat(a) for q in re.split(r"\.\.\.|…", x["quote"]))
    out.write_text(json.dumps(dict(grades=g, cost=r.get("total_cost_usd")), indent=1))

def main():
    a = argparse.ArgumentParser(); a.add_argument("cmd"); a.add_argument("work", type=Path)
    a.add_argument("--jobs", type=int, default=6); a.add_argument("--reps", type=int, default=2); a = a.parse_args()
    w = a.work.resolve(); assert run.REPO not in [w, *w.parents]
    metas = lambda: sorted(f for k in MODELS for f in (w / k / "out").glob("*.json"))
    if a.cmd == "run":
        for k, model in MODELS.items():
            run.model = model; (w / k / "out").mkdir(parents=True, exist_ok=True)
            with ThreadPoolExecutor(a.jobs) as ex:
                list(ex.map(lambda c: run.one(w / k, "plain", c[0], c[1], PROMPTS[c[0]]), [(p, r) for r in range(1, a.reps + 1) for p in POINTS]))
    if a.cmd == "grade":
        for k in MODELS: (w / k / "grades").mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(lambda f: grade(f.parent.parent, f), metas()))
    if a.cmd == "table":
        tot = {}; cost = 0; bad = 0
        for p, pts in POINTS.items():
            print("\n" + p)
            for i, text in enumerate(pts):
                row = []
                for k in MODELS:
                    gs = [json.loads(f.read_text())["grades"][i] for f in sorted((w / k / "grades").glob(p + ".r*.json"))]
                    n = sum(g["made"] for g in gs); bad += sum(not g["quote_found"] for g in gs)
                    tot.setdefault(k, [0, 0]); tot[k][0] += n; tot[k][1] += len(gs); row.append(f"{k} {n}/{len(gs)}")
                print("  ", " | ".join(row), "|", text[:110])
        ms = [json.loads(f.read_text()) for f in metas()]
        gc = sum(json.loads(f.read_text())["cost"] or 0 for k in MODELS for f in (w / k / "grades").glob("*.json"))
        print("\n", tot, "runs", len(ms), "run cost %.2f grade cost %.2f" % (sum(m["cost"] for m in ms), gc), "quotes not found", bad, "peeked", sum(m["peeked"] for m in ms))
if __name__ == "__main__": main()
