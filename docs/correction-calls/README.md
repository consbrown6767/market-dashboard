# Buying calls on corrections in the biggest stocks: results

*Run once on 2026-11-24 by the plan in `PLAN.md` (committed first, no changes). Code:
`collectors/correction_calls.py`. Trade list: `~/MarketData/correction_calls/trades.csv`. Research only.*

## In one paragraph

Over March 2024 to November 2026, the rule found 92 corrections in the 20 biggest stocks and traded 91.
On $1,000 per trade, the calls made **$18,854 in total**, against $5,640 for buying the stock on the same
days. That sounds good, but **all of it came from three trades.** Without them the rule lost money. Most
trades lost nearly everything: 41 of 91 lost 90% or more, and the median trade lost 75%. The average
gain isn't clearly above zero, so **it fails the plan's rule. Nothing goes to a live test.**

## The numbers

| | All 91 trades | Signals in 2024-2025 (59) | Signals in 2026 (32) |
|---|---|---|---|
| Trades that made money | 38% | 37% | 41% |
| Average trade, calls | **+20.7%** (95% range −14% to +58%) | +29.2% | +5.0% |
| Median trade, calls | **−74.8%** | −87.7% | −46.1% |
| Total profit, calls ($1,000 a trade) | $18,854 | $17,252 | $1,602 |
| Total profit, stock instead (same days) | $5,640 | $5,061 | $580 |
| SPY over the same days, average | +4.7% | +6.4% | +1.5% |
| Average days held | 71 | 80 | 54 |

**How trades ended:** 59 got back to the pre-correction high, 21 gave up after six months, and 11
were still open on Nov 17, 2026, valued at their last price.

**Where the money came from:**

| Trade | Held | Stock | Calls |
|---|---|---|---|
| Broadcom, Nov 2024 | 19 days | +51% | +685% |
| Oracle, Sep 2025 | 7 days | +37% | +647% |
| Oracle, Apr 2024 | 38 days | +22% | +622% |
| **These 3 together** | | | **+$19,543** |
| **The other 88** | | | **−$689** |

**By stock:** Oracle (+$12,974), Broadcom (+$10,311) and Apple (+$7,636) made money. NVIDIA, the stock
that inspired the idea, **lost $3,916 over 7 trades**. Amazon lost $3,565 and Alphabet $2,893.

## Why it works this way

- **Even when the stock recovers, the calls often don't.** A recovery that takes more than about a
  month means rolling into new calls. If the stock keeps falling first (NVIDIA from January to April
  2025, for example), each month's calls expire nearly worthless, and by the time the stock comes back
  there's almost nothing left to ride it. Only 59% of the trades that **did** get back to the old high
  made money on the calls.
- **The winners are fast, sharp rebounds** (a good earnings report within weeks), where the calls are
  worth 5 to 8 times what they cost. That pattern makes the result a lottery: a few huge wins carry
  everything, and which few you get is mostly luck.
- **The period flattered it:** 2024-2026 was a strong bull market for the biggest stocks. In a 2022, a
  2008 or a 2000, corrections in the biggest stocks often kept going for a year or more, which is
  exactly where this rule loses the whole stake again and again.

## Verdict against the plan

| Rule | Result |
|---|---|
| Average call trade above zero, with the 95% range above zero | **Fails:** −14% to +58% |
| Positive in both halves | Passes (+29% and +5%) |
| More profit than buying the stock instead | Passes ($18,854 vs $5,640) |

**Fails.** Two out of three, and the one it fails is the one that separates skill from luck.

## Ideas this suggests (not tested; each would need its own plan)

- **Longer-dated calls** (6 to 12 months) would avoid the monthly rolls that ate most trades. The free
  options history here only reaches about 49 days out, so this can't be tested with the data we have.
- **Buying the stock instead** is the plain version. It made $5,640, but over the same days SPY did
  almost as well (+4.7% vs +6.2% a trade), so the dip-buying itself added little.
