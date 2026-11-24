# NVIDIA: 20%-out-of-the-money calls bought on every big-drop day

*A question from the owner, 2026-11-24, not a strategy to run. Code: `collectors/nvda_otm_calls.py`.
Trade list: `~/MarketData/nvda_otm_calls/trades.csv`. Real traded prices only.*

**Rule:** every day NVIDIA closes 20% or more below its close 20 trading days earlier, buy $100 of the call
whose strike is closest to 20% above the stock price, expiring about 30 days out, at the next day's average
traded price plus 3%. Hold to expiry. Calls not yet expired are valued at their Nov 24, 2026 traded price.

**Result:** only 14 signal days since Feb 2024, in two episodes. $1,400 in, worth $905: **−$495 (−35%)**.

| Episode | Buys | Outcome |
|---|---|---|
| Aug 5-7, 2024 | 3 | All expired worthless: NVIDIA bounced but stayed below the 119-126 strikes by Sep 6 |
| Nov 5-20, 2026 | 11 | Still open. Calls bought Nov 5-16 (strikes 187-225) worth 6-66% of cost; Nov 17-19 buys up 41%, 72% and **236%** (Friday's $150 strike); the Nov 23 buy, made after the bounce, down 60% |

Only the calls bought in the last two or three days before the low made money. The far-out strikes bought
earlier in the slide need NVIDIA back above $187-225 within weeks. Options history before Feb 2024 isn't
available, so earlier crashes (2018, 2020, 2022) aren't covered.

## Follow-up: sell at +20% or −20% (`nvda_otm_calls.py --bracket 0.2`)

Same buys, but each call is sold as soon as it's 20% up or 20% down from its price (checked from the day
after buying, using each day's high and low). A gap past either level fills at the day's open. If both
levels were touched the same day, the stop is assumed to come first. 3% cost on each side.

**Result: $1,400 in, $1,431 out: +$31 (+2%).** 10 of 14 hit the stop and lost 25% to 67% (gaps through the
stop made it worse than −20%). 4 hit the target. **One trade made everything:** Friday's $150 strike
(bought at $3.71) gapped to $19.35 at Monday's open, +406%. Without it, the other 13 lost $375. The
Aug 2024 buys lost less than holding to expiry (−$41 instead of −$300), because the stops cut them early.
