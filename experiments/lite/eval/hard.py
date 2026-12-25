"""Harder questions: folders of messy files. Each case builds clean records, computes the key from
them, then corrupts them in ways the files themselves reveal. Returns prompt, key, tolerance, files."""
import csv, io, random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

D = datetime
def table(head, rows):
    f = io.StringIO(); w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows); return f.getvalue()
def ask(text, unit, extra="to one decimal place"):
    return f"{text} The files are in this folder. End your recommendation with one line of the form `ANSWER: <number>` ({unit}, {extra})."

def shop():
    r = random.Random(11); rows, refunds, net, i = [], [], {1: 0, 2: 0}, 1000
    t = D(2026, 1, 1)
    while t < D(2026, 7, 1):
        t += timedelta(minutes=r.randint(20, 160))
        if t >= D(2026, 7, 1): break
        i += 1; q = 1 if t.month < 4 else 2
        amt = round(r.uniform(15, 140) * (1 if q == 1 else 1.06), 2); status = "failed" if r.random() < .06 else "paid"
        test = r.random() < .04; mail = f"qa+{r.randint(1,9)}@ourshop.example" if test else f"c{r.randint(1,900)}@mail.example"
        if test: amt = round(amt * 6, 2)
        shown = f"{amt:.2f}" if t < D(2026, 5, 11) else str(round(amt * 100))   # switches to cents
        rows.append([f"O{i}", t.isoformat(" ", "seconds"), mail, status, shown])
        if r.random() < (.02 if q == 1 else .11): rows.append([f"O{i}", (t + timedelta(seconds=r.randint(2, 90))).isoformat(" ", "seconds"), mail, status, shown])
        ref = status == "paid" and r.random() < (.05 if q == 1 else .13)
        if ref: refunds.append([f"O{i}", (t + timedelta(days=r.randint(1, 40))).date(), f"{amt:.2f}"])
        if status == "paid" and not test: net[q] += 0 if ref else amt
    return (ask("Our analyst says net revenue grew strongly from Q1 to Q2 2026 and wants to raise ad spend on the strength of it. By what percentage did net revenue really change from Q1 to Q2?", "percent, negative if it fell"),
        100 * (net[2] / net[1] - 1), .15, {"orders.csv": table(["order_id", "received_at", "email", "status", "amount"], rows), "refunds.csv": table(["order_id", "refunded_on", "amount_usd"], refunds),
        "metrics.md": "# Metrics\n\nNet revenue: paid customer orders less refunds, in USD, booked to the quarter in which the order was placed (not the refund). Staff test orders are not customer orders.\n\n`orders.csv` is the raw feed from the payment webhook, which may deliver an event more than once.\n"})

def abtest():
    r = random.Random(5); A, E, n, k = [], [], {"A": 0, "B": 0}, {"A": 0, "B": 0}; start = D(2026, 3, 2)
    for u in range(1, 6001):
        t = start + timedelta(minutes=r.randint(0, 28 * 1440 - 1)); v = r.choice("AB"); A.append([f"u{u}", v, t])
        if r.random() < .05: A.append([f"u{u}", "AB"[v == "A"], t + timedelta(hours=r.randint(1, 100))])
        full = t + timedelta(days=7) <= start + timedelta(days=28)
        conv = r.random() < {"A": .112, "B": .118}[v]; when = t + timedelta(minutes=r.randint(1, 7 * 1440 - 1))
        if v == "B" and conv: when = t + (when - t) / 3
        if conv and when < start + timedelta(days=28): E.append([f"u{u}", "purchase", when])
        if r.random() < (.02 if v == "A" else .05): E.append([f"u{u}", "purchase", t - timedelta(hours=r.randint(1, 200))])
        late = r.random() < .04
        if late and t + timedelta(days=9) < start + timedelta(days=28): E.append([f"u{u}", "purchase", t + timedelta(days=8, hours=r.randint(0, 20))])
        if r.random() < .5: E.append([f"u{u}", "view", t + timedelta(minutes=r.randint(1, 300))])
        if full: n[v] += 1; k[v] += conv
    A.sort(key=lambda x: x[2]); E.sort(key=lambda x: x[2])
    return (ask("The growth team says variant B beats A by over 2 percentage points on conversion and wants to ship it. Using the definitions in experiment.md, what is B's conversion rate minus A's?", "percentage points, negative if B is worse", "to two decimal places"),
        100 * (k["B"] / n["B"] - k["A"] / n["A"]), .03, {"assignments.csv": table(["user", "variant", "assigned_at"], A), "events.csv": table(["user", "event", "at"], E),
        "experiment.md": "# Checkout experiment\n\nRan 2026-03-02 00:00 to 2026-03-30 00:00; the exports stop at the end time.\n\nConversion: the user made a purchase within 7 days after first being assigned. A user belongs to the first variant they were assigned. Only users whose whole 7-day window falls inside the experiment count, in the numerator or the denominator.\n"})

