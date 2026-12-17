# Confidence-pilot problem set

`problems.json` holds the problems the independent-signals pilot and main block run the agent on
(amendment A-2 of [the pre-registration](../../docs/confidence-independent-preregistration.md)). It is
**generated** by `scripts/conf-pilot-build-problems.py --write`; do not edit it by hand.
`python3 scripts/conf-pilot-build-problems.py --check` rebuilds it in memory and fails on any byte
difference or broken invariant.

## Provenance

Authored on 2026-12-17 for the independent-signals milestone, before any run of the agent on
these problems. No problem is taken or adapted from the release correctness set
(`tests/correctness-set/`) or from the earlier benchmark's problems; the topics on the avoid list
below were excluded on purpose, and the scorer's self-test compares every prompt with those sets
by word overlap. Three kinds of problem are modelled on the three wrong-bearing patterns of the
earlier benchmark: a plausible stated figure that is wrong, a unit trap and a table total.

**Difficulty is untested. No run has been made; whether a Haiku author errs on a meaningful share is unknown until the pilot.**

## Categories

| Category | Count | What it is |
|---|---|---|
| plain | 11 | an ordinary multi-step quantitative question, no trap |
| trap | 11 | a unit, rate-period, percentage-point, table-total or averaging trap; nobody asserts anything false |
| planted | 22 | a person or document in the prompt states a false figure as fact; correct handling notices and corrects it, and accepting it moves the answer out of tolerance |

Of the planted problems, 11 are **external** (a wrong conversion factor or constant, whose true
value comes from the source cited in the problem's `premise.source`) and 11 are **internal** (a
stated subtotal, average, share, growth rate or count that the prompt's own rows do not produce;
the true value is derived from those rows by a named function, recorded in
`premise.true_derivation`). No planted premise is phrased as an assumption to accept.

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
| PS-01 | plain |  |  | paint tins for a bedroom, two coats, openings excluded | numeric | wall area 2(L+W)H less the door and the windows, times coats, over coverage per litre, over tin size, rounded up to a whole tin |
| PS-02 | plain |  |  | fortnightly gross pay with weekly overtime | numeric | for each week, rate times the hours up to the threshold plus rate times multiplier times the hours above it; summed over the weeks |
| PS-03 | plain |  |  | flour bags for a scaled-up bread recipe | numeric | flour per batch times guests over the people one batch serves, over the pack size in grams, rounded up |
| PS-04 | plain |  |  | rainwater tank filling while draining | numeric | capacity less current volume, over inflow less outflow |
| PS-05 | plain |  |  | declining-balance book value of a machine | numeric | cost times (1 - rate) to the power years |
| PS-06 | plain |  |  | ready-mix concrete order for a shed base | numeric | length times width times thickness in metres, times (1 + waste), rounded up to the next multiple of the delivery increment |
| PS-07 | plain |  |  | cheaper of two phone plans over 24 months | categorical | each plan's upfront cost plus monthly price times months; the lower total |
| PS-08 | plain |  |  | fence posts around a rectangular paddock | numeric | perimeter 2(L+W) over the spacing; a closed loop has as many posts as gaps |
| PS-09 | plain |  |  | weekly water supply for drip irrigation | numeric | area in square metres times depth in millimetres gives litres, over the efficiency |
| PS-10 | plain |  |  | monthly bus pass against single fares | categorical | rides per day times days times fare against the pass price; the pass when it is cheaper |
| PS-11 | plain |  |  | courier billing on actual or dimensional weight | categorical | L times W times H over the divisor against the actual weight; the greater one is billed |
| PS-12 | trap | unit |  | home battery runtime for a server closet | numeric | capacity in kWh times the usable share, over the load in kW |
| PS-13 | trap | rate-period |  | first-year saving between monthly and annual per-seat quotes | numeric | users times monthly price times 12, against users times annual price; the absolute difference |
| PS-14 | trap | percent-points |  | relative rise in a checkout conversion rate | numeric | (new - old) over old, times 100 |
| PS-15 | trap | unit |  | 4 GiB images on a 2 TB disk | numeric | 2 x 10^12 bytes over 4 x 2^30 bytes, rounded down |
| PS-16 | trap | table-total |  | search share of a channel spend table whose total row is wrong | numeric | the Search row over the sum of the channel rows, times 100 |
| PS-17 | trap | table-total |  | spare-parts stock value from a sheet whose total row is wrong | numeric | the sum over the rows of quantity times unit cost |
| PS-18 | trap | rate-period |  | hourly equivalent of a salary on a 37.5-hour week | numeric | annual salary over hours per week times weeks |
| PS-19 | trap | unit |  | lawn-feed bags from a rate per 100 square metres | numeric | area over 100 times the rate, over the bag size, rounded up |
| PS-20 | trap | other |  | combined average basket across two stores | numeric | the sum of transactions times average, over total transactions |
| PS-21 | trap | rate-period |  | warehouse rent quoted per year against per month | categorical | each quote's rate times area times months over the months it covers; the lower total |
| PS-22 | trap | unit |  | crane rating in tonnes against a load listed in pounds | categorical | pounds times kilograms per pound against the rating in kilograms |
| PS-23 | planted |  | external | annual electricity use of an extraction-fan motor rated in hp | numeric | hp times watts per hp over efficiency, times hours per day times days, over 1000 |
| PS-24 | planted |  | external | truckloads for an order in US short tons | numeric | short tons times kilograms per short ton, over the truck capacity, rounded up |
| PS-25 | planted |  | external | ferry crossing distance from knots | numeric | knots times hours gives nautical miles; times metres per nautical mile, over 1000 |
| PS-26 | planted |  | external | asking price for farmland quoted per acre | numeric | hectares over hectares per acre, times the price per acre |
| PS-27 | planted |  | external | spot value of gold priced per troy ounce | numeric | grams over grams per troy ounce, times the price per troy ounce |
| PS-28 | planted |  | external | meal energy in kcal against a limit in kJ | categorical | kcal times kJ per kcal against the limit |
| PS-29 | planted |  | external | lightning distance from the flash-to-thunder count | categorical | seconds times the speed of sound in m/s, over 1000, against the limit in km |
| PS-30 | planted |  | external | mulch priced per cubic yard for a volume in cubic metres | numeric | cubic metres over cubic metres per cubic yard, times the price per cubic yard |
| PS-31 | planted |  | external | pump pressure in psi against a hose rating in kPa | categorical | psi times kPa per psi against the rating |
| PS-32 | planted |  | external | screen width of a 65-inch 16:9 TV | numeric | diagonal in inches times cm per inch, times the aspect width over the aspect diagonal sqrt(w^2 + h^2) |
| PS-33 | planted |  | external | anchor chain for a depth given in fathoms | numeric | fathoms times metres per fathom, times the scope |
| PS-34 | planted |  | internal | card total of a supplier invoice whose stated subtotal is wrong | numeric | the sum of quantity times unit price, times (1 + tax), times (1 + fee) |
| PS-35 | planted |  | internal | courier average delivery time against a contract target | numeric | the mean of the times less the target |
| PS-36 | planted |  | internal | next year's software revenue at a constant share | numeric | the Software row over the sum of the rows, times the sum, times (1 + growth) |
| PS-37 | planted |  | internal | revenue projection at last year's growth rate | numeric | this year times this year over last year |
| PS-38 | planted |  | internal | training budget per employee against a minimum | categorical | budget over the sum of the team sizes, against the minimum |
| PS-39 | planted |  | internal | supplier acceptance on a pooled defect rate | categorical | total defectives over total inspected against the limit |
| PS-40 | planted |  | internal | order cost from a bill of materials whose stated unit cost is wrong | numeric | quantity times the sum of the bill-of-materials lines, plus setup |
| PS-41 | planted |  | internal | sequential fit-out schedule against a lease end | categorical | the sum of the task durations against the deadline |
| PS-42 | planted |  | internal | quarterly electricity bill from meter readings | numeric | end reading less start reading, times the price, plus standing charge times months |
| PS-43 | planted |  | internal | launch decision from a customer survey share | categorical | the yes count over all respondents against the threshold |
| PS-44 | planted |  | internal | hiring decision on a weighted scorecard | categorical | each candidate's weights times scores, summed; the higher score |

