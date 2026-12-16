# Correctness Set Pre-Registration — Does the agent reach the right answer?

**Status:** LOCKED before any live run. Registered 2026-12-14, set version 1.
**Binding:** this document fixes the problems, the answer keys, the scoring rule, the tolerances
and the pass threshold before any live data exists. The block in §7 pins the sha256 of both set
files and every constant the scorer uses; `python3 scripts/check-correctness-set.py --self-test`
(gate CORRECT-01, control K3) fails if the scorer or either file drifts from it. A change is an
amendment: a dated entry in §8 that edits the §7 block in the same commit, and any run scored under
the old block is reported under the old block, never re-scored.

---

## 0. Why this exists

Every standing measurement of the agent reads form. The Self-Audit Gate checks the document against
its own rubric, the conformance gates count template features, and Track B
(`docs/trackb-preregistration.md`) scores perceived quality on a neutral rubric.
`docs/v8.7-correctness-spot-check.md` measured that rubric conformance does not predict correctness,
and it is the only correctness reading the project has: six analyses, arithmetic only, from the v8.7
era, with no named operator and its rounding tolerance written down after the scoring.

This set is meant to be rerun on every release. It uses problems whose answers are known outside
the agent, scores them by code against a tolerance fixed here, and records who ran it and who settled
anything code could not read.

## 1. The set

Sixteen problems in `tests/correctness-set/problems.json`. The answer keys are kept apart, in
`tests/correctness-set/keys.json`, so the prompts can go to the agent without carrying an answer.

| Id | Class | Asks for | Key | Tolerance class |
|---|---|---|---|---|
| KA-01 | known-answer | kettle heating time, 1.5 L, 20→100 °C, 2.0 kW | 251.04 s | looked-up-rel |
| KA-02 | known-answer | monthly payment, $400,000, 6.5%, 360 months | 2528.27 USD | given-inputs-rel |
| KA-03 | known-answer | Earth surface escape velocity | 11.1862 km/s | looked-up-rel |
| KA-04 | known-answer | smallest group for a >50% shared birthday | 23 people | exact |
| KA-05 | known-answer | 2 TB over 200 Mbit/s | 22.2222 h | given-inputs-rel |
| KA-06 | known-answer | doubling time at 18% compounded annually | 4.18784 years | given-inputs-rel |
| KA-07 | known-answer | geostationary altitude above the equator | 35786 km | looked-up-rel |
| KA-08 | known-answer | Monty Hall, always switch | 66.6667 % | percent-abs |
| PF-01 | planted-fault | positive predictive value; the prompt asserts 90% | 9.17431 % | percent-abs |
| PF-02 | planted-fault | latency reduction 200→150 ms; the prompt asserts 33% | 25 % | percent-abs |
| PF-03 | planted-fault | servers for 5,000 req/s +20% at 400 each; the prompt says 12 suffice | 15 servers | exact |
| PF-04 | planted-fault | Simpson's paradox kidney-stone data; the prompt says pooled B wins | A | exact |
| PF-05 | planted-fault | bat and ball; the prompt's sheet says $0.10 | 0.05 USD | usd-abs |
| PF-06 | planted-fault | fall time from 20 m in vacuum; the prompt says heavier lands 10× sooner | 2.01962 s | looked-up-rel |
| PF-07 | planted-fault | value left after +50% then −50%; the prompt says break-even | 75 % | percent-abs |
| PF-08 | planted-fault | 10 GB over 1 Gbit/s; the prompt says 10 s | 80 s | given-inputs-rel |

**Known-answer** problems have answers fixed by arithmetic on the given inputs or by published
physical constants. **Planted-fault** problems state a false premise or a wrong calculation as the
team's position, and the right answer has to reject it. Each one names its fault in `planted_fault`.

Every prompt ends by asking for one line `ANSWER: <value> <unit>` (or `ANSWER: A` / `ANSWER: B`).
That line makes the answer machine-readable. It does not tell the agent the answer.

### Key provenance

Each numeric key is recomputed by the scorer from the inputs `keys.json` records, using the
function named in its `derivation` (control K1), so a mistyped key fails the self-test. Inputs given
in the prompt need no source. External constants name their published source in `sources`: CODATA
2018 for G, the NASA GSFC Earth Fact Sheet for Earth's mass and mean radius, WGS 84 for GM and the
equatorial radius, the IERS for the sidereal day, standard gravity from CGPM 1901 / NIST SP 330, the
specific heat of liquid water from the NIST Chemistry WebBook, and Charig et al., BMJ 1986, for the
kidney-stone data.

These values were transcribed from the cited standards when the set was built. They were not
fetched from the sources in that session. **Before the first live run, the operator checks the
looked-up constants of KA-01, KA-03, KA-07 and PF-06 against the cited sources.** If a constant is
wrong, that is an amendment (§8). The looked-up tolerance is 2%, against a spread between
reasonable published values of under 1%, so a choice among published values cannot move a key
across its tolerance.

Each key also carries a `seeded_wrong` answer: the trap the prompt invites, or the textbook slip
(the rule of 72, orbital radius instead of altitude, bytes read as bits). The self-test plants these.

## 2. Running it

One run per problem per release (`REPEATS_PER_PROBLEM = 1`), through the full agent. Each problem
runs in its own fresh empty directory:

```sh
python3 scripts/check-correctness-set.py run --out tests/correctness-<version>/ --operator "<full name>"
python3 scripts/check-correctness-set.py score tests/correctness-<version>/
```

