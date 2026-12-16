# Credit spread compression: the plan, fixed before any result
Status: planned

*Written 2026-12-16 at the owner's request ("Test credit spread compression as an indicator of a sell off to
come"). The owner OK'd these rules on 2026-12-16 ("yeah run it with those rules").
Committed before the backtest runs. Changes go at the bottom.*

## The idea

A credit spread is the extra yield investors demand to lend to riskier companies. When it's unusually small
("compressed"), investors are relaxed about risk. The test: are stock selloffs more likely after that?

## The signal

Checked at each month end: the gap between Moody's BAA and AAA corporate bond yields is in the **lowest 10% of
its own past 20 years** (the 240 earlier months plus the current one). Signals start in January 1939.

## Two questions

1. **Does it warn? (the main test)** A **selloff** is the US market closing 10% or more below its month-end
   level at any point in the next 12 months. Compare how often that followed compressed months and all other
   months.
2. **Does acting on it pay?** Hold T-bills in the month after each compressed month end, and stocks otherwise.
   Cost: 0.05% per switch.

**[assumed]** The owner gave the idea. Claude chose every number (10%, 20 years, the 10% fall, 12 months) and the
choice of spread. They're fixed here and not tuned.

## Data

- **Spread:** FRED `BAA` and `AAA`, monthly averages, 1919 to now. A monthly average is known at the month's end.
- **Stocks and T-bills:** French's US market total return and T-bill rate (`ff_daily`), to Sep 2026.
  Question 1 ends with the Sep 2025 signal, the last with a full 12 months after it.
- **Junk bonds:** the best-known spread (`BAMLH0A0HYM2`) is free only from Dec 2023, too short to test.
- **Second spread, information only:** BAA minus the 10-year Treasury (`BAA10Y`, from 1986), lowest 10% of
  its past 10 years, signals from 1996. It can't change the verdict.
- **Not fully fresh:** the macro-timing study used BAA − AAA among 14 inputs to predict the next month's return
  (1947-2025), and it didn't help on its own. Not looked at before: the compressed end, selloffs, and a
  12-month view. The stock history itself has been used many times.

## How it's judged

- **Question 1 passes** if selloffs were more common after compressed months in the full period, **and** in
  both 1939-1979 and 1980-2025, **and** the full-period gap is unlikely to be luck (p < 0.05). Luck is measured
  by sliding the signal's whole history along the stock history, through every possible offset of at least
  12 months. That respects the fact that compressed months come in long runs.
- **Question 2 passes** if the rule ends with more money than buy and hold ($10,000 becomes...) over 1939 to
  Sep 2026 **and** over 1980 to Sep 2026. Less money with smaller crashes is "safer, not better".
- **The verdicts are reported separately.** A real warning sign can still be a losing trading rule.
- **Also reported:** every compressed period with the worst fall that followed; the selloffs that came with no
  warning; worst fall, yearly return and time out of stocks; the 10-month trend rule for comparison.
- **Nothing goes live from this.** A pass would need the owner's OK for a paper-record version.

## Known before running

- On the spread alone (no stock returns used), the signal was on in 216 of 1,055 months, but in only **10
  separate periods**. That's few, so only a strong effect could pass.
- The dates of those periods were seen while checking this, and stock history is well known to Claude, so the
  test isn't fully blind. The signal is also on now (Nov 2026).

## Changes

- **2026-12-16: set aside before any result was seen.** The owner stopped it to test the opposite, spread
  *de*compression, instead (`docs/credit-decompression/`). This test was never run.
