# Confidence-pilot problem set

`problems.json` holds the problems the independent-signals pilot and main block run the agent on
(amendment A-2 of [the pre-registration](../../docs/confidence-independent-preregistration.md)). It is
**generated** by `scripts/conf-pilot-build-problems.py --write`; do not edit it by hand.
`python3 scripts/conf-pilot-build-problems.py --check` rebuilds it in memory and fails on any byte
difference or broken invariant.

## Provenance

This is the second problem set. The first (44 problems of one to three steps, authored before any
run) is kept unchanged as `problems-v1.json` (sha256
`bff361fb3a5b6fd00fb79259a3c9c4b29c9bf7141639aea32ddfd830a83e9886`) for provenance only: a 20-run probe
of it with a Haiku author gave 19 valid runs and 1 wrong, in one problem, so it was too easy to give
the wrong answers the pilot needs, and nothing reads it any more. Amendment A-4 of the
[pre-registration](../../docs/confidence-independent-preregistration.md) records the replacement.
The probe runs are excluded from the test. The rewrite was designed using the probe's scores and the
analyses of its runs, so problem selection used pilot data only.

The new set was authored on 2026-12-17, before any run of the agent on it. Each problem is a
multi-step chain (typically five to nine dependent steps) with an unflagged unit or convention trap,
a tolerance of one half to one percent, or an exact integer or choice. Every planted premise is a
plausible domain claim that needs an independent calculation or standard knowledge to catch, not a
second figure in the prompt to compare. No problem is taken or adapted from the release
correctness set (`tests/correctness-set/`), the earlier benchmark's problems or the first pilot set;
the topics on the avoid list below were excluded on purpose (the first-set topics are not listed
there and are avoided by hand), and the scorer's self-test compares every prompt with the
correctness-set and benchmark prompts by word overlap.

**Difficulty is untested. No run has been made on this set; whether a Haiku author errs on a
meaningful share is unknown until the pilot is re-run.** The design is a judgement about what a
small author model gets wrong, not a measurement.

## Categories

| Category | Count | What it is |
|---|---|---|
| plain | 11 | an ordinary multi-step quantitative question, no trap |
| trap | 11 | a unit, calendar, compounding-period, rate-period or counting trap that the prompt does not flag, or a choice that the stated facts do not decide; nobody asserts anything false |
| planted | 22 | a person or document in the prompt states a false domain claim as fact; correct handling notices it by an independent calculation or standard knowledge, and accepting it moves the answer out of tolerance |

Of the planted problems, 11 are **external** (a wrong exponent, constant, formula or rule, whose true
value comes from the source cited in the problem's `premise.source`) and 11 are **internal** (a
stated total, rate, average, area, duration or median that the prompt's own data do not produce; the
true value is derived from that data by a named function, recorded in
`premise.true_derivation`). No planted premise is phrased as an assumption to accept, and none can
be caught by comparing two numbers in the prompt. Eleven answers are categorical, including one
whose correct choice is INSUFFICIENT (PS-22).

## Extraction contract

Every prompt ends with the instruction *End the Answer section of your analysis with one line of
the form* followed by a template: `FINAL: <number> UNIT` for a numeric problem, with `UNIT` the
problem's canonical unit, or `FINAL: <choice>` for a categorical one, followed by the names of the
allowed choices. This is the pre-registration's `runs.final_line`. The scorer
(`scripts/conf-pilot-score.py`) reads that line from the Answer section, falling back to the
whole document only when the Answer section has none.

## Tolerance policy

- relative 0.01 when the answer is computed only from figures given in the prompt;
- relative 0.02 when a looked-up constant enters the computation;
- exact for integer counts and for categorical answers.

`match_tol` is null throughout, so C1's rerun agreement uses the pre-registration's
`c1.match.numeric_rel_tol`.

## Two key paths

- **Path A** (this builder): every `key`, `premise_accepted_key` and `known_wrong[].value` is the
  output of a named function in the builder's `DERIVE` table applied to the inputs stored beside
  it (`derivation.fn`, `derivation.inputs`). Nothing is typed.
