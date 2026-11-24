# Megacap crash ladder: results

*Run once on 2026-11-24 by `PLAN.md` (committed first, no changes). Code: `collectors/crash_ladder.py`.
Output: `~/MarketData/crash_ladder/`. Research only. **15 cases: anecdotes, not evidence.***

## In one paragraph

Since January 2024 a $500B+ company fell 25% in 30 days 15 times, and 14 could be priced. **The call
ladder lost $1,010 in total on $1,000 per case; buying the stock on the same days made $347.** Fast
rebounds (Micron, AMD, Broadcom, NVIDIA in Aug 2024) paid 17% to 84% within days. Slow declines (Oracle
twice, Intel twice) lost 64% to 100%. On the 9 finished cases the ladder and the stock made about the
same (+$1,181 vs +$1,122), so the options added risk without adding return.

## Every case

| Stock | Bought | How it ended | Days | Stock | Ladder | 1m | 2m | 3m | 6m |
|---|---|---|---|---|---|---|---|---|---|
| NVDA | 2024-08-06 | up 15%, sold | 8 | +20% | **+84%** | +133% | +87% | +69% | +47% |
| AVGO | 2025-04-07 | up 15%, sold | 3 | +12% | +26% | +50% | +27% | +18% | +7% |
| ORCL | 2025-11-13 | all expired | 125 | −11% | **−100%** | −100% | −100% | −100% | −100% |
| ORCL | 2026-06-12 | still open | 113 | −38% | **−100%** | −100% | −100% | −100% | −100% |
| INTC | 2026-07-14 | up 15%, sold | 52 | +14% | **−65%** | −100% | −100% | −32% | −26% |
| MU | 2026-07-16 | up 15%, sold | 6 | +8% | +17% | +23% | +18% | +15% | +11% |
| MU | 2026-07-29 | up 15%, sold | 2 | +11% | +32% | +50% | +33% | +26% | +18% |
| AMD | 2026-07-30 | up 15%, sold | 36 | +27% | +17% | −100% | +83% | +56% | +30% |
| INTC | 2026-10-16 | still open | 26 | −34% | **−92%** | −100% | −99% | −93% | −76% |
| AMD | 2026-11-03 | up 15%, sold | 8 | +10% | +23% | +40% | +25% | +19% | +10% |
| MU | 2026-11-05 | up 15%, sold | 5 | +22% | **+84%** | +138% | +87% | +67% | +43% |
| NVDA | 2026-11-11 | still open | 8 | −5% | −14% | −37% | −14% | −6% | +3% |
| MU | 2026-11-17 | still open | 4 | −1% | −11% | −17% | −11% | −8% | −6% |
| AMD | 2026-11-23 | still open | 0 | 0% | −3% | −3% | −3% | −3% | −3% |
| TSLA | 2024-01-26 | not priced (no volatility data before Feb 2024) | | | | | | | |

## Totals ($1,000 per case)

| | All 14 | 9 finished |
|---|---|---|
| Ladder | **−$1,010** | +$1,181 |
| Stock instead | +$347 | +$1,122 |
| 1-month leg alone | −$1,244 | |
| 2-month leg alone | −$666 | |
| 3-month leg alone | −$712 | |
| 6-month leg alone | −$1,418 | |

## What it shows

- **The NVIDIA case you were thinking of:** the rule triggered on **Nov 10**, the day NVIDIA first hit
  −25%, and bought at $173.73, before the further fall to $125 and Monday's bounce to $165. It's down
  14%. A crash rule fires at the first threshold, not at the bottom.
- **The ladder spreads timing risk but doesn't remove it.** When a recovery took longer than a month
  (Intel, July), the short legs expired worthless even though the stock did get back up 15%.
- **When the stock never recovers** (Oracle twice), every leg goes to zero. Buying the stock loses only
  the size of the fall.
- **Nearly half the cases are from the last five months**, a period of big swings in chip stocks. A
  broader or longer sample could look very different.

## Caveats

- **The 2-, 3- and 6-month calls are priced with a formula, not from trades** (the free history only
  reaches about 45 days). It uses each stock's own short-dated volatility for every expiry, which probably
  overprices the long calls in a crash. Checked against real 1-month trades: the formula was within about
  ±25% of the real price, typically ±15%.
- Market values use today's share counts. Open cases are valued by the formula on Nov 23.
