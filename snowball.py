#!/usr/bin/env python3
"""Reference debt snowball and APR calculator (Decimal math, stdlib only).

Used two ways:
  1. The coder can import it or port it exactly.
  2. QA uses it as an independent oracle to check the web app's numbers.

Run the self-tests:  python3 snowball.py --test
Run a JSON plan:     python3 snowball.py plan.json
"""
import json
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext

getcontext().prec = 28
CENT = Decimal("0.01")
MAX_MONTHS = 1200  # 100 years: treat anything longer as "never"


def D(x):
    return Decimal(str(x))


def money(x):
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------- APR from balance and interest charged ----------
def apr_from_interest(balance, interest_charged, days_in_cycle=None):
    """Estimate APR (percent) from the balance interest was charged on and the
    interest charged for one billing cycle.

    balance: the balance the interest was charged on (average daily balance or
             previous statement balance). If only the ending balance is known the
             result is approximate.
    days_in_cycle: if given, uses a daily rate x 365. If omitted, assumes a
             monthly cycle and multiplies the periodic rate by 12.
    """
    balance, interest_charged = D(balance), D(interest_charged)
    if balance <= 0:
        raise ValueError("balance must be greater than 0")
    if interest_charged < 0:
        raise ValueError("interest must not be negative")
    periodic = interest_charged / balance
    if days_in_cycle:
        days = D(days_in_cycle)
        if days <= 0:
            raise ValueError("days_in_cycle must be greater than 0")
        return (periodic / days * 365 * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return (periodic * 12 * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)



def apr_trend(entries):
    """Track what rate is really being charged over time (for variable-rate debts).

    entries: list of {"date": "YYYY-MM-DD", "balance", "interest", "days" (optional)}
        one per statement. balance is the balance the interest was charged on.
    Returns a list, oldest first, each with the estimated apr and the change from
    the previous statement, plus a summary with the current (latest) APR.
    """
    rows = sorted(entries, key=lambda e: e["date"])
    out, prev = [], None
    for e in rows:
        apr = apr_from_interest(e["balance"], e["interest"], e.get("days"))
        out.append({"date": e["date"], "apr": apr,
                    "change": None if prev is None else (apr - prev).quantize(Decimal("0.01"))})
        prev = apr
    if not out:
        return {"history": [], "current": None, "changed_recently": False, "warnings": ["no statements entered"]}
    changed = len(out) > 1 and abs(out[-1]["change"]) >= Decimal("0.25")
    warnings = []
    if len(out) == 1:
        warnings.append("only one statement: enter more to see whether the rate is changing")
    return {"history": out, "current": out[-1]["apr"], "changed_recently": changed, "warnings": warnings}

# ---------- Snowball simulation ----------
def snowball(debts, monthly_total, start=None, starter_fund_now=0, starter_fund_target=1000,
             order=None, variable_apr_shift=0):
    """Simulate the debt snowball.

    debts: list of {"name", "balance", "apr" (percent), "min_payment"}
    monthly_total: total dollars available each month for debts + starter fund.
        Must be >= the sum of minimum payments.
    starter_fund_now / target: Baby Step 1. While the fund is below target,
        all money above the minimums goes to the fund first.
    order: optional list of names to override the default smallest-balance-first.
    variable_apr_shift: what-if, in percentage points, added to the APR of debts
        marked "variable": true (for example 2 means rates rise by 2 points).
    Returns a dict with months, debt_free_date, total_interest, payoff schedule,
    this_month (where to send money now), and warnings.
    """
    start = start or date.today()
    monthly_total = money(monthly_total)
    items = []
    for d in debts:
        items.append({
            "name": d["name"],
            "balance": money(d["balance"]),
            "rate": (D(d["apr"]) + (D(variable_apr_shift) if d.get("variable") else 0)) / 100 / 12,
            "min": money(d["min_payment"]),
            "start_balance": money(d["balance"]),
        })
    if order:
        pos = {n: i for i, n in enumerate(order)}
        items.sort(key=lambda x: pos.get(x["name"], len(pos)))
    else:
        items.sort(key=lambda x: (x["balance"], x["name"]))  # smallest balance first

    warnings = []
    total_min = sum((i["min"] for i in items), Decimal(0))
    if monthly_total < total_min:
        warnings.append("monthly_total is below the sum of minimum payments")
        return {"months": None, "debt_free_date": None, "total_interest": None,
                "payoffs": [], "this_month": [], "warnings": warnings}

    fund = money(starter_fund_now)
    target = money(starter_fund_target)
    total_interest = Decimal(0)
    payoffs = []
    this_month = None
    month = 0

    while any(i["balance"] > 0 for i in items) and month < MAX_MONTHS:
        month += 1
        # 1. interest accrues
        for i in items:
            if i["balance"] > 0:
                interest = money(i["balance"] * i["rate"])
                i["balance"] += interest
                total_interest += interest
        # 2. minimums
        plan = {i["name"]: Decimal(0) for i in items}
        available = monthly_total
        for i in items:
            if i["balance"] > 0:
                pay = min(i["min"], i["balance"])
                plan[i["name"]] += pay
                i["balance"] -= pay
                available -= pay
        # 3. Baby Step 1: starter fund before the snowball
        fund_add = Decimal(0)
        if fund < target and available > 0:
            fund_add = min(available, target - fund)
            fund += fund_add
            available -= fund_add
        # 4. extra goes to the first unpaid debt, then rolls to the next
        for i in items:
            if available <= 0:
                break
            if i["balance"] > 0:
                pay = min(available, i["balance"])
                plan[i["name"]] += pay
                i["balance"] -= pay
                available -= pay
        for i in items:
            if i["balance"] == 0 and not any(p["name"] == i["name"] for p in payoffs):
                payoffs.append({"name": i["name"], "month": month})
        if month == 1:
            this_month = [{"name": n, "pay": str(money(v))} for n, v in plan.items() if v > 0]
            if fund_add > 0:
                this_month.append({"name": "Starter emergency fund", "pay": str(money(fund_add))})

    if any(i["balance"] > 0 for i in items):
        warnings.append("not paid off within %d months; increase monthly_total" % MAX_MONTHS)
        return {"months": None, "debt_free_date": None, "total_interest": str(money(total_interest)),
                "payoffs": payoffs, "this_month": this_month or [], "warnings": warnings}

    y, m = start.year, start.month + month
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    free = date(y, m, 1)
    for p in payoffs:
        yy, mm = start.year, start.month + p["month"]
        yy += (mm - 1) // 12
        mm = (mm - 1) % 12 + 1
        p["date"] = date(yy, mm, 1).isoformat()
    return {"months": month, "debt_free_date": free.isoformat(),
            "total_interest": str(money(total_interest)), "payoffs": payoffs,
            "this_month": this_month or [], "warnings": warnings}


def months_to_save(target, monthly, now=0):
    """Baby Step 3 helper: months to reach an emergency-fund target."""
    target, monthly, now = D(target), D(monthly), D(now)
    if monthly <= 0:
        return None
    left = max(Decimal(0), target - now)
    return int((left / monthly).to_integral_value(rounding="ROUND_CEILING"))


# ---------- Self tests ----------
def _tests():
    # APR: monthly basis
    assert apr_from_interest(1000, 15) == Decimal("18.00")
    # APR: daily basis, 30 day cycle
    assert apr_from_interest(1000, 15, 30) == Decimal("18.25")
    # Single debt: 1000 at 12% APR, 100/month -> 11 months (closed form 10.59)
    r = snowball([{"name": "A", "balance": 1000, "apr": 12, "min_payment": 100}], 100,
                 start=date(2027, 1, 1), starter_fund_now=1000)
    assert r["months"] == 11, r
    # Snowball order and rollover: smaller balance is paid first, then its money rolls.
    r = snowball([
        {"name": "Big", "balance": 2000, "apr": 10, "min_payment": 50},
        {"name": "Small", "balance": 300, "apr": 25, "min_payment": 25},
    ], 300, start=date(2027, 1, 1), starter_fund_now=1000)
    assert r["payoffs"][0]["name"] == "Small", r
    assert r["this_month"][0]["name"] == "Small" or r["this_month"][1]["name"] == "Small"
    # Starter fund first: with 0 saved and 300 spare after minimums, 300 goes to the fund.
    r = snowball([{"name": "A", "balance": 5000, "apr": 15, "min_payment": 100}], 400,
                 start=date(2027, 1, 1), starter_fund_now=0)
    assert {"name": "Starter emergency fund", "pay": "300.00"} in r["this_month"], r
    # Payment below minimums is rejected
    r = snowball([{"name": "A", "balance": 500, "apr": 20, "min_payment": 100}], 50)
    assert r["months"] is None and r["warnings"]
    # Payment that never covers interest does not loop forever
    r = snowball([{"name": "A", "balance": 100000, "apr": 24, "min_payment": 100}], 100,
                 starter_fund_now=1000)
    assert r["months"] is None and r["warnings"]
    assert months_to_save(12000, 1000, 2000) == 10
    # Variable rate tracking: rate rose from 18.00% to 20.40%
    t = apr_trend([
        {"date": "2027-02-01", "balance": 1000, "interest": 17},
        {"date": "2027-01-01", "balance": 1000, "interest": 15},
    ])
    assert t["history"][0]["apr"] == Decimal("18.00") and t["current"] == Decimal("20.40"), t
    assert t["history"][1]["change"] == Decimal("2.40") and t["changed_recently"] is True
    assert apr_trend([])["current"] is None
    # What-if: a 2 point rise on a variable debt costs more interest; fixed debts are unchanged
    base = snowball([{"name": "V", "balance": 3000, "apr": 18, "min_payment": 90, "variable": True}],
                    200, start=date(2027, 1, 1), starter_fund_now=1000)
    up = snowball([{"name": "V", "balance": 3000, "apr": 18, "min_payment": 90, "variable": True}],
                  200, start=date(2027, 1, 1), starter_fund_now=1000, variable_apr_shift=2)
    assert Decimal(up["total_interest"]) > Decimal(base["total_interest"])
    fixed = snowball([{"name": "F", "balance": 3000, "apr": 18, "min_payment": 90}],
                     200, start=date(2027, 1, 1), starter_fund_now=1000, variable_apr_shift=2)
    assert fixed["total_interest"] == base["total_interest"]
    print("all tests passed")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        _tests()
    elif len(sys.argv) > 1:
        plan = json.load(open(sys.argv[1]))
        print(json.dumps(snowball(**plan, start=date.today()), indent=2, default=str))
    else:
        print(__doc__)
