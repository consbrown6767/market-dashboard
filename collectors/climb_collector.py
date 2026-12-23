# Climb tab, background job: keeps what the weather models said a few hours ahead, to compare with the gauges.
#
# Every 3 hours, for each crag in shared/climb_crags.json (read in place), stores the American (GFS) and European
# (ECMWF) models' hourly rain for the next 12 hours, as issued. Rows are never edited. The Climb tab then takes, for
# each past hour, the latest forecast made before that hour (normally 1-4 hours ahead), next to the measured rain.
# The gauges stay the main measure; these forecasts don't feed the dryness model.
#
# It also saves the Climb tab's odds (dashboard/climb.py, imported in place) for each crag and the next 7 days, from the
# new rock model and the old drying-hours model, so both can be graded against field reports. Table climb_odds.
#
# Table climb_rain_forecast: one row per crag, model, run and hour. valid_hour is the hour's END, US Eastern.
from __future__ import annotations

import json
import sys
import traceback
import urllib.parse
from datetime import datetime, timedelta

from options_collector import ET, PROJECT_DIR, connect, finish_run, http_get, start_run

CRAGS = PROJECT_DIR / "shared" / "climb_crags.json"
MODELS = {"gfs_seamless": "american", "ecmwf_ifs025": "european"}
HOURS_AHEAD = 12
SCHEMA = """
CREATE TABLE IF NOT EXISTS climb_rain_forecast (
    crag_id TEXT, model TEXT, issued_at TEXT, valid_hour TEXT, lead_h INTEGER, rain_in REAL,
    PRIMARY KEY (crag_id, model, valid_hour, issued_at)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS climb_odds (
    crag_id TEXT, date TEXT, issued_at TEXT, model TEXT, prob REAL, prob_old REAL, versions INTEGER,
    PRIMARY KEY (crag_id, date, issued_at)
) WITHOUT ROWID;
"""


def save_odds(db) -> tuple[int, list[str]]:
    sys.path.insert(0, str(PROJECT_DIR / "dashboard"))
    import climb
    import climb_rock
    page = climb.build()
    at, bad = page["now"], [f"{c['id']}: {c['error']}" for c in page["crags"] if c.get("error")] + page["ensemble_problems"]
    rows = [(c["id"], d["date"], at, climb_rock.VERSION, d["prob"], d["prob_old"], c["odds"]["versions"])
            for c in page["crags"] if not c.get("error") for d in c["days"]]
    db.executemany("INSERT OR IGNORE INTO climb_odds VALUES (?,?,?,?,?,?,?)", rows)
    db.commit()
    return len(rows), bad


def collect(db) -> tuple[str, int, str]:
    crags = json.loads(CRAGS.read_text())["crags"]
    now = datetime.now(ET)
    this_hour = now.replace(minute=0, second=0, microsecond=0, tzinfo=None)
    rows, empty = [], []
    for model, name in MODELS.items():
        q = urllib.parse.urlencode({
            "latitude": ",".join(str(c["lat"]) for c in crags), "longitude": ",".join(str(c["lon"]) for c in crags),
            "hourly": "precipitation", "models": model, "forecast_days": 2, "timezone": "America/New_York",
            "precipitation_unit": "inch"})
        data = json.loads(http_get(f"https://api.open-meteo.com/v1/forecast?{q}"))
        data = data if isinstance(data, list) else [data]
        if len(data) != len(crags):
            raise RuntimeError(f"{name}: asked for {len(crags)} crags, got {len(data)}")
        for c, d in zip(crags, data):
            n = len(rows)
            for t, v in zip(d["hourly"]["time"], d["hourly"]["precipitation"]):
                # Lead 2 = the first hour that starts after now; the hour in progress isn't a forecast.
                lead = round((datetime.fromisoformat(t) - this_hour) / timedelta(hours=1))
                if v is not None and 2 <= lead <= HOURS_AHEAD + 1:
                    rows.append((c["id"], name, now.isoformat(timespec="seconds"), t, lead - 1, v))
            if len(rows) == n:
                empty.append(f"{name} {c['id']}")
    db.executemany("INSERT OR IGNORE INTO climb_rain_forecast VALUES (?,?,?,?,?,?)", rows)
    db.commit()
    return "partial" if empty else "ok", len(rows), f"crags={len(crags)}" + (f" no data: {', '.join(empty)}" if empty else "")


def main() -> int:
    db = connect()
    db.executescript(SCHEMA)
    run_id = start_run(db, "climb")
    try:
        result = collect(db)
        try:
            n, bad = save_odds(db)
        except Exception as e:
            db.rollback()
            n, bad = 0, [f"odds: {e}"]
        result = ("partial" if bad else result[0], result[1] + n, result[2] + f" odds={n}" + (f" problems: {'; '.join(bad)}" if bad else ""))
    except Exception as e:
        db.rollback()
        result = ("failed", 0, f"{e}\n{traceback.format_exc()[-1500:]}")
    finish_run(db, run_id, *result)
    print(f"[{datetime.now(ET):%Y-%m-%d %H:%M:%S}] climb run {run_id}: {result[0]} rows={result[1]} {result[2][:400]}")
    return 0 if result[0] in ("ok", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