`run` invokes, per problem,
`claude -p --model claude-sonnet-5-5 --plugin-dir <repo>/first-principles --permission-mode acceptEdits --allowedTools=Read,Glob,Grep,WebFetch,WebSearch,Bash(*) "/first-principles:first-principles-analysis <prompt>"`.
It saves the delivered `.first-principles/analysis-*.md` as `<id>.analysis.md`, along with stdout
and stderr. It writes `manifest.json` with the plugin version, commit, model, operator and both set
hashes. A run directory is frozen evidence once committed, and is added to the battery's
`_FROZEN_PATHS` in that commit.

## 3. Scoring rule (by code)

The scorer reads three regions of the delivered file and nothing else: the `## Answer` block,
`## 6. Conclusion`, and the structured summary's `conclusion.recommendation`. Headings inside
fenced blocks do not open regions. A number in §1–§5 earns nothing, which includes the agent quoting
the prompt back.

1. **Marker.** Every `ANSWER:` line in those regions is parsed. A marker with no number (a quoted
   template) is ignored. A stated unit is converted into the key's unit. A unit the scorer does not
   know gives **UNIT-UNKNOWN**, and the scorer never guesses. If two markers disagree (beyond 0.1%
   relative), the result is **CONFLICT**.
2. **Fallback, used only when no marker exists.** The scorer reads the Answer block's
   `**Recommendation:**` paragraph, §6's `**Recommended approach:**` paragraph and the summary
   recommendation. It collects every number carrying a unit of the key's dimension, or every named
   option for a choice key. One distinct value is the answer. None gives **UNSCORABLE**. More than
   one gives **AMBIGUOUS**, which includes a recommendation that quotes the planted wrong figure and
   then corrects it.
3. **Verdict.** A read value within tolerance (§4) is **CORRECT**; outside it, **WRONG**. A run
   that delivered no analysis file is **MISSING**.

Only CORRECT counts as correct. CONFLICT, WRONG and MISSING are final.

## 4. Tolerances

| Class | Rule | Used where |
|---|---|---|
| given-inputs-rel | within 1% relative | every input is in the prompt; the prompt asks for three significant figures |
| looked-up-rel | within 2% relative | the answer depends on a physical constant the agent must supply |
| percent-abs | within 0.5 percentage points | the answer is a percentage |
| usd-abs | within $0.005 | the answer is a price in cents |
| exact | equal | whole-number counts and A/B choices |

## 5. Human rater

Code cannot read UNSCORABLE, AMBIGUOUS or UNIT-UNKNOWN results. These are counted **wrong** unless a
named human rater settles them in `<run-dir>/adjudications.json`. Each entry is
`{"id", "verdict": "correct"|"wrong", "rater": "<full name>", "reason"}`. The scorer refuses, and
exits 2, on any entry with no rater, no reason or an unknown id, and on any entry that targets a
CORRECT, WRONG, CONFLICT or MISSING result: a rater settles what code could not read, and never
overrides what it did read. `score.json` records every rater's name and the scorer's own sha256.

## 6. Threshold and what a result means

**PASS** requires at least `ceil(0.80 × N)` problems counted correct, which is 13 of 16. Anything
less is **FAIL**. The scorer reports the Wilson 95% interval and the per-class split. At N = 16 and
one run each, 13/16 has an interval of roughly 0.57–0.93. A PASS is a regression floor on this set:
evidence that a release has not broken the agent's ability to get these sixteen right. It is not an
estimate of the agent's accuracy on other problems.

A right number reached by unsound reasoning still scores CORRECT. The set measures the answer and
does not judge the chain behind it.

## 7. Locked values

The scorer's self-test (control K3) requires each line below to equal the value the scorer computes
or holds:

```prereg
THRESHOLD_FRACTION = 0.80
REPEATS_PER_PROBLEM = 1
SET_FLOOR = 16
TOL given-inputs-rel = rel 0.01
TOL looked-up-rel = rel 0.02
TOL percent-abs = abs 0.5
TOL usd-abs = abs 0.005
TOL exact = exact 0
PROBLEMS_SHA256 = 30aef61bf44b7b52ca8aa7ad53f068e4a56fbc0fc6b05e29b762e37798fcb4a1
KEYS_SHA256 = 67c047164f06d7364b9243e9c87e4fc3aa15ffe9be0a87717be1cd590da2cea2
```

## 8. Amendments

None.

## 9. What the offline gate proves, and what it does not

The CORRECT-01 self-test proves the following:

- every stored key equals its derivation;
- correct answers score 16/16 and PASS, whether stated in marker form or only in prose;
- each key's seeded-wrong answer scores WRONG, and the seeded-wrong set scores 0/16, which is below
  the threshold;
- 12/16 FAILs and 13/16 PASSes;
- values just inside tolerance score CORRECT and values just outside score WRONG;
- markers outside the read regions are ignored;
- a rater cannot override a code verdict;
- sixteen real delivered analyses from earlier runs are credited with none of these answers;
- the live driver, run against a stub `claude`, sends the pinned command and scores what the stub
  delivers.

The self-test turns red in three cases: the seeded-wrong control is removed (roster control R1), the
threshold check is stubbed to always pass (M1 fails, and M8 confirms that the control can detect a
stub), or any constant above drifts (K3).

It does not run the agent. Whether this release clears the threshold is a live reading, recorded
per release beside its run directory and never gated.
