# Credit spread decompression: results
Status: done: failed

*Run on 2026-12-16 by `PLAN.md` (committed first; the plan's changes were all made before any result). Code:
`collectors/credit_decompression.py`. Output: `~/MarketData/credit_decompression/`. Research only. **Verdict: failed, for
both the AAA-BBB gap and the Fed's spread.***

## In one paragraph

The owner's theory: when AAA and BBB spreads decompress a lot, the market suffers soon after. Selloffs (a 10% fall
within 12 months) **were more common after the signal: 43% of the time against 28%** in other months for AAA-BBB,
and 46% against 29% for the Fed's broader spread. But with only 11 and 8 separate signal periods, gaps that big
turn up by luck about 1 time in 7. The Fed version also failed before 2005, and without the owner's 2007 and 2018
examples its edge disappeared (29% against 29%). Selling on the signal made less money than holding.

## Does it warn?

| | Selloff within 12 months: after signal | After other months | Chance of luck (needed under 2.5%) |
|---|---|---|---|
| **A. AAA-BBB (Moody's), 1940-2025** | 43% | 28% | 14% |
| 1940-1979 | 46% | 24% | 14% |
| 1980-2025 | 39% | 31% | 35% |
| **B. Fed's GZ spread, 1984-2025** | 46% | 29% | 13% |
| 1984-2004 | 9% | 25% | wrong direction |
| 2005-2025 | 62% | 33% | 6% |
| Without 2007-08 and 2018-20 | 29% | 29% | no edge |

## Money ($10,000)

| Period | Sell on the signal | Buy and hold | 10-month trend | Time out of stocks |
|---|---|---|---|---|
| A: May 1940 to Sep 2026 | $70.0M (10.8%/yr), worst -50% | **$108.7M** (11.4%/yr), worst -50% | $39.1M (10.0%/yr), worst -27% | 8% |
| A: 1980 to Sep 2026 | $1.69M | **$2.18M** | $1.10M | 9% |
| B: Feb 1984 to Sep 2026 | $745k (10.6%/yr), worst -47% | **$1.15M** (11.8%/yr), worst -50% | $568k (9.9%/yr), worst -24% | 12% |
| B: 2005 to Sep 2026 | $82k | **$98k** | $72k | 17% |

By the plan's rule, A's money test is a fail and B's is "safer, not better" (by 3 points on the worst fall).

## Every signal period

"Worst next 12 months" is the lowest close against the first signal's month end.

| A: AAA-BBB | Worst next 12 months | | B: Fed's spread | Worst next 12 months |
|---|---|---|---|---|
| Jun 1951 | no fall | | Aug 1984 | -2% |
| Jul 1953 | -7% | | Nov 1995 | -2% |
| Jul 1956 | **-11%** | | Nov 1997 | -4% |
| Mar 1966 | **-17%** | | Jul 2007 | **-14%** (then -47% from Mar 2008) |
| Nov 1992 | 0% | | Nov 2014 | -8% |
| Oct 1998 | no fall | | Nov 2018 | **-15%** |
| Apr 2000 | **-25%** | | Jan 2022 | **-20%** |
| Sep 2014 | -6% | | Mar 2025 | **-11%** (bottom on Apr 8, days later) |
| May 2018 | **-13%** | | Oct 2026 | on now |
| Mar 2022 | **-21%** | | | |
| May 2025 | no fall | | | |

(B's Oct 2026 signal is less than a year after its Mar 2026 one, so the code counts it in the 2025-26 period.)

## What it shows

- **There may be something there, but this can't prove it.** The direction fits the theory, and 2000 and 2022
  were good calls. About half the signal periods had no 10% fall.
- **It misses most selloffs.** Of the falls of 10% or more from a record high, AAA-BBB had fired in the year before
  5 of 29, and the Fed's spread before 5 of 13. AAA-BBB gave no warning before 1973, 1987, 2007 or 2020.
- **Selling on it often meant selling late and missing the rebound.** In Oct 1998 stocks rose 18% while the rule was out.
- **"Soon after" didn't help:** over 3 and 6 months the gaps were smaller, and no less likely to be luck for AAA-BBB.

## Now (information only)

- The Fed's spread signal is **on** for Oct and Nov 2026 (0.88 in Aug, 1.08 in Nov). Moody's AAA-BBB signal is **off**
  (0.44 in Aug, 0.45 in Nov).
- ICE's daily BBB minus AAA gap has widened quickly, from 0.56 to 0.77 in 3 months (to Dec 15). It isn't wide by
  level: it was 0.95 in Apr 2025. That series is free only from Dec 2023.

## Caveats

- Claude chose the cutoffs. The Fed's spread and its cutoffs were picked partly because they catch 2007, 2018 and now.
- The Fed's spread is published weeks after the month ends. Acting a month later made it worse ($511k instead of $745k).
- Moody's bonds are long-dated and investment grade, and move slowly. A daily AAA-BBB series with a long history
  could behave differently, but none is free.
- **A lead, not a result:** *any* fast widening in the Fed's spread, tight beforehand or not, was followed by selloffs 40% of
  the time against 28% (luck: 3.6%). It was listed in advance as information only, and it's one of many numbers
  looked at here. Only future data could test it fairly.