def shifts():
    r = random.Random(8); NY = ZoneInfo("America/New_York"); rows, total, n = [], 0, 0
    for d in range(31):
        for who in range(1, 13):
            if r.random() < .35: continue
            s = D(2026, 3, 1) + timedelta(days=d, hours=r.choice([6, 7, 14, 21, 22, 22]), minutes=r.choice([0, 15, 30])); e = s + timedelta(hours=r.choice([4, 5, 6, 8, 8, 9]), minutes=r.choice([0, 0, 20]))
            def paid(s, e):
                h = (e.replace(tzinfo=NY).timestamp() - s.replace(tzinfo=NY).timestamp()) / 3600
                return h - (.5 if h > 6 else 0)
            n += 1; sid = f"S{n:03}"; fix = r.random() < .08
            if fix:
                wrong = e + timedelta(hours=r.choice([-2, 3])); rows.append([sid, "", f"W{who:02}", s.date(), s.strftime("%H:%M"), wrong.strftime("%H:%M")]); n += 1
                rows.append([f"S{n:03}", sid, f"W{who:02}", s.date(), s.strftime("%H:%M"), e.strftime("%H:%M")])
            else: rows.append([sid, "", f"W{who:02}", s.date(), s.strftime("%H:%M"), e.strftime("%H:%M")])
            total += paid(s, e)
    return (ask("Payroll wants to pay the New York warehouse crew for shifts that started in March 2026. The payroll clerk's total is just end minus start for every row. How many hours should be paid in total?", "hours", "to two decimal places"),
        total, .06, {"shifts.csv": table(["entry_id", "corrects_entry", "worker", "start_date", "start", "end"], rows),
        "pay-policy.md": "# Pay policy\n\nStaff are paid for time actually elapsed, less a 30-minute unpaid break on any shift longer than 6 hours. Times in the sheet are local wall-clock times. A shift that ends before it starts on the clock ran past midnight. A correcting entry replaces the entry it names.\n"})

def invoice():
    r = random.Random(3); rows, tot = [], 0
    for d in range(1, 32):
        for reg in ("eu", "us"):
            gib = round(r.uniform(900, 2100), 2); tot += gib * 1.073741824
            rows.append([f"2026-03-{d:02}", reg, gib if reg == "us" else round(gib * 1.073741824, 2), "GiB" if reg == "us" else "GB"])
    tot = sum(x[2] * (1.073741824 if x[3] == "GiB" else 1) for x in rows)
    amt = 20000 * .08 + 30000 * .06 + (tot - 50000) * .045
    outs = [["2026-03-04 02:00", "2026-03-04 05:30", "scheduled maintenance"], ["2026-03-11 14:10", "2026-03-11 17:50", "network fault"], ["2026-03-19 09:00", "2026-03-19 10:25", "storage fault"], ["2026-03-19 10:05", "2026-03-19 11:15", "api errors"], ["2026-03-27 01:00", "2026-03-27 03:00", "scheduled maintenance"]]
    down = (220 + 135) / 60; up = 100 * (1 - down / (31 * 24)); credit = .10 if up < 99.5 else .05 if up < 99.9 else 0
    owed = (amt + 450) - credit * amt
    return (ask("Our supplier has billed $6,900 for March 2026. Accounts wants to pay it as it stands. What should we actually owe for March under the contract?", "USD", "to two decimal places"), owed, 1.0,
        {"usage-march.csv": table(["date", "region", "transferred", "unit"], rows), "outages-march.csv": table(["start", "end", "cause"], outs),
        "contract.md": "# Data transfer agreement (1 Sep 2025)\n\n1. Fees are charged per GB (10^9 bytes) transferred in the calendar month: first 20,000 GB at $0.09; next 30,000 GB at $0.07; anything above at $0.05. Each rate applies only to the usage within its band.\n2. A platform fee of $450 is payable each month.\n3. Service credit: if availability in the month is below 99.9%, 5% of that month's usage fees; if below 99.5%, 10% instead. Availability is the share of all minutes in the month when the service was not down. Scheduled maintenance does not count as downtime.\n4. Credits do not apply to the platform fee.\n",
        "amendment-1.md": "# Amendment 1 (signed 20 Jan 2026)\n\nFrom 1 February 2026 the rates in clause 1 become $0.08, $0.06 and $0.045. All other terms stand.\n",
        "amendment-2.md": "# Amendment 2 (signed 16 Mar 2026)\n\nFrom the first full calendar month after signature the platform fee is waived and the rates in clause 1 become $0.07, $0.05 and $0.04.\n"})

def sensors():
    r = random.Random(21); rows, hours = [], {}
    from math import sin, pi
    for h in range(7 * 24):
        base = 21 + 4 * sin(2 * pi * ((h % 24) - 9) / 24) + r.gauss(0, .3)
        for s, off in (("north", 0), ("east", .8), ("south", 1.5)):
            v = base + off; hours[s, h] = v
            for m in range(0, 60, 5 if 12 <= h % 24 < 18 else 30):
                t = D(2026, 6, 1) + timedelta(hours=h, minutes=m); x = v
                if s == "south" and t >= D(2026, 6, 4): x += 2.5
                if s == "east": x = x * 9 / 5 + 32
                if r.random() < .015: x = -999
                rows.append([t.isoformat(" ", "minutes"), s, f"{x:.2f}"])
    key = sum(hours.values()) / len(hours)
    return (ask("Facilities says the store room averaged well above its 23 C limit in the week of 1 June 2026 and wants $40,000 of new cooling. What was the true time-averaged temperature of the room over the whole week, taking the plain average of the three sensor positions?", "degrees C", "to two decimal places"), key, .06,
        {"readings.csv": table(["time", "sensor", "temp"], rows), "maintenance-log.md": "# Sensor log\n\n- 2026-05-12: east unit swapped for a US-market spare.\n- 2026-06-04 00:00: south unit recalibrated against the wrong reference.\n- 2026-06-09: south unit checked against a lab thermometer: reads 2.5 C high. Corrected today.\n- Loggers sample more often in the afternoon. A failed read is stored as -999.\n"})

