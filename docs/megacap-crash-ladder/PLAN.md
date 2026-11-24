# Megacap crash ladder: the plan, fixed before any result

*Written 2026-11-24 at the owner's request. Committed before the backtest runs. Changes go at the bottom.*

## The rule (owner's)

1. **Trigger:** a company worth more than $500 billion closes **25% or more below its highest close of
   the past 30 calendar days.** One trade per stock at a time. A stock can trigger again only after its
   trade has closed and a new 30-day window shows a fresh 25% fall.
2. **Buy, at the next day's close:** an equal-dollar ladder of at-the-money calls, $250 each, with expiries
   about **1, 2, 3 and 6 months** out (30, 61, 91 and 182 calendar days).
3. **Sell everything** on the day after the stock first closes **15% above the entry price.** Any call
   that expires first is settled at what it's worth at expiry (stock price minus strike, or zero).
   Calls still alive after 182 days are gone by then: the 6-month leg sets the longest hold.
4. **Costs:** 1.5% of the option price on each buy and sell.

## How the calls are priced (the big caveat)

The free options history here only reaches about 45 days out, so the 2-, 3- and 6-month calls **can't be
priced from real trades.** All four legs are priced with the Black-Scholes formula:
- **volatility:** that stock's at-the-money implied volatility on the day (`direction_iv_daily`, from real
  option trades), the same for every expiry. **[assumed]** In a crash, short-dated options usually carry
  *higher* volatility than long-dated ones, so this probably **overprices** the long calls, at both
  purchase and sale. The effect on returns can go either way.
- **interest rate:** 4% a year **[assumed]**; no dividends **[assumed]** (all small for these stocks).
- **check:** the 1-month leg's modelled entry price is compared with real traded prices where both exist,
  and the gap is reported.

## Data and limits

- Market value: today's share count × the split-adjusted price (as in `correction-calls`).
- Volatility from Feb 2024; prices to Nov 23 2026. Events since mid-2026 are still open; they're valued at
  the last date by the model and flagged.
- **A first count found only 15 triggers since Jan 2024, several of them on the same few stocks (Tesla,
  Oracle, AMD, Micron, Intel, NVIDIA), and 7 in the last five months.** That's far too few to tell skill
  from luck. **Results will be reported as a list of cases, not as evidence.** There's no pass rule;
  nothing from this goes live without a larger test.

## Reported

Each case: stock, trigger date, entry and exit, days held, how it ended, each leg's return, the ladder's
return, and the stock's own return over the same days. Then totals, with the same done for each leg alone.

## Changes

(none yet)
