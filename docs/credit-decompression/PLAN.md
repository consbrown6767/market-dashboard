# Credit spread decompression: the plan, fixed before any result
Status: approved

*Written 2026-12-16 at the owner's request ("Wait sorry I want to test spread decompression"), replacing
`docs/credit-compression/`, which was never run. A first version (BAA − AAA) was approved and committed the same day,
then stopped by the owner before any result: "it should be signaling right now because spreads are widening right
now to the extreme similiar to 2007 and 2018". This version changes the spread. The owner
OK'd it on 2026-12-16 ("Ok go test"). **See Changes: there are two main tests, A and B.***

## The idea

A credit spread is the extra yield investors demand to lend to riskier companies. When spreads have been
unusually small and then start widening ("decompression"), lenders are getting nervous. The test: does that
come before a stock selloff?

## The signal

Checked at each month end, using the **Gilchrist-Zakrajšek (GZ) spread**: the Federal Reserve's average extra yield
on a broad set of US company bonds, junk included, over matching Treasuries. It's on when both are true:

1. **It was tight:** in at least one of the previous 12 months, the spread was in the lowest 20% of its past 10 years.
2. **It's now widening fast:** its 3-month change is above zero and in the largest 20% of 3-month changes over
   the past 10 years.

Each window is the 120 earlier months plus the current one. Signals start in January 1984.

## Two questions

1. **Does it warn? (the main test)** A **selloff** is the US market closing 10% or more below its month-end
   level at any point in the next 12 months. Compare how often that followed signal months and all other months.
2. **Does acting on it pay?** Move to T-bills when the signal comes on. Go back to stocks at the first month end
   where the spread's 3-month change is zero or below. Cost: 0.05% per switch.

**[assumed]** The owner gave the idea. Claude read "decompression" as widening *after a tight spell*, not any
widening, and chose every number and the choice of spread. They're fixed here and not tuned.

## Data

- **Spread:** the Fed's `ebp_csv.csv` (`gz_spread`), monthly, Jan 1973 to Nov 2026. The Fed posts each month's value
  some weeks later, and the measure was only invented around 2012. But it's built from bond prices that were public
  at the time, so the signal is dated to the month end. **A version acted on one month later is also reported.**
- **Stocks and T-bills:** French's US market total return and T-bill rate (`ff_daily`), to Sep 2026.
  Question 1 ends with the Sep 2025 signal, the last with a full 12 months after it.
- **Junk bonds:** the best-known spread (`BAMLH0A0HYM2`) is free only from late 2023, too short to test.
- **Second spread, information only:** the first version's BAA − AAA rule (lowest 10% and largest 20% of 20 years, from
  1940). It can't change the verdict.
- **Not fully fresh:** the owner named 2007 and 2018 as examples, and this spread was picked partly because it catches
  them. Those two can't count as evidence, so there's a separate check without them (below). The stock history has
  been used many times.

## How it's judged

- **Question 1 passes** if selloffs were more common after signal months in the full period, **and** in both
  1984-2004 and 2005-2025, **and** it still holds with the 2007-08 and 2018-20 signal periods taken out,
  **and** the full-period gap is unlikely to be luck (p < 0.05). Luck is measured by
  sliding the signal's whole history along the stock history, through every possible offset of at least 12 months.
- **Question 2 passes** if the rule ends with more money than buy and hold ($10,000 becomes...) over 1984 to
  Sep 2026 **and** over 2005 to Sep 2026. Less money with smaller crashes is "safer, not better".
- **The verdicts are reported separately.**
- **Also reported:** every signal with the worst fall that followed and how far stocks had already fallen when it
  fired; the selloffs that came with no warning; worst fall, yearly return and time out of stocks; the 10-month
  trend rule; and, for information only, the same table for fast widening without the "was tight" condition.
- **Nothing goes live from this.** A pass would need the owner's OK for a paper-record version.

## Known before running

- On the spread alone (no stock returns used), the signal was on in 40 of 515 months, in only **8 separate
  periods**: 1984-85, 1995, 1997-98, 2007-08, 2014-15, 2018-20, 2022 and 2025-26. **It's on now** (Oct and Nov 2026).
- Claude compared six cutoff sets by signal dates and count. This one gave the most periods (tied) and includes 2007,
  2018 and now. Stock history is well known, so the test isn't blind.

## Changes

- **2026-12-16, before any result:** the spread changed from BAA − AAA to the GZ spread, and the windows and cutoffs
  with it, after the owner pointed out that the signal should be on now. They were right: the junk spread went from 2.60 on
  Aug 28 to 3.91 on Dec 15, while BAA − AAA, which holds only investment-grade bonds, moved from 0.43 to 0.50 in 3
  months. The stopped command left no output, and no stock result was seen. The first version is in git (`f73d1e6`).
- **2026-12-16, with the owner's OK, before any result:** the owner spelled out the theory: "when aaa and bbb are
  decompressing a lot the market will suffer soon after". So AAA against BBB is no longer information only. There are
  two main tests, each with its own verdicts:
  - **Test A, the owner's AAA-BBB gap:** Moody's BAA − AAA under the rules approved in `f73d1e6`: lowest 10% of
    the past 20 years within the previous 12 months, and a 3-month widening in the largest 20% of the past 20 years. From April 1940,
    split at 1980. Moody's BAA is the long-history match for BBB.
  - **Test B, the Fed's GZ spread:** as written above.
  - Because there are two tests, each must reach **p < 0.025** instead of 0.05.
  - "Soon after" stays at 12 months for the verdict. 3 and 6 months are also reported, for information only.
