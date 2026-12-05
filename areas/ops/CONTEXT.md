# Ops: jobs, alerts, backups, storage

## What it is
Keeping the 18 jobs and the dashboard server running, telling the owner when something breaks, and backing up
what can't be downloaded again.

## Where to look first when something's wrong
1. The Status tab, or `~/MarketData/.venv/bin/python ~/MarketData/app/options_collector.py status`.
2. What the watchdog would send right now: `~/MarketData/.venv/bin/python ~/MarketData/app/watchdog.py dry`.
3. The job's log: `~/MarketData/logs/<job>.log`; its rows in `runs`.
4. Are the running copies current? `diff -rq collectors ~/MarketData/app` (only files `install.sh` copies matter).
   Old copies there mean `install.sh` was run from somewhere else (`_shared/install-and-jobs.md`).

## Files
| Piece | Code | Job |
|---|---|---|
| Installer (copies and job definitions) | `collectors/install.sh` (`uninstall` too) | |
| Failure alerts to the owner's iPhone (ntfy) | `collectors/watchdog.py` (`test`, `dry`) | `watchdog` :20/:50 |
| Daily update at 10:00 (contents chosen by the owner; see README "Daily update" before changing) | `collectors/briefing.py` (`dry`) | `briefing` |
| Nightly backup | `options_collector.py backup` | `backup` 20:30 |
| Restore | `collectors/restore_backup.py` (steps in README "Restoring from the backup") | |
| Dashboard server | `dashboard/server.py` (always on) | `dashboard` |

## Data
`runs` (every job records itself), `~/MarketData/watchdog_state.json`. Backups go to the iCloud folder
`Vibe Coding/Market Dashboard/backups/`: `options-core.db.gz` plus one file per month (only the open month is rewritten).

## Rules
- `install.sh` at a quiet minute, with zsh, only from this repo (`_shared/install-and-jobs.md`).
- The alert channel name is a secret (`_shared/limits.md`). No email alerts.
- New jobs need no watchdog change, but must record themselves in `runs`.
- **No mute switch.** A known outage (like shipping) re-alerts once a day while it lasts. Silencing a job means a code
  change to `watchdog.py`: ask the owner first.
- The Mac must stay awake while plugged in; if it sleeps, the next check reports missed runs.

## Check your work
`watchdog.py dry` shows nothing new; the job's next run is ok; the dashboard answers at http://127.0.0.1:8765.

## Python
`~/MarketData/.venv` (uses `truststore`, because python.org Python ships without CA certificates).

## Storage
Database 2.2 GB on 2026-11-02, growing about 100-150 MB a trading day. Projected backup about 10 GB after a year.
Next levers if needed: keep Polymarket hourly for 90 days then daily; store option snapshots without repeated columns.

## Open items
- The `shipping` job fails while IMF PortWatch's chokepoint query is broken (since 2026-11-30, their side).
- Offered, no answer: an `install.sh` that reloads only changed jobs.
