# Doctor Copper: the plan, fixed before any result

*Written 2026-11-30 at the owner's request ("sell when copper dips a lot before stocks follow"). The owner
OK'd these rules on 2026-11-30. Committed before the backtest runs. Changes go at the bottom.*

## The idea

Copper is used in nearly everything that gets built, so its price is said to sense a slowdown before the
stock market does ("Doctor Copper"). The test: when copper falls hard while stocks are still near their
highs, move to T-bills, and come back once copper recovers.

## The rule

Checked at each month end, acted on for the next month:

1. **Sell (move to T-bills)** when both of these are true:
   - **Copper fell a lot:** its 3-month change is in the worst 10% of all 3-month changes from 1960 up to that
     month. Only past months count, so the cutoff moves over time. At least 10 years of history are needed
     first, so signals start in 1970.
   - **Stocks haven't followed yet:** the US market is within 5% of its highest month-end in the past 12 months.
2. **Buy back** at the first month end where copper's 3-month change is above zero.
3. **While out:** earn the T-bill rate. **Cost:** 0.05% on each switch (the same as the other timing studies).

**[assumed]** The 10% cutoff, the 5% margin, the 3-month window and the buy-back rule are the owner's idea
put into numbers by Claude. They are fixed here and not tuned.

## Data

- **Copper:** World Bank monthly average price (LME, $/tonne) from Jan 1960 to Dec 2025, then FRED's
  `PCOPPUSDM` (IMF, the same LME average) for 2026. Their overlap in 2025 is compared and the gap reported.
- **Timing:** a monthly average is known on the month's last trading day, because daily LME prices were
  public. So the signal at a month end uses that month's average, and the position applies to the next month.
- **Stocks:** French's US market total return and T-bill rate (`ff_daily`, the same series as the
  classic-strategies study), from 1960 to Sep 2026.
- **Daily check, 2000 to 2026:** COMEX copper futures (Yahoo `HG=F`) and the same market data, using the same
  rule on daily data: a 63-trading-day change, a 252-day high, and trading at the next day's close. Signals
  start in 2005, after 5 years of history.

## How it's judged

- **The yardstick is buy and hold of the US market in dollars** ($10,000 becomes...). The 10-month trend rule
  is shown as a second comparison.
- **Pass:** the rule ends with **more money than buy and hold over 1970 to 2026, AND over 1970 to 1999**.
  1970 to 1999 has not been looked at in this project with copper; 2000 to 2026 has been seen many times
  for stocks. A rule that loses money but has smaller crashes is reported as **"safer, not better"**, not
  as a pass.
- **Also reported:** every sell signal (date, how far stocks then fell within 6 months, and whether it
  came before a recession that the NBER later dated), time spent out of the market, the worst fall, and
  the yearly return.
- **Nothing goes live from this.** A pass would need the owner's OK for a paper-record version.

## Changes

(none yet)
