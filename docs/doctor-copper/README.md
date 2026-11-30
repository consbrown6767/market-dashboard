# Doctor Copper: results

*Run once on 2026-11-30 by `PLAN.md` (committed first, no changes). Code: `collectors/doctor_copper.py`.
Output: `~/MarketData/doctor_copper/`. Research only. **Verdict: fail.***

## In one paragraph

Selling stocks when copper fell hard while stocks were still near their highs **lost money against simply
holding the market**: $10,000 in 1970 became **$2.18M versus $4.03M**, with the **same worst fall (−50%)**. It
failed in 1970 to 1999 (the years this project hadn't looked at) and again in 2000 to 2026. Copper's big drops
mostly came *without* a stock fall: only 2 of 14 monthly sell signals were out of stocks while they fell. The
crashes the rule needed to dodge (2000-02, 2008, 2020) came when copper and stocks fell together, so the "stocks
haven't followed yet" condition was never true.

## Money ($10,000, monthly test)

| Period | Copper rule | Buy and hold | 10-month trend | Time out of stocks |
|---|---|---|---|---|
| 1970 to Sep 2026 | $2.18M (10.0%/yr), worst −50% | **$4.03M** (11.2%/yr), worst −50% | $2.47M (10.2%/yr), worst −24% | 7% |
| 1970 to 1999 | $265k (11.7%/yr) | **$453k** (13.7%/yr) | $292k (12.0%/yr) | 11% |
| 2000 to Sep 2026 | $82k (8.2%/yr) | **$89k** (8.5%/yr) | $84k (8.3%/yr) | 2% |

**Daily check (COMEX copper, Dec 2005 to Sep 2026):** $76.6k vs buy and hold $91.4k; worst fall −51% vs −55%.
16 sell signals; 4 saved money. The best two: Dec 2007 (stocks −10% while out) and Nov 2015 (−8%).

## Every monthly sell signal

| Sold | Back in | Stocks while out | Worst stock fall in next 6 months | Recession started within 12 months |
|---|---|---|---|---|
| Dec 1970 | Mar 1971 | +11.8% | none | |
| Oct 1976 | Jan 1977 | +3.1% | none | |
| May 1980 | Jul 1980 | +10.8% | none | |
| Oct 1983 | Feb 1984 | **−3.5%** | −3.5% | |
| Jun 1989 | Aug 1989 | +10.1% | none | |
| Dec 1989 | Mar 1990 | **−3.3%** | −7.2% | Jul 1990 |
| Nov 1992 | Jan 1993 | +2.9% | none | |
| May 1993 | Aug 1993 | +4.3% | none | |
| Oct 1993 | Jan 1994 | +3.3% | −3.7% | |
| Feb 1996 | May 1996 | +6.6% | −0.1% | |
| Jun 1996 | Nov 1996 | +11.1% | −5.5% | |
| Sep 1997 | Apr 1998 | +16.9% | −3.3% | |
| Jan 2007 | Apr 2007 | +3.4% | −1.6% | Dec 2007 |
| Jan 2015 | Apr 2015 | +5.6% | none | |

## What it shows

- **Copper falls hard much more often than stocks crash.** China's demand, mine supply, the dollar and
  speculators all move it, not just the economy. Most signals were false alarms, and each one sat out a
  few months of rising stocks.
- **When a real slowdown came, stocks fell at the same time.** In 2008 and 2020 copper and stocks crashed
  together, so there was no early warning to act on. The two signals ahead of recessions (Dec 1989,
  Jan 2007) were too early or too brief to help.
- **The 10-month trend rule did the "get out of crashes" job better:** half the worst fall, though it also
  made less than buy and hold.

## Caveats

- The cutoffs (worst 10%, within 5% of the high, back in when copper's 3-month change is positive) were put
  into numbers by Claude and fixed before the run; other numbers would give other answers, and trying many
  would be data mining.
- The World Bank and FRED copper series agree to within 0.2% in 2025 (12 months compared).
