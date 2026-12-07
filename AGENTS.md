# Market Dashboard: start here

A local research dashboard (no trading) at http://127.0.0.1:8765, also http://Connors-Macbook-Pro-2.local:8765
on the home Wi-Fi (no login; edits are accepted only from this Mac). Background jobs on this Mac feed it.

**How to use these files:** read this page, then only the files the table below names for the task. Each
area's `CONTEXT.md` says what it uses, what's safe to change, its rules and how to check the work.
`README.md` is the full reference (open only the section you need). `reference.md` is the owner's one-file
overview. The plan is `docs/ROADMAP.md`.

## Always, on every task

1. **Short, plain-English answers**, from a strategy level, with no jargon assumed. Answer the question asked.
   Never put words in the owner's mouth, and say whose forecast or idea something is. → `_shared/answer-style.md`
2. **Ask before big or structural changes.** Small, clear fixes can go ahead. Don't move or reorganize files
   on your own.
3. **Research only.** No trades, no personal investment advice. Secrets are never printed, copied or sent.
   Some records are never edited. → `_shared/limits.md`
4. **Work only in this folder** (`~/Code/market-dashboard`). The old iCloud copy (`Vibe Coding/Market Dashboard/`)
   is obsolete: never edit or run anything there. Only its `backups/` folder is still used, for the nightly backups.
5. **Jobs run copies.** After editing a collector, a copied `shared/*.json` or `politics/`, run
   `zsh collectors/install.sh` at a quiet minute. After editing `dashboard/server.py`, restart the server.
   → `_shared/install-and-jobs.md`
6. **Test for real** (the browser, the job itself) and report honestly, including what failed or was skipped.
7. **Finish properly:** update what the change touched (`reference.md`, the Research list, the area's
   `CONTEXT.md`), then commit. Never commit data, logs, keys or backups. → `_shared/upkeep.md`
8. **The plan** (`docs/ROADMAP.md`, agreed 2026-11-16): decision support and forecasting come first, with one
   research bet at a time. No more backtests on data already looked at, and no new tabs for new data sources.
   Each new piece in step 3 or 4 needs the owner's OK.

## Where to go

| If the owner asks... | Read |
|---|---|
| "test / backtest X", "does X beat the market", a new strategy idea | `areas/research/CONTEXT.md`, then `_templates/study/` and `_shared/testing-standards.md` |
| "what are the odds of X", "log my forecast", "how did my forecast do" | `areas/forecasts/CONTEXT.md` |
| "how is model X doing", Scorecard, S&P move size, stock direction, paper record | `areas/scorecard/CONTEXT.md` |
| ski conditions, snowfall, snowmaking, a resort's runs and lifts | `areas/snow/CONTEXT.md` |
| climbing conditions, a crag, field reports, the dry-rock model | `dashboard/climb.py` (its top comment), settings `shared/climb_crags.json` |
| "what's going on with X", news, shipping, Hormuz, the Fed calendar | `areas/news/CONTEXT.md` |
| "why did the market move", options, spreads, Polymarket, the Today tab, economy gauges | `areas/markets/CONTEXT.md` (then `areas/news/` for headlines) |
| phone alerts, a failed job, dashboard down, installing, backups, disk space | `areas/ops/CONTEXT.md` |
| the Gamma tab (breakout tracker) | `areas/gamma/CONTEXT.md` |
| the Politics tab, 2028 odds, Senate seats | `areas/politics/CONTEXT.md` |
| the NVIDIA data center demand forecast | `nvda_forecast/PLAN.md` |
| a new tab or feature | `docs/ROADMAP.md` first, then the closest area, then propose before building |
| anything else | `README.md`'s headings, then ask |

## Folder map

| Folder | What's in it |
|---|---|
| `collectors/` | every job, model and study script (one `.py` each), `install.sh`, tests |
| `dashboard/` | `server.py` (read-only JSON API) and `static/` (one `.js` per tab) |
| `shared/` | lists and settings as JSON (watchlist, resorts, news feeds, the Research list) |
| `docs/` | `ROADMAP.md`; one folder per study or model (`PLAN.md`, `README.md`); `INDEX.md` (generated list of studies) |
| `politics/` | the political game machine (code and inputs) |
| `nvda_forecast/`, `research/` | the NVIDIA demand forecast; one-off scripts |
| `areas/` | one `CONTEXT.md` per area of the project |
| `_shared/` | rules that apply to every task |
| `_templates/` | starting points (`study/`: plan, run, write-up) |
| `_tools/` | helper scripts and checks (`study_index.py`, `walk-test.md`) |

**Outside the repo:** `~/MarketData/` holds `options.db` (the database), `app/` (the running copies), `logs/`,
`.venv/` (Python), `politics/`, and one output folder per study. `~/.config/market-dashboard/` holds keys and
the alert channel: never print them.