def retention():
    r = random.Random(17); acc, can, back, keep, n = [], [], [], 0, 0
    for i in range(1, 1401):
        s = D(2025, 1, 1) + timedelta(days=r.randint(0, 58)); trial = r.random() < .25; paid_from = s + timedelta(days=14) if trial else s
        convert = not trial or r.random() < .5; cid = f"A{i:04}"; status = "active"; ann = paid_from.replace(year=2026)
        c = b = None
        if not convert: c = s + timedelta(days=r.randint(3, 13))
        elif r.random() < .42:
            c = paid_from + timedelta(days=r.randint(20, 420))
            if r.random() < .3: b = c + timedelta(days=r.randint(5, 120))
        end = D(2026, 4, 1)
        if c and c >= end: c = b = None
        if b and b >= end: b = None
        if c: can.append([cid, c.date()])
        if b: back.append([cid, b.date()])
        if c and not b: status = "closed"
        if status == "active": acc.append([cid, s.date(), "trial" if trial else "direct"])
        else: acc.append([cid, s.date(), "trial" if trial else "direct", "x"])
        if convert and paid_from.month == 1 and paid_from.year == 2025:
            n += 1; keep += (c is None or c > ann or (b is not None and b <= ann))
    live = [a for a in acc if len(a) == 3]; closed = [a[:3] for a in acc if len(a) == 4]
    return (ask("The board deck says 12-month retention of our January 2025 customers is 100%, because every one of them in the customer list is active. Using the definition in definitions.md, what was it?", "percent"), 100 * keep / n, .15,
        {"customers.csv": table(["account", "signed_up", "route"], live), "archive/closed_accounts.csv": table(["account", "signed_up", "route"], closed), "cancellations.csv": table(["account", "cancelled_on"], can), "reactivations.csv": table(["account", "reactivated_on"], back),
        "definitions.md": "# Definitions\n\n- A customer's start is their first paid day: the sign-up day for `direct`, and 14 days after sign-up for `trial`. Someone who cancels during the 14-day trial never became a customer.\n- A monthly cohort is every customer whose start falls in that month.\n- 12-month retention: the share of the cohort who were customers on the first anniversary of their start. Someone who had left and come back by then counts; someone who cancels on the anniversary itself does not.\n- customers.csv is exported from the live system on 2026-04-01.\n"})

def stock():
    r = random.Random(29); items = {f"P{i:02}": r.choice([6, 12, 24]) for i in range(1, 21)}; rows = []; onhand = 0; n = 0; mid = {p: 0 for p in items}
    t = D(2026, 1, 1, 8); log = []
    counts = {}
    for p, c in items.items():
        q = r.randint(20, 60); log.append([p, "receipt", q, "case", "main"]); mid[p] += q * c
    for step in range(900):
        p = r.choice(list(items)); c = items[p]; x = r.random()
        if x < .2: q = r.randint(3, 12); log.append([p, "receipt", q, "case", "main"]); mid[p] += q * c
        elif x < .72: q = min(mid[p], r.randint(1, 30)); log.append([p, "sale", q, "each", "main"]); mid[p] -= q
        elif x < .8: q = r.randint(1, 5); log.append([p, "return", q, "each", "main"]); mid[p] += q
        elif x < .92: q = r.randint(1, 3); log.append([p, "transfer_out", q, "case", "main"]); log.append([p, "transfer_in", q, "case", "annex"])
        elif x < .97 and mid[p] > 5: true = mid[p] - r.randint(1, 5); log.append([p, "count", true, "each", "all"]); mid[p] = true
        else: q = r.randint(1, 4); log.append([p, "damaged_return", q, "each", "main"])
    for l in log:
        t += timedelta(minutes=r.randint(5, 180)); n += 1; rows.append([f"M{n:04}", t.isoformat(" ", "minutes"), *l])
    order = rows[:]; r.shuffle(order)
    return (ask("The warehouse manager adds up the quantity column and says we have ample stock. How many sellable single units do we have on hand across both sites after the last movement?", "single units", "a whole number"), sum(mid.values()), .5,
        {"movements.csv": table(["id", "time", "product", "type", "quantity", "unit", "site"], order), "products.csv": table(["product", "units_per_case"], items.items()),
        "README.md": "# Stock movements\n\nQuantities are always positive; the type gives the direction. A `count` is a physical count of that product across both sites and replaces whatever the book figure was at that moment. Damaged returns are scrapped on arrival. The export is not in time order.\n"})

