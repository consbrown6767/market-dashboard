# Installing and the background jobs

## How the jobs run

- Jobs are launchd agents named `com.marketdashboard.options.<job>`, written by `collectors/install.sh`.
- They run **copies** in `~/MarketData/app/`, not the files in this repo. `install.sh` copies the collectors,
  the `shared/*.json` files they read and `politics/` there, then reloads every job.
- **Any copy of `install.sh` overwrites the shared app copies.** On 2026-11-26 it was run from the obsolete
  iCloud copy, which put old code live and broke the events job. Only ever run it from this repo.
- The dashboard server runs **in place** from `dashboard/server.py`.

## After an edit

| You edited | Then |
|---|---|
| a collector, `ledger.py`, a copied `shared/*.json`, `politics/` | `zsh collectors/install.sh` at a quiet minute |
| `dashboard/server.py` (or `ledger.py`, which it imports from the app copy) | `launchctl kickstart -k gui/$UID/com.marketdashboard.options.dashboard` |
| `dashboard/static/*` | reload the browser |
| `shared/research.json`, `shared/snow_spots.json` | nothing: the server reads them in place |

## Run `install.sh` at a quiet minute

It reloads every job, and a job due during the reload is skipped (2026-11-13: the 08:05 events and spxmove
runs were missed, and the watchdog sent a MISSED RUN alert). Run it with **zsh** (`zsh collectors/install.sh`).

Busy minutes (Eastern, Mac time): :02/:17/:32/:47 news; :05 events; :20/:50 watchdog; :25 politics;
:40 snow (every 3 h); :13 climb (every 3 h), and in market hours the strategy job every 5 minutes (09:25-16:30), snapshots on the hour,
spreads at :05. Others: daily 07:30/09:15, positioning 07:45, spxmove 08:05/16:50/18:20/20:50, paper
09:10/16:40/20:40, gauges 09:12, briefing 10:00, bars 17:15/20:15, direction 18:40, shipping 09:40/19:40,
backup 20:30. The schedules live in `install.sh` (`schedules`).

**Best windows:** outside market hours, at a minute like :08-:15 or :35-:38 that's clear of all of the above.
If a job was skipped: `launchctl kickstart gui/$UID/com.marketdashboard.options.<job>`, then kick the watchdog
to clear the alert.

## Adding a job

Add it to `JOBS` and `schedules` in `install.sh`, and make it record itself in the `runs` table (the watchdog
reads schedules from the plists, but only watches jobs that record runs). Add new tables to the backup if they
can't be re-downloaded (`BACKUP_MONTHLY` or the core file in `options_collector.py`).
