# Buying calls on corrections in the biggest stocks: the plan, fixed before any result

*Written 2026-11-24 at the owner's request ("buy every correction with calls, only top-20 stocks by
market cap, hold until it's back to where it was before the correction"). Committed before the
backtest is run. Changes go at the bottom and don't count.*

## The rule

1. **Universe:** each day, the 20 largest S&P 500 companies by market value.
2. **Correction:** a stock in that top 20 closes **10% or more below its highest close of the previous
   63 trading days** (about 3 months). That earlier high is the "pre-correction level" H. One trade per
   correction: the stock can't trigger again until it has closed back at H or above.
3. **Buy:** on the next trading day, a call option on that stock: the expiry closest to 40 days away
   (25 to 49 days allowed) and the strike closest to the stock's price (at the money). Price paid: that
   day's average traded price of the option (its VWAP), plus 1.5% for the bid-ask cost.
4. **Hold until the stock is back at H.** On the first close at or above H, the call is sold on the next
   trading day at that day's average traded price, minus 1.5%.
   - *Interpretation, written down now:* "until the call is worth what it was before the correction" is
     read as "until the stock is back where it was before the correction". The call bought after the
     drop is a different contract from any call before it, so the stock's own level is the only clean
     yardstick.
5. **Roll:** the options data only goes out about 49 days, so a call with 7 or fewer days left is sold
   and the money goes into a new ~40-day at-the-money call on the same stock, with the same costs.
6. **Give up after 6 months** (126 trading days): sell whatever is held.
7. **Size:** $1,000 of calls per correction. Trades are independent; there's no shared account.

## Data

- **Options:** daily trade bars for S&P 500 options from Alpaca (`option_bars_daily`), Feb 2024 to Nov 17
  2026. Days with no trade in a held contract use its last traded price.
- **Stocks:** split-adjusted closes (`stock_bars_split_adj`) for corrections and H; unadjusted prices
  (`stock_bars_daily`) for picking strikes, since strikes aren't split-adjusted.
- **Market value:** today's share count (from Yahoo, all share classes) × the split-adjusted price on
  each day. That ignores buybacks and issuance between then and now, a small error for ranking the top 20.
- **Signals possible from:** about mid-March 2024 (the 63-day high needs history from Dec 2023).
  Trades still open on Nov 17 2026 are valued at their last price and flagged.

## Compared with

1. **The same trades with the stock instead of calls:** buy $1,000 of the stock at the same moment,
   sell at the same moment.
2. **SPY over the same days**, to see how much was just the market moving.

## Reported

Number of trades, how many hit H vs. gave up vs. still open, the share that made money, the average and
median return per trade, total profit on $1,000 a trade, the worst trade, and the average days held.
Plus the same for the stock-only version. A bootstrap 95% range for the average call trade.

## Worth a live paper test only if

- the average call trade made money after costs, with the bootstrap range above zero, **and**
- it made money in both halves (signals in 2024-2025, and in 2026), **and**
- it beat the stock-only version on total profit per dollar risked.

## Honest limits, written now

- **About 2.7 years and probably a few dozen corrections.** 2024-2026 was a strong bull market for the
  biggest stocks, so most corrections recovered. A rule that buys dips looks best in exactly that kind of
  market. It says little about a 2000 or 2008, when the biggest stocks fell 50-80% and took years to come back.
- **The idea came after watching NVIDIA bounce 31% on Nov 23**, a case outside this data. That makes it
  easy to like the rule for the wrong reason.
- Calls magnify both directions: a correction that keeps going can lose most of the $1,000.
- Option prices come from trades, not quotes, and the 1.5% cost is an estimate for these very liquid
  options.

## Changes

(none yet)
