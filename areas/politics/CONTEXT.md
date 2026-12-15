# Politics: the political game machine (2028)

## What it is
Treats the 2028 race as a turn-based game, with raw model, market and blended odds side by side. Research only:
it places no bets.

## Files
- **Read `politics/HANDOFF.md` first** (commands, what's built, what needs the owner); design in `politics/PLAN.md`.
- Code and inputs: `politics/` (edits need `install.sh`). Running copy and data: `~/MarketData/politics`
  (`install.sh` never touches its `data/`, `kalshi/` or `outputs/`).
- Hourly job at :25: `collectors/politics_job.py` (prices, headlines, then `run_all.py`, which writes `outputs/data.json`).
- Page: `dashboard/static/politics.js`, `politics.css`; `game_engine.js` served at `/politics-engine.js`.
- The original of the political machine is in `Vibe Coding/box of scraps/` (copied 2026-11-06); this repo's copy is the live one.

**Past prices** (`backfill_history.py`, the 2:25 am run): Kalshi candles and Polymarket's `data-api.polymarket.com/v2/prices-history`
(since 2026-12-15; the old `clob` address was retired). Rerun by hand from `~/MarketData/app`: `politics_job.py --daily`.

## Inputs
Candidate ratings `politics/ratings.json`, set by fixed rules from sourced evidence in `politics/ratings_evidence.md`
(still mostly Claude's drafts). Change evidence, then re-apply the rule; never nudge a number
(`_shared/answer-style.md`). Keep market prices out of the raw model's evidence.

## Rules
Forecast logs are hash-chained: never edit them. `run_all.py --log` stays manual on purpose.

## Check your work
The politics tests (`politics/test_*.py`); the `politics` run is ok; the tab's sections load.

## Open items
- The owner's review of the researched ratings (see HANDOFF "What needs you").
- The politics-to-sectors tracker was set aside by the owner on 2026-11-10: don't propose it again until closer to 2028.