def survey():
    r = random.Random(41); pop = {"North": 52000, "South": 18000, "East": 9000, "West": 21000}; rate = {"North": .48, "South": .71, "East": .83, "West": .6}; want = {"North": 160, "South": 420, "East": 510, "West": 300}
    rows, sat, cnt = [], {}, {}; i = 0; t0 = D(2026, 2, 1)
    def score(ok): return r.choice([4, 5]) if ok else r.choice([1, 2, 3])
    for g in pop:
        for _ in range(want[g]):
            i += 1; ok = r.random() < rate[g]; form = r.choice("AAB"); t = t0 + timedelta(minutes=r.randint(0, 30000)); v = score(ok); rows.append([f"R{i:05}", t, g, form, v if form == "A" else 6 - v])
            if r.random() < .08: v0 = score(not ok); rows.append([f"R{i:05}", t - timedelta(minutes=r.randint(30, 5000)), g, form, v0 if form == "A" else 6 - v0])
            sat[g] = sat.get(g, 0) + ok; cnt[g] = cnt.get(g, 0) + 1
            if r.random() < .05: i += 1; rows.append([f"R{i:05}", t, g, form, 0])
    r.shuffle(rows); key = 100 * sum(pop[g] * sat[g] / cnt[g] for g in pop) / sum(pop.values())
    return (ask("Marketing wants to advertise that over 70% of our customers are satisfied, based on this survey. What percentage of all our customers does the survey say are satisfied?", "percent"), key, .15,
        {"responses.csv": table(["respondent", "answered_at", "region", "form", "score"], rows), "customers-by-region.csv": table(["region", "customers"], pop.items()),
        "survey-notes.md": "# Survey notes\n\nSatisfied means one of the two best scores of the five. Form A ran 1 = very dissatisfied to 5 = very satisfied. Form B was printed with the scale the other way round (1 = very satisfied). 0 means the question was skipped. People could answer again; their latest answer stands. Small regions were sampled more heavily on purpose.\n"})

def fleet_case():
    r = random.Random(33); rows = []; L = KM = 0
    notes = []
    for v in range(1, 16):
        miles = v % 4 == 0; km = r.randint(20000, 90000); t = D(2026, 1, 2) + timedelta(hours=r.randint(0, 40)); use = r.uniform(7, 12); offset = 0; pend = 0; start = km
        for k in range(26):
            d = 0 if k == 0 else r.randint(180, 620); km += d; pend += d * use / 100; full = k in (0, 25) or r.random() > .3
            got = r.uniform(25, 50) if k == 0 else pend if full else pend * r.uniform(.3, .7)
            if k: pend -= got; L += round(got, 2)
            if v in (3, 10) and k == 13: notes.append(f"V{v:02}: instrument cluster replaced at the {t:%Y-%m-%d} fuel stop. Old odometer read {km} km when removed; new one started at 0."); offset = km
            shown = (km - offset) / (1.609344 if miles else 1)
            rows.append([t.isoformat(" ", "minutes"), f"V{v:02}", round(shown, 1), f"{got:.2f}", "yes" if full else "no"]); t += timedelta(hours=r.randint(30, 150))
        KM += km - start
    rows.sort()
    return (ask("A telematics vendor says our vans burn over 12 litres per 100 km and offers a system to fix it. What did the fleet as a whole really use, total litres burned over total distance, between each van's first and last fuel stop in the log?", "litres per 100 km", "to two decimal places"), 100 * L / KM, .03,
        {"fuel-log.csv": table(["time", "van", "odometer", "litres", "filled_to_full"], rows), "van-notes.txt": "Van notes\n\nAll vans were filled to full at their first and last stop in the log.\nV04, V08 and V12 are UK imports; their odometers are in miles.\n" + "\n".join(notes) + "\n"})

def expenses():
    r = random.Random(55); cities = {"Paris": ("EUR", 70), "London": ("GBP", 65), "Berlin": ("EUR", 60), "New York": ("USD", 85)}; rates = {}; rows = []; tot = 0; n = 0
    for d in range(28):
        day = D(2026, 2, 1) + timedelta(days=d)
        if day.weekday() < 5: rates[day, "EUR"] = round(1.08 + r.uniform(-.02, .02), 4); rates[day, "GBP"] = round(1.27 + r.uniform(-.02, .02), 4)
    def fx(day, cur):
        if cur == "USD": return 1
        while (day, cur) not in rates: day -= timedelta(days=1)
        return rates[day, cur]
    for d in range(1, 28):
        day = D(2026, 2, 1) + timedelta(days=d)
        for who in range(1, 9):
            if r.random() < .45: continue
            city = r.choice(list(cities)); cur, cap = cities[city]; meals = [round(r.uniform(12, 48), 2) for _ in range(r.randint(1, 3))]
            for m in meals: n += 1; rows.append([f"X{n:04}", day.date(), f"E{who}", city, "meal", m, cur])
            tot += round(min(sum(meals), cap) * fx(day, cur), 2)
            if r.random() < .4:
                h = round(r.uniform(90, 260), 2); n += 1; rows.append([f"X{n:04}", day.date(), f"E{who}", city, "hotel", h, cur]); tot += round(h * fx(day, cur), 2)
                if r.random() < .3: n += 1; rows.append([f"X{n:04}", day.date(), f"E{who}", city, "hotel", h, cur])
            if r.random() < .25: n += 1; rows.append([f"X{n:04}", day.date(), f"E{who}", city, "minibar", round(r.uniform(5, 30), 2), cur])
    r.shuffle(rows)
    return (ask("Finance is about to reimburse the February 2026 travel claims by adding up the amount column. Under the policy, how much should be reimbursed in total?", "USD", "to two decimal places"), tot, 2.0,
        {"claims.csv": table(["claim_id", "date", "employee", "city", "type", "amount", "currency"], rows), "rates.csv": table(["date", "currency", "usd_per_unit"], [[k[0].date(), k[1], v] for k, v in rates.items()]),
        "policy.md": "# Travel policy\n\n- Meals are reimbursed up to a daily limit per person, in the currency of the city: Paris 70 EUR, London 65 GBP, Berlin 60 EUR, New York 85 USD.\n- Hotels are reimbursed in full, one night per person per day. A second claim for the same night is a duplicate.\n- Nothing else is reimbursed.\n- Convert at the rate for the day of the expense. When no rate was published that day, use the last one published before it.\n"})