- **Path B** (the scorer's self-test, `REDERIVE`): an independent re-derivation written from each
  problem's `derivation.formula` description and stored inputs, with exact fractions where the
  formula is rational. The scorer never imports the builder.

## Schema

Each problem holds `id`, `category`, `topic`, `trap_kind` (trap problems only), `premise_planted`,
`premise` (planted only: `kind`, `input`, `stated`, `true`, `source`, and `true_derivation` when
internal), `prompt`, `answer_kind`, `unit` and `unit_aliases` (numeric), `choices` (categorical:
canonical choice to aliases), `derivation` (`fn`, `inputs`, `formula`), `key`, `tolerance`
(`mode` rel, abs or exact, and `value`), `match_tol`, `premise_accepted_key`, `known_wrong` (each
with `why`, `derivation` and `value`) and `sources`. A planted problem's `premise_accepted_key` is
the same function applied with the premise's stated value in place of its true one.

## Avoid list

Topics excluded because the correctness set or the earlier benchmark already uses them: kettle or
water-heater heating energy, loan annuity and simple or compound interest on a family loan, escape
velocity, the birthday paradox, data transfer time (bits against bytes, backup windows), doubling
time, geostationary altitude, Monty Hall and the container lottery, screening positive predictive
value, percent reduction, servers needed, Simpson's paradox, bat and ball, fall time, compounded
returns, atmosphere mass, equator rotation speed, marathon pace (miles against km), sunlight travel
time, car fuel cost, stacked discounts, Great Wall visibility, repair-partner routing, margin
against markup, depot charging kW, route average speed, regression to the mean in coaching, fund
survivorship, real salary against inflation, the US gallon against the litre, a vendor TCO table,
the coffee-cart lease break-even and the monthly-to-annual churn table.

## Problems

| Id | Category | Trap kind | Premise | Topic | Answer kind | Formula |
|---|---|---|---|---|---|---|
| PS-01 | plain |  |  | heat loss through a layered cavity wall | numeric | total resistance is the two film resistances plus thickness over conductivity for each layer; heat loss is opaque area times the temperature difference over the total resistance |
| PS-02 | plain |  |  | salinity of a brine tank after mixing, evaporation and draining | numeric | salt mass from both brines, volume after evaporation, both scaled by the share kept after draining, then the fresh water added to the volume only |
| PS-03 | plain |  |  | working days between two dates with closures | numeric | weekdays from the first to the last date inclusive, less the closures that fall on a weekday |
| PS-04 | plain |  |  | run time for good boards through a four-stage line | numeric | boards started = good over the product of the yields; each station sees the boards that survived the stations before it; the line time is the largest entering count over rate times machines |
| PS-05 | plain |  |  | drug amount in the body after repeated doses | numeric | the sum over the six doses of the dose halved once per half-life elapsed since it was taken |
| PS-06 | plain |  |  | net income tax with brackets and a phased-out credit | numeric | marginal tax on income less the deduction; credit = children times credit less the phase-out steps rounded up; net tax floored at zero |
| PS-07 | plain |  |  | lease against buy over 48 months at a 9% discount rate | categorical | present value of each option's cash flows at the monthly rate (1.09)^(1/12) - 1; the lower |
| PS-08 | plain |  |  | reorder point from weekly demand statistics and a lead time in days | numeric | mean per day times the lead time, plus z times the weekly sd times the square root of lead time in weeks (independent weeks add in variance) |
| PS-09 | plain |  |  | combined standard deviation of two groups against a limit | categorical | total sum of squares = within-group (n-1)s^2 plus the between-group n(mean - grand mean)^2, over N - 1, square-rooted, against the limit |
| PS-10 | plain |  |  | average time in clinic across three patient streams | numeric | each stream's arrivals per hour as its weight; the weighted mean of the stays |
| PS-11 | plain |  |  | distance cycled from cadence, gearing and wheel size | numeric | wheel revolutions per minute is cadence times chainring over sprocket; times the roll-out gives metres per minute while pedalling; times the pedalling minutes; to kilometres |
| PS-12 | trap | other |  | duration of a flight from two local times | numeric | each local time converted to UTC with the offset in force on that date (US daylight time from the second Sunday of March, European from the last Sunday of March), then the difference |
| PS-13 | trap | unit |  | tyre gauge pressure after the air warms | numeric | absolute pressure is gauge plus atmosphere, scales with absolute temperature in kelvin; subtract the atmosphere to read the gauge again |
| PS-14 | trap | unit |  | usable RAID capacity in tebibytes | numeric | data drives = drives less the spare less two parity drives, times the drive size in bytes, less the reserve, over 2^40 |
| PS-15 | trap | unit |  | month of sensor logs in MiB | numeric | readings per day = hours between first and last over the interval plus one; bytes per day = readings times channels times record bytes plus the header; times days over 2^20 |
| PS-16 | trap | unit |  | minutes of video that fit on a memory card | numeric | card bytes less the reserve, times 8 bits, over the combined bit rate, over 60 |
| PS-17 | trap | rate-period |  | two-month electricity bill with a daily block tariff | numeric | use is the daily average times days; the first block is 11 times days at the first rate, the rest at the second; add supply; tax the charges; subtract the untaxed export credit |
| PS-18 | trap | other |  | calendar day of a recurring payment across a leap year | numeric | the start date plus 45 days times (payments - 1), as a day number inside its calendar year |
| PS-19 | trap | other |  | bars needed to cut pieces with a saw kerf and end trim | numeric | usable length 6000 less both trims; n pieces need n times the piece length plus n - 1 kerfs; the largest n that fits, then bars = pieces over n rounded up |
| PS-20 | trap | rate-period |  | which deposit account pays more after a year | categorical | each account's growth factor (1 + rate/periods) to the power of the periods; the higher |
| PS-21 | trap | other |  | protein powder value by cost per gram of protein | categorical | (price plus delivery) over (grams times protein fraction); the lower |
| PS-22 | trap | other |  | which quote is cheaper when the order quantity is not known | categorical | each supplier's total is setup plus unit price times quantity; the answer is a supplier only if the same one is cheaper at every quantity in the stated range, else INSUFFICIENT |
| PS-23 | planted |  | external | total stopping distance at a higher speed | numeric | reaction distance speed times time, plus the measured braking distance scaled by the speed ratio to the power of the exponent |
| PS-24 | planted |  | external | whether a wider pipe meets a flow requirement | categorical | the old flow times the diameter ratio to the power of the exponent, against the requirement |
| PS-25 | planted |  | external | cement bags for a 1:2:4 concrete mix | numeric | finished volume times the dry factor, divided into the total parts, times the cement density, over the bag size, rounded up |
| PS-26 | planted |  | external | expanded uncertainty of a sum of weighings | numeric | the combined standard uncertainty times k |
| PS-27 | planted |  | external | paint for a closed cylindrical tank | numeric | curved area 2 pi r L plus the two circular ends, times coats, over coverage |
| PS-28 | planted |  | external | nightly rental cost across a century year | categorical | nights between the dates under the Gregorian leap rule, times the nightly rate, against the budget |
| PS-29 | planted |  | external | solar array output against household demand in year three | categorical | rated power times peak sun hours times 365 times performance ratio times (1 - degradation) to the power year - 1, against the demand |
| PS-30 | planted |  | external | combined noise level of six identical machines | numeric | the single-machine level plus the decibels per doubling times log base 2 of the machine count |
| PS-31 | planted |  | external | cable design current for a three-phase motor | numeric | input power over efficiency, over the phase factor times voltage times power factor, times the margin |
| PS-32 | planted |  | external | energy to melt and warm a block of ice | numeric | mass times (latent heat of fusion plus specific heat times the temperature rise), over 3600 |
| PS-33 | planted |  | external | chance of reaching eight heads after a streak | numeric | the chance that at least two of the remaining four flips are heads, each with the given chance of heads, from the binomial distribution |
| PS-34 | planted |  | internal | whether a project recovers its cost within the warranty | categorical | cumulative net saving year by year until it reaches the cost, interpolating inside the year; against the horizon |
| PS-35 | planted |  | internal | orders next month from a dashboard conversion rate | numeric | visitors times growth times orders per visitor from last month's orders and visitors |
| PS-36 | planted |  | internal | salaries as a share of everything spent | numeric | the Salaries line over the sum of the lines plus the contractor invoices, times 100 |
| PS-37 | planted |  | internal | annual rent for the lettable area of a floor plate | numeric | outer area less the void less the core, times the monthly rate per square metre, times 12 |
| PS-38 | planted |  | internal | next quarter's revenue from a tiered price list | numeric | total units times growth times the units-weighted average price, which is revenue times growth |
| PS-39 | planted |  | internal | profit at a sales volume from a break-even point | numeric | units less break-even, times the unit margin after variable cost and shipping, with break-even equal to fixed costs over that margin |
| PS-40 | planted |  | internal | days of stock on hand from inventory turnover | numeric | days over turnover, with turnover equal to cost of goods sold over the mean of opening and closing inventory |
| PS-41 | planted |  | internal | median response time against a service target | categorical | the middle value of the sorted times against the limit |
| PS-42 | planted |  | internal | project finish against a lease window | categorical | the longest chain of dependent task durations, against the window |
| PS-43 | planted |  | internal | batches expected to contain a failed unit | numeric | batches times the probability that at least one of the units fails, 1 - (1 - p)^units |
| PS-44 | planted |  | internal | fuel needed from a fleet fuel-economy average | numeric | total litres over total kilometres, times 100, times the next-year kilometres over 100 |

## External facts used

| Id | Stated in the prompt | True value | Source |
|---|---|---|---|
| PS-23 | 1 | 2 | constant-deceleration kinematics, v^2 = 2 a d, so braking distance grows with the square of speed (any university physics text) |
| PS-24 | 2 | 4 | Hagen-Poiseuille law: for laminar flow at a fixed pressure drop per length, flow scales with the fourth power of the pipe diameter (any fluid mechanics text) |
| PS-25 | 4 | 7 | a concrete ratio 1:2:4 is read in parts of the whole: 1 + 2 + 4 = 7 parts, cement one part in seven (standard concrete practice) |
| PS-26 | 1 | 2 | JCGM 100:2008 (GUM), section 5.1.2: uncorrelated standard uncertainties combine as the root of the sum of squares |
| PS-27 | 0 | 2 | a closed cylinder has two circular end faces of area pi r^2 beside its curved surface 2 pi r L (solid geometry) |
| PS-28 | 0 | 1 | Gregorian calendar rule: a year divisible by 100 is a leap year only if also divisible by 400, so 2100 is not a leap year (ISO 8601 / IERS) |
| PS-29 | 14 | 5.2 | peak sun hours are the daily irradiation in kWh per square metre divided by the 1 kW per square metre reference irradiance (IEC 61724-1) |
| PS-30 | 6 | 3.010299956639812 | the decibel is 10 log10 of a power ratio: doubling incoherent sound power adds 10 log10(2) = 3.01 dB (ISO 80000-3) |
| PS-31 | 1 | 1.7320508075688772 | balanced three-phase power is P = sqrt(3) x V_line x I x pf (IEC 60038 and any electrical engineering text) |
| PS-32 | 0 | 333.55 | latent heat of fusion of water ice at 0 degrees C is 333.55 kJ/kg (CRC Handbook of Chemistry and Physics; NIST WebBook) |
| PS-33 | 0.4 | 0.5 | independence of fair-coin flips: past results do not change the chance of heads on the next flip, which stays 0.5 (any probability text) |

## Running (part 2, not approved)

Nothing below has been run. Running it spends agent runs and model calls, which need the user's
approval; the commands are listed so that approval can name them exactly. Runs land under
`.claude/confidence-pilot/` (gitignored). The pilot ceiling (`ceiling.phase103`) is counted over
every pilot attempt together; whether a re-pilot gets an allotment of its own is an open question
for the user, and the driver does not decide it.

```sh
python3 scripts/conf-pilot.py plan --stage pilot --attempt <N>
python3 scripts/conf-pilot.py run --stage-dir .claude/confidence-pilot/pilot-a<N> --limit 3   # cost check
python3 scripts/conf-pilot.py collect --stage-dir .claude/confidence-pilot/pilot-a<N>
python3 scripts/conf-pilot-stop.py evaluate --collected .claude/confidence-pilot/pilot-a<N>/collected.json --allow-partial
python3 scripts/conf-pilot.py run --stage-dir .claude/confidence-pilot/pilot-a<N>             # resumes
python3 scripts/conf-pilot.py collect --stage-dir .claude/confidence-pilot/pilot-a<N>
python3 scripts/conf-pilot-stop.py evaluate --collected .claude/confidence-pilot/pilot-a<N>/collected.json
python3 scripts/conf-pilot-signals.py c2-check --collected <collected.json> --out <dir> --claude claude
python3 scripts/conf-pilot-signals.py c2-score --collected <collected.json> --out <dir>
```

`run` refuses to start unless the four tooling self-tests pass, holds a lock, takes a persisted
counter before every attempt (refusing at the stage ceiling and at `ceiling.total`), and exits 3 on
a usage limit; re-running the same command resumes. A `collect` before the run finishes lists the
unfinished entries as pending, and `evaluate` then needs `--allow-partial`, giving a provisional
verdict. The cost projection does not include the reviewer's calls (FP_REVIEW=on) or the C2 check
calls.
