---
name: debt-snowball
description: Plan and calculate debt payoff using the Dave Ramsey Baby Steps and the debt snowball method. Use whenever the task involves paying off debt, ordering debts, calculating a monthly payment plan, estimating a debt-free date, working out an APR from a balance and interest charged, building or testing a debt payoff calculator or web app, or explaining Baby Steps 1 to 3. Trigger on "debt snowball", "Baby Steps", "Ramsey", "pay off my debt", "debt-free date", "APR from interest", or "where do I send my money this month".
---

# Debt Snowball and the Baby Steps

Help one household get out of debt using Dave Ramsey's Baby Steps, with clear numbers and clear instructions. The math must be exact and checkable.

## Important limits

- This is a budgeting tool and a method, not licensed financial advice. The app and any report should say so in one short line. The owner makes every money decision.
- Never ask for, store, or repeat account numbers, logins, SSNs, or card numbers. Nicknames for debts are enough ("Visa", "Truck loan").
- Real balances belong only in the owner's own web app on the home network. **Agents must not put real balances or debts into Paperclip tasks, comments, or memory.** Use made-up sample data for development and testing.
- Don't claim certainty about the future. The debt-free date is an estimate that assumes the payment stays the same and no new debt is added.

## The Baby Steps (as published by Ramsey Solutions)

1. **Save $1,000 for a starter emergency fund.**
2. **Pay off all debt except the house, using the debt snowball.**
3. **Save 3 to 6 months of expenses in a fully funded emergency fund.**
4. Invest 15% of household income for retirement.
5. Save for children's college.
6. Pay off the home early.
7. Build wealth and give.

This project covers Steps 1 to 3. Steps 4 to 7 can be added later. Ramsey advises pausing extra investing until Steps 1 to 3 are done. Verify the current wording on ramseysolutions.com if the task depends on it, because published amounts change.

## The debt snowball method

1. List every debt except the mortgage: credit cards, car loans, student loans, personal loans, medical bills, and so on.
2. Order them from the **smallest balance to the largest**, regardless of interest rate.
3. Pay the **minimum** on every debt.
4. Put every extra dollar on the smallest debt.
5. When a debt is paid off, add its payment to the next debt. The payment grows, like a snowball.
6. Repeat until all debts are gone.

Ordering by balance (not rate) is the Ramsey method. Allow an optional manual order, and optionally show how much extra interest the snowball costs compared with paying the highest rate first, so the owner can see the trade-off.

## Inputs the tool needs

For each debt: name, current balance, APR (or the data to estimate it, see below), whether the rate is variable, minimum payment, the due day of the month, and optionally a statement history (date, balance, interest charged, days).

Household inputs: total amount available each month for debts and the starter fund, current starter-fund balance, and the monthly expenses used for Step 3.

Validate: balances and payments are not negative, the monthly total is at least the sum of minimums, APR is between 0 and about 100, and any mortgage is excluded or clearly marked.

## Estimating APR from balance and interest charged

When the owner doesn't know the APR but knows the balance and the interest charged on the statement:

- Periodic rate = interest charged / balance
- **Monthly statements:** APR = periodic rate x 12
- **If the billing cycle length is known:** APR = periodic rate / days x 365

Example: $1,000 balance and $15 interest gives 1.5% per month, so 18.00% APR. With a 30-day cycle on the daily method it gives 18.25%.

Use the balance the interest was charged on (the average daily balance or the previous statement balance). If only the ending balance is available, label the result as approximate. Show the answer to two decimals and say it is an estimate, and let the owner overwrite it with the true APR from the statement.

## Finding the rate you are really paying now (variable rates)

Some debts have variable rates (many credit cards, HELOCs, some student and personal loans), so the rate on the original paperwork may be out of date. The app should work out the rate being charged **now** from the statements, and show how it has changed.

- Each debt can have a **statement history**: date, the balance interest was charged on, interest charged, and optionally the days in the cycle.
- For each statement, estimate the APR with the formula above. The **current APR is the most recent statement's estimate.**
- Show the history as a small table or line chart with the change from the previous statement. Flag the debt when the rate moved by about 0.25 points or more ("Rate changed from 18.00% to 20.40%").
- Let the owner mark a debt as **variable**. For a variable debt, the plan uses the current estimated APR and shows a note that it may change.
- Offer a **what-if**: "what if rates rise by N points" (default 2) for variable debts only, showing the new debt-free date and total interest next to the current plan.
- One statement shows only one data point. With a single statement, say that more statements are needed to see a trend.
- Let the owner overwrite the estimate with the true APR from the statement. An entered APR wins over an estimate, and it should show which one is in use.
- Remind the owner that an estimate can be off by a little because of the balance used, daily compounding, fees, or promotional rates. Interest that includes fees, or a promo balance on a different rate, can make the estimate look wrong.

`apr_trend()` and the `variable_apr_shift` option in `scripts/snowball.py` implement this and are tested.

## Estimating the debt-free date

Simulate month by month:

1. Add interest to each debt: balance x APR / 12.
2. Pay each minimum, capped at the balance.
3. If the starter fund is below $1,000, send leftover money to the fund first.
4. Send everything left to the first unpaid debt in the order, rolling over to the next debt once one is cleared.
5. Repeat until every balance is zero.

Report: months to debt-free, the estimated date, total interest paid, the payoff month for each debt, and **this month's instruction list** ("Send $X to Visa, minimum $Y to Truck loan"). Treat a plan that can't pay off within 100 years, or a payment lower than the minimums, as an error with a clear message.

A tested reference implementation is in `scripts/snowball.py` (Decimal math, stdlib only). The coder may import or port it exactly, and QA uses it as an independent check. Its built-in self-test (the `--test` option) must pass before the script is relied on.

## Money precision

Use Decimal or integer cents, never floating point for money. Round half up to the cent each month. Show dollars with two decimals.

## Output format

When producing a plan, show:
1. The step the household is on (1, 2, or 3) and why
2. The ordered debt list
3. This month's payments, per debt, with the total
4. Debt-free date, months remaining, and total interest
5. The current rate for each debt, whether it is an estimate or entered, and whether it recently changed
6. For variable debts, the what-if result
7. The assumptions used
8. The one-line reminder that this is a planning tool, not financial advice

## Later phases (not in scope yet)

Step 3 helper: months to reach 3 to 6 months of expenses at the same monthly amount (`months_to_save` in the script). Steps 4 to 7 can be added once the owner asks.