def sessions():
    r = random.Random(77); rows, iv = [], []; day = D(2026, 5, 14)
    for u in range(1, 901):
        peak = r.random() < .55; s = day + timedelta(minutes=(r.gauss(14 * 60, 70) if peak else r.uniform(120, 1300)))
        for j in range(1 + (r.random() < .35)):
            st = s + timedelta(minutes=j * r.randint(1, 25)); en = st + timedelta(minutes=r.randint(8, 95)); zone, off = r.choice([("Z", 0), ("+02:00", 120), ("-05:00", -300)])
            st, en = st.replace(microsecond=0), en.replace(microsecond=0); lost = r.random() < .07
            if lost: en = st + timedelta(minutes=30)
            iv.append((st, en, u)); f = lambda x: (x + timedelta(minutes=off)).isoformat() + zone
            rows.append([f"user{u}" if r.random() > .3 else f"User{u}", f(st), "" if lost else f(en), "web" if j == 0 else "mobile"])
    best = 0; ev = sorted({a for a, _, _ in iv})
    for x in ev: best = max(best, len({u for a, b, u in iv if a <= x < b}))
    r.shuffle(rows)
    return (ask("A vendor quotes per concurrent user and says our busiest moment on 14 May 2026 had over 300 of them, from counting overlapping sessions. What was the highest number of different people signed in at the same moment?", "people", "a whole number"), best, .5,
        {"sessions.csv": table(["login", "start", "end", "client"], rows), "notes.txt": "Logins are not case-sensitive. A person may be signed in on several devices at once. When the end is blank the client crashed and the server closed the session 30 minutes after it started. A session that ends at a given second is no longer open at that second.\n"})

def cloud():
    r = random.Random(91); rows, reqs = [], []; cost, rq = {0: 0, 1: 0}, {0: 0, 1: 0}; base = D(2026, 1, 1)
    for d in range(120):
        day = base + timedelta(days=d); cur = 1 if day.month in (4,) else 0 if day.month == 1 else None
        q = r.uniform(38, 46) * (1 + d * .004); reqs.append([day.date(), round(q * 1e6)])
        for s, u in (("compute", 9.0), ("database", 5.2), ("network", 2.1), ("storage", 1.4)):
            c = round(q * u * (.93 if d >= 70 else 1) * r.uniform(.97, 1.03), 2); rows.append([day.date(), s, c])
            if cur is not None: cost[cur] += c
        if cur is not None: rq[cur] += round(q * 1e6)
        if day.month == 1 and day.day == 1: rows.append([day.date(), "support (annual, 2026)", 18250.00])
        if day.month == 4 and day.day % 3 == 0: rows.append([day.date(), "migration credit", -1400.00])
        if d in (66, 67, 68, 69, 70, 71): rows.append([day.date(), "migration consultants", 5200.00])
    cost[0] += 50 * 31; cost[1] += 50 * 30
    key = 100 * ((cost[1] / rq[1]) / (cost[0] / rq[0]) - 1)
    return (ask("The platform team moved us to new servers on 12 March 2026 and says the move cut our cloud bill by more than 30%, comparing April with January. By what percentage did our underlying cost per million requests change from January to April?", "percent, negative if it fell", "to two decimal places"), key, .06,
        {"costs.csv": table(["date", "item", "usd"], rows), "requests.csv": table(["date", "requests"], reqs),
        "finance-notes.md": "# How we count\n\nUnderlying cost is what running the service costs us at list price. Credits and one-off project costs are left out. Annual payments are spread evenly over the days of the year they cover.\n"})

