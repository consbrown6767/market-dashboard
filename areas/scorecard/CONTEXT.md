# Scorecard: the prediction ledger and live models

## What it is
Every model's live record in one place, each judged against a simple guess made at the same moment. Backtests
are kept apart, behind a button. Also the live paper record of three trading rules against SPY.

## Files
| Piece | Code | Docs | Job |
|---|---|---|---|
| Prediction ledger | `collectors/ledger.py` (tests `test_ledger.py`) | README "Scorecard tab" | none (a library) |
| S&P 500 move size (live since 2026-11-10) | `collectors/spx_move.py` | `docs/spx-move/README.md` | `spxmove`, weekdays 08:05/16:50/18:20/20:50 |
| Stock direction (live since 2026-11-17) | `collectors/stock_direction.py` | `docs/stock-direction/PLAN.md`, `README.md` | `direction`, weekdays 18:40 (Tue predicts, other days resolve) |
| Paper record (since 2026-11-13) | `collectors/paper_record.py` (`status`, `verify`) | `docs/paper-record/PLAN.md`, `README.md` | `paper`, weekdays 09:10/16:40/20:40 |
| Page | `dashboard/static/scorecard.js`, route `/api/scorecard` | | |

The server imports `ledger` from `~/MarketData/app`: after editing it, `install.sh` **and** restart the server.

## Data
`predictions`, `prediction_outcomes` (hash-chained), `paper_positions`, `paper_marks` (hash-chained), `paper_skips`,
`index_daily` (SPX, VIX family), `market_gamma` (GEX), `econ_calendar` (Fed from federalreserve.gov; CPI and jobs from
`shared/release_dates.json`, refreshed yearly in a browser because BLS blocks scripts).
Stock direction: universes `shared/sp100.json`, `shared/sp500_ex100.json`; live versions `shared/stock_direction_live.json`.

## Safe to change
The page. Anything about a live model is a **new version** with the owner's OK (v1 inputs and method were
agreed). New versions of stock direction are judged live only (2026 has been seen on both universes).

## Rules
Written before the outcome, never edited, always next to a baseline, live and backtest apart; verdicts only after
30 resolved and a gap of about two standard errors. Never edit live rows (`_shared/limits.md`).

## Check your work
`ledger.verify()` and `paper_record.py verify` pass; the job's `runs` row is ok; the Scorecard tab shows the new rows.

## Open items
- S&P move size: v2 ideas in its write-up, unbuilt (need the owner's OK).
- Stock direction: nothing reliably beats the base rate; crash protection is the one input that held up.
- Confirm the fed-drift paper position was logged at the last Fed meeting.
