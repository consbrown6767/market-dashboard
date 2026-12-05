# Testing standards (every backtest and model)

*The owner set these after catching errors in Nov 2026 (a wrong yardstick, future data used to score 2024,
leverage hidden in a "SPY + long-short" result, unreadable tables).*

## Before running

- **Write the plan first** (`docs/<study>/PLAN.md`, from `_templates/study/01_plan.md`): the rule, the data, the
  yardstick and what counts as a pass. Get the owner's OK and **commit it before any result is seen**.
  Later changes go at the bottom, dated, with the reason.
- **Fix the numbers in advance.** Cutoffs are put into numbers once and not tuned. Trying many would be data mining.
- **Use fresh data where possible:** years after an idea was published, years this project hasn't looked at
  (the 100 years of French data before 2000), or other markets. Don't rerun backtests on data already looked
  at (the roadmap's rule). Several "vaults" are already used up: see each study's write-up.

## Honest inputs

- **No future data.** Each decision uses only what was known at that moment. Examples: SqueezeMetrics GEX for
  day D is known after D's close; CFTC rows only from `available_date`; a monthly average is known on the month's
  last trading day. Trade at the next possible close.
- **Costs:** 0.05% per switch unless the plan says otherwise.
- **Leverage stated plainly**, never hidden inside a combined result.

## Judging

- **Yardstick: buy and hold of the market (SPY or the French US market), in dollars:** "$10,000 becomes...".
  Not equal weight, not peers.
- **Pass** only by the plan's rule. Less money with smaller crashes is **"safer, not better"**, not a pass.
- Report the worst fall, the yearly return, time out of the market and every signal where it's few enough.
- **Nothing goes live from a backtest** without the owner's OK. Live tests log through `collectors/ledger.py`
  next to a simple baseline.

## Reporting

- Short plain-English tables, answer first. One paragraph says what happened and why.
- Say the caveats: who chose the numbers, what other numbers might do, data gaps.