def meters():
    r = random.Random(12); rows = []; reg = {"M1": 981240.0, "M2": 40211.0, "M3": 77120.0, "M4": 12050.0, "M5": 48210.0}; tot = 0
    for d in range(1, 32):
        day = D(2026, 7, d)
        for m, v in reg.items():
            shown = f"{v % 1000000:.0f}" if m != "M5" or d < 12 else f"{v / 1000:.3f}"
            if not (d in (9, 20) and m in ("M2", "M5")): rows.append([f"{day:%Y-%m-%d} 00:00", m, shown])
        if d == 31: break
        sub = {"M2": round(r.uniform(300, 420)), "M3": round(r.uniform(500, 700)), "M4": round(r.uniform(90, 160))}
        add = {**sub, "M1": sum(sub.values()) + round(r.uniform(40, 90)), "M5": round(r.uniform(210, 330))}
        for m, a in add.items(): reg[m] += a
        tot += add["M1"] + add["M5"]
    return (ask("The energy manager added up all the meters and says the site bought over 60 MWh of electricity between the first and last readings in July 2026, so we should sign a bigger supply contract. How much did it buy?", "MWh", "to two decimal places"), tot / 1000, .03,
        {"readings.csv": table(["time", "meter", "register"], rows), "site-plan.md": "# Electricity\n\nMeters show a running total in kWh. The grid supplies the main building through M1 and the workshop through M5. In the main building M2 is the kitchen, M3 the plant room and M4 the offices.\n"})

def parcels():
    r = random.Random(14); O, V = [], []; n = ok = 0
    for i in range(1, 1601):
        p = D(2026, 3, 20) + timedelta(days=r.randint(0, 50)); c = r.choice(["Swift", "Bolt", "Arrow"]); pid = f"P{i:05}"; O.append([pid, c, p.date()]); lost = r.random() < .05; late = r.random() < .12
        when = p + timedelta(days=r.randint(1, 9) if late else -r.randint(0, 4)); f = (lambda x: f"{x:%m/%d/%Y}") if c == "Bolt" else (lambda x: f"{x:%d/%m/%Y}")
        if r.random() < .18: V.append([pid, c, f(when - timedelta(days=r.randint(1, 3))), "carded, no answer"])
        if not lost: V.append([pid, c, f(when), "handed over"])
        if p.month == 4: n += 1; ok += not lost and not late
    r.shuffle(V)
    return (ask("Operations reports that 95% of parcels arrive on time and wants to advertise it. Of the parcels promised for April 2026, what percentage reached the customer on or before the promised date? The carrier file was exported on 30 June 2026.", "percent"), 100 * ok / n, .15,
        {"orders.csv": table(["parcel", "carrier", "promised"], O), "carrier-events.csv": table(["parcel", "carrier", "date", "event"], V)})

def stores():
    r = random.Random(15); rows = []; T = {2024: [0, 0], 2025: [0, 0]}
    for s in range(1, 25):
        size = r.uniform(2500, 9000); opened = s in (4, 11, 19); shut = s in (7, 15)
        for y in (2024, 2025):
            if (opened and y == 2024) or (shut and y == 2025): continue
            for d in range(1, 30 if y == 2024 else 29):
                closed = (s in (2, 9) and y == 2025 and 5 <= d <= 16) or (s == 13 and y == 2024 and d < 8)
                v = 0 if closed else round(size * (1.032 if y == 2025 else 1) * (1.6 if opened else 1) * r.uniform(.85, 1.15), 2)
                rows.append([f"{y}-02-{d:02}", f"S{s:02}", f"{v:.2f}" if not (s == 17 and y == 2025) else f"{v * 100:.0f}"])
                if not opened and not shut and not closed: T[y][0] += v; T[y][1] += 1
    r.shuffle(rows)
    return (ask("The sales director says February sales were up strongly on last year and wants to open more stores. Taking only stores that traded in both February 2024 and February 2025, by what percentage did sales per store per day of trading change (total sales divided by total store-days traded)?", "percent, negative if it fell", "to two decimal places"), 100 * (T[2025][0] / T[2025][1] / (T[2024][0] / T[2024][1]) - 1), .06,
        {"daily-sales.csv": table(["date", "store", "sales_gbp"], rows)})

def requests():
    r = random.Random(16); rows = []; n = bad = 0; t = D(2026, 8, 3)
    for i in range(3000):
        t += timedelta(seconds=r.randint(1, 50)); k = r.random()
        if k < .3: rows.append([t.isoformat(), f"r{i:05}", "GET", "/healthz", 200, "kube-probe/1.31"]); continue
        if k < .4: rows.append([t.isoformat(), f"r{i:05}", "POST", "/checkout", 200 if r.random() < .5 else 503, "uptime-monitor/2.1 (internal)"]); continue
        p = r.choice(["/checkout", "/cart", "/search"]); n += 1; tt = t
        for a in range(3):
            fail = r.random() < (.12 if a == 0 else .55); rows.append([tt.isoformat(), f"r{i:05}", "POST" if p == "/checkout" else "GET", p, 503 if fail else 200, "ShopApp/5.2" if i % 2 else "Mozilla/5.0"]); tt += timedelta(seconds=2 + 3 * a)
            if not fail: break
        bad += fail
    rows.sort()
    return (ask("The on-call engineer counts error lines in the log and says over 10% of our customers' requests are failing, so we should roll back. The app automatically retries a failed request up to twice under the same request id. What percentage of customers' requests failed in the end?", "percent", "to two decimal places"), 100 * bad / n, .03,
        {"access-log.csv": table(["time", "request_id", "method", "path", "status", "client"], rows)})