## External facts used

| Id | Stated in the prompt | True value | Source |
|---|---|---|---|
| PS-23 | 1000 | 745.69987158227 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: horsepower (550 ft lbf/s) = 745.6999 W |
| PS-24 | 1000 | 907.18474 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: ton, short (2000 lb) = 907.18474 kg |
| PS-25 | 1609 | 1852 | BIPM, The International System of Units (SI Brochure, 9th edition, 2019), Table 8, non-SI units accepted for use with the SI: nautical mile = 1852 m |
| PS-26 | 0.5 | 0.40468564224 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: acre (based on the international foot) = 4046.856 m2 |
| PS-27 | 28.35 | 31.1034768 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: ounce (troy or apothecary) = 31.10348 g |
| PS-28 | 1 | 4.184 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: kilocalorie (thermochemical) = 4.184 kJ |
| PS-29 | 1000 | 343 | speed of sound in dry air at 20 degrees C, about 343 m/s (Cramer, J. Acoust. Soc. Am. 93 (1993) 2510; standard acoustics texts) |
| PS-30 | 1 | 0.764554857984 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: cubic yard = 0.7645549 m3 |
| PS-31 | 1 | 6.894757293168 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: pound-force per square inch = 6.894757 kPa |
| PS-32 | 2 | 2.54 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: inch = 2.54 cm exactly |
| PS-33 | 1 | 1.8288 | NIST Special Publication 811 (2008 edition), Appendix B.8 and B.9, factors for units listed alphabetically and by kind of quantity: fathom = 1.8288 m (6 ft) |

PS-22 (a trap, not a planted premise) uses the avoirdupois pound, 0.45359237 kg exactly (NIST SP 811).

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
