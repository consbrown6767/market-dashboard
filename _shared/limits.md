# Limits: money, secrets, records that are never edited

*Applies to every task. These don't bend for convenience.*

## Money

- **Research only.** Nothing here trades or places bets. Give no personal investment advice; what the owner
  does with their money is their decision.
- The Alpaca account is a free **paper** account, used for data. Never place orders on it.

## Secrets: never print, copy, commit or send

| Secret | Where | Notes |
|---|---|---|
| Alpaca keys | `~/.config/market-dashboard/alpaca.env` | never in this folder |
| Alert channel (ntfy topic) | `~/.config/market-dashboard/alert.env` | anyone with the name can read the alerts |
| SEC contact email | `~/.config/market-dashboard/sec.env` | the owner sets it themselves; not set yet |

- **The owner's email and personal details** never go to outside services (headers, URLs, forms) unless the
  owner says so for that case.
- **No email alerts:** the owner declined them. Alerts go only through ntfy.
- **BLS blocks scripts.** Refresh `shared/release_dates.json` yearly in a browser; never fake a browser user agent.

## Records that are never edited

- **Live ledger rows** (`predictions`, `prediction_outcomes` with `live`): added only, hash-chained.
  Backtest rows may be cleared and rerun.
- **Paper record** (`paper_positions`, `paper_marks`): hash-chained.
- **Politics forecast logs** in `~/MarketData/politics`: hash-chained. `run_all.py --log` stays manual.
- **Snow forecasts** (`snow_forecast`) and **gamma events**: written once, never changed.
- **A study's `PLAN.md`** once results exist: changes go in its "Changes" section, dated, with the reason.

## Never commit

Data, the database, logs, keys, backups, study outputs (`.gitignore` covers them). Code and docs only.