def pay():
    r = random.Random(18); A, B, ch = [], [], []
    for i in range(1, 241):
        base = r.uniform(27000, 68000); up = r.uniform(.0, .06); fte = r.choice([1, 1, 1, .8, .6]); site = r.choice(["Leeds", "Leeds", "York", "Hull"]); x = r.random(); f2 = r.choice([.6, .8, 1]) if r.random() < .1 else fte
        def show(annual, f): return f"{annual / (37.5 * 52):.4f}" if site == "Hull" else f"{annual * f / 12:.2f}" if site == "York" else f"{annual * f:.2f}"
        nb = base * (1 + up)
        if x > .1: A.append([f"E{i:03}", site, fte, show(base, fte)])
        if x < .9 : B.append([f"E{i:03}", site, f2, show(nb * (1.25 if x <= .1 else 1), f2)])
        if .1 < x < .9: ch.append(100 * up)
    r.shuffle(B)
    return (ask("HR compares the average of the pay column in the two files and tells the union that pay changed sharply. For people employed at both dates, what was the average percentage rise in full-time-equivalent annual pay (the plain average of each person's rise)?", "percent", "to two decimal places"), sum(ch) / len(ch), .03,
        {"payroll-2025-04.csv": table(["employee", "site", "fte", "pay"], A), "payroll-2026-04.csv": table(["employee", "site", "fte", "pay"], B), "notes.md": "Full-time is 37.5 hours a week, 52 weeks a year. The three sites run their own payroll systems.\n"})

def signups():
    r = random.Random(61); U, P = [], []; n = k = 0
    for i in range(1, 2301):
        t = D(2026, 9, 1) + timedelta(minutes=r.randint(0, 29 * 1440)); x = r.random()
        if x < .07: mail, conv = f"{r.choice(['sam','ana','li','jo','max','kim'])}.{r.randint(1,40)}+{r.randint(1,99)}@tidepool-app.example", r.random() < .75
        else: mail, conv = f"{r.choice(['sam','ana','li','jo','max','kim'])}{i}@{r.choice(['mail','inbox','post'])}.example", r.random() < .062; n += 1; k += conv
        U.append([f"U{i:05}", t.isoformat(" ", "minutes"), mail, r.choice(["ads", "search", "friend"])])
        if conv: P.append([f"U{i:05}", (t + timedelta(days=r.randint(0, 13))).date(), "29.00"])
    return (ask("Tidepool (tidepool-app.example) sells a $29 app. The growth lead says more than 10% of people who signed up in September 2026 went on to buy, and wants to double the ad budget. What percentage of the people who signed up as potential customers bought?", "percent", "to two decimal places"), 100 * k / n, .04,
        {"signups.csv": table(["user", "signed_up", "email", "source"], U), "purchases.csv": table(["user", "date", "usd"], P)})

def runs():
    r = random.Random(62); TZ = ZoneInfo("Europe/Berlin"); rows = []; tot = 0
    for m in range(1, 9):
        t = D(2026, 10, 20, 6) + timedelta(minutes=r.randint(0, 600))
        while t < D(2026, 10, 30):
            e = t + timedelta(minutes=r.randint(500, 1500)); rows.append([f"K{m}", t.isoformat(" ", "minutes"), e.isoformat(" ", "minutes")])
            tot += (e.replace(tzinfo=TZ).timestamp() - t.replace(tzinfo=TZ).timestamp()) / 3600; t = e + timedelta(minutes=r.randint(60, 500))
            for q in (t,):
                if q.date() == D(2026, 10, 25).date() and q.hour in (2,): t += timedelta(hours=1)
    rows.sort(key=lambda x: x[1])
    return (ask("Our Berlin plant leases eight kilns by the hour of actual running time. The lessor's draft bill subtracts the start from the end of each run on the control-room wall clock. How many hours in total did the kilns actually run?", "hours", "to two decimal places"), tot, .05, {"kiln-runs.csv": table(["kiln", "started", "stopped"], rows)})

