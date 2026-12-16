# Credit spread decompression: the plan, fixed before any result
Status: approved

*Written 2026-12-16 at the owner's request ("Wait sorry I want to test spread decompression"), replacing
`docs/credit-compression/`, which was never run. The owner OK'd these rules on 2026-12-16 ("Yeah run it").
Committed before the backtest runs. Changes go at the bottom.*

## The idea

A credit spread is the extra yield investors demand to lend to riskier companies. When spreads have been
unusually small and then start widening ("decompression"), lenders are getting nervous. The test: does that
come before a stock selloff?

## The signal

Checked at each month end, using the gap between Moody's BAA and AAA corporate bond yields. It's on when both are true:

1. **It was tight:** in at least one of the previous 12 months, the gap was in the lowest 10% of its past 20 years.
2. **It's now widening fast:** its 3-month change is above zero and in the largest 20% of 3-month changes over
   the past 20 years.

Each window is the 240 earlier months plus the current one. Signals start in April 1940.

## Two questions

1. **Does it warn? (the main test)** A **selloff** is the US market closing 10% or more below its month-end
   level at any point in the next 12 months. Compare how often that followed signal months and all other months.
2. **Does acting on it pay?** Move to T-bills when the signal comes on. Go back to stocks at the first month end
   where the gap's 3-month change is zero or below. Cost: 0.05% per switch.

**[assumed]** The owner gave the idea. Claude read "decompression" as widening *after a tight spell*, not any
widening, and chose every number and the choice of spread. They're fixed here and not tuned.

## Data

- **Spread:** FRED `BAA` and `AAA`, monthly averages, 1919 to now. A monthly average is known at the month's end.
- **Stocks and T-bills:** French's US market total return and T-bill rate (`ff_daily`), to Sep 2026.
  Question 1 ends with the Sep 2025 signal, the last with a full 12 months after it.
- **Junk bonds:** the best-known spread (`BAMLH0A0HYM2`) is free only from Dec 2023, too short to test.
- **Second spread, information only:** BAA minus the 10-year Treasury (`BAA10Y`, from 1986), same rule with
  10-year windows. It can't change the verdict.
- **Not fully fresh:** the macro-timing study used the *level* of BAA − AAA among 14 inputs to predict the next
  month's return (1947-2025), and it didn't help on its own. Widening, selloffs and a 12-month view are new. The
  stock history itself has been used many times.

## How it's judged

- **Question 1 passes** if selloffs were more common after signal months in the full period, **and** in both
  1940-1979 and 1980-2025, **and** the full-period gap is unlikely to be luck (p < 0.05). Luck is measured by
  sliding the signal's whole history along the stock history, through every possible offset of at least 12 months.
- **Question 2 passes** if the rule ends with more money than buy and hold ($10,000 becomes...) over 1940 to
  Sep 2026 **and** over 1980 to Sep 2026. Less money with smaller crashes is "safer, not better".
- **The verdicts are reported separately.**
- **Also reported:** every signal with the worst fall that followed and how far stocks had already fallen when it
  fired; the selloffs that came with no warning; worst fall, yearly return and time out of stocks; the 10-month
  trend rule; and, for information only, the same table for fast widening without the "was tight" condition.
- **Nothing goes live from this.** A pass would need the owner's OK for a paper-record version.

## Known before running

- On the spread alone (no stock returns used), the signal was on in 49 of 1,040 months, in **11 separate
  periods**: 1951, 1953, 1956-57, 1966, 1992-93, 1998, 2000, 2014-15, 2018, 2022 and 2025. It's off now.
- Claude compared a few cutoffs by **how many signals** they gave. 10% was kept from the first plan; the 20% was
  chosen because 10% left only 6 periods. The dates were visible and stock history is well known, so the test
  isn't blind: 2000 and 2022 sit near known selloffs, and the signal was not on ahead of 2008 or 2020.

## Changes

(none yet)
