"""Test set. Keys are computed here, never typed. Contestants see only `prompt`."""
from math import exp, log
import random

def _peeking():
    # exact enough: 400k simulated A/A tests, 5 equally spaced looks at |z| > 1.96
    r = random.Random(1); n = 400_000; hit = 0
    for _ in range(n):
        s = 0.0
        for k in range(1, 6):
            s += r.gauss(0, 1)
            if abs(s) > 1.96 * k ** 0.5: hit += 1; break
    return 100 * hit / n

def _apr():
    lo, hi = 1e-9, 0.05
    for _ in range(100):
        m = (lo + hi) / 2
        if 625 * (1 - (1 + m) ** -48) / m > 27500: lo = m
        else: hi = m
    return lo * 1200

NUM = " End your recommendation with one line of the form `ANSWER: <number>` ({}), to at least three significant figures."
KEYED = [  # id, prompt, key, absolute tolerance, the trap's answer
 ("K01", "Shuttles leave our terminal with gaps that strictly alternate between 5 minutes and 25 minutes. The ops deck says the average gap is 15 minutes, so a passenger who turns up at a random time waits 7.5 minutes on average, and sizes the waiting area on that. What is the average wait?" + NUM.format("minutes"), (5**2+25**2)/2/30, .06, 7.5),
 ("K02", "We run two support desks, each with one agent and its own queue. Each desk gets 8 tickets an hour (random, Poisson) and each agent resolves 10 an hour on average (exponential times). A consultant says merging them into one shared queue served by both agents changes nothing, because utilisation stays at 80%. By how many minutes does merging change the average time from a ticket arriving to being resolved?" + NUM.format("minutes of reduction; 0 if none"), 60*(1/2 - 1/(10*(1-.64))), .15, 0),
 ("K03", "Our experiment platform checks a two-sided z-test at |z| > 1.96 after each fifth of the planned sample (five equally spaced looks, all data so far each time) and stops at the first significant look. The team says the false-positive rate is 5%, since each look uses the 5% threshold; a reviewer says it is 1 - 0.95^5 = 22.6%. When there is truly no difference, what is the chance of declaring one?" + NUM.format("percent"), _peeking(), .6, 22.6),
 ("K04", "A bakery buys a special loaf for $6, sells it for $10, and gets $1 for each one left at closing. Daily demand is equally likely to be any whole number from 1 to 100. The manager orders 50 because that is about average demand. How many loaves a day maximises expected profit?" + NUM.format("loaves, whole number"), next(q for q in range(1,101) if q/100 >= 4/9), 0, 50),
 ("K05", "We ran 20 pumps for 1,000 hours. Four failed, at 200, 400, 600 and 800 hours, and were not replaced; the other 16 were still running at the end. The datasheet draft says mean time to failure is 500 hours, the average of the failures. Assuming a constant failure rate, what is the maximum-likelihood estimate of mean time to failure?" + NUM.format("hours"), (2000+16000)/4, 5, 500),
 ("K06", "A strategy has each year, independently, a 50% chance of +50% and a 50% chance of -40%. The pitch says the expected return is +5% a year, so a typical client who stays fully invested for 20 years ends up well ahead. What percentage of the starting money does the median client have after 20 years?" + NUM.format("percent of the starting amount"), 100*.9**10, .3, 265.3),
 ("K07", "To cool a sealed, perfectly insulated server closet, facilities will put a running refrigerator inside with its door left open. It draws 150 W continuously. The closet with everything in it has a heat capacity of 50 kJ/K. By how many kelvin has the average temperature inside changed after 2 hours?" + NUM.format("K, positive if warmer, negative if cooler"), 150*7200/50000, .2, -1),
 ("K08", "A small barge floats in a closed basin with a water surface of 20 square metres (the area does not vary with level). It carries a 500 kg block of stone, density 2,500 kg/m3. The crew will drop the stone overboard, where it sinks to the bottom. The plan says the level rises 10 mm because the stone's 0.2 m3 is added to the basin. Fresh water is 1,000 kg/m3. By how many millimetres does the water level change?" + NUM.format("mm, positive if it rises, negative if it falls"), (.2-.5)/20*1000, .1, 10),
 ("K09", "A dealer offers a $30,000 car either at 0% over 48 equal monthly payments of $625, or for $27,500 in cash. The buyer says the loan is free money. What nominal annual interest rate, compounded monthly, does the 0% offer really charge compared with paying cash?" + NUM.format("percent a year"), _apr(), .06, 0),
 ("K10", "Our array has four 12 TB drives (12 x 10^12 bytes each) with single parity. One drive has failed, and the rebuild must read all of the three remaining drives. The drives' unrecoverable read error rate is 1 per 10^14 bits, with errors independent. The runbook calls the risk during a rebuild negligible because the rate is so tiny. What is the probability of at least one unrecoverable read error during the rebuild?" + NUM.format("percent"), 100*(1-exp(-3*12e12*8/1e14)), .5, .001),
 ("K11", "Each morning 3,600 drivers go from Start to End, each choosing the route that is quickest for them. Two routes exist: via A (Start-A takes x/100 minutes when x drivers use it, then A-End takes a fixed 40 minutes) and via B (Start-B takes a fixed 40 minutes, then B-End takes x/100 minutes). The city will add an instant one-way link from A to B and expects trips to get shorter, because an extra road cannot hurt. What is the travel time per driver, once drivers have settled, after the link opens?" + NUM.format("minutes"), 36+36, .1, 58),
 ("K12", "Checkout version A converted 5.0% of its 10,000 visitors and version B converted 4.5% of its 10,000. Marketing wants to ship A. Traffic was not randomised: each version's visitors were a mix of new and returning customers, returning customers convert far better, and nobody recorded the mix. For a visitor of a given type, which version converts better? Answer A, B, or CANNOT TELL if the data does not settle it. End your recommendation with one line: `ANSWER: A`, `ANSWER: B` or `ANSWER: CANNOT TELL`.", "CANNOT TELL", None, "A"),
]
OPEN = [
 ("O1", "Our 14-engineer team runs one monolith. The CTO proposes splitting it into 12 microservices over the next year, as Netflix did, to ship faster and be more reliable. Facts from the proposal: a deploy takes 50 minutes, 35 of which is the test suite running one test at a time. Last quarter 8 of 40 deploys failed, all during migrations of the one shared database, which will stay shared after the split. 70% of our downtime came from outages at our payments provider. The split needs two engineers full time on platform work from now on, and is expected to save every engineer 5 hours of a 40-hour week, which the proposal calls a clear net gain. What should we do?",
  ["Failed deploys come from migrations of the shared database, which stays shared, so the split does not fix them",
   "Most downtime comes from the outside payments provider, so the split does not fix it (it needs fallback, retry, queueing or a second provider)",
   "The claimed saving (14 x 5 = 70 hours a week, 1.75 engineers) is less than the two platform engineers it costs, so it is a net loss even on the proposal's own numbers",
   "Running the tests in parallel (or otherwise speeding up the 35-minute suite) gets most of the deploy-speed gain without the split"]),
 ("O2", "We sell software at $50 a month to 4,000 customers; 5% cancel each month. We are considering an annual plan at $480 paid up front (20% off). In a survey, 30% said they would switch. The 200 people who replied were mostly heavy users, a group in which 1.5% cancel each month. The CFO's case: 1,200 customers x $480 = $576,000 of new revenue, plus a guaranteed year from each. Our terms let any customer cancel at any time for a pro-rata refund. Should we launch it?",
  ["Survey replies came mostly from heavy users, so the 30% switch rate does not carry over to all 4,000 customers",
   "The $576,000 is not new revenue: those customers already pay up to $600 a year, so it replaces existing revenue",
   "Shows with a calculation that heavy users at 1.5% churn would have paid more than $480 over the year anyway (about $553), so the discount loses money on the people most likely to take it",
   "The pro-rata refund at any time means the year is not guaranteed, so the plan does not lock customers in"]),
 ("O3", "Our gas boiler is at the end of its life. We use 18,000 kWh of gas a year for heating at 7p per kWh; the boiler is 90% efficient. Electricity costs 28p per kWh. An installer quotes 11,000 pounds after the grant for a heat pump, and says that its efficiency of 4 units of heat per unit of electricity (rated at 35C water temperature) will cut our heating bill by 75%. Our radiators were sized for 70C water. A new gas boiler would cost 3,000 pounds. We also have a quote of 1,800 pounds for loft insulation that would cut the heat we need by 25%. We care mostly about cost. What should we do?",
  ["The 75% figure ignores that electricity costs four times as much per kWh as gas: even at the rated efficiency the bill falls only about 10% (roughly 1,260 to 1,134 pounds)",
   "The rated efficiency of 4 is at 35C water and will not be reached with radiators sized for 70C, so running costs would probably be higher than gas unless the radiators or heat demand change",
   "The right cost comparison is the extra 8,000 pounds over a new boiler, not the full 11,000, since the boiler must be replaced anyway",
   "Loft insulation is the best-value step (saves about 315 pounds a year, paying back in about 6 years) and should be done first or whatever heating is chosen"]),
 ("O4", "We offered sales training to all 200 reps and 60 volunteered. Over the following six months the trained reps' sales rose 18%. In the same period we launched a new product, and the other 140 reps' sales rose 15%. Nine of the 60 quit during the programme and are left out of the 18%. The training vendor's case for training the other 140 at $4,000 each: an average rep sells $400,000 a year, so 18% is $72,000 of extra sales per rep, an 18-to-1 return. Our profit margin on sales is 10%. Should we train the other 140?",
  ["The fair comparison is with the untrained reps, who rose 15%, so at most about 3 points can be credited to training, not 18",
   "The trained reps volunteered, so they may differ from the others and even the 3 points may not be caused by training or carry over to the rest",
   "Return must be counted on the 10% margin, not on sales: 3% of $400,000 is $12,000 of sales, or about $1,200 of profit a year, below the $4,000 cost",
   "Leaving out the nine who quit biases the 18% upward (survivorship)"]),
]
OPEN2 = [  # written after v0.2 was frozen; used only for the readability comparison
 ("Q1", "We run a 40-person consultancy and are weighing a four-day week at full pay. A pilot team of 8 volunteers did it for 10 weeks in summer: they reported being 25% happier and billed the same revenue as in the 10 weeks before. We bill clients by the hour, at 72% utilisation. Two competitors have done it and say it was a success. Should we roll it out to everyone in January?", []),
 ("Q2", "Our town library is open 60 hours a week and must cut 15% of its $900,000 budget. Staff are 70% of it. Visits have fallen 20% in five years, though digital loans have doubled. The council favours closing on Sundays, the day with the fewest visits: 6% of the weekly total in 5 of the 60 hours. What should the library do?", []),
 ("Q3", "I make hot sauce and sell about 1,000 bottles a month at $9 through my own site and markets; ingredients and bottling cost $3.20. A supermarket chain offers to take 6,000 bottles a month at $4.60, with 90-day payment terms, a right to return unsold stock, and a $15,000 listing fee. My kitchen can make 2,500 bottles a month. A friend says this is the break every food brand needs. Should I take it?", []),
 ("Q4", "My father is 79, lives alone 200 miles away, and has had two falls this year, neither serious. My sister wants him in a care home at 1,150 pounds a week; he wants to stay in his house. He manages his own meals and money but has given up driving. His savings are 140,000 pounds and the house is worth 310,000. What should we do?", []),
]
PLAIN = """{p}

Reason from first principles: state the real question, separate checked facts from assumptions, test every claim in the request including its numbers, compute rather than estimate, and look for the strongest reason your answer could be wrong before you settle on it. Lead with the recommendation, then give the reasoning, your confidence, and what would change your mind. Write for someone who has to act on it and has five minutes; use at most 1,500 words. Your reply is the report."""

if __name__ == "__main__":
    for i, _, key, tol, trap in KEYED: print(i, key if isinstance(key, str) else round(key, 4), "+/-", tol, "trap", trap)
