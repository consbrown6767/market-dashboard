# Gamma: the breakout tracker

## What it is
Tests one idea: when a liquid large-cap stock breaks above its options call wall and holds, dealer hedging pushes
it further up. It makes predictions and grades them; it never trades. Live forward test since 2026-11-09. About one
prediction a week, so its 30-prediction verdict is more than six months away.

## Files
- **Rules:** `collectors/scoring.py` (tests `test_scoring.py`). **Agreed with the owner: never change unasked.**
- Data and grading: `collectors/strategy_collector.py` (job `strategy`, every 5 min, 09:25-16:30 weekdays;
  `replay` reruns past days with point-in-time inputs).
- Stocks and sector ETFs: `shared/strategy.json` (then `install.sh`).
- Page: `dashboard/static/gamma.js`; routes `/api/gamma`, `/api/gamma_bars`.
- Design: `docs/gamma-strategy/` (`HANDOFF.md`, `SCORING.md`); full detail in README "Gamma tab".
- The original of the gamma strategy is in `Vibe Coding/box of scraps/` (copied 2026-11-06); this repo's copy is the live one.

## Data
`strategy_levels`, `strategy_events` (written once, never changed), `strategy_grades`, `strategy_state`,
`strategy_bars_5m` (not backed up; can be downloaded again). Inputs: OCC open interest, option snapshots, SIP 5-minute bars.

## Rules
**Changing a rule** (for example `VOLUME_MULTIPLE`, now 1.5: cumulative volume above 1.5x its 20-day average at
decision time) needs the owner's clear OK. It's a new version: predictions made under the old rules stay as they
are and are scored on their own, and the change, its date and the reason go in `docs/gamma-strategy/SCORING.md`.
The rules and their numbers are listed at the top of `scoring.py`.
Live days (`mode = live`) and the 2026-10-27 to 11-06 replay are kept apart; only live days count. No free
short-interest data, so that point is never earned (scores run 0 to 2).

**Missing days:** a day with no open interest collected can't be filled in later. Dec 8-11, 2026 are missing (Mac off).

## Check your work
`test_scoring.py` passes; the `strategy` run is ok; the Gamma tab shows today's levels.

## Open items
Sector matches in `shared/strategy.json` are Claude's picks (ORCL, PLTR → XLK; LLY → XLV; TSM → SMH), never
confirmed by the owner.
