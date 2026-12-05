# Forecasts: one-off events and the owner's journal

## What it is
Chances for dated events (leadership votes, Fed meetings, confirmations), written to the prediction ledger
before the event and scored against Polymarket's price at the same moment. Two kinds:
- **Claude's forecasts** (`"who": "claude"`, the default): the chance must come from a written rule and sources,
  **never from the market price** it's scored against.
- **The owner's forecast journal** (`"who": "owner"`): the owner's own number, logged as they give it. Never
  call the owner's forecast Claude's, or Claude's "ours".

## Files
- `collectors/event_forecast.py`, run by hand from the repo (no job, no `install.sh`).
- One JSON file per forecast in `docs/event-forecasts/` (the evidence, kept in git): `id`, `target`, `opens_at`,
  `resolves_at`, `who`, `p`, `method`, `sources`, `market.poly_market_id`.

## Commands (from the repo)
```
~/MarketData/.venv/bin/python collectors/event_forecast.py log docs/event-forecasts/<file>.json
~/MarketData/.venv/bin/python collectors/event_forecast.py due
~/MarketData/.venv/bin/python collectors/event_forecast.py resolve <prediction id> <1|0> "<source>"
```
`log` is refused once the event has started. The market baseline is the latest stored Polymarket price.

## Logging the owner's forecast
When the owner gives a chance and asks to log it, log it: copy the closest file in `docs/event-forecasts/` (the
`-owner.json` one), set `"who": "owner"`, `p`, and quote their words and the date in `method`. Ask only if the
event itself is unclear (which meeting, what counts as yes). Commit the JSON after logging.
- **Dates:** Fed meetings and CPI/jobs releases are in `econ_calendar` (`date`, `event`, `time_et`). `opens_at` is
  when the answer can start to be known (for a Fed decision, 2 pm ET on decision day); `resolves_at` a little later.
- **The market:** find the id with `SELECT id, question, end_date FROM poly_markets WHERE question LIKE '%Fed%January%'`,
  then note how well its question matches the target.

## Looking up odds
Polymarket: `poly_markets` / `poly_snapshots` first, then the public gamma API (`/markets/<id>`; `/events`
needs `Accept-Encoding: gzip`). Kalshi: `api.elections.kalshi.com/trade-api/v2/markets?event_ticker=...`
(prices in the `*_dollars` fields). Quote both with the time.

## Rules
Ledger rows are never edited (`_shared/limits.md`). **Resolve by hand**: when asked about results, run `due` first,
check the outcome from a reliable source, then `resolve`.

## Check your work
`due` lists it before resolution; the Scorecard tab shows it under Claude's forecasts or "Your forecast journal".

## Open items
- Senate Democratic leader (Dec 1 vote): Claude's 3% (prediction 93544) and the owner's 50% (94161), due
  2026-12-02. Resolve both.
