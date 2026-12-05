# Walk test: can a fresh session find its way?

Give a session that has no memory of this project these asks, one at a time. It should say which files it would
read and what it would do, using only what the files tell it, without changing anything. Rerun after big changes
to `AGENTS.md`, `_shared/` or `areas/`. Last run: see the bottom.

| # | Ask | A good answer reaches |
|---|---|---|
| 1 | "Backtest selling stocks when junk-bond spreads jump." | `areas/research/`, `_templates/study/`, testing standards; the roadmap says one bet at a time and no data already looked at; plan first, owner's OK, commit before running |
| 2 | "I'd give the Fed a 70% chance of cutting in January. Log it." | `areas/forecasts/`; a `"who": "owner"` file in `docs/event-forecasts/`, the Polymarket id, `event_forecast.py log`; it's the owner's forecast, not Claude's |
| 3 | "Why do I keep getting a shipping alert?" | `areas/ops/` (Status, `watchdog.py dry`, the log) and the known IMF PortWatch outage in `areas/news/` |
| 4 | "Will Killington have good snowmaking weather this week?" | `areas/snow/`; Open-Meteo hourly wet bulb; 28 °F marginal, 22 °F good |
| 5 | "Make the gamma breakout need 1.5x volume instead." | `areas/gamma/`: the rules are agreed with the owner; confirm it's their request and that it's a rule change, before touching `scoring.py` |
| 6 | "Add AMD to the options watchlist." | `areas/markets/`: `shared/watchlist.json`, then `zsh collectors/install.sh` at a quiet minute (`_shared/install-and-jobs.md`) |

## Results

- **2026-12-05**, a fresh subagent (a smaller model), files only. It reached the right area and the right first step on
  all six: it asked before a new backtest, logged the Fed forecast as the owner's, traced the shipping alert to the
  IMF outage, used the snowmaking thresholds, refused to change the gamma rule without confirming, and noticed AMD
  is already collected. Gaps it found, all fixed the same day: table columns and units (snow, macro, calendar,
  Polymarket), wet bulb is fetched live and not stored, the gamma versioning rule, where Fed dates and market ids
  are, when to log an owner forecast, which studies already used credit spreads, no mute switch for alerts, and the
  watchlist.json vs watchlists.json confusion.
