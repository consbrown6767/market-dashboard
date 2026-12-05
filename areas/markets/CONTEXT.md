# Markets: Today, Options, Spreads, Events, economy gauges

## What it is
The market-data side: the home page (Today), options open interest and prices for the watchlist, relative-value
pairs (Spreads), Polymarket (Events) and economy gauges. For "why did the market move", start with Today's data,
then check headlines (`areas/news/CONTEXT.md`) and betting-market moves.

## Files
| Piece | Code | Job |
|---|---|---|
| Today tab (reads other tabs' records, decides nothing) | `dashboard/static/today.js`, `/api/today` | |
| Options collector: OCC open interest, Alpaca option snapshots, stock bars, backup | `collectors/options_collector.py` | `daily` 07:30/09:15, `snapshot` hourly in market hours, `bars` 17:15/20:15, `backup` 20:30 |
| Positioning: dealer gamma (SqueezeMetrics), CFTC | `collectors/positioning_collector.py` | `positioning` 07:45 weekdays, Fri 16:45 |
| Spreads | `collectors/spreads_collector.py`, pairs in `shared/pairs.json` | `spreads` market hours |
| Events (Polymarket) | `collectors/events_collector.py` | `events` hourly at :05 |
| Economy gauges (context only, **never a stock-timing signal**) | `collectors/macro_gauges.py` (FRED into `macro_series`, source `fred-gauges`) | `gauges` 09:12 |
| Daily phone update | `collectors/briefing.py` (see `areas/ops/`) | `briefing` 10:00 |
| Pages | `dashboard/static/app.js` (Options, Spreads, Events, Status), `layout.js` | |

**Two different files:** `shared/watchlist.json` (singular) = **the symbols collected**; edit, then `install.sh`.
`shared/watchlists.json` (plural) = **the owner's own named lists**, edited from the Options tab; changes nothing
that's collected. Is a symbol collected? `grep -w AMD shared/watchlist.json`, or rows in `stock_snapshots` today.

## Data
Official views only: `stock_snapshots`, `open_interest`, `option_quotes`. Also `daily_bars_adj`, `index_daily`,
`market_gamma`, `cftc_net`, `poly_events`, `poly_markets`, `poly_snapshots` (price = first outcome, "Yes"),
`macro_series` (`series`, `date`, `value`, `source`; for example the junk-bond spread `BAMLH0A0HYM2`, only from
2023-11 because FRED shares just three years), `econ_calendar` (`date`, `event`, `time_et`), `runs`. Backfill views: `option_bars_daily`, `stock_bars_daily`.

## Safe to change
Pages and panels (keep each `data-panel` id). The watchlist and pairs, when the owner asks.

## Rules
`_shared/data-rules.md` (official views, Alpaca 16-minute delay and rate limit). Status:
`~/MarketData/.venv/bin/python ~/MarketData/app/options_collector.py status`.

## Check your work
The tab in the browser; the job's `runs` row; no new console errors.

## Open items
More tabs (breadth, IPOs, geopolitics) are off the plan unless the owner revives them (roadmap: no new tabs
for new data sources).

**Ruled out:** ThetaData, Goldman prime-brokerage data, building inside World Monitor.