def tickets():
    r = random.Random(63); rows = []; dur = []; end = D(2026, 6, 30, 18)
    for i in range(1, 902):
        o = D(2026, 1, 5) + timedelta(minutes=r.randint(0, 100 * 1440)); x = r.expovariate(1 / 16) if r.random() < .5 else r.expovariate(1 / 95)
        c = o + timedelta(minutes=round(x * 1440)); dur.append(x); rows.append([f"T{i:04}", o.isoformat(" ", "minutes"), c.isoformat(" ", "minutes") if c <= end else ""])
    d = sorted((D.fromisoformat(b) - D.fromisoformat(a)).total_seconds() / 86400 if b else 1e9 for _, a, b in rows)
    return (ask("The support manager reports the median time it takes us to resolve a ticket, worked out from the resolved ones, and wants to promise it to customers. What is the median time to resolve for the tickets in this file (exported 2026-06-30 18:00)?", "days"), d[len(d) // 2], .15, {"tickets.csv": table(["ticket", "opened", "resolved"], rows)})

def bank():
    r = random.Random(64); rows = []; inc = 0; t = D(2026, 1, 1)
    for i in range(1100):
        t += timedelta(minutes=r.randint(30, 420)); x = r.random(); a = r.uniform(40, 900)
        if t >= D(2026, 7, 1): break
        if x < .5: a = round(a, 2); rows.append([t.date(), "Current", f"CARD SALES BATCH {i}", a]); inc += a
        elif x < .8: rows.append([t.date(), "Current", r.choice(["FLOUR SUPPLIES LTD", "CITY POWER", "WAGES", "RENT"]), -round(a, 2)])
        elif x < .86: a = round(a * 4, 2); rows += [[t.date(), "Current", "TFR TO RESERVE", -a], [t.date(), "Reserve", "TFR FROM CURRENT", a]]
        elif x < .91: a = round(a * 3, 2); rows += [[t.date(), "Reserve", "TFR TO CURRENT", -a], [t.date(), "Current", "TFR FROM RESERVE", a]]
        elif x < .94: rows.append([t.date(), "Current", "FLOUR SUPPLIES LTD REFUND", round(a / 3, 2)])
        elif x < .95: a = round(a / 4, 2); rows.append([t.date(), "Current", f"CARD SALES CHARGEBACK {i}", -a]); inc -= a
    rows.append([D(2026, 3, 9).date(), "Current", "LOAN ADVANCE NORTHBANK", 25000.0]); rows.append([D(2026, 5, 4).date(), "Current", "OWNER CAPITAL J REED", 8000.0]); rows.sort(key=lambda z: z[0])
    return (ask("The owner added up all the money coming into the bakery's two bank accounts from January to June 2026 and wants to use the total as turnover on a loan application. What was the bakery's actual turnover (sales, less sales reversed) for the period?", "in the statement currency", "to two decimal places"), inc, 1, {"statements.csv": table(["date", "account", "description", "amount"], rows)})

def quiet(make, edits, tol=None):
    """The same case with the explanations taken out, so the problem has to be noticed in the data."""
    def case():
        p, k, t, fs = make(); fs = dict(fs)
        for name, old, new in edits:
            assert old in fs[name], (name, old); fs[name] = fs[name].replace(old, new)
        return p, k, tol or t, fs
    return case

QUIET = {
 "U01": quiet(shop, [("metrics.md", " Staff test orders are not customer orders.", ""), ("metrics.md", ", which may deliver an event more than once", "")]),
 "U03": quiet(shifts, [("pay-policy.md", " Times in the sheet are local wall-clock times. A shift that ends before it starts on the clock ran past midnight. A correcting entry replaces the entry it names.", "")]),
 "U05": quiet(sensors, [("maintenance-log.md", "- 2026-06-04 00:00: south unit recalibrated against the wrong reference.\n- 2026-06-09: south unit checked against a lab thermometer: reads 2.5 C high. Corrected today.\n- Loggers sample more often in the afternoon. A failed read is stored as -999.\n", "- 2026-06-04: south unit serviced.\n- 2026-06-09: south unit checked against a lab thermometer and turned down by 2.5 C.\n"), ("maintenance-log.md", "- 2026-05-12: east unit swapped for a US-market spare.\n", "- 2026-05-12: east unit swapped for a spare.\n")], .1),
 "U06": quiet(retention, [("definitions.md", "- customers.csv is exported from the live system on 2026-04-01.\n", "")]),
 "U07": quiet(stock, [("README.md", " The export is not in time order.", ""), ("README.md", " Damaged returns are scrapped on arrival.", "")]),
 "U08": quiet(survey, [("survey-notes.md", " 0 means the question was skipped.", ""), ("survey-notes.md", " Small regions were sampled more heavily on purpose.", ""), ("survey-notes.md", "Form A ran 1 = very dissatisfied to 5 = very satisfied. Form B was printed with the scale the other way round (1 = very satisfied).", "Two printed forms were used, A and B. Form A ran 1 = very dissatisfied to 5 = very satisfied.")]),
 "U09": quiet(fleet_case, [("van-notes.txt", "their odometers are in miles.", "they joined the fleet in 2025."), ("van-notes.txt", "All vans were filled to full at their first and last stop in the log.\n", "")]),
 "U10": quiet(expenses, [("policy.md", " A second claim for the same night is a duplicate.", ""), ("policy.md", " When no rate was published that day, use the last one published before it.", "")], 15),
 "U11": quiet(sessions, [("notes.txt", "Logins are not case-sensitive. A person may be signed in on several devices at once. ", "")]),
}
CASES = {"H01": shop, "H02": abtest, "H03": shifts, "H04": invoice, "H05": sensors, "H06": retention, "H07": stock, "H08": survey, "H09": fleet_case, "H10": expenses, "H11": sessions, "H12": cloud, **QUIET, "N1": meters, "N2": parcels, "N3": stores, "N4": requests, "N5": pay, "V1": signups, "V2": runs, "V3": tickets, "V4": bank}
if __name__ == "__main__":
    for i, f in CASES.items(): p, k, t, fs = f(); print(i, f.__name__, round(k, 3), "+/-", t, {n: len(c.splitlines()) for n, c in fs.items()})
